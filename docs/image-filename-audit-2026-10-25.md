# 图片文件名合规审计（阶段 1 — 手动改名清单）

> 生成日期：2026-10-25
> 范围：`static/images/**` 全站 1336 张位图。本期审计两类问题：**① 大小写/下划线 71 张（A/B/C 类）**；**② 分辨率 token 源文件 88 张（D 类，新增）**。`
> 本文件只列问题 + 建议新名 + 引用点，**不自动改名**。请在本地硬盘手动改名后告知，再由我同步 `seed_data.json` 与重建 srcset 变体。

---

## ⚠️ 先读：三类处置方式不同

| 类别 | 数量 | 是否进 `seed_data.json` | 改名后你要做什么 | 我接手做什么 |
|------|------|------------------------|------------------|--------------|
| **A. 必须改（大小写/下划线，线上引用）** | 13 | ✅ 是 | 本地改名 | 改 seed 引用 + `regenerate_seed` + 删旧变体重建 |
| **B. 孤儿文件（线上不引用）** | 4 | ❌ 否（seed 用别的名） | 删除 或 顺手小写 | 仅当删除时清理变体 |
| **C. 源素材（不对外服务）** | 3 | ❌ 否 | 可忽略 / 顺手小写 | 无 |
| **D. 分辨率 token 源文件** | 88 | ⚠️ 项目图多进 seed gallery | 删分辨率词→改场景词 | 同步 seed 引用 + 删旧变体重建 |

> 变体（`_variants/.../*~1248w/720w/360w.webp`，共 51 个）**全部自动生成，请勿手动改名**——
> 你改完源文件、我更新 seed 后，旧变体删除、由构建脚本重新生成（新名自然跟随）。

---

## A 类 — 必须改（13 个，线上引用，改完须同步 seed）

### A1 产品图（3 个，均已 `seed_data.json` 引用）
```
static/images/products/rt600sl-t/RT600SL-T.webp            -> rt600sl-t.webp
static/images/products/rt600sl-t/RT600SL-dimension-1.webp   -> rt600sl-dimension-1.webp
static/images/products/glare-shield-for-rt410/Glare_shield_of_RT410.webp -> glare-shield-of-rt410.webp
```
> 可选增强（非必须）：参考其它产品惯例补应用场景词，如
> `rt600sl-t.webp` → `rt600sl-t-floodlight.webp`。只做小写也能过合规，
> 但补词对图片搜索排名更友好。

### A2 项目图（10 个，均已 `seed_data.json` 引用）
```
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-01.webp -> garrison-forest-lacrosse-field-night-view-01.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-02.webp -> garrison-forest-lacrosse-field-night-view-02.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-03.webp -> garrison-forest-lacrosse-field-night-view-03.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-04.webp -> garrison-forest-lacrosse-field-night-view-04.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-05.webp -> garrison-forest-lacrosse-field-night-view-05.webp
static/images/projects/narbonne-arena/Narbonne-basketball-01.webp -> narbonne-basketball-01.webp
static/images/projects/narbonne-arena/Narbonne-basketball-02.webp -> narbonne-basketball-02.webp
static/images/projects/narbonne-arena/Narbonne-basketball-03.webp -> narbonne-basketball-03.webp
static/images/projects/narbonne-arena/Narbonne-basketball-04.webp -> narbonne-basketball-04.webp
static/images/projects/narbonne-arena/Narbonne-basketball-05.webp -> narbonne-basketball-05.webp
```
> `Lacrosse` / `Narbonne` 是地名/队名专名。本次按规范统一转小写；
> 若你坚持保留专名首字母大写，**全局须一致**（要么都留，要么都改），否则规范仍不统一。
> 注意：这 5 个 `Lacrosse` 同时属 **D2**（含 `1080p`），最终名已按 D2 删分辨率词并补场景词 `night-view`；其余 A 类（Narbonne）无分辨率词，按上表小写即可。

---

## B 类 — 孤儿文件（4 个，线上不引用，建议删除）

seed 对 `vsp-xxxxw-9m-yp` 产品引用的是 `vsp-4200w-9m-0x.webp`（已合规小写），
`gallery_paths` 为 None → 以下 4 张大写副本**站点从未使用**，是历史残留：
```
static/images/products/vsp-xxxxw-9m-yp/VSP9M-01.webp
static/images/products/vsp-xxxxw-9m-yp/VSP9M-02.webp
static/images/products/vsp-xxxxw-9m-yp/VSP9M-03.webp
static/images/products/vsp-xxxxw-9m-yp/VSP9M-04.webp
```
**建议**：直接删除（含其 `_variants` 对应 12 个变体）。如舍不得，改名 `vsp9m-0x.webp` 也行，
但不会影响线上（seed 不指向它们）。

---

## C 类 — 源素材（3 个，不对外服务，可忽略）

`news/.../_source/` 是新闻原始上传素材目录，站点服务的是处理后的版本，这 3 张不参与渲染：
```
static/images/news/low-cct-high-cri-high-mast-led-retrofit/_source/W020260827591086452823.jpg -> w020260827591086452823.jpg
static/images/news/low-cct-high-cri-high-mast-led-retrofit/_source/W020260827591086468159.jpg -> w020260827591086468159.jpg
static/images/news/low-cct-high-cri-high-mast-led-retrofit/_source/W020260827591086472965.jpg -> w020260827591086472965.jpg
```
**建议**：可忽略；若想彻底整洁则顺手转小写。

---

## D 类 — 分辨率 token 源文件（88 个，须删分辨率词）

> 全站 352 个带 `\d+p` 的文件中，**264 个是自动生成的 srcset 变体**（`_variants/*~Nw.webp`，构建管线产生，勿动）；
> 真正要你手动改的**源文件 88 个**。分辨率词（`1080p`/`855p`/`720p`/`540p`/`650p`）不是搜索词、也不是真实规格，
> 且响应式已由 srcset `~Nw` 变体接管 → **一律删除**，项目图改用场景词（`night-view`/`day-view`/`aerial`/`game-view`）。
> **D2 项目图大多进 `seed_data.json` 的 gallery_paths，改名后须同步 seed（同 A 类流程），不要漏。**

### D1 产品图（855p/720p 残留，28 个）— 删分辨率词即可
```
static/images/products/fl6m/fl6m480w-floodlight-855p-01.webp   -> fl6m480w-floodlight-01.webp
static/images/products/fl6m/fl6m480w-floodlight-855p-02.webp   -> fl6m480w-floodlight-02.webp
static/images/products/fl6m/fl6m480w-floodlight-855p-03.webp   -> fl6m480w-floodlight-03.webp
static/images/products/fl6m/fl6m480w-floodlight-855p-04.webp   -> fl6m480w-floodlight-04.webp
static/images/products/fl6m/fl6m-ngs-3d-view-540p.webp         -> fl6m-ngs-3d-view.webp
static/images/products/fl1m/fl1m80w-floodlight-855p-01.webp     -> fl1m80w-floodlight-01.webp
static/images/products/fl1m/fl1m80w-floodlight-855p-02.webp     -> fl1m80w-floodlight-02.webp
static/images/products/fl1m/fl1m80w-floodlight-855p-03.webp     -> fl1m80w-floodlight-03.webp
static/images/products/fl1m/fl1m80w-floodlight-855p-05.webp     -> fl1m80w-floodlight-05.webp
static/images/products/fl4m/fl4m320w-floodlight-855p-01.webp    -> fl4m320w-floodlight-01.webp
static/images/products/fl4m/fl4m320w-floodlight-855p-02.webp    -> fl4m320w-floodlight-02.webp
static/images/products/fl4m/fl4m320w-floodlight-855p-03.webp    -> fl4m320w-floodlight-03.webp
static/images/products/fl4m/fl4m320w-floodlight-855p-05.webp    -> fl4m320w-floodlight-05.webp
static/images/products/fl9m/fl9m720w-floodlight-855p-01.webp    -> fl9m720w-floodlight-01.webp
static/images/products/fl9m/fl9m720w-floodlight-855p-02.webp    -> fl9m720w-floodlight-02.webp
static/images/products/fl9m/fl9m720w-floodlight-855p-03.webp    -> fl9m720w-floodlight-03.webp
static/images/products/fl9m/fl9m720w-floodlight-855p-04.webp    -> fl9m720w-floodlight-04.webp
static/images/products/fl9m/fl9m-ngs-3d-view-540p.webp          -> fl9m-ngs-3d-view.webp
static/images/products/fl12m/fl12m1000w-floodlight-855p-01.webp -> fl12m1000w-floodlight-01.webp
static/images/products/fl12m/fl12m1000w-floodlight-855p-02.webp -> fl12m1000w-floodlight-02.webp
static/images/products/fl12m/fl12m1000w-floodlight-855p-03.webp -> fl12m1000w-floodlight-03.webp
static/images/products/fl12m/fl12m1000w-floodlight-855p-04.webp -> fl12m1000w-floodlight-04.webp
static/images/products/fl16m/fl16m1280w-floodlight-855p-01.webp -> fl16m1280w-floodlight-01.webp
static/images/products/fl16m/fl16m1280w-floodlight-855p-02.webp -> fl16m1280w-floodlight-02.webp
static/images/products/fl16m/fl16m1280w-floodlight-855p-03.webp -> fl16m1280w-floodlight-03.webp
static/images/products/fl16m/fl16m1280w-floodlight-855p-04.webp -> fl16m1280w-floodlight-04.webp
static/images/products/fl16m/fl16m-ngs-3d-view-650p.webp        -> fl16m-ngs-3d-view.webp
static/images/products/fl9m-rgbw/fl9m-gs-3d-view-540p.webp       -> fl9m-gs-3d-view.webp
static/images/products/rgb-rgbw/rgbw-hbm-855p-01.webp            -> rgbw-hbm-01.webp
static/images/products/rgb-rgbw/rgbw-mseries-855p-01.webp        -> rgbw-mseries-01.webp
static/images/products/rgb-rgbw/rgbw-rt410-855p-01.webp          -> rgbw-rt410-01.webp
static/images/products/accessory/mseries-glare-shield-720p-01.webp -> mseries-glare-shield-01.webp
static/images/products/accessory/mseries-glare-shield-720p-02.webp -> mseries-glare-shield-02.webp
static/images/products/accessory/mseries-glare-shield-720p-03.webp -> mseries-glare-shield-03.webp
```

### D2 项目图（1080p/720p 残留，60 个）— 删分辨率词 + 补场景词
```
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-01.webp -> garrison-forest-lacrosse-field-night-view-01.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-02.webp -> garrison-forest-lacrosse-field-night-view-02.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-03.webp -> garrison-forest-lacrosse-field-night-view-03.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-04.webp -> garrison-forest-lacrosse-field-night-view-04.webp
static/images/projects/garrison-forest-school/garrison-forest-Lacrosse-1080p-05.webp -> garrison-forest-lacrosse-field-night-view-05.webp
static/images/projects/nanshan-ski-village/nanshan-ski-resort-720p-01.webp   -> nanshan-ski-resort-day-view-01.webp
static/images/projects/nanshan-ski-village/nanshan-ski-resort-720p-02.webp   -> nanshan-ski-resort-day-view-02.webp
static/images/projects/nanshan-ski-village/nanshan-ski-resort-720p-03.webp   -> nanshan-ski-resort-day-view-03.webp
static/images/projects/nanshan-ski-village/nanshan-ski-resort-720p-04.webp   -> nanshan-ski-resort-day-view-04.webp
static/images/projects/nanshan-ski-village/nanshan-ski-resort-720p-05.webp   -> nanshan-ski-resort-day-view-05.webp
static/images/projects/beijing-liu-li-bridge/llq-roadway-1080p-01.webp  -> beijing-liu-li-bridge-roadway-night-view-01.webp
static/images/projects/beijing-liu-li-bridge/llq-roadway-1080p-02.webp  -> beijing-liu-li-bridge-roadway-night-view-02.webp
static/images/projects/beijing-liu-li-bridge/llq-roadway-1080p-03.webp  -> beijing-liu-li-bridge-roadway-night-view-03.webp
static/images/projects/beijing-liu-li-bridge/llq-roadway-1080p-04.webp  -> beijing-liu-li-bridge-roadway-night-view-04.webp
static/images/projects/beijing-liu-li-bridge/llq-roadway-1080p-05.webp  -> beijing-liu-li-bridge-roadway-night-view-05.webp
static/images/projects/beijing-international-tennis-center/bitc-tennis-court-light-720p-01.webp -> bitc-tennis-court-night-view-01.webp
static/images/projects/beijing-international-tennis-center/bitc-tennis-court-light-720p-02.webp -> bitc-tennis-court-night-view-02.webp
static/images/projects/beijing-international-tennis-center/bitc-tennis-court-light-720p-03.webp -> bitc-tennis-court-night-view-03.webp
static/images/projects/beijing-international-tennis-center/bitc-tennis-court-light-720p-04.webp -> bitc-tennis-court-night-view-04.webp
static/images/projects/morgan-state-university-tennis-courts/msu-tennis-court-720p-01.webp -> morgan-state-tennis-court-night-view-01.webp
static/images/projects/morgan-state-university-tennis-courts/msu-tennis-court-720p-02.webp -> morgan-state-tennis-court-night-view-02.webp
static/images/projects/morgan-state-university-tennis-courts/msu-tennis-court-720p-03.webp -> morgan-state-tennis-court-night-view-03.webp
static/images/projects/morgan-state-university-tennis-courts/msu-tennis-court-720p-04.webp -> morgan-state-tennis-court-night-view-04.webp
static/images/projects/national-olympic-sports-center-beijing-tennis-cour/bnoc-tennis-1080p-01.webp -> bnoc-tennis-court-night-view-01.webp
static/images/projects/national-olympic-sports-center-beijing-tennis-cour/bnoc-tennis-1080p-02.webp -> bnoc-tennis-court-night-view-02.webp
static/images/projects/national-olympic-sports-center-beijing-tennis-cour/bnoc-tennis-1080p-03.webp -> bnoc-tennis-court-night-view-03.webp
static/images/projects/national-olympic-sports-center-beijing-tennis-cour/bnoc-tennis-1080p-04.webp -> bnoc-tennis-court-night-view-04.webp
static/images/projects/pickle-n-par-club/pap-pickleball-courts-1080p-01.webp -> pap-pickleball-courts-day-view-01.webp
static/images/projects/pickle-n-par-club/pap-pickleball-courts-1080p-02.webp -> pap-pickleball-courts-day-view-02.webp
static/images/projects/pickle-n-par-club/pap-pickleball-courts-1080p-03.webp -> pap-pickleball-courts-day-view-03.webp
static/images/projects/pickle-n-par-club/pap-pickleball-courts-1080p-04.webp -> pap-pickleball-courts-day-view-04.webp
static/images/projects/red-1-karting-beijing/red1-karting-1080p-01.webp -> red-1-karting-day-view-01.webp
static/images/projects/red-1-karting-beijing/red1-karting-1080p-02.webp -> red-1-karting-day-view-02.webp
static/images/projects/red-1-karting-beijing/red1-karting-1080p-03.webp -> red-1-karting-day-view-03.webp
static/images/projects/red-1-karting-beijing/red1-karting-1080p-04.webp -> red-1-karting-day-view-04.webp
static/images/projects/yingdong-natatorium/ydyyg-swimming-pool-720p-01.webp -> yingdong-natatorium-night-view-01.webp
static/images/projects/yingdong-natatorium/ydyyg-swimming-pool-720p-02.webp -> yingdong-natatorium-night-view-02.webp
static/images/projects/yingdong-natatorium/ydyyg-swimming-pool-720p-03.webp -> yingdong-natatorium-night-view-03.webp
static/images/projects/yingdong-natatorium/ydyyg-swimming-pool-720p-04.webp -> yingdong-natatorium-night-view-04.webp
static/images/projects/national-snow-and-ice-research-center/27factory-skating-arena-720p-01.webp -> 27factory-skating-arena-night-view-01.webp
static/images/projects/national-snow-and-ice-research-center/27factory-skating-arena-720p-02.webp -> 27factory-skating-arena-night-view-02.webp
static/images/projects/national-snow-and-ice-research-center/27factory-skating-arena-720p-03.webp -> 27factory-skating-arena-night-view-03.webp
static/images/projects/national-snow-and-ice-research-center/27factory-skating-arena-720p-04.webp -> 27factory-skating-arena-night-view-04.webp
static/images/projects/baseball-field-led-retrofit/ccsc-baseball-1080p-02.webp -> ccsc-baseball-field-night-view-02.webp
static/images/projects/baseball-field-led-retrofit/ccsc-baseball-1080p-03.webp -> ccsc-baseball-field-night-view-03.webp
static/images/projects/baseball-field-led-retrofit/ccsc-baseball-1080p-04.webp -> ccsc-baseball-field-night-view-04.webp
static/images/projects/baseball-field-led-retrofit/ccsc-baseball-1080p-05.webp -> ccsc-baseball-field-night-view-05.webp
static/images/projects/baseball-field-led-retrofit/ccsc-baseball-720p-01.webp -> ccsc-baseball-field-night-view-01.webp
```
> 场景词（night-view/day-view/aerial）按图片实际内容选，上面是默认建议，你可据实调整。
> 关键：**项目图去掉分辨率词后，建议补回场馆/运动类型**（tennis-court / baseball-field / skating-arena 等）——这是 GEO 最缺的信号，之前 AI 找不到项目案例（C3/C5 假阴性），文件名带场馆类型直接对冲。

---

## 你的手动操作步骤（本地硬盘）

1. 打开本地项目目录 `E:\Python\PROJECT\website\static\images\`。
2. 按上面 **A 类 13 个 + D 类 88 个**（+ 可选 B/C 类）逐一重命名：A/D 类去掉大小写与分辨率词、补场景词；变体勿动。
3. **若你另有原始素材主副本目录**（非本项目内），同样改名以保持同步，避免日后覆盖时错位。
4. 变体文件（`_variants/...`）**不要动**。
5. 完成后告诉我「改完了」，我来做：
   - 外科手术式编辑 `seed_data.json` 的 13 处引用（A 类）→ `regenerate_seed` 同步 `pages/seed_data.py`；
   - 删除旧 `_variants` 对应文件并重建 srcset；
   - 新增一个**纯检查守卫** `tests_image_filename_convention.py`（扫描全站文件名是否符合 `^[a-z0-9]+(-[a-z0-9]+)*\.(webp|svg|png)$`），防止回退；
   - 跑回归确认无 404。

---

## 验收口径（改名 + 我同步后）

- `tests_image_filename_convention.py` 全站 1336 张扫描：0 不合规。
- 线上（curl 带 www）A 类 13 个新 URL 全部 HTTP 200；旧 URL 301 到新名（须先在 `pages/redirects.py` 登记，铁律 14）。
- `grep` 全站模板/seed 无旧大写名残留。
