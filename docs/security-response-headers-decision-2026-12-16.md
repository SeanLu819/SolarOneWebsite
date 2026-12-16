# 安全响应头补全 + 两则决策记录（Permissions-Policy / CORP / HSTS preload / 静态 404 长缓存）

> 日期：2026-12-16 · 基线 v1.10.48 · 性质：**只加两个响应头 + 写决策，不改 HSTS 参数、不改 vercel.json 缓存规则、不提交 preload 列表**
> 线上基线（本批之前实测）：CSP(nonce)、`Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`、
> `X-Content-Type-Options: nosniff`、`Referrer-Policy: strict-origin-when-cross-origin`、`X-Frame-Options: DENY`、
> `Cross-Origin-Opener-Policy: same-origin` 均已在位；**缺** `Permissions-Policy` 与 `Cross-Origin-Resource-Policy`。

---

## 0. 结论先行

| 项 | 决策 | 一句话理由 |
|---|---|---|
| `Permissions-Policy` | **加**，9 条指令全为 `()`（空允许列表） | Django 没有对应 `SECURE_*` 设置，只能由中间件发；站点确实一个都用不到（有 grep 证据） |
| `Cross-Origin-Resource-Policy` | **加 `same-origin`** | 本站没有任何需要被跨源当子资源加载的东西；`cross-origin` 反而会把已明确拒绝被嵌入的文档放开 |
| HSTS | **不动**，参数一字未改 | `preload` 是对「全站+所有子域长期 HTTPS」的承诺；本批只做事实核对，**未提交** hstspreload |
| 静态 404 带 `immutable` | **保持现状** | vercel.json 的 `headers.source` 是路径正则，无法表达「文件存在性」；任何修法都要牺牲正常静态请求的一年缓存 |
| 注入点 | 复用 `pages.middleware.ContentSecurityPolicyMiddleware` | 它已经是「每响应静态安全头」的唯一归属地，不新增机制、不往 vercel.json 塞第二套 |

---

## 1. Permissions-Policy

### 1.1 注入点与最终头值

`pages/middleware.py` → `ContentSecurityPolicyMiddleware.__call__`（同一个类，不新起中间件；
`MIDDLEWARE` 顺序不变）。实现要点：

- 值为模块常量 `PERMISSIONS_POLICY`，与 CSP 分支**互不影响**——原代码在响应已有 CSP 时
  `return response` 提前返回，若照抄会把新头一并跳过（`tests_security_headers.py:
  UpstreamOverrideTests.test_headers_land_even_when_csp_was_already_set` 钉住这点）。
- 只在响应**没有**该头时才写，视图/上游中间件可覆盖。
- CSP 的 `__NONCE__` 替换逻辑不变，admin 分支不变。

最终线上应看到的字符串（顺序固定，测试逐字比对）：

```
Permissions-Policy: autoplay=(), browsing-topics=(), camera=(), fullscreen=(), geolocation=(), interest-cohort=(), microphone=(), payment=(), usb=()
```

### 1.2 逐条依据（为什么敢全关）

先做能力盘点，再关：

| 指令 | 站点是否使用 | 证据 |
|---|---|---|
| `geolocation` | 否 | `templates/`、`static/` 全量 grep `navigator.geolocation` / `geolocation` 无命中 |
| `camera` / `microphone` | 否 | 无 `getUserMedia`、无 `<video>`/`<audio>`、无 `<iframe>`（六语模板全量 grep） |
| `payment` | 否 | 无 `PaymentRequest`；站内唯一的表单是联系表单（`contact.html`），不是支付 |
| `usb` | 否 | 无 `navigator.usb` |
| `interest-cohort` | 否（且主动退出） | 老 Chrome 的 FLoC/Topics 退出指令，仍被部分版本读取 |
| `browsing-topics` | 否（且主动退出） | Chrome 115+ 把 Topics 退出指令改名为 `browsing-topics`，`interest-cohort` 不再被读取；两条并存才能同时覆盖新旧版本，语义与 `base.html` 里 Consent Mode v2 默认 `denied` 一致 |
| `fullscreen` | 否 | 无 `Element.requestFullscreen()` 调用。注意：浏览器 **F11/菜单全屏不是 Fullscreen API**，不受该指令影响；站内图片轮播是 `<img>` 切换，不涉及全屏元素 |
| `autoplay` | 否 | 该指令只管 `HTMLMediaElement` 的自动播放；`static/css/base.css` 里的 `.hero-autoplay-toggle` / `.ps-autoplay-toggle` 是**轮播计时器**（`<img>` 幻灯片 + `setInterval`），与媒体自动播放无关，关掉不影响 |

⚠️ 后续如果加「首页背景视频」「YouTube 嵌入」「地图」这类内容，必须回到本文件新增对应指令，
否则会静默失效（浏览器不报错，只是功能被拒）。

### 1.3 为什么不写进 `vercel.json`

- Vercel 的 `headers` 规则只能匹配**路径**，而 `pages.edge_cache.py` 已记录过同一条限制
  （`source` 不含 querystring、`missing` 无通配）。安全头挂在那里等于维护两套真相：
  Django 侧改动（CSP/COOP/XFO）与边缘侧会各自演化。
- 静态资源不经过 Django 进程（见 §2.3），本来也拿不到这些头——用 `/static/(.*)` 规则反而会把
  文档级头贴到字体/图片上，收益为零、语义混乱。

---

## 2. Cross-Origin-Resource-Policy: same-origin

```
Cross-Origin-Resource-Policy: same-origin
```

### 2.1 为什么不是 `cross-origin`

CORP 描述的是「**这个响应**允许被谁当作 no-cors 子资源取用」。

- `cross-origin` 等于对全网放开：任何第三方页面都能用 `<embed>` / `<object>` / `<img src="/contact/">`
  把本站 HTML 拉进来并观察其字节。而本站已经明确拒绝被嵌入（`X-Frame-Options: DENY` +
  CSP `frame-ancestors 'none'`），再给它开一个跨源子资源通道是自相矛盾。
- `same-origin` 是二者中更严格的一个，且本站**不存在**需要跨源供应的应用响应。

### 2.2 为什么不影响 Google / 社交平台抓取

- CORP 只对**子资源**加载生效。Googlebot 抓页面、以及 OG/Twitter/Facebook 抓 `og:image`
  都是**顶层导航**（直接 GET 那个 URL），不进入 CORP 判定。
- `og:image` 用的是站内同源绝对地址（`pages/context_processors.py` + `tests_seo_og_image.py` 覆盖），
  抓取方拿到的是图片本身，不是被 CORP 保护的那份文档。
- `/news/feed.xml`、`/sitemap.xml`、`/llm.txt`、`/robots.txt` 同样是被顶层 GET 的，不受影响。

### 2.3 为什么静态图片/字体完全不受影响（架构事实，不是假设）

`build.sh` 把 collectstatic 结果写进 `public/static/`，由 Vercel 边缘 CDN **直接出文件**——
这些响应根本不进 Django 进程，`vercel.json` 只给 12 位哈希名配了
`public, max-age=31536000, immutable`。所以：

- 本站静态资源**永远不会**带上 CORP，外部图床式引用/热链行为与改动前一致；
- 反过来，这也意味着 CORP 只覆盖 HTML/动态响应，属于「文档级加固」而不是「资源级封锁」。

本地验证时静态资源同样不带这两个头：`WhiteNoiseMiddleware` 排在 CSP 中间件**之前**，
命中 `/static/` 即短路，请求到不了发头的中间件（见 §5 的负向守卫）。

---

## 3. HSTS：只做事实核对，不动参数

生产现状（未改动）：

```
Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
```

对应设置保持原样（`solarone/settings.py`）：`SECURE_HSTS_SECONDS = 31536000`、
`SECURE_HSTS_INCLUDE_SUBDOMAINS = True`、`SECURE_HSTS_PRELOAD = True`（仅 `IS_VERCEL` 分支）。
**本批没有修改任何一个参数，也没有向 hstspreload.org 提交。**

### 3.1 「是否已提交 preload 列表」的事实核对

2026-12-16 直接查 hstspreload 官方状态 API：

```
GET https://hstspreload.org/api/v2/status?domain=solaronelighting.com
{"name": "solaronelighting.com", "status": "unknown", "bulk": false, "preloadedDomain": ""}

GET https://hstspreload.org/api/v2/status?domain=www.solaronelighting.com
{"name": "www.solaronelighting.com", "status": "unknown", "bulk": false, "preloadedDomain": ""}
```

`status: "unknown"` = 两个域名都**不在** preload 列表、也没有待审/已移除记录。
也就是说 `preload` 指令目前只是「声明意图」，尚未兑换成任何公开承诺。

### 3.2 判断依据（要提交前必须先逐条证实，缺一条就不能交）

1. **所有子域都有有效 HTTPS 证书**——`includeSubDomains` + preload 会强制任何 `*.<domain>`
   走 HTTPS，任何一台遗留子域（邮件、旧后台、测试）都会立刻不可访问，且**移除要等数周到数月**。
2. **apex 也要带 HSTS 头**：规范要求「base domain 的 HTTPS 响应必须带 STS」。本站 apex
   `solaronelighting.com` 在 `vercel.json` 里是 301 跳 www，**这条重定向由 Vercel 边缘直接返回、
   不经过 Django**，所以 Django 设置的 HSTS 到底有没有附在这条 301 上，必须实测
   `curl -sI https://solaronelighting.com/` 才能确认——本次会话未取得该证据，因此**不提交**。
3. **全站 HTTP→HTTPS 永久重定向**（含 www 与非 www、六语路径）已由 `SECURE_SSL_REDIRECT` +
   apex 301 覆盖，但同样需要一次实测截图/输出存档。
4. `max-age >= 31536000` 已是满足值（当前正好 1 年），无需再改。

结论：**保持 `preload` 指令、不提交列表**。哪天要提交，先按上面 4 条出一个实测清单，
再走 hstspreload 表单；移除成本远高于加入成本，这一步应当当作不可逆操作对待。

复核命令（任何时候都能自查是否已被收录）：

```powershell
curl.exe -s "https://hstspreload.org/api/v2/status?domain=www.solaronelighting.com"
curl.exe -sI https://solaronelighting.com/ | Select-String -Pattern 'strict-transport-security'
```

---

## 4. 决策记录：不存在的哈希名 URL 返回 404 却带 `max-age=31536000, immutable`

**现象（线上实测）**：请求一个格式合法但**文件不存在**的哈希名，例如
`/static/css/base.000000000000.css`，返回 `404`，同时带
`Cache-Control: public, max-age=31536000, immutable`。

### 4.1 根因

`vercel.json` 的唯一静态规则是一条**路径正则**：

```json
{ "source": "/static/(.*\\.[0-9a-f]{12}\\.[A-Za-z0-9]+)",
  "headers": [{ "key": "Cache-Control", "value": "public, max-age=31536000, immutable" }] }
```

Vercel 的 `headers` 只按 `source`（路径）以及 `has`/`missing`（header/cookie/query 等）条件匹配，
**没有「文件是否存在」或「响应状态码」条件**。路径一旦命中正则，头就贴上；文件不存在时请求被
rewrite 到 `api/index.py` 拿到 404 响应，但那条 headers 规则仍然生效——于是
「404 + 一年 immutable」。

### 4.2 为什么不修（保持现状）

1. **真正的风险已经被挡住了**：`build.sh` 对 collectstatic / `staticfiles.json` /
   `pages/static_index --require-manifest` 全部 **fail-closed**（任一失败即中止构建），
   所以「页面引用了一个不存在的哈希名」这件事在构建期就不该发生。线上页面里的
   `{% static %}` 出来的哈希名必然存在。
2. **唯一的修法是降低正常路径的收益**：要 404 不带长缓存，只能把这条规则删掉或改成
   `max-age=0`，那 99.9% 的正常静态命中会失去一年 immutable（这正是 v1.9.7/P0 修掉的问题）。
   用大面积性能损失换一个「本来就该 404 的 URL」的缓存语义，不划算。
3. **失效面有界**：错的是缓存键本身（一个不存在的资源）。新部署会生成新哈希 → 新 URL，
   旧 URL 的 404 缓存不会污染任何真实请求；而引用旧哈希的那份 HTML 本身是
   `must-revalidate`，不会长期存在。

### 4.3 真出问题时的临时处置（按代价从低到高）

1. **改名解决**：让引用方指向新文件名（内容一变哈希就变），旧 404 缓存自然作废。
2. **补文件**：确认是构建漏产物（`public/static/` 里确实没有）→ 修 `build.sh` 的产物链，
   重新部署生成同名文件；此时那个 URL 的 404 缓存会被真实 200 覆盖。
3. **边缘/浏览器缓存清理**：Vercel 面板对 Deployments 做 Purge；浏览器侧本地缓存无法远程清除，
   但只影响**已经请求过那个坏 URL 的个别客户端**。
4. **最后手段**：临时把该规则降级为 `max-age=0, must-revalidate` 重新部署，问题收敛后再改回来
   （这会让所有静态资源在降级期间重新校验，属于可接受的一次性代价）。

### 4.4 明确不做的事

- ❌ 不加 `/static/(.*)` 全量长期缓存规则（会把未哈希副本钉一年，`tests_build.StaticCacheHeaderGuardTests` 直接红）。
- ❌ 不为「让 404 不带长缓存」而移除哈希资源的 `immutable`。
- ❌ 不靠 `WHITENOISE_MAX_AGE` 之类「看起来能改」的设置（生产静态不经过 Django，是死配置，见
  `solarone/settings.py` 的 CORRECTION 注记）。

---

## 5. 守卫与验证

### 5.1 守卫（`pages/tests_security_headers.py`，11 条）

| 类 | 断言 |
|---|---|
| `PermissionsPolicyResponseTests` | `/` 的头值**逐字**等于硬编码期望串（模块常量也必须等于它，防漂移）；每条指令都是 `() ` 空允许列表（`*` / `(self)` 会红）；8 条必需指令齐全；`/fr/` 同样带；404 文档同样带；`/admin/login/`（走 admin 的宽松 CSP 分支）同样带 |
| `CrossOriginResourcePolicyResponseTests` | `/` 为 `same-origin`；常量钉死 `same-origin`（改成 `cross-origin` 属于产品决策）；新头不影响既有 CSP nonce |
| `UpstreamOverrideTests` | 上游已设的两个头不被覆盖；**即使 CSP 已被上游设置，两个新头仍必须出现**（旧 `return response` 结构会漏） |
| `StaticAssetHeaderIsolationTests` | `/static/css/base.css` 返回 200（防「空通过」）且**不带** `Permissions-Policy` / `CORP` —— 静态由 WhiteNoise/Vercel 边缘直供，不得继承文档级头 |

### 5.2 变异自查（改坏 → 红 → 还原）

实测（改坏 → 跑模块 → 红 → 字节级还原，`sha256` 回读一致）：

| 改动 | 实测结果 |
|---|---|
| 删掉 `if 'Permissions-Policy' not in response` 整段 | **5 条红**（4 FAIL + 1 ERROR；含 admin、404、`/fr/`） |
| `CROSS_ORIGIN_RESOURCE_POLICY = 'cross-origin'` | **3 条红**（`/` 实测值、常量钉死、CSP 已存在分支） |
| `geolocation=()` 改成 `geolocation=*` | **5 条红**（逐字比对 + 模块常量一致性把每个带头的页面都拉红） |
| 恢复成「有 CSP 就 `return response`」 | **6 条红**（5 FAIL + 1 ERROR） |

### 5.3 上线后一条命令验收

```powershell
curl.exe -sI https://www.solaronelighting.com/ | findstr /I "permissions-policy cross-origin-resource-policy strict-transport-security"
```

期望看到（顺序无关）：

```
permissions-policy: autoplay=(), browsing-topics=(), camera=(), fullscreen=(), geolocation=(), interest-cohort=(), microphone=(), payment=(), usb=()
cross-origin-resource-policy: same-origin
strict-transport-security: max-age=31536000; includeSubDomains; preload
```

再补一条（静态资源**不该**带新头，且长缓存规则未被破坏）：

```powershell
curl.exe -sI https://www.solaronelighting.com/static/css/base.css
```

⚠️ 记得先确认 Vercel 面板里 **Production 部署的 sha** 是本批提交——main 的 push 只产出
Preview，未 Promote 时线上看不到新头。
