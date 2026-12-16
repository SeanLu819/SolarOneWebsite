# 可观测性三件套 — 运维手册（2026-12-16）

面向「线上出事了怎么知道」的最小闭环。三件事互相独立，**都靠 env 门控：不配就是静默降级，
不会影响站点启动**。

| # | 解决的问题 | 依赖 | 不配的后果 |
|---|---|---|---|
| 1 | 线上 500 没人知道 | `SENTRY_DSN`（+ 依赖 `sentry-sdk`） | 无错误聚合，只能翻 Vercel 单次部署日志 |
| 2 | 整站/关键页挂了没人知道 | GitHub Actions schedule（无需 secret） | 等客户投诉 |
| 3 | 联系表单发信失败 = 线索丢失 | `ALERT_WEBHOOK_URL`（可选） | 只有 Vercel 日志里的 `contact.delivery_failed` |

> 背景：生产零数据库（Vercel `/tmp` SQLite 每次重部署即清空），所以**通知邮件是线索的
> 唯一持久副本**。邮件坏了 = 线索没了，而且以前只有访客知道自己「发送失败」。

---

## 1. Sentry（错误追踪，env 门控）

实现：`solarone/settings.py` 末尾 `_init_sentry()`（冒烟参数由
`pages/tests_observability.py` 的 `SentryInitTests` 钉住）。

- **只有 `SENTRY_DSN` 非空才 init**；缺失时函数直接返回 `False`，不 import、不联网。
- `traces_sample_rate` 默认 **0**（不开性能采样，避免免费配额被打满）；
  需要时用 `SENTRY_TRACES_SAMPLE_RATE` 逐环境开（如 `0.05`）。
- `environment` = `VERCEL_ENV`（Preview/Production）→ 回退 `DJANGO_ENV`；
  `release` = `APP_VERSION`（`VERSION` 文件同步的那个版本号）。
- `send_default_pii=False`：访客的姓名/邮箱属于 PII，不上报请求体与身份字段。
- SDK 缺失或 `init()` 抛异常都只写一条 `solarone` warning，**站点照常起来**。

### 需要配的变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `SENTRY_DSN` | 启用才填 | Sentry 项目的 ingest URL。**属于凭据，只放 Vercel env / 本地 `.env`，绝不进 git** |
| `SENTRY_TRACES_SAMPLE_RATE` | 否 | 默认 0；填 `0.05` 之类的比例才采样性能 |

`VERCEL_ENV` / `DJANGO_ENV`、`APP_VERSION` 不用配（平台/代码自带）。

### 验证

1. 本地：不配 `SENTRY_DSN` 跑 `manage.py check`，必须 0 issue、无 warning（证明默认完全惰性）。
2. 线上：配好 DSN 后访问一个必然 404 的路径（Sentry 不一定收 404）——更可靠的做法是等
   下一次真实异常，或在 Sentry 项目里用 "Send test event" 验证 DSN 正确。
3. 版本对齐：Sentry 里的 `release` 应等于 `VERSION` 文件内容；发版后新事件应挂到新 release。

---

## 2. 线上烟雾测试（GitHub Actions，每小时）

- 脚本：`scripts/smoke_production.py`（**纯标准库**，可本地直接跑）。
  检查项与判定集中在 `MARKERS` / `ENDPOINTS`，每个标记都是「删掉就会红」的活断言
  （守卫 `pages/tests_smoke_production.py`，含真实渲染交叉验证）。
- 工作流：`.github/workflows/smoke.yml`，`cron: '0 * * * *'` + `workflow_dispatch`。
- 覆盖：`/`、`/products/`、`/projects/`、`/contact/`、`/sitemap.xml`、`/llm.txt`、
  `/admin/login/` —— 每项检查 **HTTP 200** + **结构标记**（`<title>`、`<nav`、
  表单字段名 `name="email"/"message"/"username"`、`<urlset`）。只看状态码不够：
  edge/错误页也可能 200。

本地跑：

```bash
E:/Python/python3/python.exe scripts/smoke_production.py
E:/Python/python3/python.exe scripts/smoke_production.py --base-url https://solar-one-website.vercel.app
```

退出码 0 = 全绿，1 = 有失败（逐项 PASS/FAIL 已打印）。

### 告警怎么来

GitHub Actions 对 **schedule 触发** 的失败会默认给「本工作流最近一次修改者」发失败邮件，
并在仓库 Actions 页标红 —— **不需要任何 secret 或外部服务**。因此：

- 不要给探测步骤加 `continue-on-error`（会让告警静默失效，守卫已断言）；
- 私有仓库若连续 60 天无提交，GitHub 会自动停用 schedule，需要在 Actions 面板点
  "Enable workflow"；
- 想换收件人/加 IM 通知，用仓库 Settings → Notifications，或后续接 `ALERT_WEBHOOK_URL`。

---

## 3. 邮件失败可观测 + 连续失败告警

实现：`pages/alerts.py`，调用点在 `pages/views/views_contact.py:_send_contact_notification`。

每次 `False`（= 线索未投递）都会：

1. 记一条**结构化日志**（logger `pages.alerts`，level ERROR）：

   ```
   contact.delivery_failed reason=SMTPAuthenticationError source_page=/contact/
   product=FL6M email_domain=example.com email_hash=9f2c… streak=2 threshold=3
   ```

   - `reason`：异常**类名**，或 `notify_email_unset`（压根没配收件人）。
   - **不含访客邮箱明文**：只有域名 + SHA-256 前 12 位（可关联同一访客，不可直接读出）。
   - `source_page` 只取 `request.path`（不带 query string）。

2. 在 cache 里累加**连续失败**计数（`contact_notify_failure_streak`，TTL 24h）；
   计数恰好等于 `CONTACT_ALERT_FAILURE_THRESHOLD`（默认 3）时**只告警一次**，
   持续故障不会变成每个访客一条告警。
3. 投递成功则计数清零（下一条线索成功后连击归零）。

### 告警渠道

`ALERT_WEBHOOK_URL` —— 任何接受 JSON POST 的地址（Slack/Discord/飞书机器人或自建中转）。
**故意不用邮件**：坏掉的通道不能当警报器。

- 超时 `ALERT_WEBHOOK_TIMEOUT`（默认 5s），失败只写 warning 日志，绝不影响访客请求。
- **未配置时降级为仅日志**：`alert.not_sent reason=no_webhook_configured`，靠 Vercel 日志
  或 Sentry 的日志告警兜底。
- payload 字段：`kind`、`streak`、`threshold`、`reason`、`source_page`、`product`、
  `email_domain`、`email_hash`、`environment`、`release`（无明文 PII）。

### 局限（必须知道）

计数落在 Django cache，也就是 **LocMem per-instance**：每次 Vercel 冷启动清零、计数不跨
实例。它只保证「单实例内一条坏连击只告警一次」，**不是**分布式故障检测器。要更硬的保证
需要 Redis/Upstash 或边缘日志告警。

### 需要配的变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `ALERT_WEBHOOK_URL` | 空 | 不配 = 仅日志 |
| `ALERT_WEBHOOK_TIMEOUT` | 5 | 秒；解析失败回退 5 |
| `CONTACT_ALERT_FAILURE_THRESHOLD` | 3 | 连续失败几次触发一次告警 |

> ⚠️ 跑测试/CI 时不要配 `ALERT_WEBHOOK_URL`，否则本地全量测试里的失败路径会真的发请求
> （守卫里已 mock，但其它模块的历史用例不会 mock）。

---

## 4. 依赖与版本上限策略

`requirements.txt` 新增：

```
sentry-sdk>=2.0,<3
```

- 下界 `2.0`：Django 集成（`sentry_sdk.integrations.django.DjangoIntegration`）的稳定 API 从
  2.x 起；再低的 1.x 行为差异大。
- 上界 `<3`：挡住大版本 breaking change（本项目其余依赖也统一用 `>=x,<y` 的写法）。
- **装了也不代表启用了**：没有 `SENTRY_DSN` 时 `sentry-sdk` 不会被 import。
- 构建期风险：`requirements.txt` 会被 Vercel 安装，装包失败会直接挂构建 —— 因此这里是纯
  Python 包（无编译扩展），且代码在 import 失败时降级，不会把「监控」变成「停机」。

---

## 5. 一份 checklist（上线前逐项确认）

- [ ] Vercel → Settings → Environment Variables 配 `SENTRY_DSN`（Production；Preview 可复用同一项目）
- [ ] （可选）配 `SENTRY_TRACES_SAMPLE_RATE`，默认留空即 0
- [ ] （可选）配 `ALERT_WEBHOOK_URL` + 阈值，并手动打一次测试告警（改小阈值触发）
- [ ] GitHub Actions 里手动触发一次 `Production smoke`，确认全绿
- [ ] 确认自己（或最近改 `smoke.yml` 的人）会收到 Actions 失败邮件
- [ ] 发版后核对 Sentry `release` = `VERSION`
