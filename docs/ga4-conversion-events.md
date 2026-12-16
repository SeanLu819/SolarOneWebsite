# GA4 转化埋点 + Consent Mode v2

2026-12-16 落地。范围：`templates/base.html`（Consent Mode、统一事件委托、
cookie 横幅）、`templates/contact.html`（服务端确认后的成功/失败事件）、
`templates/product_detail.html`（`data-*` 钩子）、
`pages/views/views_contact.py`（失败类型）、`pages/tests_analytics.py`（守卫）。

GA4 只在设置了 `GA4_MEASUREMENT_ID` 时渲染；未设置时所有 `gtag()` 调用被
`typeof window.gtag === 'function'` 挡住，不产生任何第三方请求。

## 1. Consent Mode v2

顺序是功能本身：`gtag('consent', 'default', …)` 必须进入 `dataLayer` 早于
`gtag/js` 库执行，否则首次命中就可能写 cookie。

- 默认：`ad_storage` / `ad_user_data` / `ad_personalization` /
  `analytics_storage` 全部 `denied`，`wait_for_update: 500`。
- 同意来源：cookie 横幅（`#cookie-banner`）。点「Accept All」→
  `gtag('consent', 'update', …granted)`；「Reject」与 Esc 关闭 → 保持
  `denied`（`finish('rejected')`，脚本里不存在从 Esc 到 granted 的路径）。
- 回访访客：横幅同时写 `cookie_consent_accepted=accepted`（1 年）。服务端模板
  读到该 cookie 时，在 `<head>` 里紧随 default 之后立即 replay 一次
  `update(granted)`，仍然早于 gtag.js 加载。
- **选择「保持加载 GA4、consent 为 denied」而不是「同意后才加载」**：前者让
  同意前的访问以无 cookie ping 进入 GA4（可用建模转化），不丢匿名数据；后者
  会整段丢失。代价是同意前仍有 cookieless 请求，CSP 与隐私政策已覆盖。

## 2. 事件表

所有事件名小写下划线；参数只含 slug / 枚举 / 文件名 / 路径，**不含**
邮箱、电话、留言正文（守卫 `test_event_parameters_carry_no_pii_field_names`
扫描事件脚本，禁止 `email:` / `phone:` / `message:` 键与任何表单取值）。

| 事件名 | 触发点 | 参数 | 用途 |
|---|---|---|---|
| `contact_submit_success` | 联系表单 POST **服务端确认投递成功**后，`contact.html` 渲染的脚本（`contact_submitted_success` 为真才渲染） | `form: 'contact'`、`page_path` | 真实线索转化；点击提交不触发 |
| `contact_submit_failure` | 联系表单 POST 被拒后渲染（`contact_error_type` 非空） | `form: 'contact'`、`failure_type`（`rate_limited` / `validation` / `delivery`） | 定位表单流失原因 |
| `product_cta_click` | 产品详情页主行动按钮点击：`data-ga-cta` + `data-ga-cta-position` | `product_slug`、`cta_name`、`cta_position` | 产品页询盘意图 |
| `contact_channel_click` | 任意页面 `mailto:` / `tel:` / WhatsApp（`wa.me`、`api.whatsapp.com`）链接点击 | `method`（`email` / `phone` / `whatsapp`）、`page_path` | 联络渠道偏好与来源页 |
| `pdf_download` | `.pdf` 链接或带 `data-ga-pdf` 的链接点击 | `file_name`、`product_slug`（非产品页为空）、`page_path` | 规格书/案例 PDF 下载 |
| `quote_view` | 产品详情页询盘 CTA 区块滚动进入视口（原有曝光事件，保留） | `page_path` | CTA 曝光漏斗上端 |

失败类型来源（`pages/views/views_contact.py`）：

- `rate_limited`：`_is_rate_limited()` 命中（`CONTACT_RATE_LIMIT`）。
- `validation`：`name` / `email` / `message` 服务端校验不通过。
- `delivery`：发信失败且运行时 DB 不持久（诚实报错分支），或保存消息抛异常。
- 蜜罐命中：既不报成功也不报失败（对机器人假装成功，但不产生事件）。

## 3. 实现方式

- 模板只落 `data-*`：产品详情 `<section data-ga-product-slug="…">`，CTA
  `data-ga-cta` / `data-ga-cta-position`，可选 `data-ga-pdf`。
- `base.html` 中一段统一的点击事件委托读取这些属性，全部走 `gaTrack()`；
  没有新增第三方库，也不需要每个模板写内联 JS。
- CSP 维持现状：内联脚本带 `{{ request.csp_nonce }}`，gtag.js 由
  `script-src` 白名单放行，beacon 由 `connect-src` 放行。

## 4. 在 GA4 里怎么验证事件已到

上线后（需已配置 `GA4_MEASUREMENT_ID`，且站点在 Vercel Production 生效）：

1. **DebugView（最快，秒级）**：本机装 Google Analytics Debugger 扩展，或访问
   `https://www.solaronelighting.com/?…` 时在控制台执行 `gtag('debug_mode', true)`
   不便时，直接用 **Admin → DebugView** 观察。先在横幅点「Accept All」，然后：
   - 打开 `/contact/` 提交一条真实留言 → 看 `contact_submit_success`；
   - 连续提交超过限流阈值 → 看 `contact_submit_failure`（`failure_type=rate_limited`）；
   - 打开任一 `/products/fl6m/` → 点「Request a Sample」→ `product_cta_click`；
   - 点页脚邮箱/电话/WhatsApp → `contact_channel_click`；
   - 点项目详情页「Download PDF」→ `pdf_download`。
   每次都能看到事件参数（`product_slug`、`cta_name`、`failure_type` 等）。
2. **实时报告**：Reports → Realtime →「Event count by Event name」，30 秒内出现
   上述事件名。DebugView 能看到参数，Realtime 只确认到达。
3. **事件注册**：Admin → Events / Conversions，把 `contact_submit_success`
   标记为关键事件（conversion）；其余按需标记。新事件通常要等流量积累后才会
   出现在「Events」列表里，DebugView 不受此限制。
4. **Consent 状态核对**：在 DebugView 的某次 page_view 上点开参数，确认
   `analytics_storage` 在点「Accept All」之前是 `denied`、之后是 `granted`；
   未点接受时 GA4 仍收到无 cookie 的 ping（Consent Mode 生效的表现）。
5. 排障：若 DebugView 无任何事件，先确认页面源码存在 `G-…` 与
   `gtag('consent', 'default'`，再确认浏览器未被拦截器挡住
   `googletagmanager.com`（CSP 已在 `script-src` 白名单）。

## 5. 守卫（`pages/tests_analytics.py`）

- default 四信号全 `denied`，且 `gtag('consent', 'default')` 出现在
  `googletagmanager.com/gtag/js` 之前。
- 接受 → `update` 为 granted（脚本按 `value === 'accepted' ? 'granted' : 'denied'`
  取值）；拒绝 / Esc 保持 denied；回访 accepted 的 replay 仍在 gtag.js 之前；
  rejected 的 head 里没有任何 grant。
- 四类事件名与参数出现在渲染 HTML / 事件脚本中；产品详情页带 slug 与 CTA 位置。
- `contact_submit_success` 在 GET、校验失败、限流、投递失败时都不出现，只在
  POST 且服务端确认后出现；点击提交的处理器里不出现任何 `gtag('event'`。
- 事件脚本不含 `email:` / `phone:` / `message:` 参数键，也不读取表单值。
