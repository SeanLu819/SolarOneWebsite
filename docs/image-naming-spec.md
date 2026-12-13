# SolarOne 图片命名规范（Image Naming Spec）

> 版本：2026-10-25 初版 | 适用范围：`static/images/**` 全部位图
> 配套：文件名合规审计 `docs/image-filename-audit-2026-10-25.md`、图片资产总规范 `docs/image-seo-spec.md`
> 目标：让每张图的文件名成为 SEO（图片搜索排名）与 GEO（AI 检索答案引用）的正向信号。
> 本文件只定规范，不改任何代码/图片。你按本规范在本地硬盘整改、重新上传。

---

## 0. 一条总原则

> **文件名 = 给搜索引擎和 AI 看的「第二句 alt」。**
> 它和页面 `<title>`、`_seo_keyword`、`<h1>`、alt 应当**讲同一组关键词**。词汇不一致（文件名写 "area-site"、标题写 "flood light"）会稀释信号；一致则三者叠加，GEO 增益最大。

- 文件名**只用英文关键词 + 小写 + 连字符 `-`**（禁用大写、空格、`_` 下划线、中文）。
- 文件名**语言中立**：六语种站共用同一文件名，本地化只靠 alt（模板已做）。不要把法语/阿语写进文件名。
- **不要过度重命名**：仅整改不合规的 71 张（见审计）+ 新上传图套用本规范。**已合规的 1265 张不要为调顺序而改**——那会凭空制造 1265 条 301 且引入回退风险。

---

## 1. 哪些命名元素对 SEO / GEO 最有利（按权重排序）

| 权重 | 元素 | 例子 | 为什么有利 | 用在哪类 |
|------|------|------|------------|----------|
| 🔴 高 | **型号 model** | `fl6m` `rt600sl-t` `vsp-9m` | B2B 买家直接搜型号；AI 答案也按型号归并产品 | 产品 |
| 🔴 高 | **应用场景词 application** | `floodlight` `high-mast` `stadium` | 这是商业查询的真正问法（"LED stadium flood light"），也是 GEO 答案的提问形态；须与页面 `_seo_keyword` 同词 | 产品 / 项目 |
| 🔴 高 | **场馆/运动类型 + 地点** | `basketball-arena` `narbonne` | 地理 + 案例证据，直接补我们 GEO 短板（之前 AI 找不到项目案例 C3/C5 假阴性） | 项目 |
| 🟡 中 | **品牌 solarone** | `solarone-...` | 仅在 hero/封面/logo 用，强化「SolarOne = 该产品/案例」实体关联（GEO 核心） | 产品 hero / logo |
| 🟡 中 | **规格值 spec** | `480w` `4000k` `9m` `ip66` | 长尾购买意图（"480w led flood light"）；真实买家筛选用 | 产品 |
> 注：`855p`/`1080p` 等**不是** spec，是分辨率残留，必须按第 2 节铁律 5 删除。
| 🟢 低 | **图片类型 token** | `dimension` `beam-angle` `installation` `cert` | SEO 权重低，但对爬虫/维护者说明「这张图是什么」，利于结构化理解 | 全部 |
| ⚪ 极低 | **序号 index** | `01` `02` | 仅用于画廊排序与唯一性，无搜索权重 | 产品画廊 / 项目组图 |

**GEO 关键洞见**：AI（GPT/Perplexity/Claude）生成答案时，若页面图片的文件名 + alt + 周边文本都出现「FL6M + stadium + flood light」，它就更可能把 SolarOne 写进"体育场照明供应商"答案。项目图文件名带「场馆类型 + 地点」则是我们**目前最缺**的信号——务必补上。

---

## 2. 通用铁律（三类通用）

1. 全小写；多词用 `-` 连接；**禁止** `_` 下划线、空格、大写、中文。
2. 仅 ASCII 英文字母 + 数字 + 连字符；扩展名统一 `.webp`（透明用 `.png`，矢量 `.svg`）。
3. 文件名中的关键词须与**该图所属页面的 `_seo_keyword` / `<title>` 同词**（见第 0 条）。
4. 禁止堆砌：一张图最多 1 个型号 + 1 个应用词 + 1~2 个规格值 + 1 个类型 token + 序号。
5. 文件名**不写**语言、**不写任何分辨率 token**（`1080p` `855p` `720p` `540p` `650p` 等——它们不是搜索词，且响应式已由 srcset 自动变体 `~Nw` 接管），改用场景词 `night-view`/`aerial`；唯一例外是图标约定尺寸 `favicon-32x32.png`。不写随机哈希。

---

## 3. 分类规范

### 3.1 产品图片（Products）

**模式**
```
{model}[-{power}][-{application}][-{spec}][-{imagetype}][-{index}].webp
```
- `model`：精确型号，取自 slug（见下表）。
- `power`：区分型号时的功率（480w/720w/1000w/1280w/260w/4200w）；系列页用系列 token。
- `application`：**从受控词表选 1 个**，须与该产品页 `_seo_keyword` 一致。
- `spec`：**仅真实的物理/电气规格**，三选一或组合：色温（`4000k`/`5000k`/`5700k`）、杆高（`9m`/`12m`）、防护等级（`ip66`/`ik08`）。**不含** `855p`/`1080p` 这类分辨率残留——那是历史手动备分辨率的标记，与规格无关，按铁律 5 删除。
- `imagetype`：hero/cover/dimension/beam-angle/ordering/installation/application/cert/banner/gallery/view。
- `index`：画廊多图用 `01`/`02`。

**型号词表（取自 seed）**
```
fl1m fl4m fl6m fl9m fl12m fl16m fl9m-rgbw
rt220ub rt390fl rt410-series rt410-rgbw rt420fs-s rt590fl-s
rt400hb rt500hb rt600sl-t rt820sl-t
m-series mseries-gs(=glare shield m)
rgb-rgbw
vsp-9m  vsp-12m        (seed slug vsp-xxxxw-9m-yp / -12m-yp)
glare-shield-rt410     (建议由 Glare_shield_of_RT410 改，去掉 of 填充词)
```

**应用词受控词表（按分类）**
```
AREA_SITE / SPORTS_LIGHTING / FLOODLIGHT : floodlight, stadium-light, sports-light, high-mast, area-light
ROADWAY                                  : street-light, roadway, parking-light
HIGHBAY_LOWBAY                           : high-bay, low-bay, warehouse-light
ACCESSORY                                : glare-shield, bracket, mount
```

**示例（✅ 现有合规，保留；➡️ 为改名/增强建议）**
```
✅ fl6m480w-floodlight-01.webp             （型号+功率+应用+序号，范本；旧版 fl6m480w-floodlight-855p-01 里的 855p 是分辨率残留，改名时直接删掉）
✅ fl6m480w-floodlight-dimension.webp
✅ fl6m480w-floodlight-beam-angle.webp
➡️ rt600sl-t-floodlight-01.webp            （由 RT600SL-T 改，roadway 应用也可写 street-light）
➡️ rt600sl-t-floodlight-dimension.webp     （由 RT600SL-dimension-1 改）
➡️ glare-shield-rt410.webp                 （由 Glare_shield_of_RT410 改）
➡️ vsp-9m-floodlight-4200w-01.webp         （seed 现用 vsp-4200w-9m-01，两种均可，统一即可）
➡️ m-series-highbay-01.webp
➡️ solarone-fl6m-stadium-floodlight-hero.webp  （品牌仅放 hero）
```

---

### 3.2 项目案例图片（Projects）

**模式**
```
{venue-or-sport-type}[-{location}][-{scene}][-{index}].webp
```
- 目录已是项目 slug（含场馆+地点，本身 SEO 友好，如 `narbonne-arena`、`garrison-forest-school`），文件名补**场景 + 序号**，地点可重复以强化地理信号。
- `venue-or-sport-type`：从受控词表选（football-field / arena / tennis-court / velodrome / natatorium / airport-apron / basketball-court / baseball-field / ski-village / gymnasium / bridge / karting / fencing-venue / community-center / pickle-club / snow-ice-center）。
- `scene`：night-view / day-view / aerial / installation / beam / close-up / wide-view / broadcast / game-view（**用场景取代 `1080p` 这类分辨率词**）。
- 项目图**一般不加品牌**进文件名（照片讲的是场馆）；品牌靠 C 档水印视觉承载。hero 级可加 `solarone-` 前缀（可选）。

**现有项目词表（取自 seed 22 个项目）**
```
football-field  stadium  baseball-field  tennis-court  tennis-center
ski-village  arena  velodrome  gymnasium  natatorium  airport-apron
bridge  fencing-venue  karting  community-center  pickle-club  snow-ice-center
location: united-states  shanghai  beijing  hangzhou  wuhan  france
```

**示例（➡️ 为改名建议，目录不变）**
```
目录 projects/garrison-forest-school/
➡️ garrison-forest-lacrosse-field-night-view-01.webp   （由 ...Lacrosse-1080p-01 改：去 1080p→night-view）
➡️ garrison-forest-lacrosse-field-installation-02.webp

目录 projects/narbonne-arena/
➡️ narbonne-basketball-arena-night-view-01.webp        （由 Narbonne-basketball-01 改：补 arena+night-view）
➡️ narbonne-basketball-arena-game-view-02.webp

目录 projects/football-field-led-retrofit/   (Bohemia Manor HS, US)
➡️ bohemia-manor-football-field-night-view-01.webp
```

---

### 3.3 其他图片（Other）

| 子类 | 模式 | 示例 |
|------|------|------|
| 认证徽章 | `{product-or-category}-certifications-{cert-list}.webp` | `m-series-certifications-ul-dlc-gs-ce-ip66.webp`（现有，保留）；`fl6m-certifications-ul-dlc-ip66.webp` |
| 新闻图 | 目录 `news/{slug}/`，文件名 `{topic}[-{index}].webp` | `low-cct-high-cri-high-mast-led-retrofit/news-cover-01.webp`；`_source/` 原始素材转小写、不服务 |
| 品牌/UI | 简短描述 | `logo.webp` `og-default.webp` `favicon-32x32.png` `icon-arrow.webp` |
| 工厂/团队/关于 | `{topic}[-{index}].webp` | `factory-assembly-line-01.webp` `warehouse-stock-01.webp` `team-engineer-01.webp` |
| 纯装饰 | 简短 + `alt=""` | `bg-pattern.webp`（装饰图必须 `alt=""` 并 `role="presentation"`） |
| **产品页 banner** | `{model}[-{power}][-{application}][-{scene}][-banner][-{index}].webp` | 见下方 **3.4**（重点，原遗漏） |

### 3.4 产品页 Banner（重点，原遗漏）

产品页 `banner_image`（**24/24 产品都有**）绝大多数是**该产品应用场景的实景案例图**，是强化 GEO「SolarOne 做 X 场景」的最直接文件名信号，必须单独规范。

**模式**
```
{model}[-{power}][-{application}][-{scene}][-banner][-{index}].webp
```
- **必须带 `application`**（stadium / high-mast / floodlight / high-bay …），如能判断场景再加 `scene`（night-view / game-view / aerial）。
- 统一 token 用 `-banner-`；**废弃 `bar` / 错别字 `barnner`**（rt400hb、rt500hb 现用 `barnner`，属拼写错误，须纠正）。
- 品牌 `solarone-` 前缀可选（banner 本质是产品页 hero，型号已隐含品牌）。

**现有 24 个 banner 整改映射（before → after）**

| 产品 slug | 现文件名（问题） | 规范新名 |
|------|------|------|
| fl6m | `fl6m-bar-1.webp` | `fl6m480w-floodlight-stadium-banner-01.webp` |
| fl1m | `fl1m-bar-1.webp` | `fl1m80w-floodlight-banner-01.webp` |
| fl9m | `fl9m-bar-1.webp` | `fl9m720w-floodlight-banner-01.webp` |
| fl16m | `fl16m-bar-01.webp` | `fl16m1280w-floodlight-banner-01.webp` |
| m-series | `m-series-bar-1.webp` | `m-series-highbay-banner-01.webp` |
| rt410-series | `rt410-bar-1.webp` | `rt410-floodlight-banner-01.webp` |
| rgb-rgbw | `rgbw-banner-02.webp` | `rgbw-floodlight-banner-02.webp` |
| fl9m-rgbw | `rgbw-bar-01.webp` | `rgbw-floodlight-banner-01.webp` |
| accessory | `accessory-banner-02.webp` | `accessory-glare-shield-banner-02.webp` |
| glare-shield-for-rt410 | `glare-shield-rt410-bar-03.webp` | `glare-shield-rt410-banner-03.webp` |
| vsp-9m | `vsp-bar-3.webp` | `vsp-9m-floodlight-banner-03.webp` |
| vsp-12m | `vsp-bar-1.webp` | `vsp-12m-floodlight-banner-01.webp` |
| rt590fl-s | `rt590-bar-02.webp` | `rt590-floodlight-banner-02.webp` |
| rt390fl | `rt390-bar-01.webp` | `rt390-floodlight-banner-01.webp` |
| rt400hb | `rt400hb-barnner-02.webp`（错别字） | `rt400hb-highbay-banner-02.webp` |
| rt500hb | `rt500hb-barnner-01.webp`（错别字） | `rt500hb-highbay-banner-01.webp` |
| rt220ub | `rt220ub-flood-light-banner.webp` | `rt220ub-floodlight-banner.webp`（flood-light→floodlight）|

已合规、保留不动：`fl4m320w-floodlight-banner-2.webp`、`fl12m1000w-floodlight-banner-01.webp`、`accessory-fl9m-banner-02.webp`（fl4m 序号 `2` 可顺手改 `01`，非必须）。

---

## 4. 禁止 / 有害命名清单（一律不可出现）

- 通用废词：`img` `image` `photo` `pic` `picture` `screenshot` `dsc` `wechat-image` `tmp` `copy` `untitled` `new`
- 纯数字/序号当名：`1.jpg` `02.webp`
- 随机哈希：`W020260827591086452823.jpg` `a1b2c3.webp`（W 开头那批是新闻源素材，转小写或删）
- 分辨率冒充场景/规格：`1080p` `855p` `720p` `540p` `650p` `4k` 都不是搜索词、也不是真实规格 → 删除；响应式已由 srcset `~Nw` 变体接管。需描述图片内容时用场景词 `night-view`/`aerial`/`game-view`。**特例**：`favicon-32x32.png` 的 `32x32` 是图标尺寸约定，合法保留。
- 中文 / 全角：`灯具图.webp` ❌（本地化交给 alt）
- 大写 + 下划线：`RT600SL-T.webp` `Glare_shield_of_RT410.webp` ❌
- 关键词堆砌：`fl6m-floodlight-stadium-warehouse-parking-road.webp` ❌（过度优化，AI 可能判 spam）

---

## 5. 重新上传 / 改名 工作流程（重要）

1. **范围控制**：改审计里的「**A 类 13 张**（大小写/下划线，seed 引用）+ **D 类 88 张**（分辨率 token 源文件，见 `docs/image-filename-audit-2026-10-25.md` D 类）+ 新上传图套规范」。**别动已合规的其余图**（仅去掉分辨率词/大小写即可，不要为调顺序而大改，避免凭空造 301）。
2. **本地改名**：在本地硬盘 `static/images/` 按本规范重命名（变体 `_variants/*~*w.webp` **不要动**，会自动重建）。
3. **若你另有原始素材主副本目录**：同样改名，保持同步（避免日后覆盖错位——你的核心顾虑）。
4. **改完告诉我「好了」**，我接手：
   - `seed_data.json` 引用手术式编辑（13 处 A 类）→ `regenerate_seed` 同步 `pages/seed_data.py`；
   - **旧 URL → 新 URL 在 `pages/redirects.py` 登记 301**（铁律 14，保收录权重、防 404）；
   - 删旧 `_variants` 对应文件并重建 srcset；
   - 新增纯检查守卫 `tests_image_filename_convention.py`（正则 `^[a-z0-9]+(-[a-z0-9]+)*\.(webp|svg|png)$` + 受控词表可选校验）；
   - 回归验证全站 0 不合规、A 类新 URL 线上 200。
5. **重新上传优化版**：若顺便重压/重编码，保持新文件名，webp 输出即可；EXIF 计划（阶段 2）后续补。

---

## 6. 与现有 71 张问题的对应

详见 `docs/image-filename-audit-2026-10-25.md`：
- **A 类 13 张（seed 引用，必须改）**：RT600SL×2、glare-shield×1、Lacrosse×5、Narbonne×5 —— 本规范第 3.1/3.2 给出其规范新名。
- **B 类 4 张（孤儿 VSP9M）**：站点从不引用，建议删除（或改名 `vsp9m-0x` 但若不引用无需）。
- **C 类 3 张（news/_source）**：转小写或忽略。
- **D 类 88 张（分辨率 token 源文件，新增）**：产品 `855p`×28 + 项目 `1080p/720p/540p/650p`×60（含与 A 类重叠的 Lacrosse×5）。全部按铁律 5 删分辨率词，项目图改用场景词。详见审计文档 D 类清单。

---

## 7. 验收口径

- 守卫 `tests_image_filename_convention.py` 全站扫描：0 不合规（格式 + 可选受控词）。
- 线上（curl 带 www）A 类新 URL 全部 200；旧 URL 301 到新名。
- `grep` 全站 seed/模板无旧大写名残留。
- 抽样 5 张产品图文件名关键词 ∈ {其页面 `_seo_keyword`}（一致性校验）。
