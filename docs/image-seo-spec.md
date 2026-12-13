# SolarOne 图片资产规范（Image Asset Spec）

> 适用范围：`static/images/**` 下全部位图（products / projects / news / cert 徽章 / UI）。
> 配套守卫：`pages/tests_image_seo_p3.py`、`tests_project_gallery_alt.py`、`tests_news_figures.py`。
> 数据真源：`seed_data.json` → `regenerate_seed` → `pages/seed_data.py`（生产走 seed）。
> 本文档改编自 Hishine LED 独立站图片 ALT/文件名/EXIF 最佳实践，并按 SolarOne 既有工程约束微调。

---

## 0. 总原则

图片是 GEO（AI 搜索可见度）的隐形资产：AI 摘要会引用页面图片的 `alt` 与文件名作为「视觉证据」。本规范目标三件事：

1. **可被发现**：文件名 + alt 含搜索短语，喂给图片搜索与 AI 检索。
2. **可被归属**：被盗用时能证明版权归属（EXIF + 可信时间戳）。
3. **不被白嫖**：提高顺手盗用 / 盗链门槛（前端 deterrent + Cloudflare 防盗链）。

⚠️ **诚实边界**：浏览器渲染出的图片本质上可被用户保存（看源码 / curl / 截图）。任何「防下载」都是**提高门槛**，不是绝对阻止。下文分 A/B/C 三档说明真实收益。

---

## 1. 图片文件名规范

### 1.1 规则（强制）
- 仅小写字母、数字、连字符 `-`；**禁止**大写、空格、`_` 下划线。
- 推荐形态：`<slug>[-<variant>][-<spec>][-<index>].webp`
  - 好例子（已存在）：`fl6m480w-floodlight-855p-01.webp`、`m-series-certifications-ul-dlc-gs-ce-ip66.webp`
  - 含「型号 + 应用场景 + 序号」三要素，直接喂图片搜索排名。
- 扩展名统一 `.webp`（透明需求用 `.png`，矢量用 `.svg`）。

### 1.2 现状（已实测，2026-10-24）
- 全站位图 **1336 张**，其中 **71 张（5.3%）不合规**（含大写 / 下划线）：
  - `news/_source/` 原始图（如 `W020260827591086452823.jpg`）：原始素材目录，**不对外服务**，影响最小。
  - 部分产品图用大写型号：`RT600SL-T.webp`、`RT600SL-dimension-1.webp`、`VSP9M-01..04.webp`、`Glare_shield_of_RT410.webp`。
  - 项目实景图含专名大写：`garrison-forest-Lacrosse-1080p-01.webp`、`Narbonne-basketball-01.webp`。
  - 上述产品/项目图的 `_variants/`（srcset 自动生成）同步带大写/下划线。
- 其余 1265 张已符合小写连字符约定。

### 1.3 处置建议
- **产品图**（RT600SL / VSP9M / Glare_shield）：统一转小写，并补齐「应用场景」词（如 `rt600sl-t-01.webp` → 建议 `rt600sl-t-floodlight-01.webp`）。
- **项目专名**（Lacrosse / Narbonne）：保留地名首字母大写可接受，但需**全局统一**一种风格；建议整体小写以符合规范，专名语义由目录名承载。
- **`news/_source/`**：不服务，可不改；若洁癖则批量转小写。
- 改名须同步：源文件 + `seed_data.json` 引用 + 删除旧 `_variants/*~*w.webp` 并重新生成 srcset（见铁律 41）。

---

## 2. ALT 标签规范

### 2.1 现状（已由守卫钉死，v1.10.22 起）
画廊 alt **公式生成**（非手写存储），形态：
```
{product_name} — {seo_keyword} — view N
```
- `seo_keyword` 与该页 `<title>` 竞价的短语同词（如 "LED Flood Light"），不再用侧栏短标签（避免「area and site lighting」这类无人搜的词）。
- **强制守卫**（`tests_image_seo_p3.py`）：
  - 每语种长度 **≥ 25 字符**（`MIN_GALLERY_ALT_LEN`）。
  - 必须含该页 SEO 关键词短语（否则 P3-C 回归）。
  - 禁止出现分类枚举（`AREA_SITE` / `FLOODLIGHT` 等 `CATEGORY_ENUMS`）。
  - 同产品内 alt **唯一**。
  - 🔴 **存储值优先**：`img.alt_text or _gallery_alt(...)`。任何非空 `ProductImage.alt_text` 都会**遮蔽**公式 → 已清空 36 行 DB 值，守卫钉死「DB alt_text 必须为空」。
- 项目图 alt 必须含**场馆类型 + 地点**（`_project_alt_qualifier`）；新闻图 alt 描述性（`tests_news_figures`）。

### 2.2 本规范扩展目标
- **自然句而非关键词堆砌**：alt 读起来像一句话，含 1 个核心搜索短语 + 应用场景，**≤ 125 字符**（Hishine 上限；当前公式产物远低于此，易满足）。
- **禁止**：纯装饰词（"image" / "photo" / "picture"）、文件名复述、空 alt（装饰图才用 `alt=""` 且须确认真装饰）、关键词堆砌。
- **Hero / Cover 图**：alt 必须含品牌 + 产品/场景，且与 `og:image` 语义一致。
- **多语种**：alt 随页面语种本地化（已做）；非拉丁译文（阿语/俄语）字符数仍须 ≥ 25，译名过短会拖低 → 改译名后须跑 `tests_image_seo_p3.py`。
- **后台新增图片规则**：`ProductImage.alt_text` / `ProjectImage.alt_text` **必须留空**让公式接管；若确须手写，须满足 2.1+2.2 且过守卫。项目图在 seed 分支**根本不读 alt_text**（见 `tests_project_gallery_alt.py`），所以项目图 alt 一律交公式，不要手写。

---

## 3. EXIF 与版权存证

### 3.1 现状（已实测，2026-10-24）
- 抽查产品图 webp 容器 **仅含 `VP8X` chunk，无 EXIF / XMP / ICCP** → 优化管线把所有元数据剥离了。
- 当前：图片**无版权 EXIF、无可信时间戳存证**。

### 3.2 规范
- **EXIF 版权字段**（对所有原创产品/项目图）：
  - `Artist` / `Copyright`：`© Beijing Solarone Energy Technology Co., Ltd.`
  - `ImageDescription`：型号 + 应用（与 alt 对齐）。
  - 可选 XMP `Rights`。
- **可信时间戳存证**（Hishine 方法，应对盗用法律证据）：
  - 对高价值原创图（产品封面、项目实景）计算哈希，提交至国家授时中心 **tsa.cn** 获取带时间戳的签名文件，离线归档。
  - **证据效力排序（强→弱）**：区块链/时间戳存证 > EXIF 版权字段 > 网页发布时间+站内首发 > 无。
  - 成本：tsa.cn 免费/低费，建议只对「高价值原创图」（非通用素材）做，不必全量。

### 3.3 落地约束（重要）
- EXIF 事后补写需两步：① 一次性脚本给现有文件写 EXIF；② **改 srcset 变体生成器**（`_ensure_variants_for_static_rels` 重编码会再丢 EXIF），要么生成时拷贝 EXIF，要么生成后统一补写，否则重新生成即失效。
- 时间戳存证独立于 EXIF（基于文件哈希），不受管线影响，优先做。

---

## 4. 防下载设计（deterrent，非硬阻断）

⚠️ 重申：浏览器里的图用户总能保存。目标分三档：

| 档 | 目标 | 真实收益 |
|----|------|----------|
| **A** | 阻止顺手右键另存 / 拖拽 | 覆盖 ~90% 非技术用户 |
| **B** | 阻止其它网站盗链/嵌入 | 省带宽 + 断盗用渠道（真有效） |
| **C** | 被盗用时提供法律证据 | 水印 + EXIF + 时间戳 |

### 4.1 前端（A 档，心理+顺手 deterrent）
- 全局 CSS：`img { -webkit-user-select: none; user-select: none; }`（禁选图）。
- 产品/项目画廊大图：`draggable="false"` + `oncontextmenu="return false;"`（禁拖拽 + 禁右键菜单）。
- 移动端长按保存：透明 `pointer-events` 拦截层（会挡正常缩放，**仅对画廊大图慎用**）。
- 局限：关 JS / 看源码 / curl 即失效，仅挡 casual。

### 4.2 后端 / 部署（B 档，唯一真有效）
- **Cloudflare → Scrape Shield / Hotlink Protection**：仅允许 `solaronelighting.com`（及自家 CDN）引用图片，拒绝对外站 `<img src>` 嵌入。
- **Cloudflare WAF Referer 规则**（可选，慎用）：对 `/static/images/**` 校验 Referer，非空且非自家域名返 403。
- **不推荐**：签名 URL（静态站难做、收益低）。

### 4.3 与 GEO 目标的冲突（🔴 必读）
- 我们的 GEO 策略依赖 AI 爬虫（GPTBot / Perplexity / Bing 等）**读取**图片与页面。
- 任何 Referer / WAF 拦截**必须白名单放行 AI crawler UA**，否则自伤 GEO 可见度（这正是此前 Cloudflare "AI Crawl Control" 全 0 要排查的背景）。
- **结论**：优先 Cloudflare 防盗链（按域名），**不要**按 UA 一刀切拦截。AI crawler 通常带自家 UA 且从零/自家 Referer 来，上线前须实测放行。

### 4.4 C 档增强：水印
- 项目实景 / 新闻图加半透明角标水印（"SolarOne"），被盗用也带品牌。
- **产品白底图不建议加水印**（降专业度）。若加，须同步 srcset 变体管线。

---

## 5. 落地前检查清单

- [ ] **文件名全量扫描**：确认 71 张不合规清单，分类处置（产品图小写+补词 / 项目专名统一 / _source 忽略）。
- [ ] **alt 守卫复跑**：`python manage.py test pages.tests_image_seo_p3 pages.tests_project_gallery_alt pages.tests_news_figures` 全绿。
- [ ] **EXIF 抽样**：抽 10 张 webp 确认无版权字段（预期：无 → 需补写脚本）。
- [ ] **防下载现状**：grep 模板确认无 `oncontextmenu`/`draggable`/`pointer-events`（已确认：无 → 需加 A 档）。
- [ ] **水印现状**：确认产品/项目图无水印（预期：无）。
- [ ] **时间戳存证**：确认未做（预期：无 → 列计划）。
- [ ] **GEO 冲突验证**：若上 Cloudflare Referer 规则，须实测 AI crawler 仍可取图。

---

## 6. 实施计划（概要，待批准，本阶段不动代码）

1. **文件名合规**：分类列出 71 张 → 产品图改名（小写+补应用场景词）→ 同步 `seed_data.json` + 重建 srcset 变体 → 守卫扫描脚本（新增纯检查 test）。
2. **EXIF 写入**：Pillow 脚本一次性补 `Copyright`/`Artist`/`ImageDescription` → 抽样验证 → 改 srcset 生成器持久化 EXIF。
3. **前端防下载（A 档）**：`base.html` 或画廊模板加 `draggable`/`oncontextmenu` + 全局 CSS `user-select:none`（注意 CRLF 文件须字节级替换，铁律 28）。
4. **Cloudflare 防盗链（B 档）**：用户后台开启 Hotlink Protection / 加 Referer WAF 规则，AI crawler UA 白名单 → 上线前实测。
5. **水印（C 档）**：决策是否对产品图加；若加，批量生成带水印变体（同步 srcset）。
6. **时间戳存证**：选高价值图，跑 tsa.cn 流程（脚本/手动），离线归档哈希+签名。
7. **回归**：跑图片 SEO 守卫 + （若新增守卫）变异探针。
