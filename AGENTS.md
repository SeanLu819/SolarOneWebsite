# AGENTS.md — SolarOne 外贸站开发约定

面向编码 Agent 的项目速查。只写「不做就会踩坑」的约束，通用 Django 知识不重复。
对外内容摘要见 `llm.txt`；详细方案见 `docs/`。

## 1. 技术栈与运行

| 项 | 值 |
|---|---|
| 框架 | Django 6.0（本地）→ Vercel（`api/index.py` + `build.sh`） |
| Python | `E:/Python/python3/python.exe`（Django 相关一律用它；Playwright 只在 `.venv`） |
| 静态 | Whitenoise + `build.sh` 输出到 `public/static/`，由 Vercel 边缘 CDN 直供 |
| 语言 | 六语种 en/fr/es/de/ru/ar（ar 为 RTL），`i18n_patterns`，**英文无 `/en/` 前缀** |
| 版本 | `VERSION` 文件，当前 v1.10.48 |

常用命令：

```bash
E:/Python/python3/python.exe manage.py check
E:/Python/python3/python.exe manage.py test          # 全量 1311 用例（本机≈40–48 秒）
E:/Python/python3/python.exe scripts/dev_preview.py  # 本地预览 :8080，runserver --noreload
E:/Python/python3/python.exe -m pages.seed_sync --json      # JSON → 构建产物（只读，见 §3）
E:/Python/python3/python.exe -m pages.seed_sync --from-db   # DB → seed_data.json（显式导出）
```

改代码后 `runserver` 不会自动重载，必须手动重启。

## 2. 目录地图

- `pages/` 主应用：`models.py`（Product/Project/NewsArticle/SiteConfig）、
  `views/`（`views_products|projects|other|contact.py`，`utils.py` 图片路径解析）、
  `admin/`、`cards.py`、`storage.py`、`static_index.py`
- `templates/` 27 个 HTML 模板 + `sitemap.xml` + `robots.txt`（共 29 个文件）
- `static/css/base.css` 全站样式单文件（含主题 token）
- `seed_data.json` **生产内容真源**（24 产品 / 22 项目 / 5 新闻 / SiteConfig）
- `pages/seed_data.py` 构建产物（git 忽略，由 build.sh 重新生成）
- `scripts/` `dev_preview.py`、`verify_static_build.py`、`smoke_production.py`、`e2e/`（run_checks、visual_review）
- `locale/` 6 个 `.po` + `.mo`（都进 git；本机无 gettext，用 polib 编译）
- `deploy/vercel/` **待应用的** Vercel Firewall 限流规则（`admin-login-rate-limit.json`
  是本批唯一要上的一条；`contact-form-rate-limit.json` 在 **Hobby 下不启用**——每项目只给
  1 条限流规则，名额给了 admin 登录，contact 靠应用层 `CONTACT_RATE_LIMIT` 兜底）。
  每个文件 = 一个 `PATCH /v1/security/firewall/config` 请求体；落地/验证/回滚/Pro 路径见
  `docs/vercel-edge-rate-limit-runbook.md`。⚠️ 这是可执行配置不是历史文档，不要挪回
  `docs/archive/`。

## 3. 内容真源 — 最高频事故区

- 生产**零数据库**：内容来自 `seed_data.json` → 构建期生成 `pages/seed_data.py`。
- 🔴 同步方向必须**显式指定**（2026-12-14 起，默认方向陷阱已拆除）：
  - `python -m pages.seed_sync --from-db` 才会把 DB 导出成 `seed_data.json`；
    **不带参数直接报错退出（退出码 2），绝不写 JSON**。
  - `python -m pages.seed_sync --json`（build.sh 用）只生成 `pages/seed_data.py`，
    默认**不改任何内容**；封面修复 / PDF 补齐必须显式 `--repair`。
  - admin 保存 / 删除 / 内联保存**不再**隐式导出，只清缓存。
  - 发布流程：后台改内容 → 本地跑 `--from-db` → 提交 `seed_data.json` → 推送构建。
    改 DB 用 `.update()`（不触发 post_save 的图片副作用）。
- 写 JSON 前必须验证字节往返一致（文件为 CRLF，读出改完要 `.replace('\n','\r\n')`）。
- 图片文件名上传即固化，改名须同步 JSON 才能避免线上 404。

## 4. 三套翻译机制（互不相通，改动要分别处理）

1. **gettext** `{% trans %}` / `.po`+`.mo`：只吃字面量；欠账冻结在 `KNOWN_UNTRANSLATED`，只许缩小。
   追加文案用文本追加（不重排既有条目、保 CRLF），再用 polib 编译。
2. **`_SIDEBAR_I18N` + `_t()`**：查不到静默回退英文；新增调用点必须登记
   `KNOWN_DYNAMIC_SITES`（common=8 / enrich=1 / views_other=4）。
3. **`translations` JSONField + `t()`**：Product/Project/NewsArticle；缺译回退英文，绝不空串。

铁律：**基础字段必须是英文**；型号（RT410、FL6M、VSP-4200W-9M-YP）、订购代码、数字单位不译；
品牌 `SolarOne` 永不音译。⚠️ HTML 注释里写 `{% trans %}` 字面也会被模板引擎解析 → TemplateSyntaxError。

## 5. 静态、构建、部署

- 生产用 `BundledManifestStaticFilesStorage`（哈希名 + 边缘长缓存）；哈希映射经
  build.sh 写入 `pages/static_index_data.HASHED_FILES`。改 CSS **不需要** bump `?v=N`。
- 边缘缓存（`pages/edge_cache.py`）：判定前**必须先剥掉可选语言前缀**再匹配排除项，
  否则只有英文路径受保护，`/fr/admin/…`、`/ar/contact/` 会被判可缓存。
  `CACHEABLE_HTML_PREFIXES` **绝不能包含根路径 `'/'`** —— 它是所有路径的前缀，会让
  白名单退化成黑名单（`/search/` 也被缓存）；首页放 `CACHEABLE_EXACT`。守卫按六种
  语言参数化，见 `tests_edge_cache.py`。
- `vercel.json` 的静态缓存**只给 12 位内容哈希名**（`<name>.<md5-12>.<ext>`）配一年
  immutable。`/static/(.*)` 全量规则会把 `cp -R -n static/*` 与清单缺失回退出的
  **未哈希副本**钉一年；未哈希路径走 Vercel 默认的
  `public, max-age=0, must-revalidate`。守卫：`tests_build.StaticCacheHeaderGuardTests`。
- `build.sh` 对 collectstatic / manifest / 静态索引 **fail-closed**，任一失败即中止构建。
- `vercel.json` 的 `functions.*.excludeFiles` 只能是一条 ≤256 字符的字符串；
  **绝不能写 `"**"`**（会让 exclude 全失效）。
- 🔴 **不要把「已推送」当成「已上线」**：main 的 push 通常只落一条 Preview，
  Production 部署会滞后数分钟到十几小时、且并非每个提交都有（实际是按需 Promote）。
  线上是否生效只看 Vercel 面板里 Production 部署的 sha —— 推送成功和 GitHub 上的
  Preview success 都不作数；要上线最新提交就去 Deployments → **Promote to Production**
  （产品一致时不要用空提交/重推，那会改 SHA 且不保证产出 Production）。
  Preview 有登录墙，curl 到 Next.js 登录页别误判为应用输出。
- 图片候选排序铁律：`_product_image_url` / `_dict_product_image_url` 中
  `images/products/{slug}/…` 必须排在 legacy 规范化路径 `images/{path}` **之前**，
  否则会命中 `staticfiles/`（本地不对外服务）里的陈旧副本 → 浏览器 404。
  守卫：`ProductImagePathResolutionTests`。

## 6. 测试约定

- `pages/tests.py`（7034 行 / 361 个 test 方法）+ 68 个 `tests_*.py` 模块；
  改动必须配守卫用例。全量 1311 用例（1 skipped，本机≈40–48 秒）。`tests_qa_bgroup` 的 `bash -n`
  守卫带 `skipUnless`：Windows 本机没有 bash 时**跳过**（计入 skipped），只有
  Linux/CI 才真正执行 —— 看到 skipped 不是失败，别当缺陷修。
- admin 测试 Client 需先 `setup_test_environment()`；打页面要带 `HTTP_HOST='localhost'`
  （ALLOWED_HOSTS 不含 testserver，否则 400）。
- 反转既有契约时，必须同步重写或删除旧守卫（例：bento 布局的 `object-fit: cover`
  与「原尺寸不裁剪」断言直接冲突）。
- 新增视图要同步导出到 `pages/views/__init__.py`；新增公开路由要登记
  `scripts/e2e/visual_review.py:DEFAULT_PATHS`（守卫会强制）。
- 断点白名单（N-31 守卫，含模板内联 `@media`）：max-width ∈ {767,1024,1199}，
  min-width ∈ {768,1025,1200}。平板导航阈值是 1024/1025。

## 7. 已知缺口状态（v1.10.48）

- ✅ **联系表单**（2026-09-27 已闭环）：`api/index.py` 冷启动 `_ensure_runtime_schema()`
  建表 + Gmail **应用专用密码**（不是账号密码，开了 2FA 才能生成 16 位）。
  线上已实测收发成功。仍配 `CONTACT_NOTIFY_EMAIL` + `EMAIL_HOST_USER/PASSWORD`。
  注意：/tmp DB 仍会随重部署清空 —— 邮件是唯一持久副本，长期仍建议迁 Neon/Supabase。
- 🟡 **RTL 隔离（部分修复）**：卡片/详情标题、项目地点与 Results、型号已包 `<bdi>`，
  base.css 有 `[dir="rtl"] bdi { unicode-bidi: isolate; }`，守卫 `RtlBidiIsolationTests`。
  **未覆盖**：规格表数值（specs/energy_data 表格）、面包屑、导航下拉、footer 联络信息。
- 🟡 **admin 登录限流**（2026-12-16）：应用层已加
  `pages.middleware.AdminLoginRateLimitMiddleware`（5 次起渐进延迟、10 次/15min 锁定 429 +
  `Retry-After`、302 成功清零，守卫 `tests_admin_login_throttle.py`）。但它是 **LocMem
  per-instance**：冷启动清零、计数不跨实例、IP 取 XFF 左端可伪造 —— 不是分布式硬防线。
  真正的分布式刹车是 Vercel Firewall 规则（`deploy/vercel/`），**尚未应用**；且已确认
  **Hobby 套餐每项目只有 1 条限流规则**，名额定给 admin 登录，`/contact/` 只有应用层闸。
  2026-12-16 复核：原 `^/contact/` 只覆盖英文（`/fr/contact/` 等 5 个语种全裸奔），文件里
  已改为覆盖六语种（Pro 升级后才启用）。
- 🟡 **可观测性三件套**（2026-12-16，均需配 env 才生效，未配即静默降级）：
  ① Sentry 在 `settings.py` 末尾 `_init_sentry()`，**只有 `SENTRY_DSN` 存在才 init**，
  `traces_sample_rate` 默认 0、`send_default_pii=False`（守卫 `tests_observability.py`）；
  ② 线上烟雾测试 `scripts/smoke_production.py` + `.github/workflows/smoke.yml`（每小时 cron，
  GET `/`、`/products/`、`/projects/`、`/contact/`、`/sitemap.xml`、`/llm.txt`、`/admin/login/`
  的状态码 + 结构标记；失败靠 GitHub Actions 默认失败邮件，无 secret）；
  ③ `pages/alerts.py`：发信失败写结构化日志（只留邮箱域名 + 哈希，**无明文**）+ cache
  连续失败计数，达 `CONTACT_ALERT_FAILURE_THRESHOLD`（默认 3）向 `ALERT_WEBHOOK_URL`
  POST 一次 JSON 告警；未配置 webhook 时降级为仅日志。计数同样是 **LocMem per-instance**。
  详见 `docs/observability-runbook.md`。
- ✅ **未知产品 slug**（v1.8.2 已修）：`product_detail()` 中 `product is None` → `Http404`
  （旧行为是渲染 "Product Not Found" 但返回 200 的软 404）。守卫
  `ProductPageLayoutSplitTests.test_unknown_slug_returns_real_404`。
- 🟢 **本地 sqlite 锁**：已设 `timeout: 2`；长跑的 `manage.py test` 会与 runserver 抢锁，别并行跑。
- ✅ **访客统计已移除**（2026-12-13）：内置 `Visitor` / `DailyStats`、`VisitorTrackingMiddleware`、
  admin 统计页与 `user-agents` 依赖全部删除（迁移 `0038_delete_visitor_dailystats`）。
  需要访问量看 GA4，不要再加回每请求写库的内置统计。
- 另见（2026-09-27 日志）：preview 子域名 `*.vercel.app` 未进 ALLOWED_HOSTS → 预览站 400；
  `images/hero-main.webp` 曾因不在静态哈希清单 → 回退未哈希 URL + 每请求 warning（2026-09-30 已修复：
  回退名改为实际存在的 `images/hero-main-1.webp`，见 `pages/tests_static_assets.py` 守卫）。

### 改模板前必查
给动态文本加包裹元素（如 RTL 的 `<bdi>`）会打破「标签内纯文本」型正则断言
（例如 `<h3 ...>([^<]+?)</h3>` 匹配为空）。改前先 grep 该类断言，改后断言应
**剥内层标签再比文本**（断言行为，不断言标记）；
或用模板源码断言（测试 DB 常无 Product/Project 行，渲染 HTML 断言会空通过）。

## 8. 硬性禁区

- **禁用 `git rm`**（曾误删 `pages/`）。
- **不要动** `old-hid-lighting.webp` / `new-led-lighting.webp`（文件名写死）。
- 样式改在 `static/css/base.css`；新增响应式断点须同步 N-31 白名单。
- JS 增强的隐藏一律用 `html.js` 门控（无 JS 时全可见）。
- 本项目有 `.workbuddy/memory/`：动工前先读最近几天的日志，收工后追加。
