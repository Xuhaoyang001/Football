# 梅西 / C罗 2014 至今生涯数据

数据覆盖 **2014-01-01 至 2026-12-16** 已结束的梅西与 C罗比赛。文件包含逐场日志、赛事-赛季分组汇总、总计和来源覆盖表。

- 每名球员 2014 至今：梅西 **598 场**、C罗 **591 场**。
- 按 **联赛 / 欧冠 / 世界杯 / 国家队其他比赛** 四类累计，不分赛季；另有“国家队合计”和“全部赛事”合计行。
- 保留逐场日志、赛事-赛季分组汇总、总计、来源覆盖四张表。
- 缺少数据的字段留空，不用 0 代替；xG/xA 等合计值只具有“有覆盖场次”的含义，覆盖情况见 `xg_matches`、`xa_matches` 和 `*_coverage`。

## 核心结果

xG/xA 为覆盖场次的合计，括号内为“有该指标场次 / 总场次”。`G-xG / xG` 与 `A-xA / xA` 同样只使用覆盖窗口：例如 `G-xG / xG = (goals_xg_window - xg) / xg`。不同供应商的 xG 模型不完全等价，跨来源合计请结合来源列阅读。

| 球员 | 赛事 | 场次 | 进球 | 助攻 | G-xG / xG | A-xA / xA | xG（覆盖场次） | xA（覆盖场次） |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 梅西 | 联赛 | 396 | 336 | 179 | +18.4% | +2.9% | 283.73（396/396） | 170.10（396/396） |
| 梅西 | 欧冠 | 77 | 62 | 22 | +51.5% | +111.9% | 2.64（7/77） | 1.89（7/77） |
| 梅西 | 世界杯 | 26 | 20 | 10 | +21.3% | +8.5% | 13.19（19/26） | 7.37（19/26） |
| 梅西 | 国家队其他比赛 | 99 | 69 | 35 | -49.8% | +8.3% | 3.98（7/99） | 2.77（7/99） |
| 梅西 | 国家队合计 | 125 | 89 | 45 | +4.8% | +8.4% | 17.17（26/125） | 10.15（26/125） |
| 梅西 | 全部赛事 | 598 | 487 | 246 | +17.9% | +4.3% | 303.54（429/598） | 182.13（429/598） |
| C罗 | 联赛 | 386 | 349 | 77 | +9.6% | +12.3% | 273.66（339/386） | 56.12（339/386） |
| C罗 | 欧冠 | 80 | 73 | 19 | — | — | —（0/80） | —（0/80） |
| C罗 | 世界杯 | 17 | 9 | 1 | +0.8% | -100.0% | 7.94（14/17） | 0.57（14/17） |
| C罗 | 国家队其他比赛 | 108 | 90 | 16 | +45.5% | +16.5% | 8.94（19/108） | 2.58（19/108） |
| C罗 | 国家队合计 | 125 | 99 | 17 | +24.4% | -4.7% | 16.88（33/125） | 3.15（33/125） |
| C罗 | 全部赛事 | 591 | 521 | 113 | +10.5% | +11.4% | 290.54（372/591） | 59.26（372/591） |

百分比列只对应上面同一窗口内的进球/助攻与 xG/xA；例如梅西欧冠的比率仅基于 7 场有 xG/xA 的比赛，不代表 77 场。`—` 表示该指标没有可用来源，或分母为 0。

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
2. 四类赛事按 2014 年至今连续累计；分组表仍保留赛季，方便回查。
3. 基础统计优先使用 SofaScore 赛季文件；没有赛季文件时，用逐场事件统计和比赛事件（incidents）回退。不会把“没有记录”直接写成 0。
4. xG/xA 的优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件统计**。总计行同时保留 `xg_source` / `xa_source`，混合来源时以分号列出。
5. 推进带球（PrgC）/推进传球（PrgP）的优先级为 **FBref > StatsBomb > SofaScore 逐场事件**；SofaScore 事件目前只用于回退推进带球，不用来推算推进传球。
6. 成功过人的优先级为 **SofaScore 赛季文件 > SofaScore 事件**。2014/15 西甲事件流把过人记为 0，因此该组改用 WhoScored 的 `apps_total × dribbles_per_game` 估算，并在 `dribbles_source` 中明确标注；该组不计算过人成功率。
7. `goals_per_xg = goals_xg_window / xg`，`assists_per_xa = assists_xa_window / xa`；`goals_minus_xg = goals_xg_window - xg`，`assists_minus_xa = assists_xa_window - xa`；两个归一化差值分别为 `goals_minus_xg_per_xg = (goals_xg_window - xg) / xg` 和 `assists_minus_xa_per_xa = (assists_xa_window - xa) / xa`。分子只取与 xG/xA 同一批有覆盖的比赛；分母为 0 时留空。`*_per90` 的分母是对应的分钟数（`xg_minutes`、`xa_minutes` 或总分钟数）；使用前先看 `*_coverage`。
8. `scope` 字段为 `2014_present`。

## 覆盖与限制

- **xG/xA**：梅西总计覆盖 429/598 场（71.74%），C罗 372/591 场（62.94%）。欧冠缺口最大：梅西仅 2022/23 的 7 场有 xG/xA，C罗欧冠为空；世界杯两人都缺 2014 年；国家队其他比赛合计覆盖梅西 7/99 场、C罗 19/108 场（主要来自 2024 美洲杯、2020/2024 欧洲杯、2024/25 及 2026/27 欧国联和 2026 友谊赛）。
- **推进带球/推进传球**：联赛主要依赖 FBref 的 2017/18–2022/23 和 StatsBomb 的 2015/16，2014/15、2016/17 联赛无推进传球来源；欧冠没有可用推进来源。国家队部分主要来自 StatsBomb 覆盖的欧洲杯/美洲杯。
- **2014/15 西甲**：SofaScore 赛季文件中射门等字段缺失，事件流的 totalShots 全是占位 0，故 `shots` 留空而不报告 0；成功过人用 WhoScored 估算。
- **逐场日志**：少数国家队友谊赛/早年预选赛缺少 SofaScore 事件统计，逐场分钟、进球、助攻可能留空；赛事-赛季总计在存在赛季文件时仍完整。`career_coverage.csv` 的 `notes` 会标出“event stats only x/y matches”等问题。
- **模型口径**：Understat、StatsBomb、SofaScore、FBref 使用不同的射门/助攻期望模型，数值不能直接混算；`career_totals.csv` 的 `xg_source` / `xa_source` 记录每一行实际采用的来源，详见下方“模型比较”。
- 数据源发布时间晚于最新比赛；当前截止日期以 `career_totals.csv` 的 `last_match_date` 为准。

## 复现

需要 Python 3.12 和 `pandas`，以及本机的外部 SofaScore 原始抓取目录 `D:/足球/sofascore_data`（需要真实的 events / event_stats / seasons JSON）。该目录不在仓库内，脚本中的 `SOFA_BASE` 如移动了位置需要同步修改。

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\build_career_2014_present.py
..\.venv\Scripts\python.exe src\validate_career_2014_present.py
```

验证脚本会检查：2014 起的时间边界、球员/类别范围、重复键、逐场与分组场次、总计加总、覆盖比例、来源标记、xG/xA 比率和 `(G-xG)/xG`、`(A-xA)/xA` 一致率。成功输出的最后一行是 `VALIDATION PASSED`。

## 数据来源与用途

| 来源 | 在本数据中的用途 | 覆盖或规模 | 模型与口径 |
|---|---|---|---|
| [SofaScore](https://www.sofascore.com/) | 逐场比赛、赛季统计、事件；无 Understat/StatsBomb 时回退 xG/xA | 1,189 场；赛季文件和逐场事件统计 | 赛季文件优先，事件统计用于补充；xG/xA 并非每季都有 |
| [Understat](https://understat.com/) | 联赛 xG/xA 主来源；xGChain、xGBuildup | 19 个球员-赛季（2014/15–2022/23 五大联赛） | Understat 自有射门期望模型 |
| [StatsBomb](https://statsbomb.com/) / [Open Data](https://github.com/statsbomb/open-data) | xG/xA 主来源之一；推进带球和推进传球 | 103 条逐场记录（2015/16 西甲、2018/2022 世界杯、欧洲杯、美洲杯等） | StatsBomb 事件模型 |
| [FBref](https://fbref.com/) | 联赛 PrgC、PrgP、带球尝试/成功 | 13 个球员-赛季（2017/18–2022/23） | 提供 Expected xG/xA，但仅用于下方模型比较，不进入主表 xG/xA 选择 |
| [WhoScored](https://www.whoscored.com/) | 2014/15 西甲成功过人估算 | 2 个球员-赛季 | `apps_total × dribbles_per_game`，已在来源列标注 |

xG/xA 主表的来源优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件**；同一行的 xG/xA 可能来自不同来源（例如 xG 有覆盖而 xA 无覆盖时），所以 `xg_source` 和 `xa_source` 分别保留。原始 SofaScore JSON 不进入仓库，复现时将本机抓取目录放在 `D:/足球/sofascore_data`。

## 模型比较

下面是多个来源对同一批球员/赛事都有数值时的对比。差异列按“A / B − 1”计算，正数表示 A 更高；它说明各站模型并不能互相替代，不代表其中一方有数据错误。

| 共同样本 | 对比（A vs B） | xG A | xG B | xG 差异 | xA A | xA B | xA 差异 |
|---|---|---:|---:|---:|---:|---:|---:|
| 2015/16 西甲，梅西+C罗（69 场） | Understat vs StatsBomb | 62.69 | 53.23 | +17.8% | 24.48 | 17.21 | +42.2% |
| 2017/18–2022/23 五大联赛（13 个球员-赛季） | Understat vs FBref | 259.17 | 241.40 | +7.4% | 107.78 | 99.50 | +8.3% |
| 2022 世界杯，梅西（7 场） | StatsBomb vs SofaScore | 6.03 | 6.62 | -8.9% | 2.45 | 1.89 | +29.6% |
| 2022/23 法甲，梅西（32 场） | Understat vs SofaScore | 17.66 | 15.49 | +14.0% | 15.24 | 16.23 | -6.1% |

比较样本只取各方都有值的赛事/赛季；FBref 的 Expected xG/xA 在源文件里保留 1 位小数。不同来源的射门、点球、助攻判定和模型版本不完全一致，因此主表按优先级只选一个来源，既不会把多来源 xG 相加，也不会用某来源的比例去换算另一来源。
