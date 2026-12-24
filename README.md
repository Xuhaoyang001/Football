# 足球高阶数据：梅西 / C罗生涯统计与 xG 射门模型

数据覆盖 **2014-01-01 至 2026-12-16** 已结束的梅西与 C罗比赛。文件包含逐场日志、赛事-赛季分组汇总、总计和来源覆盖表。

- 每名球员 2014 至今：梅西 **598 场**、C罗 **591 场**。
- 按 **联赛 / 欧冠 / 世界杯 / 国家队其他比赛** 四类累计，不分赛季；另有“国家队合计”和“全部赛事”合计行。
- 保留逐场日志、赛事-赛季分组汇总、总计、来源覆盖表。
- 另含 **联赛前四（强队）** 拆分和 **关键球** 拆分；两者都提供每 90 分钟、占比与覆盖，避免只比较总数。
- 缺少数据的字段留空，不用 0 代替；xG/xA 等合计值只具有“有覆盖场次”的含义，覆盖情况见 `xg_matches`、`xa_matches` 和 `*_coverage`。

仓库还包含一个独立的 **StatsBomb 完整赛事 xG 射门模型**：使用 1,569 场比赛、39,783 次射门建模与评估，输出模型指标、逐射门预测和图表。它不改变本页球员汇总表的供应商 xG/xA 选源，方法与结果见下文 [xG 射门模型与结果数据](#xg-射门模型与结果数据)。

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

### 面对联赛前四（强队）

“强队”按两条规则判定：

- **联赛**：对手是该球员所在联赛、该赛季最终排名前四的球队；
- **欧冠**：对手是其所属五大联赛（英超、西甲、意甲、德甲、法甲）该赛季最终排名前四的球队；非五大联赛对手不纳入。

国家队比赛不适用此拆分。2026/27 等尚未结束的赛季使用当前积分榜，`top4_provisional = 1` 标出；其余使用赛季最终榜。每 90 分钟的分母是该球员在对应强队子集中的出场分钟，不是全部比赛的分钟。强队 xG/xA 取 SofaScore 逐场事件统计，和主表按 Understat/StatsBomb 优先级选出的 xG/xA 是两套口径，不能相加；事件覆盖有限，括号内为“有该字段的场次 / 强队场次”，`—` 表示没有覆盖。

| 球员 | 类别 | 场次 | 分钟 | 进球/90 | 助攻/90 | xG/90（覆盖） | xA/90（覆盖） | 推进带球/90（覆盖） | 关键传球/90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 梅西 | 联赛强队 | 61 | 5,221 | 0.552 | 0.293 | 0.611（16/61） | 0.350（16/61） | 7.000（4/61） | 2.086 |
| 梅西 | 欧冠强队 | 47 | 4,052 | 0.666 | 0.244 | 0.282（2/47） | 0.160（2/47） | —（0/47） | 2.266 |
| C罗 | 联赛强队 | 70 | 5,942 | 0.636 | 0.076 | 0.583（11/70） | 0.078（11/70） | 0.897（7/70） | 0.803 |
| C罗 | 欧冠强队 | 39 | 3,507 | 0.796 | 0.154 | —（0/39） | —（0/39） | —（0/39） | 1.411 |

合计 217 场强队比赛。`career_strong_totals.csv` 还保留进球、助攻、xG、xA、推进带球、射门、关键传球、重大机会创造、成功过人、传球与成功率等总计及每 90 数值；`career_strong_group_totals.csv` 按赛季/赛事拆开，便于检查覆盖来自哪些赛季。当前覆盖的分布和缺口见下文“覆盖与限制”。

### 关键球

按每个进球发生前的比分分类，只统计梅西/C罗本人的进球，不含乌龙球和点球大战：

- **扳平球**：进球前落后，进球后比分相等；
- **反超球**：进球前平局，进球后领先；
- **严格关键球**：扳平球 + 反超球（改变落后/平局状态，至少拿到平局或领先）；
- **广义关键球**：进球前落后的所有进球（含没有追平的进球） + 进球前平局的进球。

`关键球/90` 的分母是“可用于判定的比赛分钟”，`关键球占比` 的分母是“可判定场次中的球员进球”；两者都排除 ESPN 进球时间线缺失或对不上的场次。`评估覆盖` 列显示被用于判定的进球 / 球员总进球。`career_key_goal_totals.csv` 还提供落后时进球、平局时进球、严格与广义关键球、对应每 90 和比例。

| 球员 | 类别 | 进球 | 扳平 | 反超 | 关键球 | 关键球/90 | 关键球占比 | 广义关键球 | 广义占比 | 评估覆盖（进球） |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 梅西 | 联赛 | 336 | 37 | 114 | 151 | 0.406 | 44.9% | 161 | 47.9% | 336/336 |
| 梅西 | 欧冠 | 62 | 6 | 22 | 28 | 0.379 | 45.2% | 28 | 45.2% | 62/62 |
| 梅西 | 世界杯 | 20 | 1 | 13 | 14 | 0.507 | 70.0% | 14 | 70.0% | 20/20 |
| 梅西 | 国家队其他比赛 | 69 | 3 | 20 | 23 | 0.317 | 33.3% | 24 | 34.8% | 69/69 |
| 梅西 | 国家队合计 | 89 | 4 | 33 | 37 | 0.369 | 41.6% | 38 | 42.7% | 89/89 |
| 梅西 | 全部赛事 | 487 | 47 | 169 | 216 | 0.396 | 44.4% | 227 | 46.6% | 487/487 |
| C罗 | 联赛 | 349 | 30 | 145 | 175 | 0.479 | 50.3% | 180 | 51.7% | 348/349 |
| C罗 | 欧冠 | 73 | 14 | 30 | 44 | 0.551 | 60.3% | 46 | 63.0% | 73/73 |
| C罗 | 世界杯 | 9 | 2 | 6 | 8 | 0.529 | 88.9% | 8 | 88.9% | 9/9 |
| C罗 | 国家队其他比赛 | 90 | 8 | 36 | 44 | 0.507 | 48.9% | 45 | 50.0% | 90/90 |
| C罗 | 国家队合计 | 99 | 10 | 42 | 52 | 0.510 | 52.5% | 53 | 53.5% | 99/99 |
| C罗 | 全部赛事 | 521 | 54 | 217 | 271 | 0.495 | 52.1% | 279 | 53.7% | 520/521 |

## 数据文件

| 文件 | 行数 | 内容 |
|---|---:|---|
| [data/processed/career_totals.csv](data/processed/career_totals.csv) | 12 | 球员 × 六种口径的总计与比率，含关键球列 |
| [data/processed/career_group_totals.csv](data/processed/career_group_totals.csv) | 97 | 球员 × 赛事 × 赛季分组，保留赛季维度，便于自行筛选 |
| [data/processed/career_match_log.csv](data/processed/career_match_log.csv) | 1,189 | 逐场比赛日志，含对手、比分、分钟、进球、助攻、强队标记、关键球判定及可用高阶字段 |
| [data/processed/career_coverage.csv](data/processed/career_coverage.csv) | 97 | 每个分组的来源、事件覆盖场次与缺失说明 |
| [data/processed/career_strong_totals.csv](data/processed/career_strong_totals.csv) | 4 | 球员 × 联赛/欧冠强队的场次、分钟、总计与每 90 数值 |
| [data/processed/career_strong_group_totals.csv](data/processed/career_strong_group_totals.csv) | 44 | 强队数据的赛季/赛事分组，便于核对覆盖 |
| [data/processed/career_key_goal_totals.csv](data/processed/career_key_goal_totals.csv) | 12 | 球员 × 六种口径的关键球总计、每 90、占比与覆盖 |
| [data/processed/career_key_goal_group_totals.csv](data/processed/career_key_goal_group_totals.csv) | 97 | 关键球的赛季/赛事分组，便于核对覆盖 |
| [data/sources/](data/sources/) | 5 个 CSV | 2014+ 高阶指标源的筛选后原始提取 |
| [data/clean/](data/clean/) | 4 个 CSV + manifest | SofaScore、Understat、FBref、WhoScored 的清洗后赛季表 |

字段含义见 [data/README.md](data/README.md)。`career_totals.csv` 的六种口径为：

- `league`：俱乐部联赛；
- `champions_league`：欧冠；
- `world_cup`：世界杯；
- `national_other`：国家队其他比赛（欧洲杯、美洲杯、预选赛、欧国联、友谊赛等）；
- `national_team`：世界杯 + 国家队其他比赛；
- `overall`：以上四类之和。

`overall` 不是所有俱乐部赛事：国内杯赛、俱乐部友谊赛、欧联杯、世俱杯、超级杯等不在当前口径内。

### 四源清洗表

`data/clean/` 是按来源分别整理的可直接分析的表。它们与上面的生涯汇总表分开存放：生涯表按四类赛事汇总，清洗表则保留来源原始赛季结构，包含全部 2014 年以来的已下载赛季。

| 清洗文件 | 行数 | 覆盖 | 主要内容 |
|---|---:|---|---|
| [sofascore_player_seasons.csv](data/clean/sofascore_player_seasons.csv) | 141 | 2014–2026 赛季 | 全部下载的 SofaScore 球员赛季：出场、分钟、进球、助攻、射门、关键传球、xG/xA、传球、过人、评分等 |
| [understat_player_seasons.csv](data/clean/understat_player_seasons.csv) | 19 | 2014/15–2022/23 | 五大联赛赛季：进球、助攻、射门、关键传球、xG/xA、xGChain、xGBuildup |
| [fbref_player_seasons.csv](data/clean/fbref_player_seasons.csv) | 13 | 2017/18–2022/23 | 五大联赛赛季：PrgC、PrgP、带球与推进距离、Take-Ons、Expected xG/xA 等 |
| [whoscored_player_seasons.csv](data/clean/whoscored_player_seasons.csv) | 10 | 2014/15–2018/19 | 五大联赛赛季：出场、分钟、进球、助攻、场均射门/关键传球/过人/评分等 |

清洗规则、字段和覆盖边界见 [data/README.md](data/README.md#clean-四源清洗表) 与 [manifest](data/clean/manifest.json)。SofaScore 表的 `in_career_scope=True` 是生涯主表使用的四类赛事范围；其余行为国内杯赛、友谊赛等 2014+ 下载赛季。缺失统计保持空值；SofaScore 相同球员/赛事/赛季/球队的多个缓存快照只保留统计更完整的一条。FBref 回源文件的 `season_start` 格式有误（如 `2017/18` 对应 `1717`、`2018/19` 对应 `1818`），清洗时统一按 `season` 重新计算。

本次四站的在线访问状态（2026-12-24）：Understat 首页为维护占位页；FBref 为 Cloudflare 人机验证；WhoScored 有 Cloudflare 挑战或间歇性访问；SofaScore 球员页曾可打开，但数据接口返回 403，页面只含近期摘要。清洗表因此基于已保存的四源快照/提取，不声称是当天重新抓取的完整数据；具体状态记录在 manifest 中。

## 统计口径

1. 只保留 `2014-01-01` 之后开球、且 SofaScore 状态为已结束的比赛。国家队从 2014 年自然年起；俱乐部以 **2014/15 赛季** 作为第一个完整赛季，因此不包含 2014 年 1–5 月的 2013/14 赛季联赛/欧冠尾部。
2. 四类赛事按 2014 年至今连续累计；分组表仍保留赛季，方便回查。
3. 基础统计优先使用 SofaScore 赛季文件；没有赛季文件时，用逐场事件统计和比赛事件（incidents）回退。不会把“没有记录”直接写成 0。
4. xG/xA 的优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件统计**。总计行同时保留 `xg_source` / `xa_source`，混合来源时以分号列出。
5. 推进带球（PrgC）/推进传球（PrgP）的优先级为 **FBref > StatsBomb > SofaScore 逐场事件**；SofaScore 事件目前只用于回退推进带球，不用来推算推进传球。
6. 成功过人的优先级为 **SofaScore 赛季文件 > SofaScore 事件**。2014/15 西甲事件流把过人记为 0，因此该组改用 WhoScored 的 `apps_total × dribbles_per_game` 估算，并在 `dribbles_source` 中明确标注；该组不计算过人成功率。
7. `goals_per_xg = goals_xg_window / xg`，`assists_per_xa = assists_xa_window / xa`；`goals_minus_xg = goals_xg_window - xg`，`assists_minus_xa = assists_xa_window - xa`；两个归一化差值分别为 `goals_minus_xg_per_xg = (goals_xg_window - xg) / xg` 和 `assists_minus_xa_per_xa = (assists_xa_window - xa) / xa`。分子只取与 xG/xA 同一批有覆盖的比赛；分母为 0 时留空。`*_per90` 的分母是对应的分钟数（`xg_minutes`、`xa_minutes` 或总分钟数）；使用前先看 `*_coverage`。
8. `scope` 字段为 `2014_present`。
9. **强队**：`top4_scope` 为 `league` 或 `champions_league`；`is_top4_opponent` 表示对手是否属于该联赛该赛季前四（欧冠限五大联赛对手）。`top4_status` 区分 `top4`、`not_top4`、`not_big_five`、`not_applicable`。`top4_provisional` 标记用未完成赛季当前榜代替最终榜的比赛。强队每 90 的分母为 `minutes`；`xg_event_per90`、`xa_event_per90`、`progressive_carries_event_per90` 只除以各自有覆盖的分钟，字段 `xg_event_matches`、`xa_event_matches`、`progressive_event_matches` 记录覆盖场次。强队 xG/xA 不等同于主表的 xG/xA 选择。
10. **关键球**：`key_goals = equalizing_goals + go_ahead_goals`，`key_goals_broad = goals_while_trailing + goals_while_tied`。`key_goals_per90 = key_goals / key_goal_minutes * 90`，`key_goal_share = key_goals / key_goal_evaluated_goals`；广义对应字段同理。`key_goal_status = ok` 表示时间线进球数和 SofaScore 一致且已评估；`no_goals` 表示该场球员无进球，可在时间线缺失时仍判定为 0；`goals_missing` 或缺时间线不进入分母；`timeline_goal_count_mismatch` 不进入关键球分母。点球大战的进球不计入关键球。
11. 强队的 `top4_status` 覆盖所有 1,189 场；关键球的评估覆盖与缺口见下一节。`career_totals.csv` 中的关键球列与 `career_key_goal_totals.csv` 对应行一致。

## 覆盖与限制

- **xG/xA**：梅西总计覆盖 429/598 场（71.74%），C罗 372/591 场（62.94%）。欧冠缺口最大：梅西仅 2022/23 的 7 场有 xG/xA，C罗欧冠为空；世界杯两人都缺 2014 年；国家队其他比赛合计覆盖梅西 7/99 场、C罗 19/108 场（主要来自 2024 美洲杯、2020/2024 欧洲杯、2024/25 及 2026/27 欧国联和 2026 友谊赛）。
- **推进带球/推进传球**：联赛主要依赖 FBref 的 2017/18–2022/23 和 StatsBomb 的 2015/16，2014/15、2016/17 联赛无推进传球来源；欧冠没有可用推进来源。国家队部分主要来自 StatsBomb 覆盖的欧洲杯/美洲杯。
- **2014/15 西甲**：SofaScore 赛季文件中射门等字段缺失，事件流的 totalShots 全是占位 0，故 `shots` 留空而不报告 0；成功过人用 WhoScored 估算。
- **逐场日志**：少数国家队友谊赛/早年预选赛缺少 SofaScore 事件统计，逐场分钟、进球、助攻可能留空；赛事-赛季总计在存在赛季文件时仍完整。`career_coverage.csv` 的 `notes` 会标出“event stats only x/y matches”等问题。
- **强队覆盖**：强队 xG/xA 使用 SofaScore 逐场事件，覆盖远低于球员总计。当前强队 xG/xA 覆盖为：梅西欧冠 2/47、梅西联赛 16/61、C罗欧冠 0/39、C罗联赛 11/70；推进带球覆盖为 0/47、4/61、0/39、7/70。0 场覆盖不是“0 次”，而是留空；强队进球、助攻、分钟、关键传球等基础字段覆盖更完整。2026/27 当前有 6 场强队比赛使用暂定积分榜，已在 `top4_provisional` 标出。
- **关键球覆盖**：1,189 场中，`ok` 662 场、`no_goals` 512 场、`goals_missing` 14 场、`timeline_goal_count_mismatch` 1 场；14 场缺失和 1 场不匹配没有进入关键球分母。可判定进球为梅西 487/487、C罗 520/521。唯一不匹配是 C罗 2026-10-23 沙特联对 Al-Faisaly：SofaScore 记为进球，但 ESPN `keyEvents` 未列出该球员，故该场该球排除。
- **ESPN 接口限制**：ESPN 只用于最终积分榜和进球时间线，不提供 xG/xA 模型。点球大战时 SofaScore 的比赛比分可能含点球、ESPN 使用常规/加时比分；`timeline_score_matches` 会标为 0，但这不影响按时间线判定常规/加时的扳平、反超球。
- **模型口径**：Understat、StatsBomb、SofaScore、FBref 使用不同的射门/助攻期望模型，数值不能直接混算；`career_totals.csv` 的 `xg_source` / `xa_source` 记录每一行实际采用的来源，详见下方“供应商 xG/xA 数值比较”。强队表的 `xg_event` / `xa_event` 是 SofaScore 事件模型，与主表选源也不是同一套数值。
- 数据源发布时间晚于最新比赛；当前截止日期以 `career_totals.csv` 的 `last_match_date` 为准。

## 复现

需要 Python 3.12、`pandas`、`requests`，以及本机的外部 SofaScore 原始抓取目录 `D:/足球/sofascore_data`（需要真实的 events / event_stats / seasons JSON）。该目录不在仓库内，脚本中的 `SOFA_BASE` 如移动了位置需要同步修改。

扩展脚本通过 ESPN 公开接口读取赛季积分榜和比赛进球时间线，并缓存到 `D:/足球/espn_cache`。缓存完整时不需要联网；删除缓存后重跑需要可访问 ESPN 接口。ESPN 仅用于强队排名和关键球，不参与 xG/xA 主表选源。

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\build_career_2014_present.py
..\.venv\Scripts\python.exe src\build_career_extended.py
..\.venv\Scripts\python.exe src\validate_career_2014_present.py
..\.venv\Scripts\python.exe src\validate_career_extended.py
..\.venv\Scripts\python.exe src\build_four_source_clean.py
..\.venv\Scripts\python.exe src\validate_four_source_clean.py
```

验证脚本会检查：2014 起的时间边界、球员/类别范围、重复键、逐场与分组场次、总计加总、覆盖比例、来源标记、xG/xA 比率和 `(G-xG)/xG`、`(A-xA)/xA` 一致率；扩展验证还检查强队排名/标记/汇总、关键球状态/总计/每 90/占比，以及 `career_totals.csv` 与关键球表的对应关系。两个脚本成功输出的最后一行都是 `VALIDATION PASSED`。

四源清洗表的构建只读取仓库中的提取文件与本机保存的 SofaScore 赛季 JSON，不依赖在线接口。验证脚本检查 2014 年边界、玩家标识、赛季/起始年、重复键、manifest 行数、SofaScore 缓存去重行数，并把清洗表中数值与 `career_group_totals.csv` 的 77 个重叠球员-赛事-赛季组进行交叉核对（空值不参与比较）。

独立的 xG 射门模型使用另一套命令，原始事件数据不进入 Git；默认路径与下文“xG 射门模型与结果数据”一致。

```powershell
..\.venv\Scripts\python.exe src\download_data.py
..\.venv\Scripts\python.exe src\build_dataset.py
..\.venv\Scripts\python.exe src\train_xg.py
..\.venv\Scripts\python.exe src\validate_xg_model.py
```

## 数据来源与用途

| 来源 | 在本数据中的用途 | 覆盖或规模 | 模型与口径 |
|---|---|---|---|
| [SofaScore](https://www.sofascore.com/) | 逐场比赛、赛季统计、事件；无 Understat/StatsBomb 时回退 xG/xA；强队事件 xG/xA/推进 | 1,189 场；赛季文件和逐场事件统计 | 赛季文件优先，事件统计用于补充；xG/xA 并非每季都有 |
| [ESPN](https://www.espn.com/soccer/) | 赛季最终积分榜、比赛进球时间线（`keyEvents`） | 2014–2026 各赛季积分榜；1,189 场匹配比赛的时间线 | 公开 API；只用于强队判定和关键球，不提供 xG/xA |
| [Understat](https://understat.com/) | 联赛 xG/xA 主来源；xGChain、xGBuildup | 19 个球员-赛季（2014/15–2022/23 五大联赛） | Understat 自有射门期望模型 |
| [StatsBomb](https://statsbomb.com/) / [Open Data](https://github.com/statsbomb/open-data) | xG/xA 主来源之一；推进带球和推进传球 | 103 条逐场记录（2015/16 西甲、2018/2022 世界杯、欧洲杯、美洲杯等） | StatsBomb 事件模型 |
| [FBref](https://fbref.com/) | 联赛 PrgC、PrgP、带球尝试/成功 | 13 个球员-赛季（2017/18–2022/23） | 提供 Expected xG/xA，但仅用于下方供应商 xG/xA 比较，不进入主表 xG/xA 选择 |
| [WhoScored](https://www.whoscored.com/) | 2014/15 西甲成功过人估算 | 2 个球员-赛季 | `apps_total × dribbles_per_game`，已在来源列标注 |

xG/xA 主表的来源优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件**；同一行的 xG/xA 可能来自不同来源（例如 xG 有覆盖而 xA 无覆盖时），所以 `xg_source` 和 `xa_source` 分别保留。原始 SofaScore JSON 不进入仓库，复现时将本机抓取目录放在 `D:/足球/sofascore_data`。

## 供应商 xG/xA 数值比较

下面是多个来源对同一批球员/赛事都有数值时的对比。差异列按“A / B − 1”计算，正数表示 A 更高；它说明各站模型并不能互相替代，不代表其中一方有数据错误。

| 共同样本 | 对比（A vs B） | xG A | xG B | xG 差异 | xA A | xA B | xA 差异 |
|---|---|---:|---:|---:|---:|---:|---:|
| 2015/16 西甲，梅西+C罗（69 场） | Understat vs StatsBomb | 62.69 | 53.23 | +17.8% | 24.48 | 17.21 | +42.2% |
| 2017/18–2022/23 五大联赛（13 个球员-赛季） | Understat vs FBref | 259.17 | 241.40 | +7.4% | 107.78 | 99.50 | +8.3% |
| 2022 世界杯，梅西（7 场） | StatsBomb vs SofaScore | 6.03 | 6.62 | -8.9% | 2.45 | 1.89 | +29.6% |
| 2022/23 法甲，梅西（32 场） | Understat vs SofaScore | 17.66 | 15.49 | +14.0% | 15.24 | 16.23 | -6.1% |

比较样本只取各方都有值的赛事/赛季；FBref 的 Expected xG/xA 在源文件里保留 1 位小数。不同来源的射门、点球、助攻判定和模型版本不完全一致，因此主表按优先级只选一个来源，既不会把多来源 xG 相加，也不会用某来源的比例去换算另一来源。强队表的 `xg_event` / `xa_event` 只采用 SofaScore 事件模型，用于强队拆分，不与上表其他来源混算；关键球只使用进球时间线，不涉及 xG 模型。

## xG 射门模型与结果数据

这是一个基于 StatsBomb Open Data 的独立赛事级 xG 模型：输入一次射门的位置、防守人、门将和射门方式等特征，估计该次射门转化为进球的概率。模型结果用于本节的评估与逐射门预测，**不替换也不改变上面球员生涯表中的 xG/xA**；主表仍按 Understat、StatsBomb、SofaScore 的选源优先级取值。

### 数据范围

样本来自 10 个完整男子成年赛事，共 **1,569 场、39,783 次射门、4,042 个进球**：

| 赛季 / 赛事 | 比赛 | 射门 | 进球 | 本项目模型 log loss | StatsBomb xG log loss |
|---|---:|---:|---:|---:|---:|
| 2015/16 西甲 | 380 | 9,168 | 1,014 | 0.2565 | 0.2593 |
| 2015/16 英超 | 380 | 9,908 | 988 | 0.2499 | 0.2550 |
| 2015/16 意甲 | 380 | 9,998 | 951 | 0.2297 | 0.2337 |
| 2021/22 印度超级联赛 | 115 | 3,087 | 341 | 0.2785 | 0.2927 |
| 2018 世界杯 | 64 | 1,667 | 157 | 0.2394 | 0.2428 |
| 2022 世界杯（留出测试） | 64 | 1,453 | 169 | 0.2635 | 0.2715 |
| 2020 欧洲杯 | 51 | 1,251 | 131 | 0.2660 | 0.2590 |
| 2024 欧洲杯 | 51 | 1,316 | 107 | 0.2244 | 0.2282 |
| 2024 美洲杯 | 32 | 751 | 69 | 0.2495 | 0.2474 |
| 2023 非洲杯 | 52 | 1,184 | 115 | 0.2352 | 0.2485 |
| **合计** | **1,569** | **39,783** | **4,042** | — | — |

表中除 2022 世界杯外，模型 log loss 都是训练池的 5 折交叉验证 out-of-fold 预测；2022 世界杯是完全留出测试。StatsBomb xG 是外部供应商基线，不是本项目训练出的模型。分类汇总为：联赛（完整赛季）32,161 次射门，模型 0.2482 / StatsBomb 0.2532；世界杯（2018+2022）3,120 次，0.2506 / 0.2562；国家队其他比赛 4,502 次，0.2430 / 0.2453；全部数据总体 39,783 次，0.2478 / 0.2525。14 个明细与汇总范围中，本项目模型的 log loss 有 12 个更低，例外是 2020 欧洲杯和 2024 美洲杯；完整数字见 [`results/model_metrics_by_scope.csv`](results/model_metrics_by_scope.csv)。

### 训练与验证设计

- **训练池**：`data/model/selected_matches.json` 中除 2022 世界杯外的全部完整赛事，共 1,505 场、38,330 次射门。
- **留出测试**：2022 世界杯完整 64 场、1,453 次射门，不参与模型拟合或选模。它是“整届赛事留出”，不是随机射门切分；训练池也包含 2024 欧洲杯等晚于 2022 年的赛事，因此不能称作严格按时间向前的外推测试。
- **交叉验证**：训练池按 `match_id` 分组做 5 折 `GroupKFold`，同一场比赛的所有射门只出现在同一折，避免同场射门同时进入训练和验证。
- **比较的模型**：逻辑回归、随机森林、直方梯度提升、先验进球率基准；另外报告 StatsBomb 供应商 xG。模型选择的唯一标准是训练池 5 折 CV 的平均 log loss 最低，选中 **逻辑回归（Logistic Regression）**。
- **特征**：共 20 个，包括射门距离、角度、横向位置，定格帧中的防守人/队友/门将位置与数量，受压、一脚射门、折射、单刀、争顶、空门、带球后射门等标志，以及射门类型、身体部位和技术动作（`shot_type`、`body_part`、`technique`）。完整特征名、预处理和超参数见 `src/train_xg.py` 与 `results/model_selection.json`。
- **逐射门预测口径**：训练池中的每场使用未见过该场的 out-of-fold 预测，2022 世界杯使用留出模型预测；因此汇总预测没有让某场比赛的模型在拟合时看过本场。`data/model/processed/shots_with_xg.csv` 同时保存所有候选模型的逐射门预测和最终采用的 `xg_best`。
- **指标**：log loss、Brier 分数和 ECE 越低越好，AUC 越高越好。`results/test_metric_confidence_intervals.csv` 给出留出集 2,000 次 bootstrap 的 95% 区间；列出的区间有重叠，不能把测试集上的小差距当成已证明的显著优势。

### 模型比较

| 模型 | CV log loss | CV Brier | CV AUC | CV ECE | 2022 世界杯 log loss | Brier | AUC | ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **逻辑回归（选中）** | **0.2472** | 0.0702 | 0.8314 | 0.0047 | **0.2635** | 0.0764 | 0.8479 | 0.0164 |
| 随机森林 | 0.2493 | 0.0708 | 0.8288 | 0.0067 | 0.2683 | 0.0767 | 0.8316 | 0.0140 |
| 直方梯度提升 | 0.2503 | 0.0709 | 0.8277 | 0.0091 | 0.2657 | 0.0763 | 0.8382 | 0.0304 |
| 先验进球率基准 | 0.3275 | 0.0909 | 0.4818 | 0.0073 | 0.3607 | 0.1030 | 0.5000 | 0.0153 |
| StatsBomb xG（外部基线） | — | — | — | — | 0.2715 | 0.0781 | 0.8299 | 0.0131 |

在本留出测试集上，选中的逻辑回归 log loss 为 0.2635、Brier 为 0.0764、AUC 为 0.8479；StatsBomb 外部 xG 分别为 0.2715、0.0781、0.8299。即该项目模型的 log loss、Brier 和 AUC 略好，但 ECE 更高（0.0164 对 0.0131）。两者 log loss 的 bootstrap 95% 区间分别为 0.2323–0.2930 和 0.2398–0.3029，相互重叠；在 2020 欧洲杯和 2024 美洲杯上，供应商 xG 的 log loss 也更低。这里只能表述为“在本样本与本次切分下的比较”，不能外推成模型普遍优于供应商。

模型在留出集上的排列重要性（log loss 下降量）前五项是：射门距离 0.0845、门将横向位置 `ff_gk_x` 0.0208、身体部位 0.0164、射门角度 0.0156、射门类型 0.0117；它是相关性解释，不是因果效应。排列重要性、校准曲线与比较图均以 2022 世界杯留出集为依据。

### 结果文件

| 文件 | 内容 |
|---|---|
| [`results/model_metrics.csv`](results/model_metrics.csv) | 各模型整体 CV 与 2022 世界杯留出指标、模型说明 |
| [`results/model_selection.json`](results/model_selection.json) | 选中模型、评估设计、样本量、20 个特征名 |
| [`results/model_metrics_by_scope.csv`](results/model_metrics_by_scope.csv) | 10 个赛事及联赛/世界杯/国家队其他/总体的模型与供应商 xG 指标 |
| [`results/test_predictions.csv`](results/test_predictions.csv) | 2022 世界杯 1,453 次射门的实际进球、StatsBomb xG、四个本项目模型的预测 |
| [`results/test_metric_confidence_intervals.csv`](results/test_metric_confidence_intervals.csv) | 留出集 log loss、Brier 的 bootstrap 95% 区间 |
| [`results/calibration.csv`](results/calibration.csv) | 测试集预测概率分箱与实际进球率的校准表 |
| [`results/feature_importance.csv`](results/feature_importance.csv) | 20 个特征的留出集排列重要性与标准差 |
| `data/model/processed/shots_with_xg.csv` | 本地生成的逐射门总表：原始射门字段 + 各候选模型预测 + `xg_best`；`raw/`、`processed/` 由 `.gitignore` 排除，运行下方命令生成 |
| `data/model/processed/matches.csv`、`shots.csv`、`player_match_stats.csv` | 本地生成的 1,569 场、39,783 次射门、44,665 条球员-比赛统计；字段与来源见 [`data/model/README.md`](data/model/README.md) |

四张结果图保存在 `figures/`：`model_comparison.png`（测试集 log loss 与 Brier）、`calibration.png`（校准曲线）、`feature_importance.png`（排列重要性）、`season_xg_comparison.png`（各赛事与类别对比）。

### 复现与限制

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\download_data.py
..\.venv\Scripts\python.exe src\build_dataset.py
..\.venv\Scripts\python.exe src\train_xg.py
..\.venv\Scripts\python.exe src\validate_xg_model.py
```

前三步分别把 StatsBomb Open Data 的完整赛事事件/阵容下载到 `data/model/raw/`、在本地生成 `data/model/processed/`、训练并在 `results/` 与 `figures/` 写出全部结果；最后一步核对计数、日期边界、切分、指标、模型选择和输出文件。下载步骤依赖公开的 StatsBomb Open Data，原始事件体积较大，未纳入版本控制。

该模型只使用 StatsBomb 事件中的射门与定格帧信息；没有使用追踪数据、门将历史、比赛状态或球员能力，不能代表“真实客观 xG”。它是对历史 StatsBomb 数据的独立复现式比较：与供应商 xG 并非等预算、等信息的对照，2022 世界杯也不是时间上最晚的赛事。不同赛事、年份与数据质量下指标会波动，见上文的分赛事表。
