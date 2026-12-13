# SolarOne 外贸站 SEO / GEO 盘点报告（只读）

- **日期**：2026-12-13
- **站点版本**：v1.10.46（`VERSION` / `solarone/settings.py:525` / `llm.txt:5` 三处一致）
- **范围**：URL 与 i18n 路由、hreflang / canonical、sitemap / robots、结构化数据、title / description / Open Graph、实体与权威信号、`llm.txt`、AI 爬虫可达性、内链与面包屑、六语内容质量、抓取/排名相关性能
- **方法**：
  1. 静态审阅 `AGENTS.md`、`llm.txt`、`docs/`（含 `seo_geo_audit_2026-10-07.md`、`ai-search-growth-audit.md`、`seo-growth-plan.md`）与 `.workbuddy/memory/2026-12-11.md`
  2. 本地以生产模式（`VERCEL=1`，内容走 `seed_data.json`，关闭访客统计）用 Django test client 渲染 **62 个 sitemap URL × 6 语言 = 372 页**，解析 `<head>`、JSON-LD、图片与内链
  3. 线上只读抓取 `https://www.solaronelighting.com/{robots.txt,llm.txt,llms.txt,products/fl6m/}`
  4. 内链爬取 101 个页面，检查 404 与孤儿页
- **只读声明**：本次未修改任何代码、模板、静态资源或内容数据；唯一新增文件是本报告。

---

## 0. 结论摘要

| 维度 | 评价 | 一句话结论 |
|---|---|---|
| URL / i18n 路由 | ✅ 强 | `i18n_patterns` + `prefix_default_language=False`，`/en/` 与旧路径全部 301，未发现重复/孤儿 URL |
| hreflang / canonical | ✅ 强 | 372 页均为 6 语 + `x-default` 自洽互指；canonical 固定 `CANONICAL_ORIGIN`，不随 Host/语言漂移 |
| sitemap.xml | ✅ 强 | 62 URL / 253 图 / 5 条真实 `lastmod`，带 xhtml 互指；产品、项目、新闻全覆盖 |
| robots.txt | ⚠️ 中 | AI bot 全放行，但**AI 分组覆盖了 `*` 组的 `Disallow: /admin/`**；文件含非 ASCII 且未声明 charset |
| 结构化数据 | ✅ 较强 | 46 个详情页 JSON-LD 全部可解析、`@id` 实体锚点完整；缺 `datePublished`（项目页）、可视面包屑与页面级 WebPage/ContactPage |
| title / description | ⚠️ 中 | 英文全部达标；**非英 27 个 title > 60、29 个 description > 160**，且**项目 description 残留 `[Customer Profile]` 段标** |
| 实体与权威信号 | ✅ 较强 | 品牌名、USCC、地址、`sameAs`、`knowsAbout`、型号（RT410/FL6M/VSP）齐备；缺 Person 作者与认证的 schema 化 |
| llm.txt | ✅ 较强 | 线上 200 可读，实体消歧与"实测数字 + 可引用来源"质量高于行业平均；**仅 ar 一个语种变体，站点结构漏列 `/stadium-lighting/` 等** |
| AI 爬虫可达性 | ✅ 强 | 页面纯 SSR（WebFetch 无需 JS 即可取全文）；GPTBot/ClaudeBot/PerplexityBot 等 16 个 agent 放行；`/llm.txt`、`/llms.txt` 线上可达 |
| 内链 / 面包屑 | ⚠️ 中 | 0 孤儿页、0 内链 404；但**没有可视面包屑**，`/stadium-lighting/` 未进导航，筛选链接指向非 canonical URL |
| 多语质量 | ⚠️ 中 | gettext 462 条 0 缺译；但产品名仅 7/24 有译名、7 个项目缺 `results` 译文、法律页正文仍英文 |
| 性能（抓取/排名相关） | ✅ 较强 | WebP 全覆盖 + srcset、1 年 immutable CDN、CSS 单文件 + 首屏内联关键 CSS、字体自托管 `font-display: swap`；17 张源图 > 300KB、多数图缺 `width/height` |

**最值得先做的 5 件事**

1. **修掉项目页 description 里的 `[Customer Profile]` 段标**（20/22 个英文项目页、18/22 个 fr/es/de/ru 项目页、15/22 个 ar 项目页，SERP 摘要直接可见）。
2. **给非英 title 做长度上限**（最差 `/ru/products/` 79 字符、`/es/products/` 77、`/de/contact/` 76、`/fr/products/` 74）。
3. **重写非英产品页品类关键词**（现在 11 个 AREA_SITE 产品在 5 个语种里都叫 "Zone et Site / Bereich und Standort / Территория и площадка"——分类名直译，不是搜索词）。
4. **robots.txt 的每个 AI 分组补 `Disallow: /admin/`**（否则 16 个 AI bot 的规则里没有这条）。
5. **法律页（privacy/terms）正文与 H1 仍是英文，但 hreflang 声明了 5 个语种**——要么翻译正文，要么收窄 hreflang。

---

## 1. 已确认问题

> 判定标准：本地/线上实测可复现，且与代码或数据直接对应。行号为当前工作区版本。

### P0-1 项目页 meta description（及正文）残留 ASCII 段标

- **现象**：`/projects/football-field-led-retrofit/` 的 description 实测为
  `LED football Stadium Lights — [Customer Profile] Bohemia Manor High School, a public institution situated in Cecil County, MD.`
  页面正文同时可见 `[Customer Profile]`、`[Scope of Work]`、`[The Solution]` 三个段标（实测 3 处）。
- **影响面**（seed 逐条统计）：

  | 语种 | 含 `[...]` 段标的项目 description |
  |---|---|
  | en | 20 / 22 |
  | fr | 18 / 22 |
  | es | 18 / 22 |
  | de | 18 / 22 |
  | ru | 18 / 22 |
  | ar | 15 / 22 |

- **根因**：清洗规则只认 CJK 括号。`pages/utils.py:548` 的
  `_CJK_SECTION_MARKER_RE = re.compile(r'[【〔][^】〕]*[】〕][ \t]*')` 只匹配 `【…】`，
  而 seed 里现存 `【` 仅 7 处、`[Customer Profile]` 这类 ASCII 段标大量存在。
  `pages/utils.py:564-568` 的 `clean_project_prose()` 与模板 `|descrub`
  （`pages/templatetags/text_filters.py:27`，`project_detail.html:124`）都走这条规则，因此
  meta 与正文一起漏。
- **守卫为什么没拦住**：`pages/tests_project_prose_scrub.py:34-65` 只断言
  `assertNotIn('【', …)`，对 ASCII 段标是空转。
- **建议**：把清洗扩成「行首 `[...]` 段标」规则（保留正文里有意义的方括号引用，如 `[1]` 需排除），
  同时更新 `tests_project_prose_scrub.py` 增加 ASCII 段标断言；改完重新生成英文与非英 description 并抽检 6 语。

### P0-2 非英 title / description 超出 SERP 预算

- **实测（372 页，HTML 实体反转义后按字符计）**：

  | 语种 | title > 60 | description > 160 |
  |---|---|---|
  | en | 0 | 0 |
  | fr | 5 | 7 |
  | es | 8 | 7 |
  | de | 5 | 6 |
  | ru | 7 | 7 |
  | ar | 2 | 2 |
  | **合计** | **27 / 372** | **29 / 372** |

- **最差样本**：
  - `/ru/products/` → 79 字符：`Продукция светодиодного освещения — Профессиональные решения освещения SolarOne`
  - `/es/products/` → 77；`/de/contact/` → 76；`/fr/products/` → 74
  - `/ru/news/low-cct-high-cri-high-mast-led-retrofit/` → 72（新闻标题 + ` — SolarOne News` 未做预算）
- **说明**：`llm.txt:258-262` 与 `pages/tests_meta_description_budget.py:198` 明确把
  「非英不裁到 160」作为设计取舍，因此这不是回归；但从 SERP 呈现看，产品/联系/新闻这几类页面
  仍会被截断，且截断点常落在品牌词前。建议对**列表页与新闻页**单独设预算（产品详情已有
  `fit_description` 保护，实测全部 ≤ 160）。

### P0-3 非英产品页关键词是「分类名直译」，不是目标市场搜索词

- **实测**：`/fr/products/fl6m/` 的 `<title>` 是
  `Zone et Site FL6M-480W-30K-S | SolarOne`；`/es/` 为 `Área y Sitio…`、`/de/` 为
  `Bereich und Standort…`、`/ru/` 为 `Территория и площадка…`、`/ar/` 为 `المنطقة والموقع…`。
- **来源**：`pages/utils.py:206-236` 的 `CATEGORY_KEYWORD_I18N`，其中
  `AREA_SITE`（`utils.py:207-210`）就是 "Area and Site" 的字面翻译。
- **影响**：11 个 `AREA_SITE` 产品 × 5 语 = 55 个页面的 H1 之外的商业词全部落空；
  同一批页面在英文用的是经过搜索量校准的 `LED Area & Site Lighting`（`utils.py:134-143`），
  非英却退回分类直译，属于「为翻译而翻译」。
- **建议**：按语种重写 5 个品类词（优先 `AREA_SITE` / `SPORTS_LIGHTING` / `FLOODLIGHT`），
  以当地实际搜索词为准；文件已有 `docs/long-tail-keyword-review-2026-10-06.md §3.2` 的候选，
  可直接复用并加渲染层守卫（断言非英 title 不包含英文品类词、且包含目标语关键词）。

### P1-1 法律页正文与 H1 仍英文，hreflang 仍声明 5 语

- **实测**：`/fr/privacy/` 的 `<title>` 已译（`Politique de confidentialité — SolarOne Éclairage LED`），
  但页面 H1 仍是 `Privacy Policy`，正文全部英文；`/fr/terms/` 同理。
- **来源**：`templates/privacy.html:18-51`、`templates/terms.html` 的可见文案是硬编码英文，
  只有 title/meta 走了 `{% trans %}`（`privacy.html:9-12`）。
- **影响**：这 10 个 URL（2 页 × 5 语）向 Google 声明了 `hreflang=fr/es/de/ru/ar`，
  但正文语言与声明不一致，属于典型的 hreflang/内容不匹配风险。
- **建议**（二选一，成本从低到高）：
  1. 正文翻译（法律文本建议人工/法务，不接受机翻）；
  2. 暂不翻译则把这些页从非英 hreflang 集合里去掉，并在 `<head>` 标 `noindex`（或至少不声明非英 alternate）。

### P1-2 7 个项目缺 `results` 译文，其中 2 个英文段落出现在非英页面

- **缺译清单**（5 语全缺）：`morgan-state-university-tennis-courts`、`nanshan-ski-village`、
  `narbonne-arena`、`red-1-karting-beijing`、`north-creek-community-center`、
  `pickle-n-par-club`、`national-olympic-sports-center-beijing-tennis-courts`。
- **其中 2 个有英文 `results` 正文**（105 / 351 字符），`translate()` 缺译回退英文
  （`pages/utils.py:40-54`），于是 `/fr/projects/morgan-state-university-tennis-courts/`
  出现英文 Results 段落（实测页面含 `uniformity`、`fc` 等英文指标）。
- **建议**：补齐 7×5 条 `results` 译文（量很小），或在模板对缺译 `results` 直接隐藏，避免混语。

### P1-3 robots.txt 的 AI 分组覆盖了 `*` 组的 `Disallow: /admin/`

- **现象**：`templates/robots.txt:1-10` 给 `*` 设了 `Disallow: /admin/`，但
  `robots.txt:24-71` 的 16 个具名 agent 分组只有 `Allow: /`。按 RFC 9309，具名分组优先生效，
  因此 GPTBot / ClaudeBot / PerplexityBot / CCBot 等实际可以抓 `/admin/`。
- **影响**：低危（admin 需登录），但会让 AI 爬虫把抓取预算花在登录页，且与「只放行内容页」的意图不符。
- **守卫现状**：`pages/tests_robots_ai_crawlers.py:20-30` 只断言 `Allow: /` 存在，未断言 admin 被禁。
- **建议**：在每个具名分组后补 `Disallow: /admin/`（或改用 `User-agent: *` 统一放行 + 单独
  `Disallow: /admin/`，具名组只保留必须差异化的 agent），并加一条守卫。

### P1-4 没有可视面包屑，只有 BreadcrumbList JSON-LD

- **现状**：`includes/breadcrumb_jsonld.html:29-39` 输出 BreadcrumbList，
  6 个页面类型调用（`products.html:116`、`product_detail.html:782`、`projects.html:13`、
  `project_detail.html:18`、`news_detail.html:15`、`stadium_lighting.html:35`），
  但模板中没有任何可见的面包屑导航（grep `breadcrumb` 只命中 JSON-LD include）。
- **风险**：Google 结构化数据政策要求标记内容对用户可见；面包屑也是内链与层级信号。
- **建议**：在 `base.html` 或详情模板加一条可见的 `Home / Products / <leaf>` 面包屑，
  复用现有 `breadcrumb_jsonld.html` 的 section/leaf 参数，保证 JSON-LD 与可见文本同源。

### P1-5 `llm.txt` 的覆盖面缺口

- **线上可达性**：`/llm.txt`、`/llms.txt`、`/llm.ar.txt` 均可 200 读取（`build.sh:222-247` 负责复制）。
- **缺口**：
  1. `llm.txt:225-228` 的 Site structure 未列 `/stadium-lighting/`（5,010/mo 的核心落地页，
     sitemap priority 0.8）、`/privacy/`、`/terms/`、`/news/feed.xml`、`/llms.txt`；
  2. 只有 `ar` 一个语言变体（`llm.txt:6-8` 自述），而 fr/es/de/ru 内容已完整翻译，AI 用这些语言回答时没有母语源文本；
  3. 未写 `last updated` 日期（只有版本号），AI 引用时缺少时间锚点。
- **建议**：先补站点结构（10 分钟），再按现有 ar 模板扩 fr/es/de/ru 四份（内容已存在，翻译成本低），
  文件头加 `Last updated: 2026-12-13`。

### P2-1 `og:locale` 不是 OG 规范的 `language_TERRITORY`

- **现状**：`base.html:27` 输出 `content="{{ LANGUAGE_CODE }}"`，372 页实测值为
  `en / fr / es / de / ru / ar`。
- **建议**：映射为 `en_US / fr_FR / es_ES / de_DE / ru_RU / ar_AR`（或按目标市场），
  并补 `og:locale:alternate`。

### P2-2 robots.txt 没有 charset，非 ASCII 字符线上呈乱码

- **现状**：`views_other.py:111-112` 返回 `content_type='text/plain'`（实测响应头无 charset）；
  文件含 `—` 等非 ASCII（`templates/robots.txt:17-22`、`:45`、`:78`），线上抓取显示 `â€”`。
- **建议**：改为 `text/plain; charset=utf-8`，或把注释里的非 ASCII 字符换成 ASCII（注释不影响规则，但乱码会影响人工维护）。

### P2-3 项目页 Article JSON-LD 缺日期；NewsArticle 的 publisher 未内联 logo

- **项目页**：`project_detail.html:646-670` 输出 `@type: Article`，但没有
  `datePublished` / `dateModified`，因此不具备 Article 富结果资格，AI 也拿不到时间信号。
  seed 里项目没有时间字段，可选方案：补 `datePublished`（以真实上线日为准）或改用
  `CreativeWork` + `about`，避免声明无法兑现的 Article 字段。
- **新闻页**：`news_detail.html:17-30` 的 `publisher` 只写 `{"@type":"Organization","name":"SolarOne","@id":"…/#organization"}`，
  依赖同页 `base.html:680-713` 的完整 Organization（含 `logo`）做 `@id` 合并。
  建议在 publisher 内直接内联 `logo`，降低解析器不合并时的富结果校验警告。

### P2-4 首页第 2/3 张 hero 图在首屏 HTML 中只有 `data-src`

- **现状**：`home.html:42-53` 的第 2/3 张 `<img>` 只有 `data-src` / `data-srcset`，
  没有 `src`（由 `base.html:501-543` 的轮播脚本后置赋值）；但
  `views_other.py:229-241` 的 `_COLLECTION_PAGE_IMAGES['home']` 把
  `hero-main-2.webp`、`hero-main-3.webp` 写进了 sitemap 图片条目（共 253 条）。
- **影响**：不执行 JS 的 AI 爬虫与部分图片索引路径看到的首页并没有这两张图，
  与「sitemap 只列页面实际渲染的图片」的既有约定（`views_other.py:211-228` 注释）冲突。
- **建议**：二选一——保留首屏预算则从 sitemap 移除这两张；或给第 2/3 张一个低优先级
  `src`（会破坏首屏预算，不推荐）。前者成本最低。

### P2-5 新闻列表与联系页缺页面级结构化数据

- **实测**：`/news/` 只有全局 `Organization`；`/contact/` 同样只有 `Organization`。
- **建议**：
  - `/news/` 加 `CollectionPage` + `ItemList`（列出 5 篇文章的 `url/headline/datePublished`）；
  - `/contact/` 加 `ContactPage`（`mainEntity` 指向 `#organization`），可同时把可见 NAP
    （`contact.html` 已渲染地址/电话/Fax/WhatsApp）映射到 `PostalAddress` / `ContactPoint`。
  - 成本低、对 AI 抽取「联系方式 + 页面类型」收益直接。

### P2-6 个别产品标题以省略号截断

- **实测**：`/products/mseries-gs/` 的 `<title>` = `LED Lighting Accessories Glare… | SolarOne`（42 字符），
  型号/名称被截成 `Glare…`。
- **来源**：`pages/utils.py:652-688` 的 `build_seo_title()` 在 `MAX_SEO_TITLE_LEN` 内对
  identifier 做词边界截断；该产品无 `model_number`，`name` 又较长。
- **建议**：为无型号产品提供短标识（如 `M-Series Glare Shield`），或允许标题在 60 字符内
  优先保留完整名称、把品类词后置。

### P2-7 筛选链接指向非 canonical URL

- **现状**：项目侧栏 `project_detail.html:49` 生成
  `/projects/?venue=OUTDOOR&sport=FOOTBALL_FIELD`（内链爬取中每个组合 38 次），
  新闻分类 `news.html` 生成 `/news/?category=Case%20Studies`；这些 URL 的 canonical 都是无参路径。
- **影响**：不是错误（canonical 正确），但会把抓取预算导向不会被索引的副本。
- **建议**：保留筛选交互，但对爬虫用 `rel="nofollow"` 或改成 `history.pushState` 的按钮式筛选；
  若希望这些聚合有排名，则应做成可索引的独立路径（如 `/projects/football/` 已有）。

### P2-8 大多数图片缺 `width` / `height`

- **实测**：`/products/fl6m/` 12 张图、`/projects/` 10 张图、`/stadium-lighting/` 11 张图，
  带 `width+height` 的均为 0；只有新闻正文图（`data_loaders.py` 的 `width/height`）与 about 主图有。
- **缓解**：部分容器用 CSS 固定比例（`product_detail.html` 的 `aspect-ratio: 16/9`、`base.css:1163` 等），
  但卡片/轮播仍有 CLS 风险。
- **建议**：借 `scripts/gen_image_variants.py` 或 seed 已有尺寸，在卡片/详情主图补
  `width`/`height`（只作比例提示，不影响 `srcset`）。

### P2-9 非英产品名仅 7/24 有译名

- **实测**：24 个产品里只有 7 个有 `translations.<lang>.name`；其余 17 个是型号
  （FL6M、RT410、VSP-…），按项目铁律「型号不译」是**正确**的。
- **真正的问题**是这 17 个页面在非英语境下只剩「型号 + 直译品类词」，缺少本地化卖点词。
  与 P0-3 合并处理即可，不建议强行翻译型号。

---

## 2. 潜在风险（需平台侧或线上验证）

| # | 风险 | 依据 / 现状 | 建议 |
|---|---|---|---|
| R1 | Cloudflare「AI Crawl Control」在边缘丢弃 AI UA | `templates/robots.txt:12-23` 注释明确提示；robots 只是礼貌信号 | 在 Cloudflare 控制台确认 Security → Bots → AI Crawl Control 已放行；Vercel 前置层同理 |
| R2 | `Vary: Accept-Language` 降低 CDN 命中率 | 实测 372 页全部返回 `Vary: Accept-Language`，但 Django 6 的 `LocaleMiddleware` 对无前缀路径强制英文（见 §4），内容并不随该头变化 | 在 `edge_cache.py` / 中间件层移除无意义的 Vary（或确认 Vercel 忽略该头），观察 `X-Vercel-Cache: HIT` 比例 |
| R3 | FAQPage 在 Google 已无通用富结果 | Google 2023 起仅对权威政府/医疗站点展示 FAQ 富结果；站内 FAQ 仍对 AI 抽取有价值 | 保留 FAQPage（GEO 有效），但不要把它当作 SERP 富结果预期；同时确保 FAQ 可见（已是 `<details>` 纯 HTML） |
| R4 | 项目页用 `Article` 但无日期 | 见 P2-3 | 补真实日期或换 `CreativeWork` |
| R5 | Product JSON-LD 无 `offers` / `aggregateRating` | B2B 无公开价格，符合预期 | 保持现状；若要争取商家富结果，可加 `offers` 的 `priceSpecification`（询价）而非价格 |
| R6 | 营销数字与案例库规模不一致 | `llm.txt:12`、`projects.html` 写 500+ projects / 50+ countries，站内案例 22 个 | 在 about/llm 中说明「500+ 为累计交付、22 为公开案例」，避免 AI 判定自相矛盾 |
| R7 | 非英 title 超预算属既有设计取舍 | `tests_meta_description_budget.py:198` 明确断言"不裁" | 若改策略，需同步改该守卫与 `llm.txt:258-262` 的表述 |

---

## 3. 可优化项（收益明确、非缺陷）

1. **结构化数据扩展**：全站补 `WebPage`（`isPartOf` → `#website`、`inLanguage`、`primaryImageOfPage`）；
   项目页补 `about`/`mentions`（产品型号）；`/about/` 补 `AboutPage` + `foundingDate`；
   `/contact/` 补 `ContactPage`（见 P2-5）。
2. **E-E-A-T**：Organization 增加 `founder`、`numberOfEmployees`、`award`/`hasCredential`；
   新闻补 `author` 为 `Person`（可用工程团队署名）并给 `sameAs`。
3. **认证信号 schema 化**：目前 UL/DLC 只在英文 meta 与可见 `cert_line`
   （`pages/utils.py:767-793`、`product_detail.html:916-931`）出现；可在 Product JSON-LD 加
   `hasCertification`（schema.org 扩展）或在 `additionalProperty` 中保留
   `Certification`（现已存在于 `JSONLD_PROPERTY_FIELDS`，`utils.py:64-75`）。
4. **导航与内链**：`includes/nav_items.html:11-16` 只有 6 个一级入口，`/stadium-lighting/`
   仅能从 `/products/`、`/projects/` 正文链接进入；建议在导航或 footer 增加
   「Stadium Lighting」入口，把核心落地页提到全站层级。
5. **运动落地页覆盖**：目前只有 `/projects/football/`、`/projects/tennis/`；
   baseball、ski、velodrome、aquatics、airport 等高意图词没有聚合页（sitemap 里也没有）。
6. **首页内容深度**：首页可见正文约 1,768 字符（hero + 2 个 preview + 统计），
   对「LED stadium lighting manufacturer」这类头部词偏薄；可加一段
   工厂/认证/交付流程的可引用段落（同时喂 `llm.txt`）。
7. **字体**：43 个 `@font-face`（`static/css/fonts.css`，Inter + IBM Plex Mono 全部子集，磁盘 1.0MB），
   首屏只加载 latin/latin-ext 对应权重；可对首屏两个 woff2 加
   `<link rel="preload" as="font" type="font/woff2" crossorigin>`，进一步压低 LCP 文本渲染。
8. **图片再压缩**：17 张源图 > 300KB（最大 466KB，`projects/baseball-field-led-retrofit/ccsc-baseball-03.webp`），
   已有 srcset 兜底，但原图仍会被 `og:image` / 直接访问命中；按 `docs/image-seo-spec.md` 的
   200KB 预算再压一轮。
9. **OG/Twitter 完整性**：补 `og:image:width/height/alt`、`og:locale:alternate`、`twitter:site`；
   `og-default.webp` 已是 1200×630，符合大卡比例。
10. **404 页面**：实测 `/not-a-page/` 返回 404 且无 description/canonical（正常），
    可补 `noindex` meta 与站内热门链接，减少软 404 风险。

---

## 4. 已确认健康项（本次实测，避免误判）

| 项 | 实测结果 |
|---|---|
| 语言路由 | `/en/`、`/en/products/` → 301 到无前缀；`/products/fl6m` → 301 加斜杠；未知路径 → 404 |
| 旧路径 301 | `/products/series/fl6m/` → `/products/fl6m/`；`/sports-lighting/` → `/stadium-lighting/`；`/products/football-stadium-lights/` → `/projects/football/`；`/tennis-court-lighting/` → `/projects/tennis/`（均 301） |
| 无前缀 URL 的语言稳定性 | 即使 `Accept-Language: fr` 或 `django_language=fr` cookie，`/` 仍渲染英文（Django 6 `LocaleMiddleware` 在 `prefix_default_language=False` 时强制 `LANGUAGE_CODE`），canonical/hreflang 不会与内容打架 |
| canonical | 372 页均指向 `https://www.solaronelighting.com{request.path}`，query string 被丢弃；预览域名/Host 无法污染 |
| hreflang | 每页 6 语 + `x-default`，互指正确；`ar` 页面 `dir="rtl"` + `lang="ar"` |
| sitemap | 62 `<url>`、253 `<image:image>`、62 `x-default`、5 条真实 `<lastmod>`（仅新闻）；`application/xml` |
| robots.txt | 线上 200；16 个 AI agent + `*`；`Sitemap` / `LLM-Txt` / `Feed` 指令齐全 |
| AI 可达 | 线上 `/llm.txt`、`/llms.txt` 200；`/products/fl6m/` 用 WebFetch 无需 JS 即取到完整正文、规格表、FAQ |
| 结构化数据 | 24 产品 + 22 项目详情页 JSON-LD 全部 `json.loads` 通过；Product/Article 的 `image` 均非裸 origin；Breadcrumb 名称无二次转义 |
| 内链 | 爬取 101 页，0 个内链 404；24 个产品与 22 个项目页面**0 孤儿**（全部有入口） |
| 图片 | 1,598 个文件 / 85.4MB，其中 1,592 个 WebP；全部 `<img>` 有 `alt`（逐页解析确认，早先"缺 alt"是 JS 注释误判）；srcset 变体 1,239 个 / 47.4MB |
| 样式/字体 | `base.css` 74.9KB + `fonts.css` 14.6KB；字体自托管、`font-display: swap`、无第三方字体请求；首屏关键 CSS 内联（`base.html:65-104`） |
| 缓存 | `/static/*` 1 年 immutable（`vercel.json:21-28`）；HTML 走 `Vercel-CDN-Cache-Control` s-maxage=300 + SWR（`edge_cache.py:108-117`），`/contact/` 与带 query 的页面被排除 |
| 翻译目录 | 5 个非英语种 `.po` 各 462 条、**0 条未翻译**；ar 全部 462 条有译文 |

---

## 5. 逐项盘点明细

### 5.1 URL 与 i18n 路由

- `solarone/urls.py:9-14`：`i18n_patterns(..., prefix_default_language=False)`，英文无前缀；`pages/urls.py:16-47` 的路由顺序把 `projects/football|tennis` 放在 `projects/<slug>` 之前，避免被 slug 吞掉。
- `/products/series/<slug>/` 由 `views_products.py:594-603` 301 到 canonical，消除了历史重复内容。
- `sitemap.xml` 的 `<loc>` 一律用英文无前缀路径 + `xhtml:link` 互指（`views_other.py:486-500`），与 HTML head 的 hreflang 同源。
- **未发现**：参数化路由导致的重复、大小写不一致、尾斜杠双版本。

### 5.2 hreflang 与 canonical

- 生成器：`pages/templatetags/seo_tags.py:27-49`，纯字符串拼接，origin 固定 `settings.CANONICAL_ORIGIN`（`settings.py:80-82`）。
- 372 页实测：每页 7 条（6 语 + x-default），无缺失、无自指错误。
- 限制：**没有按「该语种是否真有译文」做条件输出**，所以 P1-1、P1-2 这类英文正文页仍被声明为 fr/es/de/ru/ar。
- canonical 不包含 query string，因此 `/projects/?venue=…`、`/news/?category=…` 均归一到列表页（符合预期）。

### 5.3 sitemap 与 robots

- sitemap：静态 11 + 产品 24 + 项目 22 + 新闻 5 = 62；`priority` 分层合理；`lastmod` 只在新闻（有 `published_at`）输出，避免"每次部署全站更新"的假信号（`views_other.py:505-512`）。
- 图片条目：`<image:title>` / `<image:caption>` 来自页面同源数据，caption 截 200 字符；`_first_static` 存在性校验避免 404 图。
- robots：见 P1-3 / P2-2。`/media/` 刻意放行，理由已写在 `templates/robots.txt:4-8`（图片回退路径），合理。
- `Feed:` / `LLM-Txt:` 是非标准指令，不影响标准爬虫，保留即可。

### 5.4 结构化数据覆盖

| 页面 | 现有 JSON-LD | 缺口 |
|---|---|---|
| 全站 | `Organization`（`base.html:680-713`，含 `@id`/USCC/地址/`sameAs`/`knowsAbout`） | 可加 `founder`/`numberOfEmployees` |
| 首页 | `WebSite` + `Organization`（`home.html:134-143`） | 无 `WebPage`/`inLanguage`；无 SearchAction（站点无搜索，正确不加） |
| 产品列表 | `BreadcrumbList` + `ItemList(WebPage)` | `ItemList` 项可用 `Product` 摘要（不带价格） |
| 产品详情 | `BreadcrumbList` + `Product`（含 `sku`/`mpn`/`additionalProperty`）+ `FAQPage` | 无 `offers`（合理）；`additionalProperty` 的 label 未 `escapejs`（当前值安全，属隐患） |
| 项目列表 | `BreadcrumbList` + `ItemList(WebPage)` | 同上 |
| 项目详情 | `BreadcrumbList` + `FAQPage` + `Article` | 无 `datePublished`/`dateModified`；Article 与案例页语义不完全匹配 |
| 新闻详情 | `NewsArticle`（headline/description/datePublished/author/publisher/image） | publisher 未内联 `logo`；无 `dateModified`/`articleSection` |
| 新闻列表 | 仅全局 `Organization` | 建议 `CollectionPage` + `ItemList` |
| 关于/联系/法律 | 仅全局 `Organization` | 建议 `AboutPage` / `ContactPage` |

- 合法性说明：本次用 `json.loads` 验证了 46 个详情页的脚本块**语法合法**，未做 schema.org 语义校验；`additionalProperty.name` 直接插入模板（`product_detail.html:1065`）未转义，若未来 label 含引号会破坏 JSON，建议统一走 `escapejs`。

### 5.5 title / description / Open Graph

- 英文：11 个静态页 + 5 条新闻 + 24 产品 + 22 项目全部 ≤ 60 / ≤ 160；产品标题带品类词与型号（`Modular LED Flood Light FL6M-480W-30K-S | SolarOne`）。
- 非英：P0-2 的 27 / 29 例超预算；产品详情 description 有 `fit_description` 保护（实测全部 ≤160），列表页与新闻页没有。
- OG：`og:title/description/url/type/site_name/image` 齐全；产品 `og:type=product`、新闻/项目 `article`；默认卡 `og-default.webp` 1200×630。
- 缺：`og:locale` 格式（P2-1）、`og:image:alt`、`og:image:width/height`、`twitter:site`。
- 社交卡策略：刻意不输出 `twitter:title/description`，让 X/Slack/Discord 回退 OG（`base.html:30-36` 有说明），合理。

### 5.6 内容中的实体与权威信号

- **品牌与实体消歧**：`llm.txt:21-33` 明确区分 SolarOne Solutions (US)、Solar One (NY)、SolarOne/Fonroche (FR)，并在 Organization 的 `disambiguatingDescription`（`base.html:694`）重复一次，是本项目最强的一项。
- **型号实体**：RT410、FL6M、VSP-4200W-9M-YP 等型号在标题、H1、规格表、`sku`/`mpn`、`llm.txt` 均一致；`products/fl6m/` 线上正文可被直接抽取。
- **认证**：UL / DLC / CE / GS / IP66 以可见行 + meta description 出现，并按 slug 白名单控制（`pages/utils.py:767-781`），非英刻意不声明 UL/DLC（市场不同），逻辑自洽。
- **地域与行业词**：Beijing / Shunyi / USCC / 50+ countries / AFC Stadium Lighting Guidelines 2018 等可验证事实齐备；`llm.txt` 的"实测数字 + 项目页来源"是高质量的 AI 可引用结构。
- **缺口**：没有 `Person` 作者、没有认证的 schema 化、没有第三方媒体/奖项 `sameAs`。

### 5.7 llm.txt 作为 AI 入口

- 线上可读，14.6KB / 234 行，结构为 Who → 消歧 → 官方档案 → 技术差异 → 极端环境 → 实测结果 → FAQ → 产品 → 场地类型 → 站点结构。
- 优点：明确"英文是 canonical 源，不要从译文反推数字"；每条实测数字带项目 URL；型号与品牌名不译。
- 缺口：P1-5 的站点结构、语种变体、更新时间。
- 建议再加一行 `Preferred citation: SolarOne Lighting — https://www.solaronelighting.com` 与 `Content license`（若允许 AI 引用），降低 AI 引用时的归属丢失。

### 5.8 AI 爬虫可达性

- robots：16 个具名 AI agent + `*` 全放行（P1-3 的 admin 例外）。
- 渲染：纯 Django SSR，无客户端数据注入；`html.js .reveal { opacity: 0 }`（`base.css:2204-2208`）只影响有 JS 的浏览器动画，DOM 文本始终存在；WebFetch 实测可直接取到产品页全文（含规格表与 FAQ）。
- 入口：`/llm.txt`、`/llms.txt`、`/llm.ar.txt`、`/news/feed.xml` 均在 robots 公告；`/sitemap.xml` 含图片扩展。
- 风险：`/products/` 的 `products-bar-light.webp` 与首页 hero 2/3 在原始 HTML 中无 `src`（JS 后置），纯文本爬虫看不到这两张图（不影响正文）。

### 5.9 内链与面包屑

- 爬取 101 页：`/contact/` 406 次入链、`/products/` 371、`/projects/` 345、`/news/` 312；24 产品 + 22 项目**无孤儿**。
- 详情页交叉链接：产品 → 相关项目（`product_detail.html:1075-1098`）、项目 → 对口落地页（`project_detail.html:199-212`），方向正确。
- 缺口：无可见面包屑（P1-4）；`/stadium-lighting/` 不在导航；筛选链接是非 canonical URL（P2-7）。

### 5.10 多语言内容质量与缺译回退

- gettext：5 语 × 462 条，0 缺译；`locale/en` 281 条用于统一英文标签。
- `_SIDEBAR_I18N`（`pages/views/i18n.py:36-236`）：侧栏、分类、落地页标题/描述均覆盖；`KNOWN_DYNAMIC_SITES` 有守卫。
- `translations` JSONField：产品 description 24/24、项目 title/location/description 22/22、新闻 title/summary/content 5/5 全语齐全。
- 回退风险：产品 name 17/24（型号，可接受）；项目 `results` 7/22（P1-2）；法律页正文（P1-1）；`_t()` 未命中时静默回退英文（机制本身正确，但新增文案容易漏）。
- 混语实测：`/fr/projects/morgan-state-university-tennis-courts/` 出现英文 Results 段落；`/fr/privacy/` 整页英文正文。

### 5.11 性能（影响抓取与排名）

- **HTML**：SSR，项目列表页 13.7k 字符、产品详情 4.4k、落地页 5.5k；无客户端渲染依赖。
- **图片**：1,598 文件 / 85.4MB，WebP 占 99.6%；srcset 360/720/1248 三档；首页 LCP 图 75KB（1280 变体 46KB），第 2/3 张 hero 246/221KB 但延迟加载；17 张 >300KB。
- **CSS/字体**：单文件 74.9KB + 14.6KB；首屏关键 CSS 内联；43 个 `@font-face` 按 `unicode-range` 分片，`font-display: swap`；无 Google Fonts 请求。
- **缓存/CDN**：`/static/*` immutable 1 年；HTML 边缘缓存 300s + SWR 86400（`edge_cache.py:108-117`）；`/contact/`、带 query、带 `Set-Cookie` 的响应不缓存。
- **可改进**：字体 preload、17 张源图再压、图片 `width/height`、HTML 的冗余 `Vary`。

---

## 6. 优先级行动清单

### P0（本周内，影响直接可见）

| # | 动作 | 落点 | 验收 |
|---|---|---|---|
| 1 | 清洗 `[Customer Profile]` 等 ASCII 段标（meta + 正文） | `pages/utils.py:548,564-568`；`pages/templatetags/text_filters.py:27` | 6 语项目页 description 不含 `[`；`tests_project_prose_scrub.py` 增加 ASCII 断言，变异探针需变红 |
| 2 | 非英列表页/新闻页 title 设 60 字符上限 | `templates/products.html:6`、`contact.html:5`、`news_detail.html:6`；对应 `.po` | 372 页扫描 title>60 为 0（或仅白名单） |
| 3 | 重写非英产品品类关键词（先 AREA_SITE / SPORTS_LIGHTING / FLOODLIGHT） | `pages/utils.py:206-236` | `/fr/products/fl6m/` 等 55 个页面标题含母语商业词，不含英文品类名 |
| 4 | robots.txt 每个 AI 分组补 `Disallow: /admin/` | `templates/robots.txt:24-71` | `tests_robots_ai_crawlers.py` 新增 admin 断言 |
| 5 | 法律页正文翻译，或收窄 hreflang/加 noindex | `templates/privacy.html:18-51`、`terms.html`；`seo_tags.py:27-49` | `/fr/privacy/` 的 `<html lang>`、H1、正文语言一致 |

### P1（两周内，收益明确）

| # | 动作 | 落点 | 验收 |
|---|---|---|---|
| 6 | 补 7 个项目 × 5 语 `results`，或对缺译隐藏该段 | `seed_data.json` + `project_detail.html:167` | 非英项目页无英文 Results 段落 |
| 7 | 加可视面包屑（与 BreadcrumbList 同源） | `includes/breadcrumb_jsonld.html` + 详情模板 | 可见面包屑文本 = JSON-LD 名称 |
| 8 | `llm.txt` 补站点结构 + 更新时间；扩 fr/es/de/ru 变体 | `llm.txt:225-228`；`build.sh:234-244` | `/llm.txt` 列出 8 类 URL；4 个新变体 200 |
| 9 | 新闻列表 `CollectionPage`+`ItemList`；联系页 `ContactPage` | `templates/news.html`、`contact.html` | Rich Results Test 无错误 |
| 10 | 项目页补 `datePublished`（或改 `CreativeWork`）；NewsArticle publisher 内联 `logo` | `project_detail.html:646-670`、`news_detail.html:27` | 结构化数据校验 0 警告 |

### P2（持续优化）

| # | 动作 | 落点 |
|---|---|---|
| 11 | `og:locale` 映射 `en_US` 等 + `og:locale:alternate` + `og:image:alt` | `base.html:27-29` |
| 12 | robots.txt `charset=utf-8` | `pages/views/views_other.py:111-112` |
| 13 | 首页 sitemap 移除只靠 `data-src` 的 hero 2/3（或反向补 `src`） | `views_other.py:229-241`、`home.html:42-53` |
| 14 | 图片补 `width`/`height`；17 张 >300KB 源图再压 | 模板 + `scripts/gen_image_variants.py` |
| 15 | 导航/footer 暴露 `/stadium-lighting/`；评估新增 baseball/ski/velodrome 聚合页 | `includes/nav_items.html:11-16`、`base.html:182-252` |
| 16 | `mseries-gs` 标题去省略号；筛选链接 `rel="nofollow"` | `utils.py:652-688`；`project_detail.html:49` |
| 17 | 字体 preload 首屏两个 woff2 | `base.html:16-17` |

---

## 7. 实测证据附录

| 检查 | 命令/方式 | 结果 |
|---|---|---|
| 页面渲染与 head 解析 | Django test client（`VERCEL=1`、`DJANGO_DISABLE_VISITOR_TRACKING=1`），62 URL × 6 语 | 372 页全部 200；`<title>` / description / canonical / hreflang 均存在 |
| 非英预算 | 同上，`html.unescape` 后按字符计 | title>60：27；description>160：29（en 均为 0） |
| 项目段标 | seed 逐条正则 + 渲染文本 | en 20/22、fr/es/de/ru 18/22、ar 15/22；正文可见 3 处 |
| 全量详情页 JSON-LD | 24 产品 + 22 项目，`json.loads` | 0 语法错误；`image` 均非裸 origin；Breadcrumb 无二次转义 |
| sitemap | `GET /sitemap.xml` | 62 `<url>`、253 `<image:image>`、5 `<lastmod>`、62 `x-default` |
| robots | 本地 + 线上 `GET /robots.txt` | 200；16 个 AI agent；线上注释字符乱码（无 charset） |
| llm 入口 | 线上 `GET /llm.txt`、`/llms.txt` | 200，内容完整（234 行） |
| AI 可读性 | WebFetch `/products/fl6m/` | 无 JS 取到正文、规格表、FAQ 全文 |
| 内链 | 从 9 个入口爬 101 页 | 0 内链 404；24 产品 + 22 项目 0 孤儿 |
| 301 | `GET` 旧路径 | `/products/series/fl6m/`、`/sports-lighting/`、`/products/football-stadium-lights/`、`/tennis-court-lighting/`、`/en/…` 全部 301 |
| 语言稳定性 | `Accept-Language: fr` / `django_language=fr` 访问 `/` | 仍为 `<html lang="en">`，canonical `/` 不漂移 |
| 翻译目录 | `polib` 统计 5 语 `.po` | 各 462 条，0 未翻译，0 fuzzy |
| 资源体积 | `os.path.getsize` 扫描 `static/` | 图片 1,598 / 85.4MB（1,592 WebP，17 张 >300KB）；变体 1,239 / 47.4MB；`base.css` 74.9KB；字体 1.0MB |

---

## 8. 与既有审计的关系

- `docs/seo_geo_audit_2026-10-07.md` C 段记录的「非英 meta description 回退英文」**已不再成立**：
  本次实测 24 个产品的 `description` 在 5 语均有译文，产品详情 description 全部 ≤160。
- 该文档 A1–A9 的健康结论（hreflang、canonical、sitemap lastmod、og 兜底、落地页 301、FAQ）
  本次全部复核通过。
- 本次**新增**的确认项：ASCII 段标残留（P0-1）、非英品类词直译（P0-3）、
  AI robots 分组覆盖 admin（P1-3）、法律页正文语言不一致（P1-1）、
  非英 title/description 超预算的具体清单（P0-2）、llm.txt 结构缺口（P1-5）。
- 建议后续把 P0-1、P0-2、P1-3 的验收写成守卫，避免再次漂移。
