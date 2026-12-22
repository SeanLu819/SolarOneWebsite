# SolarOne 内容选题表（2026-12）

> 性质：**只读盘点 + 选题计划**。本文只新增这一份文档，未修改任何站点代码、模板、`seed_data.json` 或构建产物，也未 commit。
> 站点基线：v1.10.48，六语种 en/fr/es/de/ru/ar，英文无 `/en/` 前缀。
> 选题范围：20 条，按意图分为选型/采购、应用场景、技术对比、认证与合规、安装与维护、案例复述。
> 关键词纪律：**凡是仓库证据里没有的搜索量/KD/CTR/转化率，一律留空或写「未测量」**。本文不写任何估算数字。

---

## 0. 证据分级：先把「有证据」与「猜」分开

### 0.1 A 级：有 SEMrush 月量/KD 的词（仅 6 个）

这 6 个词全部来自 `docs/keyword-inventory.csv:34-39`，校准日 2026-09-29，市场 US。除此之外，本文不引用任何第三方搜索量。

| 关键词 | volume/mo | KD | CSV 当前 target_url | 出处 |
|---|---:|---:|---|---|
| stadium lights | 2,900 | 18 | `/products/` | `docs/keyword-inventory.csv:34` |
| led stadium lights | 1,000 | 6 | `/products/` | `docs/keyword-inventory.csv:35` |
| stadium light | 720 | 12 | `/products/` | `docs/keyword-inventory.csv:36` |
| tennis court lighting | 590 | 9 | `/projects/tennis/` | `docs/keyword-inventory.csv:37` |
| football stadium lights | 480 | 14 | `/projects/football/` | `docs/keyword-inventory.csv:38` |
| led sports lighting | 390 | 15 | `/products/` | `docs/keyword-inventory.csv:39` |

> CSV 的 `target_url` 是词库当前记录，不等同于本文建议落地页；本文在选题表里按现有页面与内链权重重新分配，理由见各行「依据」。

> 说明：`stadium lights` + `led stadium lights` + `stadium light` + `led sports lighting` 四项相加为 5,010/mo，这是站内对 `/stadium-lighting/` 词簇的**四词合计**（`docs/long-tail-keyword-review-2026-10-06.md:762`），不是任何工具对单一词的测量值，也不是本文新增的估算。

### 0.2 B 级：词库目标词，量级未测量（8 个）

以下品类词在 `docs/keyword-inventory.csv:2-9` 里被列为目标词，但 `volume`/`kd` 列是空的。本文照实标「未测量」。

| 关键词 | CSV 行 | 量级/KD |
|---|---|---|
| LED Area & Site Lighting | `:2`（产品映射 `:11-21`） | 未测量 |
| LED Stadium Lights | `:3`（产品映射 `:23-24`） | 未测量 |
| LED Flood Lights | `:4`（产品映射 `:25-26,29-30`） | 未测量 |
| High Bay & Low Bay LED Lights | `:5`（产品映射 `:27-28`） | 未测量 |
| LED Roadway & Street Lights | `:6`（产品映射 `:32-33`） | 未测量 |
| LED Lighting Accessories | `:7`（产品映射 `:10,14,22`） | 未测量 |
| Modular LED Lighting | `:8` | 未测量 |
| LED Lighting Solutions | `:9` | 未测量 |

> `:3` 的 `LED Stadium Lights` 与 `:35` 的 `led stadium lights` 大小写不同、语义相同。本文以 `:35` 的**有量测行**为准，不再把 `:3` 当作独立关键词另建一页，避免同词两页。

### 0.3 C 级：审计/SERP 观察词，无量级（本文使用 7 个）

| 关键词 | 出处 | 证据类型 |
|---|---|---|
| LED stadium lighting manufacturer | `docs/seo_geo_audit_2026-12-13.md:273-274` | 审计指出首页对这类头部词偏薄 |
| baseball field lighting | `docs/venue-aggregation-decision-2026-12-15.md:117-127` | 2026-12-15 SERP 形态观察：2/5 为厂商垂直页 |
| velodrome lighting cycling track lux | `docs/venue-aggregation-decision-2026-12-15.md:141-151` | 2026-12-15 SERP 形态观察：3/5 为标准/照度指南 |
| LED baseball Field Lights | `docs/venue-aggregation-decision-2026-12-15.md:172-180` | 项目详情页现行 `<title>` 关键词 |
| LED Velodrome Lights | 同上 | 项目详情页现行 `<title>` 关键词 |
| LED Ski Area Lights | 同上 | 项目详情页现行 `<title>` 关键词 |
| LED football Stadium Lights | 同上 + `llm.txt:242-245` | 项目详情页现行 `<title>` 关键词 |

> 这些词**没有 volume、没有 KD、没有 GSC impressions/clicks/position**。`docs/venue-aggregation-decision-2026-12-15.md:289-293` 已明确把这四项列为数据缺口。

### 0.4 D 级：站内提案词，本文不作为目标关键词

以下词出现在站内方案里，但**不是实测搜索词**，本文只允许用于标题措辞，不用于关键词归属：

- `how to choose stadium lights`、`480W LED flood light`、`modular LED stadium flood light` — `docs/long-tail-keyword-review-2026-10-06.md:140-145`
- `LED High Bay Light`、`LED Street Light` — `docs/long-tail-keyword-review-2026-10-06.md:309`

### 0.5 本文明确不使用的猜测

- 不写任何未列出的月搜索量、KD、CTR、平均排名、竞品流量、AI 引用次数、转化率。
- 不写「某国需求大」「某词一定好做」「内容越长排名越高」这类无仓库证据的判断。
- 不把 `5,010/mo` 当作单关键词工具值；它只是四个已列词之和。
- 不把 SERP 里出现的第三方标准转述当作可引用标准；标准号/版本必须回查原文（`docs/venue-aggregation-decision-2026-12-15.md:285`）。

---

## 1. 选题表

> 表内「落地页」列：已有页面写现有 URL 并标「更新」；新建写建议路径。新文章一律走现有 `/news/<slug>/` 路由，不新增路由。
> 「内链来源」只写现有页面 URL；新文章发布前必须至少被其中一个来源页正文链接，否则会成孤儿页。

### 1.1 选型/采购（5 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 1 | Stadium Lighting Buyer Guide: 5 Key Decisions | `stadium lights`（`docs/keyword-inventory.csv:34`；2,900/mo，KD 18） | 商业调查 | 更新 `/stadium-lighting/` | `/`、`/products/`、`/products/vsp-xxxxw-9m-yp/`、`/products/vsp-xxxxw-12m-yp/`、`/projects/football/`、`/projects/tennis/` | P0 | 词有量/KD；该页有 191 条内链，其中 186 条来自导航+页脚（`docs/venue-aggregation-decision-2026-12-15.md:89-107`），且 2026-12-14 起有独立导航入口（`templates/includes/nav_items.html:28`） |
| 2 | LED Stadium Lights VSP-4200W-9M-YP \| SolarOne | `led stadium lights`（`docs/keyword-inventory.csv:35`；1,000/mo，KD 6） | 交易型 | 更新 `/products/vsp-xxxxw-9m-yp/` 与 `/products/vsp-xxxxw-12m-yp/` | `/stadium-lighting/`、`/products/`、`/projects/football/`、`/projects/yuanshen-sports-centre-stadium/` | P0 | 词库把该词映射到两个 VSP 产品（`:23-24`）；`docs/seo-growth-plan.md:479` 称其为体积/难度比最好的词；产品页是询盘转化终点 |
| 3 | Stadium Light Output: Watts, Lumens, Fc | `stadium light`（`docs/keyword-inventory.csv:36`；720/mo，KD 12） | 信息型 | 新建 `/news/stadium-light-output-guide/` | `/stadium-lighting/`、`/products/vsp-xxxxw-9m-yp/`、`/products/fl16m/`、`/products/rt410-series/`、`/projects/football/` | P1 | 词有量但当前只落到 `/products/`（`docs/keyword-inventory.csv:2-9` 的品类行），没有专页承接单数形式；站内已有 lux/fc 实测数据可引用（`llm.txt:92-124`） |
| 4 | LED Stadium Lighting Manufacturer: What to Check | `LED stadium lighting manufacturer`（`docs/seo_geo_audit_2026-12-13.md:273-274`；未测量） | 商业调查 | 更新 `/about/` | `/`（页脚）、`/contact/`、`/stadium-lighting/`、`/projects/`、`/news/low-cct-high-cri-high-mast-led-retrofit/` | P1 | 审计指出首页对这类头部词偏薄（`:273-274`）；实体消歧、USCC、地址、2007 年、50+ 国家等可核事实在 `llm.txt:12-45` |
| 5 | LED Lighting Accessories: Glare Shields and Visors | `LED Lighting Accessories`（`docs/keyword-inventory.csv:7`；未测量） | 商业调查 | 更新 `/products/accessory/`，并回链 `/products/glare-shield-for-rt410/`、`/products/mseries-gs/` | `/products/rt410-series/`、`/products/m-series/`、`/products/fl6m/`、`/stadium-lighting/` | P2 | 词库把该词映射到 3 个配件页（`:10,14,22`）；图片 alt/文件名规范可复用（`docs/image-seo-spec.md:22-62`） |

### 1.2 应用场景（4 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 6 | LED Stadium Lights for Football Fields | `football stadium lights`（`docs/keyword-inventory.csv:38`；480/mo，KD 14） | 商业调查 | 更新 `/projects/football/` | `/projects/`、`/stadium-lighting/`、`/projects/football-field-led-retrofit/`、`/projects/perryville-high-school/`、`/projects/mcintosh-county-academy/` | P0 | 词有量/KD；该页列全部 5 个足球/足球场项目（`docs/venue-aggregation-decision-2026-12-15.md:36`），有 5 条来自项目详情页的上下文内链（`:96-105`） |
| 7 | Tennis Court Lighting: Club to Pro Level | `tennis court lighting`（`docs/keyword-inventory.csv:37`；590/mo，KD 9） | 商业调查 | 更新 `/projects/tennis/` | `/projects/`、`/stadium-lighting/`、`/projects/morgan-state-university-tennis-courts/`、`/projects/beijing-international-tennis-center/`、`/projects/north-creek-community-center/`、`/projects/pickle-n-par-club/`、`/projects/national-olympic-sports-center-beijing-tennis-cour/` | P0 | 词有量/KD；该页列全部 5 个网球项目（`:36`），有 5 条上下文内链（`:96-105`） |
| 8 | LED Sports Lighting for Multi-Sport Arenas | `led sports lighting`（`docs/keyword-inventory.csv:39`；390/mo，KD 15） | 商业调查 | 新建 `/news/led-sports-lighting-arena-guide/` | `/stadium-lighting/`、`/products/`、`/projects/multi-sport-arena-hd-broadcast/`、`/projects/olympic-sports-center-gymnasium-beijing/`、`/projects/tennis/` | P1 | 词有量；原 `/products/sports-lighting/` 已 301 到 `/products/`，当前无专页（`docs/long-tail-keyword-review-2026-10-06.md:273-274`） |
| 9 | Baseball Field Lighting: Infield to Outfield | `baseball field lighting`（`docs/venue-aggregation-decision-2026-12-15.md:117-127`；未测量） | 商业调查 | 更新 `/stadium-lighting/` 的 Baseball 区块 + FAQ（不新建 `/projects/baseball/`） | `/projects/baseball-field-led-retrofit/`、`/products/vsp-xxxxw-12m-yp/`、`/products/m-series/`、`/projects/` | P1 | SERP 2/5 是厂商垂直页，商业意图真实（`:117-127`）；但供给只有 1 个项目、0 专用产品，决策是并入现有页（`:195-201`） |

### 1.3 技术对比（4 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 10 | LED Flood Lights: Beam Angle and Spill Control | `LED Flood Lights`（`docs/keyword-inventory.csv:4`；未测量） | 商业调查 | 新建 `/news/led-flood-lights-beam-guide/` | `/products/rt590fl-s/`、`/products/rt390fl/`、`/products/rt220ub/`、`/products/rt420fs-s/`、`/products/fl6m/`、`/products/` | P1 | 词库把该词映射到 4 个 flood 产品（`:25-26,29-30`）；品类页在 v1.10.23 被否决（`docs/long-tail-keyword-review-2026-10-06.md:749-756`），内容应走文章而非新建品类页 |
| 11 | High Bay vs Low Bay LED Lights: Selection Guide | `High Bay & Low Bay LED Lights`（`docs/keyword-inventory.csv:5`；未测量） | 商业调查 | 新建 `/news/high-bay-vs-low-bay-led/` | `/products/rt400hb/`、`/products/rt500hb/`、`/projects/olympic-sports-center-gymnasium-beijing/`、`/products/` | P2 | 2 个产品、0 个项目（`docs/long-tail-keyword-review-2026-10-06.md:749-756`）；供给不足以建品类页，适合做对比文章 |
| 12 | LED Roadway & Street Lights: Optics and Poles | `LED Roadway & Street Lights`（`docs/keyword-inventory.csv:6`；未测量） | 商业调查 | 新建 `/news/led-roadway-street-light-guide/` | `/products/rt600sl-t/`、`/products/rt820sl-t/`、`/projects/beijing-liu-li-bridge/`、`/products/` | P2 | 2 个产品、1 个项目（`docs/long-tail-keyword-review-2026-10-06.md:749-756`）；词库有目标词但无量级 |
| 13 | Velodrome Lighting: Lux Levels for HD Broadcast | `velodrome lighting cycling track lux`（`docs/venue-aggregation-decision-2026-12-15.md:141-151`；未测量） | 信息型 | 新建 `/news/velodrome-lighting-lux-guide/`（文章，不建 `/projects/velodrome/` 聚合页） | `/projects/chunan-velodrome/`、`/stadium-lighting/`、`/products/vsp-xxxxw-9m-yp/`、`/products/rt410-series/` | P1 | SERP 3/5 是标准/照度指南（`:141-151`）；项目有 3200 lux/U=0.90 实测（`:44`；`llm.txt:98-100`）；决策明确建议文章而非列表页（`:241-252`） |

### 1.4 认证与合规（2 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 14 | LED Area & Site Lighting: Certifications by Model | `LED Area & Site Lighting`（`docs/keyword-inventory.csv:2`；未测量） | 商业调查 | 更新 `/products/`（增加 Certifications by series 区块） | `/products/m-series/`、`/products/rt410-series/`、`/products/fl6m/`、`/stadium-lighting/` | P1 | 11 个 AREA_SITE 产品、1 个项目（`docs/long-tail-keyword-review-2026-10-06.md:747-756`）；认证按 slug 白名单控制（`docs/seo_geo_audit_2026-12-13.md:360`）；IP66/10kV/-40~55°C 等可核事实在 `llm.txt:60-90` |
| 15 | LED Lighting Solutions: Tender Compliance Checklist | `LED Lighting Solutions`（`docs/keyword-inventory.csv:9`；未测量） | 商业调查 | 新建 `/news/led-lighting-solutions-tender-checklist/` | `/about/`、`/contact/`、`/products/`、`/stadium-lighting/` | P2 | 词库有目标词（`:9`）；DIALux/结构设计/48 小时方案等可核事实在 `llm.txt:64-67`；认证 schema 缺口见 `docs/seo_geo_audit_2026-12-13.md:362` |

### 1.5 安装与维护（1 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 16 | Modular LED Lighting: High-Mast Retrofit Checklist | `Modular LED Lighting`（`docs/keyword-inventory.csv:8`；未测量） | 商业调查 | 更新 `/products/m-series/` | `/products/fl1m/`、`/products/fl4m/`、`/products/fl6m/`、`/products/fl9m/`、`/products/fl12m/`、`/products/fl16m/`、`/products/fl9m-rgbw/`、`/stadium-lighting/`、`/news/low-cct-high-cri-high-mast-led-retrofit/` | P0 | M Series hub 有 6 个 FL 功率段子页（另有 FL9M-RGBW），改造前这些页面共用同一 title（`docs/long-tail-keyword-review-2026-10-06.md:90-118,149-160`）；hub 是它们的共同内链与转化枢纽；high-mast 场景事实在 `llm.txt:205-212` |

> 安装与维护只列 1 条，不是漏排：仓库里能支撑独立安装/维护页的**有出处关键词只有 `Modular LED Lighting` 一个**。其余安装角度（瞄准、遮光、支架、维护）应作为对应产品页的区块，而不是另起同词页面，否则会与自己争同一个词。

### 1.6 案例复述（4 条）

| # | 建议标题（≤60 字符） | 目标关键词（出处；量级） | 搜索意图 | 落地页 | 内链来源 | 优先级 | 依据 |
|---|---|---|---|---|---|---|---|
| 17 | Carroll County Baseball: 50/30 fc, 2.0:1 | `LED baseball Field Lights`（`docs/venue-aggregation-decision-2026-12-15.md:172-180`；未测量） | 信息型 | 更新 `/projects/baseball-field-led-retrofit/` | `/stadium-lighting/`、`/products/vsp-xxxxw-12m-yp/`、`/projects/`、`/news/` | P1 | 项目页已用该 title 关键词（`:172-180`）；实测 50/30 fc、2.0:1/2.5:1（`:40-44`；`llm.txt:119-121`） |
| 18 | Hangzhou Velodrome: 3200 lux, U0 0.90 | `LED Velodrome Lights`（`docs/venue-aggregation-decision-2026-12-15.md:172-180`；未测量） | 信息型 | 更新 `/projects/chunan-velodrome/` | `/stadium-lighting/`、`/projects/`、`/products/vsp-xxxxw-9m-yp/`、`/news/velodrome-lighting-lux-guide/`（文章发布后） | P1 | 项目页已用该 title 关键词；实测 >3200 lux/U=0.90、主摄 >2600 lux/0.84（`:44`；`llm.txt:98-100`） |
| 19 | Nanshan Ski Village: Low-Glare LED Lighting | `LED Ski Area Lights`（`docs/venue-aggregation-decision-2026-12-15.md:172-180`；未测量） | 信息型 | 更新 `/projects/nanshan-ski-village/` | `/stadium-lighting/`、`/projects/`、`/products/rt410-series/` | P2 | 项目页已用该 title 关键词；项目描述是低眩光/近零维护/10 年质保，但无 lux 数字（`:33-34,43`），所以只做案例页更新，不新建指南/聚合页 |
| 20 | Bohemia Manor Football: LED Retrofit Results | `LED football Stadium Lights`（`docs/venue-aggregation-decision-2026-12-15.md:172-180`；未测量） | 信息型 | 更新 `/projects/football-field-led-retrofit/` | `/projects/football/`、`/stadium-lighting/`、`/products/vsp-xxxxw-9m-yp/`、`/projects/perryville-high-school/`、`/projects/mcintosh-county-academy/` | P1 | 项目页已用该 title 关键词（`:172-180`；`llm.txt:242-245`）；实测 30 fc、均匀度 1.37:1–1.56:1（`llm.txt:115-118`） |

---

## 2. 不建议做的选题

| # | 不建议的选题 | 原因 | 证据 |
|---|---|---|---|
| N1 | 独立 `/projects/baseball/` 聚合页 | 只有 1 个棒球项目、0 个专用产品；套用 football 模板会得到约 90% 共享文案 + 1 张卡，属于 v1.10.20 整批删除的薄页形态。先并入 `/stadium-lighting/`，等第 2、3 个真实项目再评估 | `docs/venue-aggregation-decision-2026-12-15.md:13,32-34,195-201` |
| N2 | `/projects/ski/` 聚合页或独立滑雪指南 | 只有 1 个项目；SERP 是指南/专精品牌主导，Musco 的 20 个运动垂直里也没有 ski；项目描述无 lux 数字，做不出可引用差异化 | `docs/venue-aggregation-decision-2026-12-15.md:14,33-34,129-139,200` |
| N3 | `/projects/velodrome/` 聚合页 | 只有 1 个项目；SERP 3/5 是标准/照度指南；全球标准馆基数极小，属单点地标项目。该案例的价值在实测数据，应该写文章而不是列表页 | `docs/venue-aggregation-decision-2026-12-15.md:15,34,141-151,201,241-252` |
| N4 | 6 个产品品类独立页（high-bay / roadway / flood / accessory / area-site / modular） | 供给太薄：`HIGHBAY_LOWBAY` 2 产品/0 项目、`ROADWAY` 2/1、`FLOODLIGHT` 4/0、`ACCESSORY` 3/0、`AREA_SITE` 11/1；v1.10.23 已实测否决，建页等于重建刚删除的薄页 | `docs/long-tail-keyword-review-2026-10-06.md:745-767` |
| N5 | 恢复 `/sports-lighting/` | 该 URL 现已 301 到 `/stadium-lighting/`；`/stadium-lighting/` 已经在承载四个 sports 词合计 5,010/mo。再建一页会与现有 hub 争同一批词 | `docs/seo_geo_audit_2026-12-13.md:293`；`docs/long-tail-keyword-review-2026-10-06.md:745-767` |
| N6 | 篮球 / 冰场 / 游泳 / 击剑 / 卡丁车 / 机场等按运动各建聚合页 | 每类只有 1 个项目（`BASKETBALL`、`ICE_ARENA`、`AQUATICS_CENTRE`、`FENCING`、`KARTING`、`AIRPORT` 各 1），且 `keyword-inventory.csv` 没有这些词；与 N1-N3 同一把尺子 | `seed_data.json` 的 `sport_type` 计数；`docs/venue-aggregation-decision-2026-12-15.md:38`；`docs/keyword-inventory.csv:1-39` |
| N7 | “FIFA certified / FIFA compliance” 选题 | 站内明确不发布 FIFA 合规数字、不做 FIFA 认证声明；能引用的是 AFC Stadium Lighting Guidelines 2018 | `llm.txt:125-129,200-203` |
| N8 | “SASO / G-Mark certified” 选题 | 站内明确不持有 SASO 与 G-Mark 认证，也没有对应产品；写这个标题会与事实冲突 | `llm.txt:86-90` |
| N9 | 公开价格 / “price per lux” 对比页 | 仓库没有价格区间；B2B 询盘制没有公开报价，Product JSON-LD 也刻意不放 `offers`/`aggregateRating`，避免伪造价格或评分 | `docs/seo-growth-plan.md:508-519`；`docs/ai-search-growth-audit.md:139` |
| N10 | 国家站/城市站 doorway 页（如 `/us/`、`/france/`） | 没有关键词证据；六语种 hreflang 已覆盖语言维度，再按国家复制页面属于 doorway 风险 | `llm.txt:255-266`；`docs/keyword-inventory.csv` 无国家词 |
| N11 | “SolarOne vs [competitor]” 对比页 | `keyword-inventory.csv` 没有竞品词；没有竞品实测数据，容易写成不可核的贬损/夸大内容，且有商标风险 | `docs/keyword-inventory.csv:1-39` |
| N12 | “solar street light / solar lighting” 选题 | 与 SolarOne Solutions（美国太阳能路灯公司）名称相近但完全无关；站内已花篇幅做实体消歧，做这个选题会加重混淆 | `llm.txt:33-35` |
| N13 | 每场展会都写一篇 recap | 现有 5 篇新闻里已有 3 篇是展会/论坛 recap；没有搜索需求证据，转化路径也弱于产品页与案例页 | `seed_data.json` 新闻清单；`docs/keyword-inventory.csv` 无展会词 |
| N14 | 泛行业“LED market size”再写一篇 | 已有 `/news/global-led-lighting-market-2034/`；这类词商业意图低，且不在词库目标词内 | `seed_data.json` 新闻清单；`docs/keyword-inventory.csv:1-39` |

---

## 3. 执行顺序建议：先做哪 5 篇

> **2026-12-22 执行状态（用户拍板「按第一波做」后复核）**：本文写于 12-16，而第一波 3 条（以及可提前做的 #4）已在 12-17/12-18 由后续批次落地并上线，**无需重写代码**：
>
> | 选题 | 落地 commit | 线上 curl 实证（Production `9b4985f`，2026-12-22 11:45） | 与本文建议口径的差异 |
> |---|---|---|---|
> | #1 `/stadium-lighting/` | `6cf330b`（+ `bf2900f`、`d3827ad`） | `<title>Stadium Lights — LED Sports Lighting | SolarOne</title>`；含 `What decides the package` | 标题保留 SERP 校准版而非 `Buyer Guide: 5 Key Decisions`；决策为 4 条而非 5 条，另有 9 条 FAQ + 选型表 + 询盘 CTA。不改：现标题已含头词 `stadium lights` 且避开与 VSP 页争 `led stadium lights`，`Buyer Guide` 无搜索量证据，第 5 条决策缺 MOQ/交期/价格输入（§4 #6） |
> | #2 两个 VSP 产品页 | `1dff393` | `<title>LED Stadium Lights VSP-4200W-9M-YP | SolarOne</title>`（复数完全命中建议标题） | 无差异；守卫 `tests_seo_keywords.py:260-290` 钉住显式 `seo_title` 覆盖 |
> | #16 `/products/m-series/` | `b22e052` | 含 `mast-retrofit` 区块；`<title>LED Area & Site Lighting M Series — 80~1280W+ | SolarOne</title>` | hub 与 5/6 个 FL 子页已差异化标题，hub 另有 4 项高杆改造检查 + 6 子页自然顺序 selector（守卫 `tests_m_series_retrofit.py`、`tests_seo_p4.py:630-760`）。仅 `Modular LED Lighting` 精确短语未进 hub 标题，`FL1M` 仍用 `LED Area & Site Lighting` 词族；不改为未测量词（§0.2 B 级）动已校准标题 |
> | #4 `/about/`（可提前做） | `1dff393` | 已加信任清单 | 无差异 |
>
> **结论**：第一波按「已落地」结案；第二波（新文章）与第三波（P2）暂缓，待 GSC/GA4 有真实展现与询盘数据后再定（GEO 基线显示爬虫尚未到站，先扩文章数不解决抓取）。

排序原则：**先做已有内链权重、已有真实案例、能直接走到询盘/产品页的页面**；不按字数、不按「看起来完整」排序。新文章起步内链为 0，必须等 pillar 页先能给它正文链接。

| 顺序 | 选题 | 为什么先做（内链权重 / 转化路径） |
|---|---|---|
| 1 | #1 更新 `/stadium-lighting/` | 全站唯一有 191 条内链的体育落地页（186 条来自导航+页脚，`docs/venue-aggregation-decision-2026-12-15.md:89-107`），2026-12-14 起有独立导航入口（`templates/includes/nav_items.html:28`）；`stadium lights` 2,900/mo KD 18，是量最大的词；页面已有 VSP 产品 hero，直接走到询盘 |
| 2 | #2 更新两个 VSP 产品页 | `led stadium lights` 1,000/mo **KD 6**，是词库里体积/难度比最好的词（`docs/seo-growth-plan.md:479`）；产品页本身就是转化终点，且已被 `/stadium-lighting/` 产品 hero 与 `/products/` 链接 |
| 3 | #6 更新 `/projects/football/` | 5 个真实足球项目全在页上（`docs/venue-aggregation-decision-2026-12-15.md:36`）；有 5 条来自项目详情页的正文内链（`:96-105`）；`football stadium lights` 480/mo KD 14；案例 → VSP/RT410 的转化路径短 |
| 4 | #7 更新 `/projects/tennis/` | 5 个真实网球项目全在页上；同样有 5 条项目详情页内链；`tennis court lighting` 590/mo **KD 9**，是 sports 词里难度较低的一个；案例 → M Series/RT410 的转化路径短 |
| 5 | #16 更新 `/products/m-series/` | 它是 6 个 FL 功率段（另有 FL9M-RGBW）的 hub，改造前这些页面共用同一个 title（`docs/long-tail-keyword-review-2026-10-06.md:149-160`）；hub 一条正文链接能同时给多个产品页导流，且修复同词内耗的结构问题 |

**为什么不是先写新文章**：#3、#8、#10、#13、#15 都是新建 `/news/<slug>/`，起步内链为 0。先做上面 5 个已有页面，再把新文章从这些页面正文链出去，才能避免「写完没人链、爬虫也找不到」的孤儿页。`/projects/football/` 与 `/projects/tennis/` 目前也没有导航入口（只有各 5 条项目详情页内链），所以它们的内容更新应优先于再开新页。

**建议分三波**：

1. **第一波（P0，已有页面）**：#1、#2、#6、#7、#16。
2. **第二波（P1，支撑文章/区块）**：#3、#4、#8、#9、#10、#13、#14、#17、#18、#20。
3. **第三波（P2，量级未测量或供给偏薄）**：#5、#11、#12、#15、#19。

**发布纪律**：每篇新文章发布时，至少从对应 pillar 加 1 条正文链接；走现有 `/news/<slug>/` 路由，同步 sitemap 与 RSS，不新增路由。否则该文章不会被站内权重带到。

---

## 4. 需要业务方提供的输入

以下缺口不代填、不估算。没有这些输入，对应选题只能写「机制/流程」，不能写「实测数字/认证结论/价格」。

| # | 需要业务方提供 | 影响选题 | 说明 |
|---|---|---|---|
| 1 | 第 2、3 个棒球项目的场地类型、照度（fc/lux）、灯杆高度/布置、照片、客户授权 | #9、#17、N1 | 现在只有 Carroll County 1 个棒球项目；达到 ≥3 个才满足独立页的前置条件（`docs/venue-aggregation-decision-2026-12-15.md:199`） |
| 2 | 滑雪项目的照度实测、低温启动数据、可引用的标准号与版本 | #19、N2 | 现有南山项目只有低眩光/近零维护/10 年质保的定性描述，无 lux 数字（`:43`）；标准必须回查原文，不能引用第三方转述 |
| 3 | UCI 官方照度分级文件/版本、杭州馆摄像机机位与三档照度口径 | #13、#18 | 文章要引用标准而不是 duvon/sportlightsupply 的转述（`:252`） |
| 4 | UL 文件号、DLC listing ID、CE/GS 证书号、IP66/IK08 测试报告号 | #14、#5 | 目前只有可见标签与 slug 白名单（`docs/seo_geo_audit_2026-12-13.md:360`），没有可公开引用的证书编号 |
| 5 | 哪些型号持有哪些认证、盐雾测试小时数（按型号） | #14、#5 | `llm.txt:86-90` 明确说盐雾报告只对部分型号、按需提供，站内没有全站小时数 |
| 6 | MOQ、交期、质保条款、价格区间/付款方式/贸易术语 | #1、#3、#15 | 仓库没有这些数字；`docs/long-tail-keyword-review-2026-10-06.md:464-466` 也明确未添加 MOQ/交期/保修数据 |
| 7 | 22 个项目的 `datePublished` / `dateModified` | #17–#20、所有案例页 | 项目页 Article JSON-LD 目前没有日期（`docs/seo_geo_audit_2026-12-13.md:177-184`） |
| 8 | 7 个项目缺失的 `results` 五语译文 | #17–#20 的非英版本 | 缺译清单见 `docs/seo_geo_audit_2026-12-13.md:122-130`；缺译会回退英文，出现混语 |
| 9 | 改造项目的电费单价、年运行小时、改造前后 kW | #3、#16 | 站内只有「50%+ vs HID」的结论（`llm.txt:168-171`），没有可复算的 ROI 输入 |
| 10 | 客户名称/logo/证言的使用授权 | #17–#20 | 案例复述要出现客户名与项目名，需要确认可公开范围 |
| 11 | fr/es/de/ru/ar 的母语关键词复核 | 所有非英版本 | 目前 SEO 关键词只有英文；`docs/long-tail-keyword-review-2026-10-06.md:199-215` 已列出待母语确认的问题 |
| 12 | 未测量词的 GSC / Keyword Planner 量级与 KD | #5、#11、#12、#14、#15、#16 | `docs/venue-aggregation-decision-2026-12-15.md:289-293` 已列为数据缺口；没有这些数据，只能按结构/内链优先，不能按搜索量排 |
| 13 | 是否给 `/projects/football/`、`/projects/tennis/` 增加导航或页脚入口 | #6、#7 | 目前两页只有各 5 条项目详情页内链，没有导航入口（`:96-105`） |
| 14 | AFC 2018 的公开引用许可/准确版本 | #14、#18、#20 | 站内已引用 AFC 2018（`llm.txt:125-129`），但正式文章引用前建议法务/工程确认版本与措辞 |
| 15 | 安装现场照片/视频（高杆、支架、瞄准、维护） | #16 | 现有项目图以完工实景为主，缺安装过程素材；视频还可补 VideoObject，但不在本批范围 |

---

## 5. 关键词出处索引（本文 20 个目标词）

| 关键词 | 出处 | 量级/KD |
|---|---|---|
| stadium lights | `docs/keyword-inventory.csv:34` | 2,900/mo，KD 18 |
| led stadium lights | `docs/keyword-inventory.csv:35` | 1,000/mo，KD 6 |
| stadium light | `docs/keyword-inventory.csv:36` | 720/mo，KD 12 |
| football stadium lights | `docs/keyword-inventory.csv:38` | 480/mo，KD 14 |
| tennis court lighting | `docs/keyword-inventory.csv:37` | 590/mo，KD 9 |
| led sports lighting | `docs/keyword-inventory.csv:39` | 390/mo，KD 15 |
| LED Flood Lights | `docs/keyword-inventory.csv:4`（映射 `:25-26,29-30`） | 未测量 |
| High Bay & Low Bay LED Lights | `docs/keyword-inventory.csv:5`（映射 `:27-28`） | 未测量 |
| LED Roadway & Street Lights | `docs/keyword-inventory.csv:6`（映射 `:32-33`） | 未测量 |
| LED Area & Site Lighting | `docs/keyword-inventory.csv:2`（映射 `:11-21`） | 未测量 |
| LED Lighting Accessories | `docs/keyword-inventory.csv:7`（映射 `:10,14,22`） | 未测量 |
| Modular LED Lighting | `docs/keyword-inventory.csv:8` | 未测量 |
| LED Lighting Solutions | `docs/keyword-inventory.csv:9` | 未测量 |
| LED stadium lighting manufacturer | `docs/seo_geo_audit_2026-12-13.md:273-274` | 未测量 |
| baseball field lighting | `docs/venue-aggregation-decision-2026-12-15.md:117-127` | 未测量 |
| velodrome lighting cycling track lux | `docs/venue-aggregation-decision-2026-12-15.md:141-151` | 未测量 |
| LED baseball Field Lights | `docs/venue-aggregation-decision-2026-12-15.md:172-180` | 未测量 |
| LED Velodrome Lights | `docs/venue-aggregation-decision-2026-12-15.md:172-180` | 未测量 |
| LED Ski Area Lights | `docs/venue-aggregation-decision-2026-12-15.md:172-180` | 未测量 |
| LED football Stadium Lights | `docs/venue-aggregation-decision-2026-12-15.md:172-180`；`llm.txt:242-245` | 未测量 |

---

## 6. 验收自查

- [x] 20 条选题，覆盖 6 个意图组。
- [x] 每条选题都有：英文标题（≤60 字符）、目标关键词、搜索意图、落地页（更新/新建）、具体内链 URL、P0/P1/P2、一行证据。
- [x] 每个目标关键词都能在上表找到文件名 + 行号/小节；A 级 6 词以外的量级全部写「未测量」。
- [x] 没有编造搜索量、KD、CTR、转化率、竞品流量或排名周期。
- [x] 明确列出 14 条「不建议做」及原因。
- [x] 给出前 5 篇执行顺序，理由是内链权重与转化路径，不是字数。
- [x] 末尾列出业务方输入缺口，未代填数字。
- [x] 本次只新增本文件；未修改站点代码、模板、`seed_data.json` 或构建产物，未 commit。
