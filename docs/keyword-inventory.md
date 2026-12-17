---
doc_id: keyword-inventory
title: 关键词词库（docs/keyword-inventory.csv）元数据与数据口径
version: 1.0.0
last_updated: 2026-12-17
owner: Sean Lu
related:
  - path: docs/keyword-inventory.csv
    role: 数据本体（纯数据 CSV，无注释行）
  - path: docs/seo-growth-plan.md
    role: B1 / D6 的任务定义来源
  - path: docs/kpi-dashboard.md
    role: 周度回填流程（§5）
  - path: docs/content-plan-2026-12.md
    role: 引用这 6 个词量级的选题表
---

# 关键词词库：元数据与数据口径

> 本文件是 `docs/keyword-inventory.csv` 的**伴生说明**，只描述口径，不重复数据。
> CSV 保持纯数据、不写注释行：在表头前插 `# ...` 会被 `csv.DictReader` / pandas 当成一条
> 数据记录（`keyword` 列变成注释文本），任何现存的或后续的解析脚本都会脏读。
> 因此来源与时效写在这里，CSV 仍可被工具直接消费。

## 1. 数据来源（仅 volume / kd 两列）

| 项 | 值 |
|---|---|
| 工具 | SEMrush（Keyword Overview，美国库） |
| 市场 | US |
| 数据日期 | **2026-09-29** |
| 写入时间 | 2026-09-30（一次性导出，非订阅、非定时任务） |
| 覆盖范围 | 38 行数据中的 6 行（`keyword-inventory.csv:34-39`），其余 32 行 `volume`/`kd` 为空 |
| 复测状态 | **未复测**：自 2026-09-29 起至本文件 `last_updated`（2026-12-17）未重新采样 |
| 原始导出 | 仓库内**没有** SEMrush 原始导出文件；只保留这 6 行结果值，无法从仓库复算 |
| 口径 | SEMrush 的 volume / KD 是**第三方模型估算**，不是 Google 官方口径 |

## 2. 列定义

| 列 | 含义 | 来源 | 当前状态 |
|---|---|---|---|
| `keyword` | 目标关键词（小写英文；品类目标词用站点品类名） | 人工 | 38 行有值 |
| `language` | 语言，当前恒为 `en` | 人工 | 38 行有值 |
| `intent` | 搜索意图（`commercial` / `transactional`） | 人工 | 38 行有值 |
| `level` | 层级（`category` / `product`） | 人工 | 38 行有值 |
| `target_url` | 词库当前映射的落地页（≠ 内容方案建议落地页） | 人工 | 38 行有值 |
| `impressions` | 展现次数 | GSC（站点自有数据） | 38 行全空 |
| `clicks` | 点击次数 | GSC | 38 行全空 |
| `ctr` | 点击率 | GSC | 38 行全空 |
| `avg_position` | 平均排名 | GSC | 38 行全空 |
| `volume` | 月搜索量（US） | SEMrush 模型估算 | 6 行有值，32 行空 |
| `kd` | Keyword Difficulty（0–100，US） | SEMrush 模型估算 | 6 行有值，32 行空 |
| `calibrated_date` | `volume`/`kd` 的**数据日期**（采样日） | SEMrush 导出日 | 6 行为 `2026-09-29`，32 行空 |

> 🔴 `calibrated_date` 是**数据日期**，不是复测日期，也不是行更新日期。改动其他列、
> 甚至重新导出文件都不会刷新它；只有重新采样 `volume`/`kd` 时才更新，且必须与新数值同批写入。

GSC 四列全空是既有事实（2026-09-30 记录：站点刚被读入 sitemap，查询数表为空），
不是漏填；四个事件/看板口径见 `docs/kpi-dashboard.md`。

## 3. 回填规则

- **GSC 周度导出只写** `impressions`/`clicks`/`ctr`/`avg_position` 四列，
  不改 `volume`/`kd`/`calibrated_date`。
- `volume`/`kd` 只能来自第三方工具的显式导出。GSC 不提供 volume/KD；Keyword Planner 只给
  区间值、没有 KD —— 两者都不与 SEMrush 数值混填同一列。
- 新增数值必须可追溯：工具、市场、数据日期三项缺一不可，并同步补记到本文件 §1。
- 词库不编造数字：没有导出就不填；不确定的量级留空，在正文里写「未测量」。

## 4. 当前有量级的 6 个词

| 关键词 | volume/mo | KD | `target_url` | 数据日期 |
|---|---:|---:|---|---|
| stadium lights | 2,900 | 18 | `/products/` | 2026-09-29 |
| led stadium lights | 1,000 | 6 | `/products/` | 2026-09-29 |
| stadium light | 720 | 12 | `/products/` | 2026-09-29 |
| tennis court lighting | 590 | 9 | `/projects/tennis/` | 2026-09-29 |
| football stadium lights | 480 | 14 | `/projects/football/` | 2026-09-29 |
| led sports lighting | 390 | 15 | `/products/` | 2026-09-29 |

## 5. 变更记录

- **2026-12-17**：新建本文件，把工具/市场/数据日期/复测状态/估算口径固化为文档；
  `keyword-inventory.csv` 的数据行（含这 6 个词的数值）未改动，避免破坏任何 CSV 解析。
