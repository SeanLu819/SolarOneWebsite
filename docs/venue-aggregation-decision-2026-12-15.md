# 场馆聚合页需求测量与决策（baseball / ski / velodrome）

> 日期：2026-12-15 · 版本基线：v1.10.47 · 性质：**测量 + 决策，不改代码、不改模板、不改 seed**
> 方法：`seed_data.json` 静态核对 + 本地 Django `Client` 全站渲染实测（62 页）+ 公开 SERP / 竞品页面取证（2026-12-15）。
> **站内数字全部为实测值**（附复现命令，见 §8）；搜索侧只有 SERP 与竞品结构证据，**没有付费关键词工具的搜索量/KD，因此本文不写任何量级估算**，缺口清单见 §6。

---

## 0. 结论先行

| 垂直 | 决策 | 一句话理由 |
|---|---|---|
| **baseball** | **并入现有页**（`/stadium-lighting/`），**暂不建独立页** | 需求侧最像 football/tennis（SERP 有厂商垂直页、龙头 Musco 有 `/baseball/` 垂直页），但供给只有 **1 个** 项目；此时建页 ≈ 90% 文案与 football 页重复。先把第 2、3 个真实项目补齐再建。 |
| **ski** | **暂不建** | 供给 1 个项目；SERP 前三名形态是**指南/案例**而非产品聚合页；连 Musco 的 20 个运动垂直里都**没有 ski**。 |
| **velodrome** | **暂不建**（若要投入，做**技术文章**而不是聚合页） | 供给 1 个项目；SERP 是工程指南主导；全球 UCI 标准馆数量极少，属「单个国家级地标」生意。该资产的价值在**可引用的实测数据**，那该写文章，不该做列表页。 |

三个垂直的共性事实（这是决策的真正依据，不是猜测）：

- 每类**只有 1 个**真实项目（`BASEBALL_FIELD` / `SKI_AREA` / `VELODROME` 在 seed 中各计 1，全站 22 个项目）。
- **没有为它们专用的产品**：24 个产品里 0 个是棒球/滑雪/自行车馆专属；实际供货记录是 VSP 与 RT410/M 系列这些通用平台。
- 现有的 `/projects/football/`、`/projects/tennis/` 模板，**内容量的大头是共享文案**：football 页 556 词，其中 5 张案例卡只贡献约 27 词（每卡 5–6 词）。把同一个模板套 1 个项目，得到的是「football 页 + 1 张卡」。
- 站内已有的**长尾其实已经占住了**：三个项目的 `<title>` 分别是 `LED baseball Field Lights` / `LED Ski Area Lights` / `LED Velodrome Lights`，且 `PROJECT_CATEGORY_KEYWORD_I18N` 已给出六语种搜索词版本（`pages/utils.py:350-400`）。新建聚合页抢的是**头部词**，不是长尾。

---

## 1. 站内资产盘点（实测）

### 1.1 供给：项目、产品、内容深度

| 垂直 | `sport_type` | 项目数 | 项目 | 关联产品（`related_product_slugs`） | 图库 | 描述词数 | 案例 PDF | 六语翻译 |
|---|---|---|---|---|---|---|---|---|
| baseball | `BASEBALL_FIELD` | **1** | Carroll County Sports Complex（美国） | `vsp-xxxxw-12m-yp` | 5 | 138 | 无 | 5/5 |
| ski | `SKI_AREA` | **1** | Nanshan Ski Village（北京） | `rt410-series` | 5 | 156 | 有 | 5/5 |
| velodrome | `VELODROME` | **1** | Hangzhou Asian Games Velodrome（杭州） | `rt410-series`, `fl9m` | 5 | 153 | 无 | 5/5 |

作为对照：football = 5（`FOOTBALL_FIELD` 3 + `SOCCER_FIELD` 2），tennis = 5（`TENNIS_COURTS` 3 + `TENNIS` 2）。这两个页面之所以成立，是因为**页面列出的案例正好是全部 5 个真实项目**（`pages/tests_project_collections.py` 的守卫就是这么断言的）。

产品侧：24 个产品中 `SPORTS_LIGHTING` 只有 2 个（VSP-9M / VSP-12M），其余是 M Series、RT410、RT400HB 等通用平台。**没有任何一个产品页面的品类词是 baseball / ski / velodrome**（`docs/keyword-inventory.csv` 里也没有这三类词）。

三份实测数据本身是**可用且罕见的**（这是这三个资产真正的价值）：

- baseball：`50/30fc average illuminance, uniformity 2.0:1 / 2.5:1 — Exceeding the project specifications and NCAA standards`
- ski：低眩光 + 近零维护 + 10 年质保（定性描述，**无 lux 数字**）
- velodrome：`>3200 lux (U=0.90)` 水平照度 / 主摄 `>2600 lux (0.84)` / 副摄 `>2200 lux (0.70)`，`Complies with HD broadcasting standards`

### 1.2 现有页面能承载到什么程度

#### 1.2.1 `/projects/?sport=…` 筛选：**结构上无法承载关键词**

实测（本地渲染）：

| URL | 状态 | `<title>` | `<h1>` | canonical | 可见词数 |
|---|---|---|---|---|---|
| `/projects/?venue=OUTDOOR&sport=BASEBALL_FIELD` | 200 | `LED Lighting Projects — SolarOne Projects Worldwide`（与未筛选页同题） | `Baseball Field` | `https://www.solaronelighting.com/projects/` | 205 |
| `/projects/?venue=OUTDOOR&sport=SKI_AREA` | 200 | 同上 | `Ski Area` | 同上 | 255 |
| `/projects/?venue=INDOOR&sport=VELODROME` | 200 | 同上 | `Velodrome` | 同上 | 224 |

两个结构性障碍（与 `pages/tests_project_collections.py` 模块 docstring 记录的一致，本次复核仍然成立）：

1. `base.html:38` 的 canonical 用 `request.path`，**不带 query string** → 三个筛选 URL 全部收敛到 `/projects/`，不会各自被索引。
2. 侧栏筛选链接本身是 `rel="nofollow"`（`templates/includes/sidebar_projects.html:24`）→ 连抓取入口都是主动放弃的。

结论：**「并入 /projects/ 筛选」不是一个选项**——它不产生可索引 URL。所谓「并入现有页」只能指并入 `/stadium-lighting/` 或项目详情页。

#### 1.2.2 `/stadium-lighting/`：三个项目**已经都在上面**

- 该页从 `related_links.PRODUCT_CATEGORY_TO_PROJECT_SPORTS['SPORTS_LIGHTING']` 取场馆，该表**已包含** `BASEBALL_FIELD` / `SKI_AREA` / `VELODROME`（`pages/views/related_links.py:26-31`）。
- `VENUE_PROJECT_LIMIT = 9`（`pages/views/views_stadium.py:49`），实测三个项目链接**均出现在 `/stadium-lighting/` 页面上**（`True/True/True`）。
- 该页可见 634 词，是站内体育方向最厚的落地页，且已进主导航 + 页脚。

也就是说：**这三类场馆的「头部落地」今天是 `/stadium-lighting/` 在做**，而不是空白。

#### 1.2.3 `/projects/football|tennis/` 的骨架（可复用程度）

两页共用 `stadium_lighting.html`，由 `SPORT_LANDING_PAGES`（`pages/views/views_projects.py:226-338`）驱动。单页构成与实测词数：

| 区块 | football | 说明 |
|---|---|---|
| accent / H1 / intro | ✅ | 每垂直独有 |
| 产品 hero（2 个 slug） | ✅ | 每垂直独有 |
| 「Choosing the Right Output」选型表（4 行 × 4 列） | ✅ | 每垂直独有 |
| 案例网格 | **5 张卡** | 每卡 5–6 词（标题 + 地点） |
| FAQ（7 条，含 UL/DLC） | ✅ | 每垂直独有 |
| 回链 `/stadium-lighting/` | ✅ | 共享 |
| **合计可见词数** | **556**（tennis 541） | 见 §8 复现 |

关键比例：**5 张案例卡只占 556 词里的约 27 词**。文案主体（intro / 选型 / FAQ）是可替换的模板文字。所以一个只有 1 个案例的新页，等于 90% 复用 football 的文字 + 1 张卡——这正是 v1.10.20 花整批删除的「薄页」形态，也是 v1.10.23 拒绝为 6 个品类各建一页的理由（`pages/views/views_stadium.py:3-24` 有完整记录）。

### 1.3 内部链接入口：实测全站抓取（62 页）

抓取范围：11 个静态页 + 24 个产品详情 + 22 个项目详情 + 5 篇新闻 = **62 页**，解析全部 `<a href>`。

| 目标 URL | 全站 `<a>` 实例 | 覆盖页面数 | 其中导航 + 页脚 | 正文上下文链接 |
|---|---|---|---|---|
| `/stadium-lighting/` | **191** | 62 / 62 | **186**（每页 2 个导航 + 1 个页脚） | **3** |
| `/projects/football/` | 7 | 6 | **0** | **5**（5 个项目详情页） |
| `/projects/tennis/` | 7 | 6 | **0** | **5**（5 个项目详情页） |

（191/7/7 里的差额是语言切换器的 2 个自链接，不计权重。）

锚文本分布：

- `/stadium-lighting/`：`Stadium Lighting` × 186（导航/页脚）、`Stadium lighting →` × 3。
- `/projects/football/`：`Football Stadium Lights` × 5，全部来自 `SPORT_TYPE_TO_LANDING` → `related_landing` → `project_detail.html:591-592`。
- `/projects/tennis/`：`Tennis Court Lighting` × 5，同上。

**这意味着：football / tennis 是两个「只有 5 条内链、无导航入口」的页面；而三维度候选页若照此办理，起步内链是 0。**

---

## 2. 搜索需求评估（公开证据，非工具数据）

### 2.1 三类词的 SERP 组成（2026-12-15 实测抓取）

对三个词各取 10 条结果、逐条判形态（厂商垂直页 / 指南文章 / 案例页 / 品牌官网）：

**`baseball field lighting`**

| # | 结果 | 形态 |
|---|---|---|
| 1 | `legacysportlighting.com/industries/baseball-softball/` | **厂商垂直页**（`/industries/` 下按运动分） |
| 2 | `reitalight.com/baseball-softball-field-lighting/` | **厂商垂直页** |
| 3 | `duvonlighting.com/lighting-guides/baseball-field-lighting` | 指南（footcandles / pole layout / cost） |
| 4 | `littleleague.org/partnerships/official-sponsors/musco-lighting` | 联盟官方赞助商页（Musco） |
| 5 | `sigostreetlight.com/blogs/led-baseball-field-lighting` | 博客指南 |

→ **商业意图明确**：5 条里 2 条是「按运动建垂直页」的制造商页，另有联盟背书页。这里的竞争是**页面对页面**，不是文章对文章。

**`ski slope lighting`**

| # | 结果 | 形态 |
|---|---|---|
| 1 | `reitalight.com/night-skiing-lights-…` | 指南（pole layout / beam angle / glare） |
| 2 | `ieeexplore.ieee.org/document/10794910/` | 学术论文（低能见度天气光谱照明） |
| 3 | `ledlightexpert.com/led-ski-slope-lights` | 产品/垂直页 |
| 4 | `snowluxlighting.com/services` | **只做滑雪照明的专精品牌** |
| 5 | `saminfo.com/under-the-lights/` | 行业杂志 |

→ 混合形态：1/5 垂直页，但出现了**只做滑雪灯的专精品牌**。这说明该细分已被「专精厂商」占据，通用厂商的聚合页很难靠列表取胜。

**`velodrome lighting cycling track lux`**

| # | 结果 | 形态 |
|---|---|---|
| 1 | `duvonlighting.com/lighting-guides/cycling-velodrome-lighting-…` | 工程指南（UCI 2000 lux 分级表） |
| 2 | `sportlightsupply.com/…/how-bright-should-velodrome-lighting-be` | 标准指南（300 / 800–1200 / 1500–4000 lux 分档） |
| 3 | `stadiumlightspro.com/velodrome-lighting/` | 厂商垂直页 |
| 4 | `reitalight.com/velodrome-lighting-requirements/` | 指南（lux 表） |
| 5 | `thornlighting.co.uk/…/derby-area-and-velodrome-derbyshire/` | **项目案例页** |

→ **指南型主导**（3/5 是规范/照度表文章）。赢的是「照度标准 + 布灯」这类可引用内容，不是产品列表。

### 2.2 竞品结构：Musco 的 20 个运动垂直

抓取 `musco.com/sports-lighting/` 的永久方案清单（2026-12-15），共 20 个运动垂直：

```
American Football · Aquatics · Baseball/Softball · Basketball · Cricket · Golf ·
Horse Tracks · Ice Arenas · Lacrosse · Mini-Pitch · Motorsports · Pickleball ·
Recreation · Riding Arenas & Rodeos · Rugby · Skateparks & BMX ·
Soccer (Football) · Tennis · Track & Field · Volleyball
```

**没有 ski，也没有 velodrome。** 同时 `musco.com/baseball/` 是一张完整的垂直页（H1 `Baseball/Softball`、按水平分档的规划问答、7 条 FAQ、精选项目）。

这条证据的分量在于：Musco 是这个品类里唯一有资源把「每个运动都建一页」的公司，它建到 20 个就停了——**停在 baseball 之内，停不到 ski / velodrome**。也就是说，这两个垂直线下没有「因为没人做所以我去做」的机会，而是**市场本身容不下一个垂直页**：全球符合 UCI 标准的自行车馆是国家级地标量级，夜间滑雪场也是以度假区为单位的资本项目。

参考同业的另一种结构：`legacysportlighting.com/industries/`（澳洲厂商）同样是「按运动建 industries 子页」，含 Baseball & Softball，**也不含 ski / velodrome**。

### 2.3 站内已有的长尾覆盖（这是「不建页」的另一个前提）

| 垂直 | 项目详情页 `<title>`（实测） | 六语搜索词（`PROJECT_CATEGORY_KEYWORD_I18N`） |
|---|---|---|
| baseball | `Carroll County… — LED baseball Field Lights \| SolarOne`（54 字符） | de/fr/es/ru/ar 均有 |
| ski | `Nanshan Ski Village — LED Ski Area Lights \| SolarOne`（52） | 有 |
| velodrome | `Hangzhou Asian Games… — LED Velodrome Lights \| SolarOne`（55） | 有 |

三页都已带 `Article` + 项目级 `FAQPage` JSON-LD（实测 `has FAQPage: True / has Article: True`），且 description 都在 133–158 字符预算内。

即：**「场馆类型词 + 具体场馆名」的长尾已经由详情页承接，且是六语种的。** 新建聚合页唯一能增加的是「无场馆名的头部词」覆盖，而头部词的竞争形态（§2.1）要求的是**多案例 + 多产品**，恰好是这三类最缺的。

### 2.4 与 football / tennis 的对照基线

`docs/keyword-inventory.csv` 里已校准的六个词（校准日 2026-09-29）中，与本次相关的只有两个：

| 词 | volume/mo | KD | 目标 URL |
|---|---|---|---|
| tennis court lighting | 590 | 9 | `/projects/tennis/` |
| football stadium lights | 480 | 14 | `/projects/football/` |

**这三类词一个都不在表内**——没有 volume、没有 KD、没有 GSC 的 impressions/clicks/position。这是本次测量最大的数据缺口（§6）。

---

## 3. 决策表

| 垂直 | 决策 | 判定依据（可核） | 工作量 | 前置条件 |
|---|---|---|---|---|
| **baseball** | **并入 `/stadium-lighting/`**，待供给 ≥3 个项目再建独立页 | 需求侧：SERP 2/5 为厂商垂直页 + Musco 有 `/baseball/` → 商业意图真实存在。供给侧：仅 1 个项目、0 专用产品 → 建页等于复用 football 文案（§1.2.3）。内链侧：即便建页，起步内链 0（§1.3） | **并入＝小**；建独立页＝**中** | 补到第 3 个棒球项目（或新增 1 个美国高中/公园案例）后再评估 |
| **ski** | **暂不建** | SERP 为指南/专精品牌主导（§2.1）；Musco 20 垂直中无 ski（§2.2）；唯一项目已占住 `LED Ski Area Lights` 长尾且六语（§2.3）；项目本身**无 lux 数字**，做不出「可引用实测」的差异化 | 不投入 | 有 3 个以上滑雪场项目 + 至少一个有照度实测 |
| **velodrome** | **暂不建聚合页**；若要投入，做**一篇技术文章**而非列表页 | SERP 3/5 是标准/照度指南（§2.1）；Musco 无 velodrome 垂直（§2.2）；全球标准馆基数极小，属单点地标项目。但该案例**有全网少见的实测数据**（3200 lux / U=0.90 / HD 广播合规）——这是文章的素材，不是列表页的素材 | 文章＝**中**；聚合页＝**中**但预期低 | 无（素材已具备，见 §4.3） |

### 为什么「建页」在三个方向上都不是最优

项目自己已经立过两条规则，本次测量只是复核它们仍然适用：

1. **v1.10.20**：整批删除薄页。
2. **v1.10.23**：审计提议「6 个产品品类各建落地页」，测量后否决——`HIGHBAY_LOWBAY`、`ROADWAY` 各只有 2 个产品、0 个项目，`FLOODLIGHT` 4 个、`ACCESSORY` 3 个；结论是只做能承载「5 010/mo」泛词的 `/stadium-lighting/` 一张（`pages/views/views_stadium.py:3-24`）。

本次三个垂直的供给（各 1 个项目）比当年被否决的品类更薄。**按同一把尺子，结论只能是「不建」，而不是「因为审计提了就建」。**

---

## 4. 如果要做：内容骨架

### 4.1 baseball（前置条件达成后，URL 建议 `/projects/baseball/`）

| 区块 | 内容来源（全部站内已有） |
|---|---|
| accent / H1 | `Baseball Lighting` / `Baseball Field Lighting` |
| intro | 内野高动作区 + 外野球的飞行轨迹；本地是高杆/斜照、远端是长投射 |
| 产品 hero（2） | `vsp-xxxxw-12m-yp`（本项目实际用灯）+ `m-series`（高中/社区场） |
| 选型表（4 行） | 高中/大学 NCAA 级（本项目实测 **50/30 fc，2.0:1 / 2.5:1**）、社区/青少棒、训练场、多场组合 |
| 案例网格 | 需 ≥3 个（现有 1 个 Carroll County） |
| FAQ（5–7 条） | ①fielders 追高飞球的眩光控制 ②内野/外野照度分级（fc）③灯杆高度与位置 ④本垒后方眩光 ⑤改造与新建差异 |
| 差异化资产 | **国内少见的「NCAA 标准 + 实测均匀度」案例**，这是可以写进 answer 的硬数据 |
| 回链 | `/stadium-lighting/` + 引到 `/projects/football/`（同为草坪类场地，选型表可互相验证） |

### 4.2 ski（若未来供给达标，URL 建议 `/projects/ski/` 或 `/projects/ski-resort/`）

| 区块 | 内容来源 | 备注 |
|---|---|---|
| intro | 夜间滑雪的三件事：坡度视线、雪面反射、低温启动 | 需补真实工程表述 |
| 产品 hero | `rt410-series`（本项目用灯）+ `m-series` | 已有 |
| 选型表 | 初级道 / 中高级道 / 地形公园 / 缆车与基地区 | 需项目数据支撑 |
| 案例 | 需 ≥3 个（现有南山 1 个） | — |
| 标准引用 | 滑雪场照明的规范条款 | ⚠️ **必须在写稿前核实标准号与版本**（SERP 里出现的是第三方页面转述，不能直接引用） |
| 差异化 | 低眩光 + 无灯杆遮挡滑行视线 + 景区兼容 | 现有项目描述具备，但**缺 lux 实测** |
| 风险 | 竞品中有只做滑雪灯的专精品牌（Snowlux），通用厂商列表页难赢 | — |

### 4.3 velodrome（推荐「技术文章」形态，不建 `/projects/velodrome/` 列表页）

| 区块 | 内容来源 |
|---|---|
| 标题方向 | 自行车馆照明：UCI 赛道照度、坡道均匀性与 HD 广播的关系 |
| 核心表格 | 本项目实测三档：水平 `>3200 lux (U=0.90)`、主摄 `>2600 lux (0.84)`、副摄 `>2200 lux (0.70)` |
| 论点 1 | 坡道（banking）让「垂直照度」比「水平照度」更决定可看性 |
| 论点 2 | 摄像机机位决定三档照度，不是一个数字 |
| 论点 3 | 频闪与慢动作回放（VSP 的 Vision Strobe Protection 是站内已有论点） |
| 案例 | 杭州亚运会场馆 1 个即可（文章不需要案例数量） |
| 出口 | 引到 `/stadium-lighting/` 与 `/products/vsp-xxxxw-9m-yp/` |
| 注意 | 引用 UCI 的照度分级必须回查 UCI 官方文件；第三方指南（duvon / sportlightsupply）只能作为「同行在这么写」的旁证 |

---

## 5. 落地清单（若后续决定「并入」baseball）

**并入 ≠ 建页**，指的是在不新增路由的前提下，让 `/stadium-lighting/` 明确覆盖棒球意图。最小改动集（本次**未执行**，仅备查）：

| # | 落点 | 改动 | 规模 |
|---|---|---|---|
| 1 | `pages/views/views_stadium.py` | 选型表或 FAQ 增加 1 条棒球项（照度分级 / 灯杆高度） | 小 |
| 2 | 同文件 `STADIUM_FAQ` | +1 条「baseball field 要多少照度」类问答 | 小 |
| 3 | `locale/*/django.po` × 6 | 新增 msgid 的六语翻译（本机无 gettext，用 polib 编译 `.mo`） | 中 |
| 4 | `pages/tests_seo_stadium_faq.py` | 同步守卫（条数/JSON-LD） | 小 |

**不要做的事**：不要用 `?sport=BASEBALL_FIELD` 当落地 URL（§1.2.1 已证不可索引）。

---

## 6. 数据来源与局限

### 6.1 站内数据（可复现，见 §8）

`seed_data.json`（22 项目 / 24 产品 / 5 新闻）、本地 Django 渲染 62 页、模板与视图源码。全部为实测。

### 6.2 公开证据（2026-12-15 抓取）

| 证据 | 来源 | 用途 | 强度 |
|---|---|---|---|
| SERP 组成（各 10 条） | Google/Bing 搜索结果页（经 WebSearch） | 判断意图形态（产品页 vs 指南） | 中：单次快照，无排名波动与地域细分 |
| Musco 运动垂直清单（20 个，无 ski / velodrome） | `musco.com/sports-lighting/`、`musco.com/baseball/` | 判断「这个垂直值不值得单独建页」的行业惯例 | 强：一手站内导航结构 |
| Legacy Sport Lighting `/industries/` | `legacysportlighting.com/industries/` | 同上（中型厂商的结构） | 中 |
| 竞品垂直页样例 | legacysportlighting / reitalight / stadiumlightspro / ledlightexpert | 判断内容骨架的行业通行做法 | 中 |
| 滑雪场照明标准条款 | 第三方页面（ISOLED 转述 DIN 12193） | 仅作线索 | **弱：不可直接引用，需回查标准原文** |

### 6.3 缺什么才能定量（明确缺口）

| 缺的数据 | 为什么关键 | 怎么拿 |
|---|---|---|
| `baseball field lights` / `ski slope lighting` / `velodrome lighting` 的月搜索量 | 现在只能说「SERP 有商业页」，不能说「值 N 次搜索」 | Google Keyword Planner / Ahrefs / Semrush（付费），或 GSC 的 Query 报表 |
| 这三类词的 GSC impressions / clicks / avg position | 站内已有 3 个项目页在承接这些长尾，**GSC 能直接告诉我们它们现在拿到多少曝光** —— 这是最便宜的一条证据 | Search Console → 效果 → 按查询筛选 `baseball` / `ski` / `velodrome` |
| 上述词的 KD | 判断「做一页能不能排上去」 | Ahrefs / Semrush |
| 竞品垂直页的流量结构 | 判断「建一页能分到多少」 | 第三方流量工具 |
| SERP feature 组成（图片包 / PAA / 本地包） | 决定骨架该放表格还是 FAQ | 人工记录 SERP 特征，本次未做 |

**在没有上表第 1、2 行之前，任何「这三类词值得建页」的结论都是猜的。** 本文的决策只用两侧都能核的事实：需求侧看 SERP 形态，供给侧看案例数量。

---

## 7. 附带发现（本次测量撞到，不在本任务范围，未修复）

1. **`templates/projects.html:86` 的 `collection_key` 是死条件**：模板判断 `{% if collection_key %}`，但 `views_projects.projects()` 从未传这个变量 → `/projects/` 上那段「Which luminaire do these venues use? →」的回链**永远不渲染**。实测 `/projects/` 上 `/stadium-lighting/` 的上下文链接数为 0（只有导航/页脚）。这是 `/projects/` → 核心落地页的一条断链。
2. **`SPORT_TYPE_TO_LANDING` 把 10 种运动映射到字符串 `'sports'`，而模板把 `'sports'` 渲染成 `/products/`**（`views_projects.py:32-40` + `project_detail.html:595-596`）。后果：**baseball / ski / velodrome / 冰球馆等项目详情页的「相关照明方案」指向产品总览，而不是 `/stadium-lighting/`**——这三个垂直线在今天本来可以得到 1 条上下文内链，但没得到。
3. **`/projects/football/` 与 `/projects/tennis/` 没有任何导航或页脚入口**（实测：5 条内链，全部来自各自的项目详情页）。若未来确实要提升这两个词的位置，这是比新建 3 个页面更便宜的动作。
4. `LED baseball Field Lights` 的 `baseball` 小写是**既有契约**（`pages/utils.py:250-252` 注释明确写了「不要改大小写，`tests_project_seo_title.py` 断言它」）。若要改，是数据契约变更，需同步守卫，不属于本任务。

---

## 8. 复现方式

```bash
# 供给盘点（项目数 / 产品数 / 关联产品 / PDF / 翻译）
E:/Python/python3/python.exe -c "import json,collections; d=json.load(open('seed_data.json',encoding='utf-8')); print(collections.Counter(p['sport_type'] for p in d['projects']))"

# 页面可索引性与词数（canonical / title / h1 / 可见词数）
# 内链统计（62 页，逐页解析 <a href>，输出实例数 / 覆盖页数 / 锚文本）
# 见本批临时脚本思路：django.setup() + Client(HTTP_HOST='localhost') + 正则解析
E:/Python/python3/python.exe manage.py check
```

实测口径备注：可见词数 = 去掉 `<script|style|svg>` 与注释后，取 `<main>`（无则 `<body>`）内去标签文本，按 `[A-Za-z][A-Za-z'-]+` 计词；因此只统计拉丁词，非英语页的可见词数不可与英语页直接比较。

---

## 9. 一句话总结

**这三个垂直不缺「页面」，缺的是「第二个案例」。** 需求侧能证明 baseball 值得做、ski 与 velodrome 不值得单独做；供给侧三类都只有 1 个项目，此时建页产出的是与 football/tennis 高度重复的薄页，与项目自己在 v1.10.20 / v1.10.23 立下的规则冲突。**先补内容，再谈页面**；要立刻动手的话，优先修 §7 的两条内链断点——成本远低于建页，收益覆盖全部三个垂直。
