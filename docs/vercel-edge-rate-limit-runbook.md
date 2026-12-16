---
doc_id: vercel-edge-rate-limit-runbook
title: Vercel 边缘限流落地说明（Hobby 定稿：只上 admin 登录规则）
version: 1.1.0
status: hobby-final（2026-12-16 确认 Hobby 套餐；只应用 admin 登录规则，尚未应用）
last_updated: 2026-12-16
owner: Sean Lu
related:
  - path: deploy/vercel/admin-login-rate-limit.json
    role: 待应用的 admin 登录边缘限流规则（本批唯一要上的一条）
  - path: deploy/vercel/contact-form-rate-limit.json
    role: contact 表单规则——**Hobby 下不启用**，仅作 Pro 升级后的备用 payload
  - path: pages/middleware.py
    role: 应用层 AdminLoginRateLimitMiddleware（per-instance，非分布式）
  - path: pages/views/views_contact.py
    role: 应用层 contact 限流（CONTACT_RATE_LIMIT=3/600s，per-instance）
---

# Vercel 边缘限流落地说明（Hobby 定稿）

> **一句话**：项目已确认是 **Vercel Hobby**，每项目只能有 **1 条限流规则**，因此
> **只上 `admin-login-rate-limit.json`（60s / 5 次 / IP）**；`/contact/` 的边缘规则
> **Hobby 下不启用**，靠应用层 `CONTACT_RATE_LIMIT`（3 次/600s）兜底。Pro 升级后的
> 启用路径见 §10 附注。**本文档本身不调用任何 Vercel API**，应用动作由你自己执行。

## 0. 为什么要落到边缘（应用层挡不住什么）

| 层 | 位置 | 计数范围 | 冷启动后 | 抗「换 IP 之外」的绕过 |
|---|---|---|---|---|
| 应用层 | `pages/middleware.py`（admin 登录）、`pages/views/views_contact.py`（contact） | 每个函数实例一个 LocMem cache | 计数清零 | 不能 |
| 边缘 | Vercel Firewall（本文） | 项目级，按区域 | 不受部署影响 | 能（跨实例/跨冷启动） |

结论：应用层是**兜底 + 渐进延迟**（即使边缘规则缺失也不会更差），真正的分布式刹车只能
是边缘规则。两层都要，别把任何一层当成"硬防线"。

Hobby 下的实际形态：`admin/login/` = 应用层 + 边缘两层；`/contact/` = **只有应用层**
（边缘那条因套餐限制不启用，见 §3）。

## 1. 规则复核结论（2026-12-16）

原规则文件在 `docs/archive/vercel-firewall-rate-limit.json`，只有一个动作、且被判为
「历史归档」——但它其实是**待执行配置**，不是历史文档，因此已移到 `deploy/vercel/`
（一条规则一个文件，每个文件就是一个完整的 `PATCH` 请求体）。

⚠️ **Hobby 定稿（2026-12-16）**：下表前四行（contact）**只改文件、不启用**——Hobby
每项目只允许 1 条限流规则，名额给了 admin 登录；contact 的边缘规则留作 Pro 备用 payload。
最后一行（admin 登录）是本批**唯一要上**的一条。

| 项 | 原规则 | 复核结论 | 现在 |
|---|---|---|---|
| 路径 | `^/contact/` | 🔴 **只覆盖英文**。站点走 `i18n_patterns`，`/fr/contact/`、`/ar/contact/` 都是真实路由，原正则对它们完全不生效 | `^/(?:(?:fr|es|de|ru|ar)/)?contact/?$`（Hobby 下不启用） |
| 方法 | `POST`（`op: re`） | 正确，表单只有 POST 会写库/发信 | 保持（收紧为 `^POST$`） |
| 阈值 | 60s / 10 次 / IP | 合理：正常访客 1–2 次，10 次/分钟只可能是机器人 | 保持（Hobby 下不启用） |
| 动作 | `rate_limit` + `deny` | ⚠️ `deny` 在 Vercel 是 **403** 拦截页，不是 429。面板里默认的那一项才是 429 | 保留 `deny`（见 §2 末尾取舍） |
| admin 登录 | 无 | 🔴 线上 2026-12-16 实测：连续 5 次错误密码全部 200，无 429、无锁定 | **新增并启用**：`^/(?:(?:fr|es|de|ru|ar)/)?admin/login/?$`，60s / 5 次 / IP，`deny` |

阈值为什么是 5 次/分钟（登录）而不是 10：管理员正常 1–2 次就进去了，5 次/分钟对人是
三倍余量，对爆破是 5 倍减速；再低会把「密码管理器自动重试 + 手抖」也拦掉。

## 2. 与应用层阈值的关系（不矛盾，但别指望它们精确对齐）

> ⚠️ Hobby 定稿后这张表的「边缘」列**线上并不存在**（contact 规则不启用）：Hobby 下
> `/contact/` 只有应用层 `CONTACT_RATE_LIMIT=3 次/600s` 在挡，第 4 次就提示
> 「Too many messages…」。表里的边缘列是 §10 Pro 升级后的行为，保留是为了说明阈值为什么这么定。

| 场景 | 应用层（contact 3 次/600s） | 边缘（10 次/60s，Hobby 不启用） | 谁先拦（Pro 升级后） |
|---|---|---|---|
| 正常访客 1–2 次 | 放行 | 放行 | 都不拦 |
| 同一会话第 4 次提交（10 分钟内） | **拦**，页面提示「Too many messages…」 | 放行（才 4 次） | 应用层 |
| 无 cookie 机器人 1 分钟内 15 次 | 第 4 次起拦（键退化为纯 IP） | 第 11 次起 403 | 应用层先，边缘补刀 |
| 分布式/多实例刷（应用层计数被分散） | 每个实例各自 3 次 | 按 IP 累计 | 边缘 |

要点：

- 应用层 `CONTACT_RATE_LIMIT` 是**线索质量闸**（防止同一访客反复灌表单），计数发生在
  字段校验**之前**，所以校验失败也吃额度，第 4 次就看到提示——这是既有语义，本批**没有改**。
- 边缘规则是**洪水闸**，10 次/分钟的门槛刻意留在应用层之上，保证正常访客永远先看到
  友好的中文/英文提示，而不是 Vercel 的空白 403 页。
- 因此「边缘 10/60s + 应用 3/600s」不构成矛盾，也不需要改 `CONTACT_RATE_LIMIT`。
  如果以后希望边缘更早生效（例如应用层被冷启动打得形同虚设），建议值是把边缘降到
  **5 次/60s**——仍然是人类的 5 倍余量；但这会让「友好提示优先」变成「403 优先」，
  属于产品取舍，不是技术缺陷。
- 状态码取舍：`deny` = 403（浏览器看到 Vercel 拦截页）；面板默认项 = 429
  （`Too Many Requests`，更贴近应用层的 429 语义）。两者都能挡爆破，只是文案与可观测性
  不同。想统一成 429：在面板里把 Then action 选成默认的 429 那一项保存即可，
  JSON 侧对应的枚举值以「面板保存后 GET 一次拿到的回显」为准，不要凭猜。

## 3. 动手前的准备

1. **项目定位与套餐（已确认：Hobby）**
   - `npx vercel link` 之后 `npx vercel project ls`，或面板 URL
     `vercel.com/<team>/<project>/settings` 里拿 `projectId`（`prj_…`）；
     个人账号没有 `teamId`，团队账号才有（`team_…`）。
   - ✅ **2026-12-16 已确认：Hobby 免费套餐**。由此有两条硬限制（Vercel 文档 2026-08 版）：
     - 每个项目**只能有 1 条限流规则**（Hobby 的 rate limit 配额就是 1 条）；
     - 自定义防火墙规则总数也只有 **3 条**（Pro 才有 40 条限流规则）。
   - 因此**定稿**：这唯一 1 条名额给 **admin 登录**（站点唯一的高权限入口，且线上实测
     此前毫无限制）；`/contact/` **不占名额**，靠应用层 `CONTACT_RATE_LIMIT`（3 次/600s）
     兜底，第 4 次提交由应用层提示「Too many messages…」。
   - 升级 Pro 之后再按 §10 把 contact 那条补上（额度足够，两条并存）。
   - 限流计数**按区域**统计：攻击者分布在多个区域时可以超过单个区域的阈值。
2. **确认规则尚未存在**（见 §5 的 GET），避免 `rules.insert` 重复插入同名规则。
3. **规则不会自动生效**：所有改动先落成 draft，必须在面板 `Review Changes → Publish`
   （或 CLI `vercel firewall publish`）之后才对线上生效。

## 4. 方式 A：面板手点（推荐，字段与 JSON 一一对应）

**Hobby 下只做一条**：`deploy/vercel/admin-login-rate-limit.json`
（`contact-form-rate-limit.json` 跳过，见 §10）。

1. 打开 `vercel.com/dashboard` → 选中项目 → 左侧 **Firewall**。
2. 右上角 **Configure** → **+ New Rule**。
3. **Name**：填 JSON 里的 `value.name`（例：`Rate limit admin login (POST /admin/login/, all 6 locales)`）。
4. **Configure（If）**：加两条条件（默认 AND，两条都必须成立）
   - 条件 1：参数选 **Request Path**，运算符选 **Matches Expression**，值填
     `^/(?:(?:fr|es|de|ru|ar)/)?admin/login/?$`
   - 条件 2：参数选 **Method**，运算符选 **Equals**，值选 `POST`
5. **Then**：动作选 **Rate Limit**（首次使用会弹一次计费说明，选 Continue）。
6. 算法选 **Fixed Window**；**Time Window** = `60` 秒；**Request Limit** = `5`。
7. **Key**：勾 **IP Address**（Hobby 只提供 IP / JA4，User Agent、自定义 Header 要 Enterprise/Priority，也用不上）。
8. 超出限量后的动作：**Deny**（= JSON 里的 `"action": "deny"`；想要 429 就选默认那一项）。
9. **Save Rule** → 右上角 **Review Changes** → **Publish**。
10. 打开 **Firewall → Overview**，在流量分组下拉里选这条规则，确认它能被看到。

字段对照表：

| JSON | 面板字段 |
|---|---|
| `value.conditionGroup[0].conditions[0]`（`type: path`, `op: re`） | If → Request Path → Matches Expression |
| `value.conditionGroup[0].conditions[1]`（`type: method`） | If → Method → Equals `POST` |
| `rateLimit.algo: fixed_window` | 算法 Fixed Window |
| `rateLimit.window: 60` | Time Window 60s |
| `rateLimit.limit` | Request Limit |
| `rateLimit.keys: ["ip"]` | Key → IP Address |
| `rateLimit.action: deny` | 动作 Deny（429 则是默认那一项） |

## 5. 方式 B：REST API（token 只从环境变量读）

> 端点与请求体格式来自 Vercel 官方 KB 示例（`PATCH /v1/security/firewall/config`）。
> **不要**把 token 写进仓库、文档或 shell 历史：下面一律用 `$env:VERCEL_TOKEN` /
> `$VERCEL_TOKEN`。

准备环境变量（PowerShell 5）：

```powershell
$env:VERCEL_TOKEN      = '<在本机设置，不要提交>'
$env:VERCEL_PROJECT_ID = 'prj_xxx'
$env:VERCEL_TEAM_ID    = 'team_xxx'   # 个人账号留空
```

bash/zsh：

```bash
export VERCEL_TOKEN='...'
export VERCEL_PROJECT_ID='prj_xxx'
export VERCEL_TEAM_ID='team_xxx'   # 个人账号留空
```

**第 1 步：读现状（也是 dry-run，最安全）**

```powershell
curl.exe -sS "https://api.vercel.com/v1/security/firewall/config?projectId=$env:VERCEL_PROJECT_ID&teamId=$env:VERCEL_TEAM_ID" `
  -H "Authorization: Bearer $env:VERCEL_TOKEN"
```

```bash
curl -sS "https://api.vercel.com/v1/security/firewall/config?projectId=$VERCEL_PROJECT_ID&teamId=$VERCEL_TEAM_ID" \
  -H "Authorization: Bearer $VERCEL_TOKEN"
```

看两点：① 是否已经有同 `name` 的规则（有就跳过 insert，改 `rules.update`）；
② 返回里的 `draft` / `active` 结构，确认你的账号这套端点可用（若返回 404，
直接走 §4 面板路径，别跟端点较劲）。

**第 2 步：应用（Hobby 下只发这一个文件）**

```powershell
curl.exe -sS -X PATCH "https://api.vercel.com/v1/security/firewall/config?projectId=$env:VERCEL_PROJECT_ID&teamId=$env:VERCEL_TEAM_ID" `
  -H "Authorization: Bearer $env:VERCEL_TOKEN" `
  -H "Content-Type: application/json" `
  --data-binary "@deploy/vercel/admin-login-rate-limit.json"
```

```bash
curl -sS -X PATCH "https://api.vercel.com/v1/security/firewall/config?projectId=$VERCEL_PROJECT_ID&teamId=$VERCEL_TEAM_ID" \
  -H "Authorization: Bearer $VERCEL_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @deploy/vercel/admin-login-rate-limit.json
```

🔴 **Hobby 下不要应用 `contact-form-rate-limit.json`**：套餐只给 1 条限流规则，再插一条
会被拒绝，或者把 admin 登录挤掉（谁先谁后取决于返回顺序，两种都不可接受）。它只作为
Pro 升级后的备用 payload，见 §10。

**第 3 步：发布（不发布 = 没生效）**

- 面板：Firewall → 右上角 **Review Changes** → **Publish**；
- 或 CLI（新版才有该子命令，报 `unknown command` 就用面板）：
  `npx vercel firewall publish --yes`（需先 `vercel link`）。

**第 4 步：回读确认**

再跑一次第 1 步的 GET，确认这条 admin 登录规则在 `active` 里、`limit`/`window`/`keys` 与
JSON 一致（应恰好只有 1 条限流规则）。`PATCH` 是**增量**接口：重复执行会插入重复规则，
所以每次应用前先 GET。

## 6. 验证（打自己，不压测）

**先做一个"不拦流量"的 dry-run**（可选但推荐）：把面板里的动作临时选 **Log** 保存并
Publish，观察 1–2 天命中量，确认不会误伤正常访客后再改回 **Deny**。

**验证 admin 登录规则**（关键：必须带 CSRF token，否则一定会 403，那是 CSRF 不是限流）

```powershell
1..7 | ForEach-Object {
  E:/Python/python3/python.exe scripts/check_admin_login.py `
    --base https://www.solaronelighting.com --probe clean
}
```

- 前 5 次应打印 `rejected: wrong username/password`（说明请求真的到达 Django 并被拒）；
- 第 6 次起应打印 `HTTP 403`（`deny`）或 `HTTP 429`，并且响应头多半带
  `x-vercel-mitigated: deny`（以实际响应为准）——那一刻请求**没有**到函数。
- 🔴 不要用裸 `curl -X POST /admin/login/` 判断：没有 `csrfmiddlewaretoken` 时 Django
  永远返回 403，你会把 CSRF 误判成限流。

**验证 contact 的应用层兜底**（Hobby 下 contact 没有边缘规则，这是唯一的闸）：

- 真实浏览器在 10 分钟内第 4 次提交，应看到「Too many messages submitted recently…」，
  HTTP 仍是 200（应用层不返回 429，这是既有语义）；
- 或本地跑 `E:/Python/python3/python.exe manage.py test pages.tests_contact`。
- 🔴 不要用裸 POST 的 403 当结论（没有 CSRF token 一定 403）。

**验证应用层仍工作**（本地）：
`E:/Python/python3/python.exe manage.py test pages.tests_admin_login_throttle`

## 7. 回滚

| 方式 | 操作 |
|---|---|
| 面板（最快） | Firewall → Configure → 选中规则 → **Disable**（或 Delete）→ **Review Changes** → **Publish** |
| API 停用 | `PATCH` body `{"action": "rules.update", "id": "<rule_id>", "value": {"active": false}}`（`rule_id` 从 GET 结果里取），然后 publish |
| API 删除 | `PATCH` body `{"action": "rules.remove", "id": "<rule_id>"}`，然后 publish |
| 全站应急 | Firewall → **Attack Challenge Mode**（挑战所有浏览器流量），它不替代限流，但能立刻止血 |

回滚后验证：重跑 §6 的 7 次循环，应当每次都打印
`rejected: wrong username/password`（不再出现 `HTTP 403`/`429`）。

## 8. 不要做的事

- ❌ 不要把 `VERCEL_TOKEN` 写进 `vercel.json`、`docs/`、脚本或 shell 历史。
- ❌ 不要把 `rate_limit` 写进 `vercel.json`：它不支持，只有 Firewall（面板/API）才有。
- ❌ 不要对生产做压力测试来"验证限流"（本机也没有 token，本批未调用任何 API）。
- ❌ 不要把 `deploy/vercel/*.json` 当成历史文档挪回 `docs/archive/`——它们是待执行配置。

## 9. 待办勾选（Hobby 定稿，需要你执行）

- [ ] 面板或 API 应用 `deploy/vercel/admin-login-rate-limit.json`（**只这一条**）。
- [ ] Review Changes → Publish。
- [ ] 按 §6 验证（带 CSRF、7 次循环），把 `x-vercel-mitigated` 与状态码记进
      `docs/生产环境测试方案.md` 的用例结果。
- [ ] 决定状态码策略：`deny`（403）还是面板默认的 429；决定后回写本文件与 JSON。
- [ ] ~~应用 `contact-form-rate-limit.json`~~ —— Hobby 下**不做**，靠应用层兜底（§10 是 Pro 路径）。

## 10. 附注：升级 Pro 后的 contact 启用路径

Hobby 的 1 条限流名额已被 admin 登录占用，contact 规则文件先留在
`deploy/vercel/contact-form-rate-limit.json`（文件内 description 已标注「Hobby 下不启用」）。
升级 Pro（限流规则上限 40 条）之后按顺序做：

1. 先 GET 确认现有规则（应只有 admin 登录那条）；
2. `PATCH` 应用 `contact-form-rate-limit.json`（命令同 §5 第 2 步，只换文件名）；
3. Review Changes → Publish；
4. 建议先把该规则动作临时设为 **Log** 观察 1–2 天命中量，确认无误伤再改回 **Deny**；
5. 验证方式同 §6（必须带 CSRF 的真实表单，别用裸 POST 的 403 当结论）；
6. 回写本文件与 `deploy/vercel/contact-form-rate-limit.json` 的「不启用」标注为已启用。

阈值建议不变（60s / 10 次 / IP）：应用层 3 次/600s 仍是「线索质量闸」，边缘 10 次/60s 是
「洪水闸」，两者单位不同、不冲突；若希望边缘更早生效可降到 5 次/60s（产品取舍，见 §2）。
