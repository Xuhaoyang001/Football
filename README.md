# 足球高阶数据：梅西 / C罗生涯统计与 xG 射门模型

数据快照截至 **2026-12-25**，只保留已经完整结束的赛事-赛季；球员比赛范围为 **2014-03-05 至 2026-11-28**。文件包含逐场日志、赛事-赛季分组汇总、总计和来源覆盖表。

- 每名球员 2014 至今：梅西 **594 场**、C罗 **573 场**。
- 按 **联赛 / 欧冠 / 世界杯 / 国家队其他比赛** 四类累计，不分赛季；另有“国家队合计”和“全部赛事”合计行。
- 保留逐场日志、赛事-赛季分组汇总、总计、来源覆盖表。
- 另含 **联赛前四（强队）** 拆分和 **关键球** 拆分；两者都提供每 90 分钟、占比与覆盖，避免只比较总数。
- 缺少数据的字段留空，不用 0 代替；xG/xA 等合计值只具有“有覆盖场次”的含义，覆盖情况见 `xg_matches`、`xa_matches` 和 `*_coverage`。

**完整赛季口径**：`career_*` 主表、强队表、关键球表和四源清洗表都以 2026-12-25 为快照，只保留当时已经结束的赛事-赛季。足球赛季跨年，或某国联赛/杯赛在自然年内开始和结束，所以不能只看比赛日期的年份。截至快照日仍未结束的四组生涯记录已整组剔除：梅西的 2026 国际友谊赛、C罗的沙特联 2026/27、欧国联 2026/27 和 2026 国际友谊赛（共 22 场）；2025/26 俱乐部赛季、2026 世界杯等已完整结束的赛事保留，梅西的 MLS 2026 在 MLS Cup 于 12 月 18 日结束后也确认保留。四源清洗表按自己的来源赛季结构独立应用同一规则，剔除五行：梅西的俱乐部友谊赛 2026，以及 C罗的沙特联 2026/27、欧国联 2026/27、亚冠精英联赛 2026/27 和沙特超级杯 2026/27。因此本页强队表全部使用赛季最终积分榜，`top4_provisional` 字段保留但本快照全部为 0。xG 模型也只用完整样本，其更严格的赛制完整性检查见下文。

仓库还包含两套独立的 **xG 射门模型**：**扩展跨来源模型**覆盖 5 大联赛 46 个完整赛季与 6 个完整国家队赛事（2018、2022 世界杯及 2020、2024 欧洲杯、2024 美洲杯、2023 非洲杯），使用 427,333 次非乌龙射门；**原始 StatsBomb 基准模型**保留 10 个完整赛事、39,783 次射门的评估。两套模型均不改变本页球员汇总表的供应商 xG/xA 选源，覆盖、来源、模型比较与结果文件见下文 [xG 射门模型与结果数据](#xg-射门模型与结果数据)。

## 核心结果

xG/xA 为覆盖场次的合计，括号内为“有该指标场次 / 总场次”。`G-xG / xG` 与 `A-xA / xA` 同样只使用覆盖窗口：例如 `G-xG / xG = (goals_xg_window - xg) / xg`。不同供应商的 xG 模型不完全等价，跨来源合计请结合来源列阅读。

| 球员 | 赛事 | 场次 | 进球 | 助攻 | G-xG / xG | A-xA / xA | xG（覆盖场次） | xA（覆盖场次） |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 梅西 | 联赛 | 396 | 336 | 179 | +18.4% | +2.9% | 283.73（396/396） | 170.10（396/396） |
| 梅西 | 欧冠 | 77 | 62 | 22 | +51.5% | +111.9% | 2.64（7/77） | 1.89（7/77） |
| 梅西 | 世界杯 | 26 | 20 | 10 | +21.3% | +8.5% | 13.19（19/26） | 7.37（19/26） |
| 梅西 | 国家队其他比赛 | 95 | 66 | 33 | -51.2% | -53.3% | 2.05（5/95） | 2.14（5/95） |
| 梅西 | 国家队合计 | 121 | 86 | 43 | +11.5% | -5.4% | 15.24（24/121） | 9.52（24/121） |
| 梅西 | 全部赛事 | 594 | 484 | 244 | +18.4% | +3.6% | 301.61（427/594） | 181.50（427/594） |
| C罗 | 联赛 | 371 | 336 | 76 | +9.8% | +12.8% | 261.50（324/371） | 54.97（324/371） |
| C罗 | 欧冠 | 80 | 73 | 19 | — | — | — | — |
| C罗 | 世界杯 | 17 | 9 | 1 | +0.8% | -100.0% | 7.94（14/17） | 0.57（14/17） |
| C罗 | 国家队其他比赛 | 105 | 90 | 16 | +64.5% | +19.2% | 7.90（18/105） | 2.52（18/105） |
| C罗 | 国家队合计 | 122 | 99 | 17 | +32.6% | -2.9% | 15.84（32/122） | 3.09（32/122） |
| C罗 | 全部赛事 | 573 | 508 | 112 | +11.1% | +11.9% | 277.35（356/573） | 58.06（356/573） |

百分比列只对应上面同一窗口内的进球/助攻与 xG/xA；例如梅西欧冠的比率仅基于 7 场有 xG/xA 的比赛，不代表 77 场。`—` 表示该指标没有可用来源，或分母为 0。

### 面对联赛前四（强队）

“强队”按两条规则判定：

- **联赛**：对手是该球员所在联赛、该赛季最终排名前四的球队；
- **欧冠**：对手是其所属五大联赛（英超、西甲、意甲、德甲、法甲）该赛季最终排名前四的球队；非五大联赛对手不纳入。

国家队比赛不适用此拆分。所有行均使用已结束赛季的最终积分榜；`top4_provisional` 字段保留但本快照全部为 0。每 90 分钟的分母是该球员在对应强队子集中的出场分钟，不是全部比赛的分钟。强队 xG/xA 取 SofaScore 逐场事件统计，和主表按 Understat/StatsBomb 优先级选出的 xG/xA 是两套口径，不能相加；事件覆盖有限，括号内为“有该字段的场次 / 强队场次”，`—` 表示没有覆盖。

| 球员 | 类别 | 场次 | 分钟 | 进球/90 | 助攻/90 | xG/90（覆盖） | xA/90（覆盖） | 推进带球/90（覆盖） | 关键传球/90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 梅西 | 联赛强队 | 61 | 5,221 | 0.552 | 0.293 | 0.611（16/61） | 0.350（16/61） | 7.000（4/61） | 2.086 |
| 梅西 | 欧冠强队 | 47 | 4,052 | 0.666 | 0.244 | 0.282（2/47） | 0.160（2/47） | —（0/47） | 2.266 |
| C罗 | 联赛强队 | 68 | 5,775 | 0.623 | 0.078 | 0.408（9/68） | 0.094（9/68） | 0.828（5/68） | 0.795 |
| C罗 | 欧冠强队 | 39 | 3,507 | 0.796 | 0.154 | —（0/39） | —（0/39） | —（0/39） | 1.411 |

合计 215 场强队比赛。`career_strong_totals.csv` 还保留进球、助攻、xG、xA、推进带球、射门、关键传球、重大机会创造、成功过人、传球与成功率等总计及每 90 数值；`career_strong_group_totals.csv` 按赛季/赛事拆开，便于检查覆盖来自哪些赛季。当前覆盖的分布和缺口见下文“覆盖与限制”。梅西联赛强队的推进带球覆盖来自已确认完赛并保留的 2026 MLS，共 4/61 场；0 场覆盖仍表示没有可用记录，不是“0 次”。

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
| 梅西 | 国家队其他比赛 | 66 | 3 | 20 | 23 | 0.329 | 34.8% | 24 | 36.4% | 66/66 |
| 梅西 | 国家队合计 | 86 | 4 | 33 | 37 | 0.380 | 43.0% | 38 | 44.2% | 86/86 |
| 梅西 | 全部赛事 | 484 | 47 | 169 | 216 | 0.398 | 44.6% | 227 | 46.9% | 484/484 |
| C罗 | 联赛 | 336 | 29 | 139 | 168 | 0.476 | 50.0% | 173 | 51.5% | 336/336 |
| C罗 | 欧冠 | 73 | 14 | 30 | 44 | 0.551 | 60.3% | 46 | 63.0% | 73/73 |
| C罗 | 世界杯 | 9 | 2 | 6 | 8 | 0.529 | 88.9% | 8 | 88.9% | 9/9 |
| C罗 | 国家队其他比赛 | 90 | 8 | 36 | 44 | 0.518 | 48.9% | 45 | 50.0% | 90/90 |
| C罗 | 国家队合计 | 99 | 10 | 42 | 52 | 0.520 | 52.5% | 53 | 53.5% | 99/99 |
| C罗 | 全部赛事 | 508 | 53 | 211 | 264 | 0.495 | 52.0% | 272 | 53.5% | 508/508 |

## 数据文件

| 文件 | 行数 | 内容 |
|---|---:|---|
| [data/processed/career_totals.csv](data/processed/career_totals.csv) | 12 | 球员 × 六种口径的总计与比率，含关键球列 |
| [data/processed/career_group_totals.csv](data/processed/career_group_totals.csv) | 93 | 球员 × 赛事 × 赛季分组，仅保留完整赛季，便于自行筛选 |
| [data/processed/career_match_log.csv](data/processed/career_match_log.csv) | 1,167 | 逐场比赛日志，含对手、比分、分钟、进球、助攻、强队标记、关键球判定及可用高阶字段 |
| [data/processed/career_coverage.csv](data/processed/career_coverage.csv) | 93 | 每个完整赛季分组的来源、事件覆盖场次与缺失说明 |
| [data/processed/career_strong_totals.csv](data/processed/career_strong_totals.csv) | 4 | 球员 × 联赛/欧冠强队的场次、分钟、总计与每 90 数值 |
| [data/processed/career_strong_group_totals.csv](data/processed/career_strong_group_totals.csv) | 43 | 强队数据的赛季/赛事分组，便于核对覆盖 |
| [data/processed/career_key_goal_totals.csv](data/processed/career_key_goal_totals.csv) | 12 | 球员 × 六种口径的关键球总计、每 90、占比与覆盖 |
| [data/processed/career_key_goal_group_totals.csv](data/processed/career_key_goal_group_totals.csv) | 93 | 关键球的赛季/赛事分组，便于核对覆盖 |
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

`data/clean/` 是按来源分别整理的可直接分析的表。它们与上面的生涯汇总表分开存放：生涯表按四类赛事汇总，清洗表则保留来源原始赛季结构，包含 2014 年以来已完整结束的赛事-赛季。和主表一样，未完整结束的赛季不进入本目录。

| 清洗文件 | 行数 | 覆盖 | 主要内容 |
|---|---:|---|---|
| [sofascore_player_seasons.csv](data/clean/sofascore_player_seasons.csv) | 136 | 2014–2026 已结束赛季 | 完整赛季的 SofaScore 球员赛季：出场、分钟、进球、助攻、射门、关键传球、xG/xA、传球、过人、评分等 |
| [understat_player_seasons.csv](data/clean/understat_player_seasons.csv) | 19 | 2014/15–2022/23 | 五大联赛赛季：进球、助攻、射门、关键传球、xG/xA、xGChain、xGBuildup |
| [fbref_player_seasons.csv](data/clean/fbref_player_seasons.csv) | 13 | 2017/18–2022/23 | 五大联赛赛季：PrgC、PrgP、带球与推进距离、Take-Ons、Expected xG/xA 等 |
| [whoscored_player_seasons.csv](data/clean/whoscored_player_seasons.csv) | 10 | 2014/15–2018/19 | 五大联赛赛季：出场、分钟、进球、助攻、场均射门/关键传球/过人/评分等 |

清洗规则、字段和覆盖边界见 [data/README.md](data/README.md#clean-四源清洗表) 与 [manifest](data/clean/manifest.json)。SofaScore 表的 `in_career_scope=True` 是生涯主表使用的四类赛事范围；其余行为国内杯赛、友谊赛等已完整结束的赛季。缺失统计保持空值；SofaScore 原始 142 条缓存快照先去重 1 条，再剔除 5 个未完整结束的赛事-赛季，得到 136 行；相同球员/赛事/赛季/球队的多个缓存快照只保留统计更完整的一条。FBref 回源文件的 `season_start` 格式有误（如 `2017/18` 对应 `1717`、`2018/19` 对应 `1818`），清洗时统一按 `season` 重新计算。

本次四站的在线访问状态（2026-12-24）：Understat 首页为维护占位页；FBref 为 Cloudflare 人机验证；WhoScored 有 Cloudflare 挑战或间歇性访问；SofaScore 球员页曾可打开，但数据接口返回 403，页面只含近期摘要。清洗表因此基于已保存的四源快照/提取，不声称是当天重新抓取的完整数据；具体状态记录在 manifest 中。

## 统计口径

1. 只保留 `2014-01-01` 之后开球、且 SofaScore 状态为已结束的比赛。国家队从 2014 年自然年起；俱乐部以 **2014/15 赛季** 作为第一个完整赛季，因此不包含 2014 年 1–5 月的 2013/14 赛季联赛/欧冠尾部。此外，所有明细、分组、清洗表都只保留快照日 **2026-12-25** 已完整结束的赛事-赛季；未结束赛季整组剔除，规则见开头“完整赛季口径”。
2. 四类赛事按 2014 年至今连续累计；分组表仍保留赛季，方便回查。
3. 基础统计优先使用 SofaScore 赛季文件；没有赛季文件时，用逐场事件统计和比赛事件（incidents）回退。不会把“没有记录”直接写成 0。
4. xG/xA 的优先级为 **Understat > StatsBomb > SofaScore 赛季文件 > SofaScore 逐场事件统计**。总计行同时保留 `xg_source` / `xa_source`，混合来源时以分号列出。
5. 推进带球（PrgC）/推进传球（PrgP）的优先级为 **FBref > StatsBomb > SofaScore 逐场事件**；SofaScore 事件目前只用于回退推进带球，不用来推算推进传球。
6. 成功过人的优先级为 **SofaScore 赛季文件 > SofaScore 事件**。2014/15 西甲事件流把过人记为 0，因此该组改用 WhoScored 的 `apps_total × dribbles_per_game` 估算，并在 `dribbles_source` 中明确标注；该组不计算过人成功率。
7. `goals_per_xg = goals_xg_window / xg`，`assists_per_xa = assists_xa_window / xa`；`goals_minus_xg = goals_xg_window - xg`，`assists_minus_xa = assists_xa_window - xa`；两个归一化差值分别为 `goals_minus_xg_per_xg = (goals_xg_window - xg) / xg` 和 `assists_minus_xa_per_xa = (assists_xa_window - xa) / xa`。分子只取与 xG/xA 同一批有覆盖的比赛；分母为 0 时留空。`*_per90` 的分母是对应的分钟数（`xg_minutes`、`xa_minutes` 或总分钟数）；使用前先看 `*_coverage`。
8. `scope` 字段为 `2014_present`。
9. **强队**：`top4_scope` 为 `league` 或 `champions_league`；`is_top4_opponent` 表示对手是否属于该联赛该赛季前四（欧冠限五大联赛对手）。`top4_status` 区分 `top4`、`not_top4`、`not_big_five`、`not_applicable`。所有行均使用已结束赛季的最终积分榜；`top4_provisional` 字段保留但本快照全部为 0。强队每 90 的分母为 `minutes`；`xg_event_per90`、`xa_event_per90`、`progressive_carries_event_per90` 只除以各自有覆盖的分钟，字段 `xg_event_matches`、`xa_event_matches`、`progressive_carries_event_matches` 记录覆盖场次。强队 xG/xA 不等同于主表的 xG/xA 选择。
10. **关键球**：`key_goals = equalizing_goals + go_ahead_goals`，`key_goals_broad = goals_while_trailing + goals_while_tied`。`key_goals_per90 = key_goals / key_goal_minutes * 90`，`key_goal_share = key_goals / key_goal_evaluated_goals`；广义对应字段同理。`key_goal_status = ok` 表示时间线进球数和 SofaScore 一致且已评估；`no_goals` 表示该场球员无进球，可在时间线缺失时仍判定为 0；`goals_missing` 或缺时间线不进入分母；`timeline_goal_count_mismatch` 不进入关键球分母。点球大战的进球不计入关键球。
11. 强队的 `top4_status` 覆盖所有 1,167 场；关键球的评估覆盖与缺口见下一节。`career_totals.csv` 中的关键球列与 `career_key_goal_totals.csv` 对应行一致。

## 覆盖与限制

- **xG/xA**：梅西总计覆盖 427/594 场（71.89%），C罗 356/573 场（62.13%）。欧冠缺口最大：梅西仅 2022/23 的 7 场有 xG/xA，C罗欧冠为空；世界杯两人都缺 2014 年；国家队其他比赛覆盖为梅西 5/95 场（2024 美洲杯，StatsBomb）、C罗 18/105 场（2020、2024 欧洲杯来自 StatsBomb，2024/25 欧国联来自 SofaScore 赛季文件）。
- **推进带球/推进传球**：联赛主要依赖 FBref 的 2017/18–2022/23 和 StatsBomb 的 2015/16，2014/15、2016/17 联赛无推进传球来源；欧冠没有可用推进来源。国家队部分主要来自 StatsBomb 覆盖的欧洲杯/美洲杯。
- **2014/15 西甲**：SofaScore 赛季文件中射门等字段缺失，事件流的 totalShots 全是占位 0，故 `shots` 留空而不报告 0；成功过人用 WhoScored 估算。
- **逐场日志**：少数国家队友谊赛/早年预选赛缺少 SofaScore 事件统计，逐场分钟、进球、助攻可能留空；赛事-赛季总计在存在赛季文件时仍完整。`career_coverage.csv` 的 `notes` 会标出“event stats only x/y matches”等问题。
- **强队覆盖**：强队 xG/xA 使用 SofaScore 逐场事件，覆盖远低于球员总计。当前强队 xG/xA 覆盖为：梅西欧冠 2/47、梅西联赛 16/61、C罗欧冠 0/39、C罗联赛 9/68；推进带球覆盖为 0/47、4/61、0/39、5/68。0 场覆盖不是“0 次”，而是留空；强队进球、助攻、分钟、关键传球等基础字段覆盖更完整。所有行均为已结束赛季的最终积分榜，`top4_provisional` 全为 0。
- **关键球覆盖**：1,167 场中，`ok` 650 场、`no_goals` 503 场、`goals_missing` 14 场；可评估场次合计 1,153，无进球时间线数量不匹配。14 场缺失没有进入关键球分母：梅西 9 场（2015 美洲杯 4 场、2016 世预赛 1 场、2017–2019 友谊赛 3 场、2023 MLS 1 场），C罗 5 场（2015–2021 年间 5 场国家队比赛）。在这 1,153 场可评估比赛中，可判定进球为梅西 484/484、C罗 508/508；逐场可用 `career_match_log.csv` 的 `key_goal_status`、`date`、`tournament` 筛选 14 场缺失记录。
- **ESPN 接口限制**：ESPN 只用于最终积分榜和进球时间线，不提供 xG/xA 模型。点球大战时 SofaScore 的比赛比分可能含点球、ESPN 使用常规/加时比分；`timeline_score_matches` 会标为 0，但这不影响按时间线判定常规/加时的扳平、反超球。
- **模型口径**：Understat、StatsBomb、SofaScore、FBref 使用不同的射门/助攻期望模型，数值不能直接混算；`career_totals.csv` 的 `xg_source` / `xa_source` 记录每一行实际采用的来源，详见下方“供应商 xG/xA 数值比较”。强队表的 `xg_event` / `xa_event` 是 SofaScore 事件模型，与主表选源也不是同一套数值。
- 数据源发布时间晚于最新比赛；当前截止日期以 `career_totals.csv` 的 `last_match_date` 为准。

## 复现

需要 Python 3.12、`pandas`、`requests`，以及本机的外部 SofaScore 原始抓取目录 `D:/足球/sofascore_data`（需要真实的 events / event_stats / seasons JSON）。该目录不在仓库内，脚本中的 `SOFA_BASE` 如移动了位置需要同步修改。xG 模型还需要 `numpy`、`scikit-learn`、`matplotlib` 和 `curl_cffi`（仅下载 StatsBomb 数据时使用）。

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

验证脚本会检查：2014 起的时间边界、球员/类别范围、重复键、逐场与分组场次、总计加总、覆盖比例、来源标记、xG/xA 比率和 `(G-xG)/xG`、`(A-xA)/xA` 一致率；所有验证脚本都会检查数据只来自完整赛季，不允许进行中的赛事-赛季混入。扩展验证还检查强队排名/标记/汇总、关键球状态/总计/每 90/占比，以及 `career_totals.csv` 与关键球表的对应关系。每个验证脚本成功输出的最后一行都是 `VALIDATION PASSED`。

四源清洗表的构建只读取仓库中的提取文件与本机保存的 SofaScore 赛季 JSON，不依赖在线接口。验证脚本检查 2014 年边界、玩家标识、赛季/起始年、重复键、manifest 行数、完整赛季规则、SofaScore 142→1 条重复缓存→5 个未完整赛季→136 行的账目，并把清洗表中数值与 `career_group_totals.csv` 的 75 个重叠球员-赛事-赛季组进行交叉核对（空值不参与比较）。

扩展跨来源 xG 模型和原始 StatsBomb 基准模型各用一套命令；原始事件、联赛源快照不进入 Git，默认路径与下文“xG 射门模型与结果数据”一致。

```powershell
..\.venv\Scripts\python.exe src\download_extended_xg.py
..\.venv\Scripts\python.exe src\build_extended_xg_dataset.py
..\.venv\Scripts\python.exe src\train_extended_xg.py --rf-trees 300
..\.venv\Scripts\python.exe src\validate_extended_xg.py
```

原始 StatsBomb 10 赛事基准模型：

```powershell
..\.venv\Scripts\python.exe src\download_data.py
..\.venv\Scripts\python.exe src\build_dataset.py
..\.venv\Scripts\python.exe src\train_xg.py
..\.venv\Scripts\python.exe src\validate_xg_model.py
```

## 数据来源与用途

| 来源 | 在本数据中的用途 | 覆盖或规模 | 模型与口径 |
|---|---|---|---|
| [SofaScore](https://www.sofascore.com/) | 逐场比赛、赛季统计、事件；无 Understat/StatsBomb 时回退 xG/xA；强队事件 xG/xA/推进 | 1,167 场（仅完整赛季）；赛季文件和逐场事件统计 | 赛季文件优先，事件统计用于补充；xG/xA 并非每季都有 |
| [ESPN](https://www.espn.com/soccer/) | 已结束赛季的最终积分榜、比赛进球时间线（`keyEvents`） | 完整赛季最终积分榜；1,167 场匹配比赛的时间线 | 公开 API；只用于强队判定和关键球，不提供 xG/xA |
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

这里有两套彼此独立的射门 xG 研究：**扩展跨来源模型**（下文主模型）和保留的 **原始 StatsBomb 基准模型**。两者都用单次射门的位置、身体部位和比赛情形等特征估计进球概率，结果只用于本节及 `results/xg_extended/`、`results/` 中的评估，**不替换、也不改写上面梅西/C罗汇总表里的供应商 xG/xA**；球员主表仍按 Understat、StatsBomb、SofaScore 的选源优先级取值。

| 项目 | 扩展跨来源模型 | 原始 StatsBomb 基准模型 |
|---|---|---|
| 样本 | 5 大联赛 46 个完整赛季 + 6 个完整国家队赛事，共 52 个赛季/赛事 | StatsBomb Open Data 的 10 个完整男子成年赛事 |
| 比赛 / 射门 / 进球 | 16,980 场 / 427,333 射 / 45,756 球 | 1,569 场 / 39,783 射 / 4,042 球 |
| 特征 | 两套源共同可得的 5 个：距离、角度、横向位置、身体部位、比赛情形 | StatsBomb 的 20 个特征（含定格帧中的防守人、门将等信息） |
| 训练 / 测试划分 | 按 `provider + match_id` 分组 5 折；2022 世界杯整届留出 | 按 `match_id` 分组 5 折；2022 世界杯整届留出 |
| 选中模型 | 直方梯度提升（HistGradientBoosting） | 逻辑回归（Logistic Regression） |
| 评估入口 | `results/xg_extended/extended_model_metrics.csv` | `results/model_metrics.csv` |

### 扩展跨来源样本：范围与完整性

联赛部分使用 Understat 的 **46 个完整赛季**：英超、西甲、意甲各 2014/15–2023/24（各 10 季，每季 380 场），德甲 2014/15–2023/24（10 季，每季 306 场），法甲 2017/18–2023/24（6 季）。只保留按赛制打完全部赛程的赛季：**法甲 2019/20 因疫情提前结束，只有 279/380 场，整季剔除**；法甲 2023/24 为 18 队赛制、306/306 场，属于完整赛季并保留。保留的原始表有 **16,666 场、421,077 次射门、45,008 个非乌龙进球和 1,366 个乌龙球**；乌龙球保留在原始表供审计，但不能当作可建模射门，因此建模时排除，得到 **419,711 次、45,008 个进球**。法甲 2018/19 与意甲 2019/20 各缺 1 场，由第二份 Understat 快照补回。逐季场次、射门、实际进球、供应商 xG 合计、快照和完整性见 [`results/xg_extended/extended_league_coverage.csv`](results/xg_extended/extended_league_coverage.csv)。本节扩展 xG 数据集还要求按赛制打完全部场次，并要求国家队赛事的各届目录完整。球员生涯主表、强队表、关键球表和四源清洗表同样按快照日 2026-12-25 只保留已完整结束的赛事-赛季；其中梅西的 MLS 2026 在 MLS Cup 于 12 月 18 日结束后被确认保留，完整赛季规则贯穿整个仓库。

国家队部分只纳入 **6 个覆盖完整的男子成年赛事**，共 **314 场、7,622 次射门、748 个进球**：

| 赛事 | 赛季 | 场次 | 射门 | 进球 |
|---|---|---:|---:|---:|
| 世界杯 | 2018 | 64 | 1,667 | 157 |
| 世界杯 | 2022（留出） | 64 | 1,453 | 169 |
| 欧洲杯 | 2020 | 51 | 1,251 | 131 |
| 欧洲杯 | 2024 | 51 | 1,316 | 107 |
| 美洲杯 | 2024 | 32 | 751 | 69 |
| 非洲杯 | 2023 | 52 | 1,184 | 115 |
| **合计** | **6 个赛事** | **314** | **7,622** | **748** |

StatsBomb 目录中的 1958、1962、1970、1974、1986、1990 世界杯仅有 2、1、6、6、3、1 场比赛，覆盖不完整；下载脚本按“目录应有场次 vs 实际比赛数”识别并跳过，建模表再次要求 `edition_complete=1`，**不会把这些残缺样本计入任何指标**。各届世界杯和其余国家队赛事的覆盖见 [`extended_world_cup_coverage.csv`](results/xg_extended/extended_world_cup_coverage.csv) 与 [`extended_national_team_other_coverage.csv`](results/xg_extended/extended_national_team_other_coverage.csv)。

两套源合并后的可建模总表是：**16,980 场、427,333 次非乌龙射门、45,756 个进球、52 个完整赛季/赛事**（46 个联赛赛季 + 2 届世界杯 + 4 个其他国家队杯赛）。这里的“最新”指当前公开源中可核验的最新完整样本：联赛覆盖到 2023/24；StatsBomb Open Data 目录中的完整男子成年国家队赛事覆盖到 2022 世界杯、2020/2024 欧洲杯、2024 美洲杯和 2023 非洲杯。Understat 站点目前只返回“We will come back soon”占位页，因此没有用不完整或无法核验的 2024/25 起联赛数据充数；StatsBomb 目录也没有 2026 世界杯的完整赛事。

### 训练、验证与模型比较

扩展模型的训练池是除 2022 世界杯之外的 **425,880 次射门、45,587 个进球、16,916 场、51 个赛季/赛事**；2022 世界杯 **64 场、1,453 次射门、169 个进球**整届留出，不参与拟合、特征工程拟合或选模。训练池按 `provider + match_id` 分组（`match_group`）做 5 折 `GroupKFold`：同一场比赛全部射门只在同一折；不同供应商的同名 `match_id` 也不会混进同一组。训练池每场使用未见该场的 out-of-fold 预测，留出集使用最终模型预测；`xg_source` 区分 `training_pool_oof` 与 `2022_world_cup_holdout`。

候选模型为逻辑回归、随机森林、直方梯度提升和先验进球率基准，模型选择的唯一标准是训练池 5 折 CV log loss 最低，选中 **直方梯度提升**。另报告**供应商 xG**：联赛用 Understat 原值、国际赛用 StatsBomb 原值。它不是本项目训练的单一模型，且拥有更丰富的专有特征，因此是“外部参考基线”，不是等特征、等预算的对照。供应商数值不作训练标签，也不把两家的 xG 混成一个模型。

| 模型 | CV log loss | CV Brier | CV AUC | CV ECE | 2022 世界杯 log loss | Brier | AUC | ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 逻辑回归 | 0.2939 | 0.0827 | 0.7539 | 0.0142 | 0.3010 | 0.0868 | 0.7972 | 0.0294 |
| 随机森林 | 0.2778 | 0.0791 | 0.7884 | 0.0015 | 0.2958 | 0.0852 | 0.7817 | 0.0050 |
| **直方梯度提升（选中）** | **0.2758** | 0.0787 | 0.7933 | 0.0011 | 0.2945 | 0.0846 | 0.7825 | 0.0109 |
| 先验进球率基准 | 0.3403 | 0.0956 | 0.4986 | 0.0000 | 0.3599 | 0.1029 | 0.5000 | 0.0093 |
| 供应商 xG（外部参考） | 0.2550 | 0.0722 | 0.8269 | 0.0057 | 0.2715 | 0.0781 | 0.8299 | 0.0131 |

指标越低越好（log loss、Brier、ECE），AUC 越高越好。在 2022 世界杯留出集上，直方梯度提升的 log loss 为 0.2945、Brier 为 0.0846、AUC 为 0.7825；供应商 xG 分别为 0.2715、0.0781、0.8299。**供应商 xG 在这个留出集上的 log loss、Brier 和 AUC 都更好；模型 ECE 略低**（0.0109 对 0.0131）。两者的留出 log loss bootstrap 95% 区间分别为 0.2620–0.3254 和 0.2390–0.3032，区间有重叠，不能把这组差距表述为普遍优越或已证明显著。与原始 StatsBomb 基准相比，扩展模型只使用跨源共有的 5 个粗粒度特征，供应商模型使用更多信息，因此扩展模型中供应商基线领先；原始基准使用 StatsBomb 20 个更丰富的特征，结果是另一种约束下的比较，两者不能直接当作同特征“升级/退步”。

分范围的 log loss / Brier 如下；每个数字都来自对应范围自己的行，不把不同供应商当作同一模型相加：

| 范围 | 射门 | 进球 | 模型 log loss | 供应商 log loss | 模型 Brier | 供应商 Brier |
|---|---:|---:|---:|---:|---:|---:|
| 训练池总体（5 折 OOF） | 425,880 | 45,587 | 0.2758 | 0.2550 | 0.0787 | 0.0722 |
| 联赛（5 联赛全部完整赛季） | 419,711 | 45,008 | 0.2760 | 0.2552 | 0.0787 | 0.0723 |
| 世界杯（2018；2022 之外） | 1,667 | 157 | 0.2571 | 0.2428 | 0.0711 | 0.0660 |
| 国家队其他赛事 | 4,502 | 422 | 0.2671 | 0.2453 | 0.0745 | 0.0686 |
| 2022 世界杯（完全留出） | 1,453 | 169 | 0.2945 | 0.2715 | 0.0846 | 0.0781 |

供应商 xG 按来源分别评估：Understat 的 419,711 射 log loss 0.2552、Brier 0.0723；StatsBomb 的 7,622 射 log loss 0.2497、Brier 0.0698。更细的分联赛/分赛事以及 ECE、AUC 见 [`extended_model_metrics_by_scope.csv`](results/xg_extended/extended_model_metrics_by_scope.csv)、[`extended_model_metrics_by_edition.csv`](results/xg_extended/extended_model_metrics_by_edition.csv) 和 [`extended_provider_metrics_by_source.csv`](results/xg_extended/extended_provider_metrics_by_source.csv)。

在 2022 世界杯留出集上，直方梯度提升的排列重要性（log loss 下降量）依次为：射门距离 0.0869、比赛情形 0.0221、身体部位 0.0129、横向位置绝对值 0.0083、射门角度 0.0005。距离的贡献最大；在模型已有距离和横向位置时，角度与其他特征相关，单独置换后的增量很小，这不等于角度在足球意义上不重要。排列重要性只是相关性解释，不是因果效应；校准分箱、bootstrap 区间和四张图均由 2022 世界杯留出集生成。

### 扩展模型输出文件

| 文件 | 内容 |
|---|---|
| [`results/xg_extended/extended_dataset_summary.json`](results/xg_extended/extended_dataset_summary.json) | 扩展样本的场次、射门、进球、赛季/赛事数和来源计数 |
| [`results/xg_extended/extended_model_metrics.csv`](results/xg_extended/extended_model_metrics.csv) | 四个候选模型与供应商基线的 CV 和留出指标 |
| [`results/xg_extended/extended_model_selection.json`](results/xg_extended/extended_model_selection.json) | 选中模型、分组方式、样本量、特征名和评估设计 |
| [`results/xg_extended/extended_model_metrics_by_scope.csv`](results/xg_extended/extended_model_metrics_by_scope.csv) | 总体、联赛、世界杯、国家队其他赛事、留出集的分范围指标 |
| [`results/xg_extended/extended_model_metrics_by_edition.csv`](results/xg_extended/extended_model_metrics_by_edition.csv) | 46 个联赛赛季与 6 个国际赛事的逐赛事实测 log loss、Brier、AUC、ECE（其中 2022 世界杯为 holdout） |
| [`results/xg_extended/extended_test_predictions.csv`](results/xg_extended/extended_test_predictions.csv) | 2022 世界杯 1,453 次射门的实际进球、供应商 xG、四个候选模型预测和选中预测 |
| [`results/xg_extended/extended_test_metric_confidence_intervals.csv`](results/xg_extended/extended_test_metric_confidence_intervals.csv) | 2022 世界杯留出集 log loss、Brier 的 2,000 次按比赛分组 bootstrap 95% 区间 |
| [`results/xg_extended/extended_calibration.csv`](results/xg_extended/extended_calibration.csv) | 留出集预测概率 8 个分箱的均值与实测进球率 |
| [`results/xg_extended/extended_feature_importance.csv`](results/xg_extended/extended_feature_importance.csv) | 5 个特征的留出集置换重要性（5 次重复） |
| [`results/xg_extended/extended_provider_metrics_by_source.csv`](results/xg_extended/extended_provider_metrics_by_source.csv) | Understat 与 StatsBomb 原始 xG 的分来源 Brier、AUC、ECE |
| [`results/xg_extended/extended_league_coverage.csv`](results/xg_extended/extended_league_coverage.csv) | 46 个联赛赛季的场次、射门、实际进球、供应商 xG、来源快照和完整性 |
| [`results/xg_extended/extended_world_cup_coverage.csv`](results/xg_extended/extended_world_cup_coverage.csv)、[`extended_national_team_other_coverage.csv`](results/xg_extended/extended_national_team_other_coverage.csv) | 国际赛事的完整性与分赛事覆盖 |
| `data/model/processed/extended_shots_with_xg.csv` | 本地生成的 427,333 行逐射门总表：来源/比赛/球员/特征、供应商 xG、四个候选模型预测、`xg_best`、`xg_source`、`cv_fold`；`data/model/processed/`、`data/model/raw/` 不进入 Git，运行下方命令重建 |

四张扩展图保存在 `figures/xg_extended/`：[`extended_model_comparison.png`](figures/xg_extended/extended_model_comparison.png)（模型 log loss / Brier）、[`extended_calibration.png`](figures/xg_extended/extended_calibration.png)（校准曲线）、[`extended_feature_importance.png`](figures/xg_extended/extended_feature_importance.png)（置换重要性）、[`extended_scope_comparison.png`](figures/xg_extended/extended_scope_comparison.png)（分范围模型与供应商对比）。

### 原始 StatsBomb 基准模型（10 个完整赛事）

原始基准仍保留在 `src/train_xg.py`，没有删除：它使用 StatsBomb Open Data 的 10 个完整男子成年赛事（2015/16 西甲、英超、意甲，2021/22 印度超，2018/2022 世界杯，2020/2024 欧洲杯，2024 美洲杯，2023 非洲杯），共 1,569 场、39,783 射门、4,042 球；训练池 38,330 射，2022 世界杯 1,453 射留出。它使用 20 个 StatsBomb 特征（包括定格帧中防守人、队友和门将的位置/数量，受压、一脚射门、折射、单刀、争顶、空门、带球后射门等标志，以及射门类型、身体部位、技术动作），按 `match_id` 分组 5 折 GroupKFold，唯一选模标准是训练池 CV log loss；选中逻辑回归。该基准在 2022 世界杯留出集的 log loss 为 0.2635、Brier 0.0764、AUC 0.8479，StatsBomb 供应商 xG 为 0.2715、0.0781、0.8299；同一 StatsBomb 口径下旧基准略优，但测试集 bootstrap 区间重叠，也不能外推到其他年份或赛事。

原始基准的指标、逐射门预测、校准与图仍在 [`results/model_metrics.csv`](results/model_metrics.csv)、[`results/model_metrics_by_scope.csv`](results/model_metrics_by_scope.csv)、[`results/test_predictions.csv`](results/test_predictions.csv)、[`results/test_metric_confidence_intervals.csv`](results/test_metric_confidence_intervals.csv)、[`results/calibration.csv`](results/calibration.csv)、[`results/feature_importance.csv`](results/feature_importance.csv) 与 `figures/model_comparison.png`、`calibration.png`、`feature_importance.png`、`season_xg_comparison.png`。字段和本地文件说明见 [`data/model/README.md`](data/model/README.md)。

### 复现与限制

扩展模型的数据来源和步骤：

1. `src/download_extended_xg.py` 下载 StatsBomb Open Data 的完整国家队赛事事件，并筛选目录中覆盖完整的赛事；StatsBomb 赛事目录快照保存在 `data/model/competitions_available.json`，选中的 314 场比赛清单在 `data/model/extended_selected_matches.json`。
2. 联赛射门读取本机 Understat 全量射门库 `D:/足球/understat_database/understats`；第二份用于补缺的 Understat 射门快照位于 `D:/足球/understat_shots_arkadiusz.csv`。这两个目录/文件体积较大，不在 Git 中，路径在 `src/build_extended_xg_dataset.py` 顶部可修改。国际赛事事件位于 `data/model/raw/events/`，也不进入 Git。
3. `src/build_extended_xg_dataset.py` 生成 `data/model/processed/league_shots.csv`、`statsbomb_international_shots.csv`、`extended_shots_with_xg.csv` 前的特征表和覆盖表；`src/train_extended_xg.py` 训练四个模型、生成逐射门预测和结果文件；`src/validate_extended_xg.py` 独立核对样本计数、完整性、折分、预测概率、指标、校准、区间与图文件。

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\download_extended_xg.py
..\.venv\Scripts\python.exe src\build_extended_xg_dataset.py
..\.venv\Scripts\python.exe src\train_extended_xg.py --rf-trees 300
..\.venv\Scripts\python.exe src\validate_extended_xg.py
```

原始 StatsBomb 基准使用另一套命令（下载原始 10 个赛事的事件/阵容、生成表、训练和验证）：

```powershell
cd D:\足球\Football
..\.venv\Scripts\python.exe src\download_data.py
..\.venv\Scripts\python.exe src\build_dataset.py
..\.venv\Scripts\python.exe src\train_xg.py
..\.venv\Scripts\python.exe src\validate_xg_model.py
```

限制：扩展模型只使用两套源共有的 5 个粗粒度特征，未使用定格帧、门将、防守人、球员能力或追踪数据，不等于“真实客观 xG”；与 Understat/StatsBomb 的供应商模型既不同特征预算，也不是同一训练目标。2022 世界杯整届留出并非按时间最晚的训练测试，因为训练池还包含 2024 欧洲杯、2024 美洲杯等同去年份之后的赛事。不同赛事、年份和来源的 xG 定义与数据质量可能变化，分赛事指标波动应在解读时一并考虑。两套模型均没有改变球员汇总表的 xG/xA 选源。
