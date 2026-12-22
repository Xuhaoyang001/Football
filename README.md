# 梅西 / C罗 2014 至今生涯数据

本项目只保留 **2014-01-01 至今、已结束** 的梅西与 C罗比赛数据，不再保留旧的完整赛季池、xG 模型、强队对手和连续赛季报告。当前数据截至 **2026-12-16**。

- 每名球员 2014 至今：梅西 **598 场**、C罗 **591 场**。
- 按 **联赛 / 欧冠 / 世界杯 / 国家队其他比赛** 四类累计，不分赛季；另有“国家队合计”和“全部赛事”合计行。
- 保留逐场日志、赛事-赛季分组汇总、总计、来源覆盖四张表。
- 缺少数据的字段留空，不用 0 代替；xG/xA 等合计值只具有“有覆盖场次”的含义，覆盖情况见 `xg_matches`、`xa_matches` 和 `*_coverage`。

## 核心结果

xG/xA 为覆盖场次的合计，括号内为“有该指标场次 / 总场次”。不同供应商的 xG 模型不完全等价，跨来源合计请结合来源列阅读。

| 球员 | 赛事 | 场次 | 进球 | 助攻 | xG（覆盖场次） | xA（覆盖场次） |
|---|---|---:|---:|---:|---:|---:|
| 梅西 | 联赛 | 396 | 336 | 179 | 283.73（396/396） | 170.10（396/396） |
| 梅西 | 欧冠 | 77 | 62 | 22 | 2.64（7/77） | 1.89（7/77） |
| 梅西 | 世界杯 | 26 | 20 | 10 | 13.19（19/26） | 7.37（19/26） |
| 梅西 | 国家队其他比赛 | 99 | 69 | 35 | 3.98（7/99） | 2.77（7/99） |
| 梅西 | 国家队合计 | 125 | 89 | 45 | 17.17（26/125） | 10.15（26/125） |
| 梅西 | 全部赛事 | 598 | 487 | 246 | 303.54（429/598） | 182.13（429/598） |
| C罗 | 联赛 | 386 | 349 | 77 | 273.66（339/386） | 56.12（339/386） |
| C罗 | 欧冠 | 80 | 73 | 19 | —（0/80） | —（0/80） |
| C罗 | 世界杯 | 17 | 9 | 1 | 7.94（14/17） | 0.57（14/17） |
| C罗 | 国家队其他比赛 | 108 | 90 | 16 | 8.94（19/108） | 2.58（19/108） |
| C罗 | 国家队合计 | 125 | 99 | 17 | 16.88（33/125） | 3.15（33/125） |
| C罗 | 全部赛事 | 591 | 521 | 113 | 290.54（372/591） | 59.26（372/591） |

## 数据文件

| 文件 | 行数 | 内容 |
|---|---:|---|
| [data/processed/career_totals.csv](data/processed/career_totals.csv) | 12 | 球员 × 六种口径的总计与比率，适合直接看结论 |
| [data/processed/career_group_totals.csv](data/processed/career_group_totals.csv) | 97 | 球员 × 赛事 × 赛季分组，保留赛季维度，便于自行筛选 |
| [data/processed/career_match_log.csv](data/processed/career_match_log.csv) | 1,189 | 逐场比赛日志，含对手、比分、分钟、进球、助攻及可用高阶字段 |
| [data/processed/career_coverage.csv](data/processed/career_coverage.csv) | 97 | 每个分组的来源、事件覆盖场次与缺失说明 |
| [data/sources/](data/sources/) | 5 个 CSV | 2014+ 高阶指标源的筛选后原始提取 |

字段含义见 [data/README.md](data/README.md)。`career_totals.csv` 的六种口径为：

- `league`：俱乐部联赛；
- `champions_league`：欧冠；
- `world_cup`：世界杯；
- `national_other`：国家队其他比赛（欧洲杯、美洲杯、预选赛、欧国联、友谊赛等）；
- `national_team`：世界杯 + 国家队其他比赛；
- `overall`：以上四类之和。

`overall` 不是所有俱乐部赛事：国内杯赛、俱乐部友谊赛、欧联杯、世俱杯、超级杯等不在当前口径内。

## 统计口径

1. 只保留 `2014-01-01` 之后开球、且 SofaScore 状态为已结束的比赛。国家队从 2014 年自然年起；俱乐部以 **2014/15 赛季** 作为第一个完整赛季，因此不包含 2014 年 1–5 月的 2013/14 赛季联赛/欧冠尾部。
2. 四类赛事按 2014 年至今连续累计，不再按“退出五大联赛”截断；分组表仍保留赛季，方便回查。
3. 基础统计优先使用 SofaScore 赛季文件；没有赛季文件时，用逐场事件统计和比赛事件（incidents）回退。不会把“没有记录”直接写成 0。
4. xG/xA 的优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件统计**。总计行同时保留 `xg_source` / `xa_source`，混合来源时以分号列出。
5. 推进带球（PrgC）/推进传球（PrgP）的优先级为 **FBref > StatsBomb > SofaScore 逐场事件**；SofaScore 事件目前只用于回退推进带球，不用来推算推进传球。
6. 成功过人的优先级为 **SofaScore 赛季文件 > SofaScore 事件**。2014/15 西甲事件流把过人记为 0，因此该组改用 WhoScored 的 `apps_total × dribbles_per_game` 估算，并在 `dribbles_source` 中明确标注；该组不计算过人成功率。
7. `goals_per_xg = goals_xg_window / xg`，`assists_per_xa = assists_xa_window / xa`；分子只取与 xG/xA 同一批有覆盖的比赛。`*_per90` 的分母是对应的分钟数（`xg_minutes`、`xa_minutes` 或总分钟数）；使用前先看 `*_coverage`。
8. `scope` 固定为 `2014_present`。当前只有这一种口径，因此没有重复保存“退出五大联赛”版本。

## 覆盖与限制

- **xG/xA**：梅西总计覆盖 429/598 场（71.74%），C罗 372/591 场（62.94%）。欧冠缺口最大：梅西仅 2022/23 的 7 场有 xG/xA，C罗欧冠为空；世界杯两人都缺 2014 年；国家队其他比赛合计覆盖梅西 7/99 场、C罗 19/108 场（主要来自 2024 美洲杯、2020/2024 欧洲杯、2024/25 及 2026/27 欧国联和 2026 友谊赛）。
- **推进带球/推进传球**：联赛主要依赖 FBref 的 2017/18–2022/23 和 StatsBomb 的 2015/16，2014/15、2016/17 联赛无推进传球来源；欧冠没有可用推进来源。国家队部分主要来自 StatsBomb 覆盖的欧洲杯/美洲杯。
- **2014/15 西甲**：SofaScore 赛季文件中射门等字段缺失，事件流的 totalShots 全是占位 0，故 `shots` 留空而不报告 0；成功过人用 WhoScored 估算。
- **逐场日志**：少数国家队友谊赛/旧预选赛缺少 SofaScore 事件统计，逐场分钟、进球、助攻可能留空；赛事-赛季总计在存在赛季文件时仍完整。`career_coverage.csv` 的 `notes` 会标出“event stats only x/y matches”等问题。
- **模型口径**：Understat、StatsBomb、SofaScore 的 xG/xA 不是同一套模型，跨来源合计只适合作生涯量级参考；需要严格比较时请按 `xg_source` 筛选单一来源。
- 数据源发布时间晚于最新比赛；当前截止日期以 `career_totals.csv` 的 `last_match_date` 为准。

## 复现

需要 Python 3.12 和 `pandas`，以及本机的外部 SofaScore 原始抓取目录 `D:/足球/sofascore_data`（需要真实的 events / event_stats / seasons JSON）。该目录不在仓库内，脚本中的 `SOFA_BASE` 如移动了位置需要同步修改。

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\build_career_2014_present.py
..\.venv\Scripts\python.exe src\validate_career_2014_present.py
```

验证脚本会检查：2014 起的时间边界、球员/类别范围、重复键、逐场与分组场次、总计加总、覆盖比例、来源标记和 xG/xA 一致率。成功输出的最后一行是 `VALIDATION PASSED`。

## 数据来源

- [SofaScore](https://www.sofascore.com/)：逐场比赛、赛季统计、事件与缺失信息；本项目的基础统计和部分 xG/xA 来自这里。
- [Understat](https://understat.com/)：2014/15–2022/23 五大联赛赛季 xG、xA、xGChain、xGBuildup。
- [FBref](https://fbref.com/)：2017/18–2022/23 五大联赛 PrgC、PrgP、带球尝试/成功等进阶数据。
- [StatsBomb Open Data](https://github.com/statsbomb/open-data) / [StatsBomb](https://statsbomb.com/)：2015/16 西甲、2018/2022 世界杯、欧洲杯、美洲杯等比赛的逐场 xG/xA 与推进指标。
- [WhoScored](https://www.whoscored.com/)：仅用于 2014/15 西甲成功过人估算，结果已单独标注来源。

更高阶数据也可以直接在这些网站查询：FBref 的进阶统计、Understat 的 xG/xA、StatsBomb 的事件数据、SofaScore 的球员赛季页和 WhoScored 的场上统计。不同站点的高阶指标定义和模型不同，横向比较前应先统一口径。
