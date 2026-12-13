# SolarOne 前端体验 / 性能 / 可访问性盘点（只读）

- 盘点日期：2026-12-13
- 代码版本：`v1.10.46`（`VERSION`）
- 方式：纯静态审阅 + 度量脚本，**未修改任何代码、样式或模板**（本轮也未按 AGENTS.md §8 追加 `.workbuddy/memory/`，因为任务要求「不改动任何现有文件」）。
- 结论分级：**✅ 已确认问题**（有可复现的代码证据）／**🟡 潜在风险**（取决于环境或用户配置）／**🔵 可优化项**（非缺陷）。
- 与既有文档的关系：`docs/performance-action-plan.md` 覆盖的是网络层（TTFB / 边缘缓存 / 区域），本报告只覆盖**前端层**（CSS、断点、RTL、a11y、图片、字体、交互、模板结构），两者不重叠。

---

## 0. 度量基线（本轮实测数字）

| 对象 | 数值 | 来源 |
|---|---|---|
| `static/css/base.css` | 76,741 B / 2,400 行 / 45 个 `@media` | 文件度量 |
| `static/css/fonts.css` | 14,966 B / 45 个 `@font-face`（注释自称 43） | 文件度量 |
| 模板内联 `<style>` 合计 | 54,976 B / 2,092 行，分布在 13 个模板 | 脚本统计 |
| 单页最大 CSS 交付 | 产品详情页 ≈ 76.7 + 15.0 + 20.5 + 4.6 ≈ **117 KB**（未压缩） | 相加 |
| `templates/` 内联 `style="…"` 属性 | **282 处**（about 78 / contact 60 / stadium 52 / projects 21 / privacy 13 / terms 12） | 脚本统计 |
| `base.css` 中模板从未使用的 class 选择器 | **24 / 183**（13%） | 脚本统计 |
| `base.css` 中声明但从未 `var()` 引用的自定义属性 | **11 个** | 脚本统计 |
| 字体 | 43 个 woff2 / 1,002.9 KB；单页 latin 命中 7 个文件 = **232.7 KB** | 文件度量 |
| 图片 | 1,592 个 webp / 86.8 MB；最大单图 **465.9 KB**；10 张 > 300 KB | 文件度量 |
| 断点 | `base.css` 45 个 + 模板 15 个，**全部**落在白名单 `{767,1024,1199}` / `{768,1025,1200}` | 全量 grep |

---

## 1. `base.css` 的组织与体积

### 1.1 ✅ 死代码约 300 行（13% 的选择器在模板中不存在）

脚本比对（`base.css` 的 class 选择器 × `templates/**/*.html`）得到 24 个从未出现的类，按代码块定位：

| 行号区间 | 死内容 | 说明 |
|---|---|---|
| 1070–1090 | `.section-label` / `.section-label .num` / `::before` | 模板改用 `.section-accent-label` |
| 1109–1112 | `.page-hero` | 无任何模板使用 |
| 1496–1498 | `.project-card-results { display: none }` | 见 §10.3，模板仍在渲染该内容 |
| 1499–1513 | `.project-card-quote` / `.project-card-attribution` | 无模板使用 |
| 1516–1569 | `.about-content` / `.about-text` / `.about-stats` / `.about-stat*` | about.html 实际用 `.about-story-*` / `.about-stat-circle*` |
| 1581–1647 | `.contact-info-list` / `-item` / `-icon` / `-label` / `-value` / `.contact-whatsapp` | 联系页已改成全内联样式（contact.html:74–101） |
| 1678–1728 | `.form-group` / `.form-group input:focus` / `.form-submit` / `.form-whatsapp-row` | 联系表单用 `.contact-form-control`，整套 `.form-group` 无人使用 |
| 716–722 | `.hero-bg::after { background: transparent }` | 装饰层已被下方统一 `display:none` |
| 758–863 | `.hero-grid` / `.hero-noise` / `.hero-field-glow` / `.hero-field-lines` / `.hero-corner-marks` 及其 `::before/::after` | 835–863 用 `display:none !important` 全部中和，约 100 行只为了关掉上面的 100 行 |
| 136–159 | light 主题下上述装饰层的覆盖 | 同上，一并失效 |

另有 2 个 CSS 变量整组未使用：`--sp-1 … --sp-6`（68–73，完整间距刻度）、`--info` / `--success` / `--warning` / `--accent-warm-deep` / `--accent-warm-soft`（21–30）。

> 注意：`.form-group` 与 `.contact-form-control` 是**两套并存的表单样式**（1660–1676 vs 1678–1716）。真正生效的那套（`.contact-form-control`）没有 `:focus` 环形高亮，直接导致 §5.3 的焦点可见性问题——删死代码的同时应该把强焦点样式迁过去。

### 1.2 ✅ 未定义的 token：`--card`

```
project_detail.html:231  .related-product-card { background: var(--card); … }
project_detail.html:235  .related-product-card img { background: var(--card); }
product_detail.html:1080 .related-project-card { background: var(--card); … }
```

`--card` 在 `base.css:1–75` 与 base.html 的 critical CSS 里都不存在（只有 `--bg` / `--bg-soft` / `--bg-raised`）。按 CSS 规范，未定义的自定义属性在 computed-value 阶段使整条声明 IACVT → `background` 回落为初始值 `transparent`。后果：两处「相关产品 / 相关项目」卡片没有底色，只剩 1px 边框，在深色主题下与页面背景融为一体。

### 1.3 ✅ critical CSS 里有一条永远不匹配的规则

```
base.html:105   .footer{background:var(--bg);border-top:1px solid var(--line);…}
base.css:1731   footer{background:var(--bg);border-top:2px solid var(--accent-warm);…}
```

模板里是 `<footer>` **元素**（base.html:182），没有 `.footer` 类 → critical CSS 那条是死规则；而且它与真实样式不一致（1px `--line` vs 2px `--accent-warm`）。

### 1.4 ✅「内联关键 CSS 消除首屏阻塞」的说法与实际不符

`base.html:60–64` 的注释称该块「消除首屏 CSS 渲染阻塞」，但：

- `base.html:52` `<link rel="stylesheet" href="fonts.css">` 与 `base.html:107` `<link rel="stylesheet" href="base.css">` **仍是阻塞式 `<link>`**，首帧必须等这两份（≈92 KB）下载并解析完。
- `base.html:16–17` 的两条 `preload as=style` 与后面同 URL 的 `<link>` 重复：浏览器会复用 preload 缓存，但**不会**让首帧提前，属于无效声明（保留无害，但不要据此认为已经做了异步 CSS）。

### 1.5 ✅ 页面级 CSS 的落点不统一（会造成样式晚到）

`base.html:135–138` 明确约定页面级 CSS 走 `{% block page_css %}`（在 `<head>` 内、`base.css` 之后）。实际只有 3 个模板遵守：

| 生效位置 | 模板 |
|---|---|
| `page_css`（正确） | product_detail.html:14、products.html:11、product_overview.html:14 |
| body 尾部 / 内容中间 | news.html:119、news_detail.html:133、projects.html:157、project_detail.html:266（另有 227 的第三份）、contact.html:169、includes/error_page.html:19 |

body 内 `<style>` 在 HTML 解析到那一行才生效，意味着上方的卡片/网格先用 `base.css` 的默认值布局、再被覆盖 → 首屏有一次性重排（视觉上是「闪一下」）。project_detail.html 甚至同时存在 227 与 266 两个 body 级 `<style>`。

### 1.6 🟡 `base.css` 是「主题 + 组件 + 页面」三层混合的单文件

2400 行里既有权 token（1–122）、light 主题覆盖（124–186）、导航（419–700）、hero（702–1064）、列表卡（1114–1513）、侧栏（1823–2187）、reveal/motion（2202–2232），也有整页专属样式（About 页 2234–2400）。模块边界只靠 `/* ====== */` 注释，删除/回滚风险高（§1.1 的死代码正是这么积累出来的）。**不建议本轮拆分**（AGENTS.md §8 指定样式改在 `base.css`），但值得在注释里维护目录。

---

## 2. 断点体系

### 2.1 ✅ 白名单合规

`base.css` 45 处、模板 15 处 `@media`，取值集合严格是 `max-width ∈ {767,1024,1199}`、`min-width ∈ {768,1025,1200}`，无越界（N-31 守卫成立）。三档语义清晰：≤767 手机 / 768–1199 平板 / ≥1200 桌面，导航单独用 1024/1025 切换。

### 2.2 🟡 断点碎片化：同一断点重复声明 15+ 次

`base.css` 里大量「一个断点只包一条规则」的写法：417、516、755、1009、1068、1069、1123、1124、1137、1206、1207、1342、1343、1461、1530、1538、1547、1578、1579、1736、1743、1744、1803。后果：

- 无法用「一个断点块」读完某个宽度下的全部覆盖，改动时需要全文搜索；
- 未来若要加第 4 档（如 1440），要改约 20 处；
- 与模板内联 `@media`（product_detail.html:682、project_detail.html:349、product_overview.html:400 用 1024）形成两套书写习惯。

### 2.3 🟡 `!important` 对抗

`base.css:2127`、`2137` 用 `!important` 压模板内联的 `grid-template-columns`；注释（2093–2111）已承认这是历史包袱（N-21/N-25）。这类对抗使「改一个断点值」需要同时检查模板内联样式，属于结构性风险。

---

## 3. 响应式与移动端

| 项 | 现状 | 评价 |
|---|---|---|
| 网格升列 | 767 单列 → 768 两列 → 1200 三列（`base.css:1123–1124`、`1743–1744`） | ✅ 合理 |
| 导航收缩 | ≤1024 隐藏 `.nav-links` 与 `.nav-actions`，只留品牌 + 汉堡（`522–532`）；≥1025 隐藏汉堡（`516`、`615`） | ✅ 无功能丢失 |
| 抽屉 | 宽 160px / `max-width:56vw`（`548–549`），`100dvh`，`env(safe-area-inset-bottom)` 兜底（`568`、`632`） | ✅ |
| 抽屉底部安全区 | 见 §3.1 | ✅ 有问题 |
| 移动端字号 | `--fs-hero-title` / `--fs-section-title` 在 ≤767 重新推导（`2227–2232`） | ✅ 保留了用户字号设置（WCAG 1.4.4） |
| 横向溢出 | `html{overflow-x:clip}`（`386–387`）+ N-25 `min-width:0`（`2112–2116`）+ N-21 `minmax(0,1fr)`（`2126–2128`） | ✅ 三道防线 |
| 320 档 | `visual_review.py` 只跑 390/768/1280；`run_checks.py:27–28` 有 360/375 | 🟡 两个脚本的宽度集合不一致 |

### 3.1 ✅ `viewport-fit=cover` 缺失，与 CSS 注释直接矛盾

```
base.css:539–541  Bottom padding uses env(safe-area-inset-bottom) — REQUIRES
                  `viewport-fit=cover` in the meta viewport tag, otherwise env()
                  returns 0 and the bottom buttons get hidden under the iOS Home Indicator.
base.html:8       <meta name="viewport" content="width=device-width, initial-scale=1.0">
```

`base.html:8` 没有 `viewport-fit=cover`，所以 `env(safe-area-inset-bottom)` 在 iOS 上恒为 0，`base.css:568` 的抽屉底部 padding 与 `base.css:632` 的 `panel-actions` 安全区计算都退回兜底分支（`max(80px, …)` 恰好掩盖了症状，但 iPhone 底部手势条区域仍然按 80px 硬编码，不随设备变化）。这是一条**低成本、高确定性**的修复。

### 3.2 🟡 固定导航 + `backdrop-filter` 的滚动成本

`base.css:420–429` 的 `.nav` 是 `position:fixed` + `saturate(180%) blur(14px)`，覆盖全宽，下方是整页 hero 图片与卡片。低端安卓滚动时每帧都要重新做一次大范围模糊合成；`base.css:202` 又给 `body/.nav/.hero-bg::after` 加了 `background-color 0.4s` 过渡。属于可接受的设计代价，但如果后续要压移动端 INP/滚动流畅度，这里是第一个可调点。

### 3.3 🟡 导航高度与多处硬编码 `100px` 耦合

`base.css:1838–1839` 的 `.sidebar-nav{position:sticky;top:100px}`、各页 `section style="padding:100px 0 …"`（products.html:119、projects.html:16、project_detail.html:32、news.html:38、contact.html:13）都假设 `.nav` 高约 100px；而 `.nav` 的字号来自 admin 注入的 `--fs-nav`（base.html:125）。后台把导航字号调大后，锚点滚动（`base.html:396–397` 用 `offsetHeight` 计算，安全）与 sticky 侧栏（写死 100px，不安全）会錯位。

---

## 4. RTL 隔离现状

### 4.1 ✅ 已覆盖（现状确认）

- `<bdi>` 共 **25 处**：news 卡/详情（news.html:98、news_detail.html:43/102/117/123）、产品卡/详情标题（products.html:226、product_detail.html:850/856/973/1030/1092）、系列页（product_overview.html:546/552/667/683）、项目列表（projects.html:78/79/81）、项目详情 FAQ/视频（project_detail.html:180/220/245）、落地页（stadium_lighting.html:72/164/165/185）。
- `base.css:258` `[dir="rtl"] bdi { unicode-bidi: isolate }`；`259–268` 共 11 条 RTL 规则（导航反转、品牌 order、footer 方向、语言菜单左右翻转、hero 角标镜像、预览卡正反）。
- 模板级 4 条：product_detail.html:638–639、product_overview.html:379–380（series-hero 右对齐 + 渐变镜像）；news.html:233（箭头镜像）。
- 移动抽屉已完整镜像（`base.css:688–700`，含 N-29 的 160px 窄抽屉修正）。

### 4.2 ✅ 未覆盖清单（与 AGENTS.md §7 的描述一致，并补齐细节）

| 位置 | 问题 | 证据 |
|---|---|---|
| 规格值 / 能源表值 / 订购表单元格 | 纯文数字（`2200 lux`、`IP66`、型号）无 `<bdi>`，在阿语段内会被重排标点 | product_detail.html:909、960、1000 |
| 页脚联络信息 | 邮箱 / 电话 / 地址直接输出，无隔离 | base.html:237、238、239、240 |
| 项目详情标题与地点 | 列表页已包 `<bdi>`，详情页没包 → 同一数据两处行为不一致 | project_detail.html:67–68 vs projects.html:78–79 |
| 侧栏目录树 | 全部用物理属性且**没有任何 `[dir="rtl"]` 覆盖**：`padding-left:10px`（1904）、`left:8px`（1927）、`padding:4px 10px 4px 22px`（1913）、`::after` 尾横线、grandchildren `padding-left:30px`（1975）、`left:16px`（1982）→ 阿语页面缩进/AI 标记仍在左侧，与右对齐文本打架 | base.css:1903–2040 |
| 折叠箭头 `›` | 打开时 `rotate(90deg)`，RTL 下应镜像为 -90/指向左；且三处按钮的 glyph 是文本字符 | base.css:2056–2068 + products.html:139 / product_detail.html:806 / product_overview.html:511 |
| 引用竖线 | `.project-card-quote{border-left}`（1500）、`.project-citable{padding-left;border-left}`（project_detail.html:293–301）→ 应 `border-inline-start` | 同上 |
| `.about-story-grid` | `1.35fr 1fr` 两列，RTL 下未交换 → 图始终在右、文在左 | base.css:2235–2240 |
| 阿拉伯语字体 | `fonts.css` 只有 Inter（latin/cyrillic/greek/vietnamese 子集）与 IBM Plex Mono，**无阿拉伯文字形** → 阿语正文回落系统字体，与同页 Inter 的数字/型号混排，字高与基线不一致 | fonts.css:1–45 |

### 4.3 ✅ RTL 从未进入视觉回归

`scripts/e2e/visual_review.py:46–62` 的 `DEFAULT_PATHS` 全是无语言前缀的英文路径，`VIEWPORTS`（65–69）只有 390/768/1280。也就是说：**阿拉伯语（以及 fr/es/de/ru）从未被截图评审过**，RTL 的回归只能靠 `run_checks.py:261/431/438/516` 那几条「计算样式等于 32px」的断言。这是当前最大的验证缺口。

---

## 5. 可访问性

### 5.1 ✅ 无 `<main>` 地标、无 skip link、无 `aria-current`

- `templates/` 中 `<main>` 出现 **0 次**。页面主体是裸 `<section>`（products.html:119、projects.html:16、news.html:38、about.html 等），`<header>` 也没有。读屏用户只能靠 `<nav>`/`<footer>` 跳转。
- 无「跳到主要内容」链接（全站搜 `skip` 只命中 base.html:505 的一句注释）。
- `<nav>` 有两处（base.html:160 主导航、products.html:128 等侧栏导航），只有 news.html:50 给了 `aria-label`。
- 无 `aria-current`：主导航（includes/nav_items.html:11–16，虽然有 `data-nav`）、新闻分类 chip（news.html:51–58）、分页当前页（projects.html:111 用 `<span>`）、语言菜单当前项（lang_switch.html:23/38 只有视觉 `.active`）。

### 5.2 ✅ 对比度：两处 token 实测不达标

用 WCAG 相对亮度公式实算（不是估算）：

| 组合 | 比值 | AA 要求 | 结论 |
|---|---|---|---|
| dark `--ink-subtle #6E675E` on `--bg #1F1E1C` | **2.99:1** | 4.5:1 | ❌ |
| dark `--ink-subtle` on `--bg-soft #262420` | **2.78:1** | 4.5:1 | ❌ |
| light `--ink-subtle #9CA3AF` on `--bg #F5F7FA` | **2.37:1** | 4.5:1 | ❌ |
| light `--ink-subtle` on `--bg-soft #EBEEF3` | **2.18:1** | 4.5:1 | ❌ |
| dark `--accent #1068C9` 作文字 on `--bg` | **3.05:1** | 4.5:1 | ❌（仅 ≥18.7px 粗体或 ≥24px 才达标） |
| dark `--accent` on `--bg-soft` | **2.84:1** | 4.5:1 | ❌ 连 3:1 都不到 |
| dark `--ink-mute #9C958B` on `--bg` | 5.62:1 | — | ✅ |
| light `--accent #0E56A8` on `--bg` | 6.71:1 | — | ✅ |
| `#FFF` on `--accent` | 5.46:1 | — | ✅ |

受影响的都是**小字号微标签**，正是它们最需要对比度：

- `--ink-subtle`：`.footer-col-label` 9px（base.css:1759–1767）、`.product-spec-label` 10px（1325–1333）、`.contact-info-label` 10px（1608–1614，当前已死）、`.footer-copy`/`.footer-legal` 11px（1804–1821）、`.project-card-attribution` 11px（1508–1513）。
- `--accent` 作正文色：`.section-accent-label` 11px（2245–2253）、`.project-card-location` 11px（1462–1469）、`.home-preview-tag` 11px（306–312）、`.sidebar-nav-header` 11px（1849–1859）、`.news-chip` 12px（news.html:127–133）、`.detail-faq-label` 13px。

### 5.3 ✅ 焦点可见性：全站只有 1 条 `:focus-visible`

- `base.css:2157–2160` 是唯一的 `:focus-visible`（侧栏折叠 label）。
- 表单控件被显式去掉轮廓：`base.css:1669`、`1696` `outline:none`；补偿环形高亮只写在 `.form-group input:focus`（1703–1707），而**联系表单用的是 `.contact-form-control`**（contact.html:42/47/51/55/59），其聚焦样式只有 contact.html:174 的 `border-color: var(--accent)` —— 1px 边框变色，属于弱焦点指示。
- 导航链、按钮、语言菜单项、chip、缩略图按钮都没有自定义焦点样式，只能落到浏览器默认（深色背景上默认环是浅色，尚可读，但完全不可控，且 `button{background:none;border:none}`（414）会让部分 UA 的默认环变淡）。

### 5.4 ✅ 联系表单的标签、错误提示与自动填充

| 问题 | 证据 |
|---|---|
| 「Product of Interest」`<label>` 无 `for`，对应 `<input>` 无 `id` → 标签与控件未关联 | contact.html:41–42 |
| 姓名/邮箱/电话缺 `autocomplete`（`name`/`email`/`tel`），WCAG 1.3.5 的输入用途识别无法满足 | contact.html:47、51、55 |
| 成功/失败提示是普通 `<div>`，无 `role="status"`/`aria-live` → 读屏不会播报「已发送」或「发送失败」 | contact.html:15–21 |
| 无字段级错误提示：后端只在 `name/email/message` 全空时静默重新渲染，速率限制/邮件失败也只发 `messages.error` | views_contact.py:99–137 |
| 蜜罐 label 文案硬编码英文，未 `{% trans %}` | contact.html:66 |
| 提交按钮在 JS 里改成 "Sending…" 并 `pointerEvents:none`，但不设 `aria-busy`，读屏无反馈 | base.html:381–383 |
| `target="_blank"` 缺 `rel="noopener"` | contact.html:92（其余 84/100 有） |

### 5.5 ✅ 自动轮播缺暂停控件（WCAG 2.2.2）

- 首页 hero：5s 自动切图（base.html:499、531），无暂停/停止按钮；`prefers-reduced-motion` 只关掉淡入（base.css:2219），轮播本身继续（注释 N-24 说明这是刻意的）。
- 产品/项目/系列画廊：3–4s 自动播放（carousel_js.html:32、48–53），同样无暂停控件；只有 `prefers-reduced-motion` 时不启动（82–85）。

WCAG 2.2.2 要求「自动更新且持续超过 5 秒的内容」提供暂停/停止/隐藏机制。当前两种轮播都不满足，且 hero 是首屏元素。

### 5.6 ✅ 画廊键盘行为会劫持整页方向键

```
includes/carousel_js.html:76–79
document.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowLeft') { handleUserSwitch(prev)(); }
  else if (e.key === 'ArrowRight') { handleUserSwitch(next)(); }
});
```

监听挂在 `document` 上且不判断焦点/目标：产品详情页存在可横向滚动的订购表（product_detail.html:982–1005，`.detail-ordering-table-wrap` 是 `overflow-x:auto`），用户想用方向键滚动表格时，画廊会同时切图。修复只需把监听限定在 `carousel.contains(document.activeElement)`，或让轮播容器可聚焦并监听自身。

配套缺失：轮播容器没有 `role="group"`/`aria-label`/`aria-live`；所有 slide 只是 `opacity:0`（product_detail.html:473–484）而**没有 `aria-hidden`**，读屏会把全部 6 张图的 alt 依次读完；缩略图按钮（885）有 `aria-label` 但没有 `aria-current`/`aria-selected`。

### 5.7 🟡 `prefers-reduced-motion` 有漏网

`base.html:353–362` 的首屏 stagger 用**内联 style** 直接设置 `opacity/transform/transition`，CSS 的 `@media (prefers-reduced-motion)`（base.css:2213–2220）管不到内联样式。开启「减少动态效果」的用户仍会看到最多 9 个元素依次上浮。

### 5.8 🟡 `.reveal` 没有失败兜底

`base.css:2204–2212`：`html.js .reveal{opacity:0}`，靠 `base.html:340–351` 的 IntersectionObserver 加 `is-visible` 才显示。`html.js` 在 `base.html:18` 就已加上，若后续脚本抛异常（或极老引擎无 IntersectionObserver，代码未做判断），这些区块会**永久不可见**——而且首页两张预览卡、产品卡、项目卡、about 各段都用 `.reveal`。建议加 `if (!('IntersectionObserver' in window)) { document.documentElement.classList.remove('js'); return; }` 或 3s 超时兜底。

---

## 6. JS 增强与无 JS 降级

### 6.1 ✅ 门控正确的部分

- `.reveal`（base.css:2204）、新闻分页 `.news-card.is-hidden`（news.html:170 + 268–287）都带 `html.js` 前缀，无 JS 时全量可见。
- 侧栏折叠用 checkbox hack（base.css:2147–2187），无 JS 也能展开/收起。
- 图片防下载（base.html:644–678）与 GA 埋点（598–637）都是纯增强，无 JS 无副作用；`gaTrack` 有 `typeof window.gtag === 'function'` 保护（601–605），未配置 GA 时零请求。

### 6.2 ✅ 违反门控：三级目录在无 JS 时永久不可见

```
base.css:1974–1977   .sidebar-nav-grandchildren { padding:…; display: none; position: relative; }
base.css:1989–1993   .sidebar-nav-grandchildren.open { display: flex; … }
```

展开逻辑完全在 JS 里（base.html:469–488，监听 `.sidebar-nav-toggle-arrow` 的点击）。服务端只在「当前激活系列」上加 `.open`（products.html:141）。因此**关掉 JS 后，除当前系列外的所有子系列链接都不可达**——这直接违反 AGENTS.md §8「JS 增强的隐藏一律用 `html.js` 门控」。修法：`html.js .sidebar-nav-grandchildren{display:none}` + `.open`，或默认全部展开、由 JS 收起。

### 6.3 ✅ 语言切换 100% 依赖 JS

```
includes/lang_switch.html:23 / 38   <a href="#" class="lang-switch-option" data-code="{{ lang_code }}">
base.html:446–461                   点击 → preventDefault() → 拼路径 → window.location.href
```

后果：
1. **无 JS 时切换语言完全失效**（六语种站的核心导航功能）；
2. 不支持中键 / Ctrl+点击 / 新标签打开；
3. 链接不能被爬虫或「复制链接」使用（`href="#"`）；
4. 无 `aria-expanded`/`aria-haspopup`，菜单打开状态对读屏不可见；
5. Esc 只关移动抽屉（base.html:333–337），不关语言菜单。

改为真实 `href="{% url ... %}"`（或至少 `href="/{{ code }}{{ request.path }}"` 的服务端版本）+ JS 仅做「同页切换不刷新」的增强，即可同时解决 1–3。

### 6.4 🔵 联系表单的 JS 校验是死代码

`base.html:369–384` 在 `submit` 事件里检查 `name/email/message` 是否为空，但三个字段都是 `required`（contact.html:47/51/59），浏览器在触发 `submit` 之前就已拦截。这段逻辑永远不会执行到 `preventDefault` 分支。

---

## 7. 图片与媒体加载

### 7.1 ✅ 全站 0 个 `<img width height>`

所有图片（含动态模板）都没有 `width`/`height` 属性，CLS 完全依赖 CSS 容器。有固定比例/固定高度的容器没问题：

| 容器 | 比例来源 |
|---|---|
| `.product-card-img` | `aspect-ratio:4/3`（base.css:1163） |
| `.news-card-cover` | `16/9`（news.html:172） |
| `.ps-carousel` | `16/9`（product_detail.html:463） |
| `.detail-single-img` | `16/9`（project_detail.html:274）、`.detail-image-placeholder` | 
| `.project-card-img` | 固定 180px（base.css:1368） |
| `.home-preview-img` | `min-height:320px`（base.css:286） |
| hero `.hero-slide` | 绝对定位 + 容器 `min-height`（base.css:705、756） |
| agent 头像 | 100×100 容器（contact.html:122） |

**没有比例约束的（CLS 风险）**：产品认证徽章图（product_detail.html:929）、beam angle 图（938）、dimension 图（943）、ordering 图（977）、about 的三个 pillar 图标（base.css:2344–2348 只有 `max-height:180px`）。这些图加载完成前高度为 0，会把下方内容顶下去。

### 7.2 ✅ 两张对比图用了每秒变化的 URL，彻底废掉 CDN 缓存

```
project_detail.html:149  src="/static/images/projects/football-field-led-retrofit/old-hid-lighting.webp?v={% now "U" %}"
project_detail.html:153  src="/static/images/projects/football-field-led-retrofit/new-led-lighting.webp?v={% now "U" %}"
```

- `{% now "U" %}` 输出**当前 Unix 时间戳**，URL 每秒都不同 → 浏览器缓存键失效，每次访问都重新下载；Vercel 边缘按 URL 缓存，等于每次穿透。
- `vercel.json:22–27` 对 `/static/(.*)` 下发 `public, max-age=31536000, immutable`，与「URL 每秒变」直接互斥，缓存声明形同虚设。
- 同时这两条没走 `{% static %}`，绕开了 `BundledManifestStaticFilesStorage` 的哈希映射（其余资源都走 `{% static %}`）。

### 7.3 ✅ 首页 hero 的 `sizes` 造成过度取图

```
home.html:38 / 45 / 52   sizes="(min-width: 1200px) 1920px, 1280px"
```

`sizes` 声明「≥1200px 视口时图片槽位宽 1920px」，而 srcset 只有 `1280w` 与 `1920w` 两档 → **所有 ≥1200px 的视口（含 1280/1366/1440 笔记本）都会选 1920w**：

| 文件 | 体积 |
|---|---|
| `hero-main-1-1280.webp` | 45.6 KB |
| `hero-main-1.webp`（1920） | 74.9 KB |

首屏多下 29 KB，在 1366 笔记本上没有任何视觉收益。第 2/3 张更明显（136.4 → 246.4 KB、107.7 → 220.6 KB）。

### 7.4 🟡 大图存量与变体压缩质量

- 1,592 个 webp 共 **86.8 MB**；>300 KB 的有 10 张，最大 **465.9 KB**（`projects/baseball-field-led-retrofit/ccsc-baseball-03.webp`），其次 441.4 / 434.0 / 433.8 / 410.3 / 395.9 / 394.8 / 393.8 / 360.2 KB。
- `_variants` 的 1248w 变体也偏大：`_variants/projects/chunan-velodrome/bycicle-chunan03~1248w.webp` = 311.6 KB（原图 337.0 KB，压缩收益仅 7%）。
- 这属于内容层存量问题（脚本 `scripts/gen_image_variants.py` 生成），不涉及模板改动；建议对 >300 KB 的图重跑一次变体并用更低质量参数。

### 7.5 ✅ 懒加载与 LCP 标记正确

- 首屏 LCP 图不 lazy 且 `fetchpriority="high"`：home.html:39、products.html:171（dark banner）、product_detail.html:838/893、product_overview 同构、project_detail.html:85（首图）、news.html:88（首卡不加 lazy）。
- 其余图片 `loading="lazy" decoding="async"`，覆盖到位。
- hero 第 2/3 张用 `data-src`/`data-srcset` 延迟（home.html:42–54 + base.html:507–518），注释（home.html:23–27）解释了「绝对定位元素永远在视口内，`loading=lazy` 对它们无效」——判断正确。

---

## 8. 字体加载

| 项 | 现状 | 评价 |
|---|---|---|
| 文件数 | 43 个 woff2 / 1,002.9 KB；`@font-face` 45 条（fonts.css:1 注释写 43） | 🔵 注释与实测差 2 条 |
| 自托管 | 是，`CSP font-src 'self'`，无第三方请求 | ✅ |
| `font-display` | 全量 `swap`（fonts.css 每条都有） | ✅ 无 FOIT |
| 子集 | `unicode-range` 按 latin / latin-ext / cyrillic / greek / vietnamese 切分 | ✅ |
| 单页实际下载 | Inter latin 400/500/600/700 = **188.4 KB** + IBM Plex Mono latin 400/500/600 = 44.2 KB = **232.7 KB** | 🟡 偏重 |
| 单权重体积 | Inter latin 每个 **47.1 KB**（正常子集约 25–35 KB） | 🟡 可再裁 |
| `preload as=font` | **无** | 🔵 字体要等 fonts.css 解析后才发现 → LCP 文本多一跳 |
| 阿拉伯文 / CJK | 无对应 webfont | 🟡 阿语回落系统字体（见 §4.2） |

字体是本站首屏最大的单一资源（232.7 KB），比 hero 首图（45.6–74.9 KB）重 3 倍以上。收益最大的两个动作：①对 `inter-latin-400/500` 与 `ibm-plex-mono-latin-400` 加 `<link rel="preload" as="font" crossorigin>`；②考虑用可变字体（Inter var latin ≈ 50 KB 覆盖 400–700），可省约 140 KB。

---

## 9. 交互细节

| 交互 | 现状 | 问题 |
|---|---|---|
| 主导航 | 桌面横向 `.nav-links`，≤1024 收进抽屉（base.css:522–532） | 无 `aria-current` |
| 语言下拉 | 点击开/关、点外部关闭（base.html:441–464） | `href="#"`（§6.3）、无 `aria-expanded`、Esc 不关闭、无键盘方向键导航 |
| 主题切换 | 两个实例（nav/panel），head 内联脚本防 FOUC（base.html:53–59） | 无 `aria-pressed` |
| 移动抽屉 | 160px、焦点陷阱、`inert` 背景、Esc 关闭（base.html:258–337） | ✅ 实现完整（N-17） |
| 产品卡 | **只有图片是 `<a>`**（products.html:221–225），标题/描述/规格不可点 | 与 projects.html:67（整卡 `<a>`）、news.html:79（整卡 `<a>`）范式不一致；可点面积小、键盘要多跳 |
| 项目卡 | 整卡 `<a>`（projects.html:67） | ✅ |
| 新闻卡 | 整卡 `<a>`（news.html:79） | ✅ |
| 分页 | 当前页 `<span>`，无 `aria-current`（projects.html:111）；按钮 36×36（113/115） | 触控目标偏小 |
| 侧栏折叠 | checkbox hack（base.css:2147–2187），label `min-height:44px` | ✅ |
| 侧栏三级箭头 | 文本字符 `›` + `rotate(90deg)` | RTL 未镜像（§4.2）、无 `aria-expanded` 初始同步之外的键盘支持（button 本身可聚焦，OK） |
| cookie 横幅 | 全内联样式（base.html:545–590），`role="dialog"` | 无 `aria-modal`、无焦点管理、无 Esc、`display:none` 起步（无 JS 永不出现）、无「仅必要」等价选项 |
| FAQ 折叠 | 原生 `<details>`（product_detail.html:1029 等） | ✅ 无 JS 可用 |

---

## 10. 模板结构与组件重复度

### 10.1 ✅ 侧栏树重复 5 份

| 模板 | 行号 | 内容 |
|---|---|---|
| products.html | 124–159 | 产品分类（含 subseries 折叠） |
| product_detail.html | 786–820 | 同上（近似复制） |
| product_overview.html | 498–520 | 同上（近似复制） |
| projects.html | 21–44 | 项目分类 |
| project_detail.html | 37–60 | 项目分类（近似复制，且「View All」用了内联样式 59 而非 `.sidebar-nav-all`） |

注释里写着「Sidebar nav styles inherited from base.html」（products.html:13）——样式确实共享，但**结构**（`<input>` + `<label>` + `<aside>` + `<nav>` + 三层 div）是复制粘贴的。任一处改 `aria-*` 或加 `<bdi>` 都要改 3–5 处，这也是 §5.1 中 `aria-current`/`aria-label` 缺失难以一次性补齐的原因。

### 10.2 ✅ 无可见面包屑

`includes/breadcrumb_jsonld.html` 只输出 `BreadcrumbList` JSON-LD（29–40），**没有任何可见面包屑 UI**（全模板搜 `class="…breadcrumb"` 为 0）。后果：内页（产品/项目/新闻详情）没有层级导航，用户只能靠返回键或侧栏；顺带也说明 AGENTS.md §7 里「面包屑 RTL 未覆盖」目前没有落点——一旦要补可见面包屑，需要同时补 `[dir="rtl"]` 与 `<bdi>`。

### 10.3 ✅ 项目卡「Results」被 CSS 静默隐藏

```
projects.html:81        <p class="project-card-desc project-card-results" …>Results: <bdi>{{ project.results_t }}</bdi></p>
base.css:1496–1498      .project-card-results { display: none; }
```

模板仍在输出这段内容（seed 里有 results 数据），但样式把它隐藏了。要么是设计上「列表不显示 results」但忘了删模板，要么是回归。建议明确取舍：留下就删 `display:none`，不显示就删模板分支（现在是无意义 DOM）。

### 10.4 ✅ 联系方式两处来源不一致

| 位置 | 来源 |
|---|---|
| base.html:237–240（页脚） | `config.contact_email` / `contact_phone_1` / `contact_whatsapp` / `contact_address` |
| contact.html:84、88、92、96、100 | 字面量硬编码（`86-010-59796555`、`+86 13910887405`、`sales@solaronelighting.com` …） |

后台改 `SiteConfig` 的电话/邮箱后，页脚会变、联系页不会变。属于内容一致性风险，不是样式问题。

### 10.5 🔵 内联样式集中度

282 处 `style="…"`，集中在 about.html（78）、contact.html（60）、stadium_lighting.html（52）、projects.html（21）。这三个页面**没有 `<style>` 块**，样式全靠内联 → 无法用主题 token 统一改（例如 contact.html 的 `#fff` 按钮字色、`rgba()` 阴影都绕过了 token 体系），也无法被 CSP 的 `style-src` 收紧。

### 10.6 🔵 错误页回首页丢语言

`includes/error_page.html:40` 用 `href="/"` → 阿语/法西德俄用户从 404 点「Back to Home」会掉回英文首页。`{% url 'home' %}` 不依赖静态文件，与「零静态依赖」的设计目标并不冲突。

---

## 11. 现有工具覆盖缺口

| 工具 | 覆盖 | 缺口 |
|---|---|---|
| `scripts/e2e/visual_review.py` | 15 条路径 × 深/浅双主题 × 390/768/1280 全页截图；横向溢出元素扫描；主题生效证据（`data-theme` + `body-bg`）；`httpStatus` 断言（485–488） | ①无 `/ar/` 等语言前缀 → RTL 从未截图；②宽度只有 3 档 → 1024/1025 导航切换点无回归；③无 no-JS 轮次（`java_script_enabled=False`）；④只测横向溢出，不测对比度/焦点/alt/CLS |
| `scripts/e2e/run_checks.py` | 有 RTL 计算样式断言（261、431、438、516–525）、图片 `naturalWidth`（538–560）、LCP 不 lazy（555、569）、抽屉 aria（422–424、468） | 无对比度、无焦点顺序、无无 JS 降级 |
| `pages/tests.py` | 251+ 断言，RTL 有 `RtlBidiIsolationTests` | 无「未知 CSS 变量」守卫（本可拦住 `var(--card)`）、无「模板 class 是否存在于 base.css」双向校验（本可拦住 §1.1 的 24 个死类） |

---

## 12. 改进建议（按优先级）

### P0 — 已确认缺陷，改动小、影响面大

| # | 动作 | 位置 | 收益 |
|---|---|---|---|
| 1 | `var(--card)` → `var(--bg-raised)` | project_detail.html:231、235；product_detail.html:1080 | 修 3 处透明卡片 |
| 2 | 去掉 `?v={% now "U" %}`，改用 `{% static %}` | project_detail.html:149、153 | 恢复 CDN/浏览器缓存，去掉每次穿透 |
| 3 | `.sidebar-nav-grandchildren` 加 `html.js` 门控 | base.css:1974–1993 | 恢复无 JS 时的三级导航（AGENTS §8 硬性规则） |
| 4 | 语言切换给真实 `href`，JS 只做增强 | lang_switch.html:23、38 + base.html:446–461 | 无 JS/新标签/爬虫可用 |
| 5 | 修 `--ink-subtle` 与暗色 `--accent` 的对比度（提亮 token 或把这些微标签改用 `--ink-mute`） | base.css:8、15、1325、1759、2245 等 | 从 2.2–3.0:1 提到 ≥4.5:1 |
| 6 | 联系表单补 `for`/`id`、`autocomplete`、`aria-live` | contact.html:41–59、15–21 | 读屏可用 |
| 7 | 轮播方向键监听限定在轮播聚焦时；加暂停按钮或尊重 reduced-motion 时停止 | carousel_js.html:76–79、48–53；base.html:492–542 | 修键盘劫持 + WCAG 2.2.2 |

### P1 — 结构性与一致性

| # | 动作 | 位置 |
|---|---|---|
| 8 | 加 `<main>` 地标 + skip link + 导航/chip/分页 `aria-current` | base.html:179；nav_items.html:11–16；news.html:51；projects.html:111 |
| 9 | 全局 `:focus-visible` 焦点环（含 `.contact-form-control`） | base.css:414/1660–1676 |
| 10 | 页面级 CSS 全部迁到 `{% block page_css %}` | news.html:119、news_detail.html:133、projects.html:157、project_detail.html:227/266、contact.html:169 |
| 11 | 删死 CSS（§1.1 表格）与 `.footer` 死规则；合并重复 `@media` | base.css 1070–1090 / 1109–1112 / 1496–1569 / 1581–1647 / 1678–1728 / 758–863；base.html:105 |
| 12 | RTL 补齐：表格值、页脚联络、项目详情标题包 `<bdi>`；侧栏树改逻辑属性；箭头镜像 | 见 §4.2 表 |
| 13 | 首页 hero `sizes` 改为 `(min-width:1200px) 1280px, 100vw` 之类 | home.html:38、45、52 |
| 14 | `viewport-fit=cover` | base.html:8 |
| 15 | 明确阿语字体策略（补 Noto Naskh/Subset，或文档化「用系统字体」） | fonts.css |
| 16 | `.reveal` 加 IO 缺失/异常兜底 | base.html:340–351、base.css:2204 |

### P2 — 性能与可维护性

| # | 动作 | 位置 |
|---|---|---|
| 17 | 抽 `includes/sidebar_products.html` / `sidebar_projects.html`（消 5 份重复） | §10.1 |
| 18 | 字体 `preload` + 评估可变字体（可省 ≈140 KB） | base.html:16–17；fonts.css |
| 19 | 10 张 >300 KB 图重压；给无比例容器补 `aspect-ratio`（认证/beam/dimension/ordering） | §7.1、§7.4 |
| 20 | 产品卡整卡可点（与项目/新闻卡统一） | products.html:221–225 |
| 21 | 移除或启用 `.project-card-results` | base.css:1496；projects.html:81 |
| 22 | visual_review 增加 `/ar/` 路径、1024/1025 宽度、no-JS 轮次 | visual_review.py:46–69 |
| 23 | 加两条守卫：CSS 中 `var(--x)` 必须在 `:root` 声明；模板 class 必须在 base.css 或页面 CSS 中存在 | pages/tests.py |

### P3 — 打磨

24. about/contact/stadium 的内联样式收敛到 `base.css` 或 `page_css`（282 处）。
25. cookie 横幅补 `aria-modal`/Esc/焦点管理，或无 JS 时的等价提示。
26. 错误页回首页改用 `{% url 'home' %}`（保留语言前缀）。
27. `fonts.css:1` 的「43 个」与实测 45 条注释对齐。
28. 断点碎片化整理（把散落的单规则 `@media` 合并到 3 个主块）。

---

## 13. 一句话结论

**骨架是健康的**（断点全部合规、LCP/懒加载标记正确、无 JS 的 reveal/分页/侧栏折叠都有门控思路、移动抽屉焦点管理完整、RTL 已有 25 处 bdi + 一套 CSS 隔离），**问题集中在「细节没闭环」**：3 处未定义 token、1 处每秒变 URL 的图片、1 处被 `display:none` 静默隐藏的内容、1 处没有 `html.js` 门控的目录、语言切换完全依赖 JS、`--ink-subtle`/暗色 `--accent` 两处对比度不达标、5 份复制的侧栏树、以及 RTL 从未进入视觉回归。以上多数可以在不动设计的前提下小步修复。
