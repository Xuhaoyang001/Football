# 数据说明

## 来源

主项目的事件和阵容信息来自 **StatsBomb Open Data**（`hudl/open-data`）。发布或转载基于这些数据的分析时，请按 StatsBomb 的要求注明数据来源为 StatsBomb；数据条款与 logo 见 [StatsBomb Media Pack](https://statsbomb.com/media-pack/)。

仓库不提交原始 JSON，只提交处理后的 CSV。`src/download_data.py` 会根据 `data/selected_matches.json` 下载原始事件和阵容文件；已有且能解析的 JSON 会跳过。

连续赛季专题另外使用公开的 Understat、WhoScored/Kaggle、FBref 和 Sofascore 数据，见下面的“连续赛季专题数据”一节；生涯累计专题另外使用 Understat 五大联赛球员赛季表、FBref Top 5、WhoScored、Kaggle UCL 2003–2026 和 StatsBomb/SofaScore 国家队赛事，见“生涯累计专题数据”；强队专题另外使用 Understat 的逐场射门/比赛结果（`shot_data.csv`、`match_info.csv`）、StatsBomb 的 2015/16 西甲明细和 Kaggle 欧冠 2016–2022 的逐场 Excel 工作表。这些数据与主项目的 StatsBomb 完整赛季池分开聚合，不混入 `player_scope_stats.csv`。

## 样本选择：完整赛季/赛事优先

`data/selected_matches.json` 是 **1,569 场**比赛的清单。选材逻辑在 `src/build_selection.py`，完整审计在 [`data/coverage_audit.csv`](coverage_audit.csv)：

- 以 StatsBomb Open Data 的 `competitions` 和 `matches` 文件为基础，检查每个 `competition / season` 的男子成年比赛场次。
- 只有该赛事/赛季的 Open Data 场次**达到完整赛事应进行的场次**时才纳入；等于预期场次的赛季才标记 `complete=True`。
- 只保留男子成年赛事，排除青年赛、女子赛和仅 1 场的欧冠决赛样本。
- 当前 80 个候选赛季/赛事中，**10 个完整并纳入，70 个排除**。欧冠 18 个赛季各只有 1 场决赛，全部排除。
- `data/selected_matches.json` 中 1,569 场都具备 StatsBomb 的 events 和 lineups JSON；下载脚本会跳过已有且可解析的文件，重跑时的下载日志只作为本地诊断输出。

### 分类口径

| scope | 中文含义 | 场次 | 射门 | 进球 | 说明 |
|---|---|---:|---:|---:|---|
| `laliga_2015_16` | 2015/16 西甲 | 380 | 9,168 | 1,014 | 完整联赛赛季 |
| `premier_league_2015_16` | 2015/16 英超 | 380 | 9,908 | 988 | 完整联赛赛季 |
| `serie_a_2015_16` | 2015/16 意甲 | 380 | 9,998 | 951 | 完整联赛赛季 |
| `indian_super_league_2021_22` | 2021/22 印度超级联赛 | 115 | 3,087 | 341 | 完整联赛赛季 |
| `world_cup_2018` | 2018 世界杯 | 64 | 1,667 | 157 | 完整赛事 |
| `world_cup_2022` | 2022 世界杯 | 64 | 1,453 | 169 | 完整赛事，同时作为 xG 模型留出集 |
| `euro_2020` | 2020 欧洲杯 | 51 | 1,251 | 131 | 完整赛事 |
| `euro_2024` | 2024 欧洲杯 | 51 | 1,316 | 107 | 完整赛事 |
| `copa_america_2024` | 2024 美洲杯 | 32 | 751 | 69 | 完整赛事 |
| `afcon_2023` | 2023 非洲杯 | 52 | 1,184 | 115 | 完整赛事 |
| `league` | 联赛（完整赛季合计） | 1,255 | 32,161 | 3,294 | 4 个完整联赛赛季 |
| `champions_league` | 欧冠 | 0 | 0 | 0 | 无完整赛季，不统计 |
| `world_cup` | 世界杯（完整赛事合计） | 128 | 3,120 | 326 | 2018 + 2022 |
| `national_team_other` | 国家队其他比赛 | 186 | 4,502 | 422 | 欧洲杯、美洲杯、非洲杯中的完整赛事 |
| `overall` | 全部数据总体 | 1,569 | 39,783 | 4,042 | 以上比赛按 `match_id` 去重 |

说明：

- 联赛、世界杯、国家队其他比赛**不混算**；`overall` 只作为单独总体口径，不能与类别合计重复相加。
- 欧冠分类保留在 scope 列表中，但因为 Open Data 只有每季决赛一场，场次为 0，而不是用单场样本代表赛季。
- `matches.csv` 中每场只属于一个 `season_key`；`scope_<scope>` 列表示聚合口径，可以同时属于多个分类。
- 加时赛保留，点球大战（StatsBomb `period == 5`）不计入常规时间射门/进球。当前有 35 场加时、26 场进入点球大战。
- 23 条出场记录缺少可用分钟区间，已跳过并在 `build_dataset.py` 输出中审计；不强行补分钟。
- 最终生成 44,665 行 `player_match_stats`（只保留实际出场分钟 > 0 的球员），覆盖 3,868 名球员、92 列。

## 处理后的文件

| 文件 | 行数 | 列数 | 内容 |
|---|---:|---:|---|
| `processed/matches.csv` | 1,569 | 31 | 每场比赛的日期、赛事、球队、scope 标记、加时/点球大战标记、事件数/射门数/进球数 |
| `processed/shots.csv` | 39,783 | 65 | 每次射门的坐标、距离、角度、身体部位、技术、结果、StatsBomb xG、freeze-frame 特征、关键传球信息 |
| `processed/player_match_stats.csv` | 44,665 | 92 | 每名球员每场的分钟、位置和高阶动作计数 |
| `processed/shots_with_xg.csv` | 39,783 | 73 | `shots.csv` + 5 折 match-grouped OOF 预测和 `xg_best` |
| `processed/scope_metadata.csv` | 15 | 11 | 各 scope 的场次、射门、进球、日期范围和中文标签 |
| `processed/player_scope_stats.csv` | 13,558 | 156 | 球员在各 scope 的聚合和派生指标 |
| `processed/player_season_stats.csv` | 5,046 | 156 | 10 个完整赛季/赛事的球员聚合 |
| `processed/player_overall_stats.csv` | 8,512 | 156 | 聚合 scope（`league`、`world_cup`、`national_team_other`、`overall`）的球员聚合；欧冠为空，无球员行 |
| `processed/player_comparison.csv` | 17 | 156 | Messi / Ronaldo 各自有数据的 scope 对比（保留单边 scope） |
| `processed/player_comparison_common.csv` | 14 | 156 | Messi / Ronaldo **同一 scope 都有数据**的对比，共 7 个 scope |
| `processed/player_percentile_profile.csv` | 42 | 9 | Messi / Ronaldo 在 2015/16 西甲前锋池（≥900 分钟，84 人）的 21 项百分位 |
| `processed/continuous_player_seasons.csv` | 22 | 57 | 连续专题的逐季/逐届明细：西甲 4 季、欧冠 4 季、世界杯 3 届 × 2 人 |
| `processed/continuous_player_windows.csv` | 6 | 63 | 连续专题的窗口合计：西甲/欧冠/世界杯 × 2 人 |
| `processed/continuous_data_availability.csv` | 3 | 9 | 三个赛事的 xG/xA、progressive、过人与来源覆盖说明 |
| `processed/strong_opponents_laliga_seasons.csv` | 16 | 35 | 西甲 2014/15–2017/18 逐季，梅西/C罗 × 全部对手/联赛前四，G/xG/A/xA 与强队占比 |
| `processed/strong_opponents_laliga_windows.csv` | 4 | 35 | 西甲 4 季窗口，梅西/C罗 × 全部对手/联赛前四 |
| `processed/strong_opponents_laliga_advanced_2015_16.csv` | 4 | 67 | StatsBomb 2015/16 西甲高阶补充：推进、带球、过人、关键传球、xA |
| `processed/strong_opponents_laliga_matches_2015_16.csv` | 11 | 36 | StatsBomb 2015/16 强队逐场明细（梅西 5 场、C罗 6 场） |
| `processed/strong_opponents_ucl_seasons.csv` | 16 | 31 | 欧冠 2014/15–2017/18 逐季强队拆分；2014/15–2015/16 强队行留空 |
| `processed/strong_opponents_ucl_windows.csv` | 4 | 31 | 欧冠 2016/17–2017/18 强队覆盖窗口合计 |
| `processed/career_category_totals.csv` | 6 | 55 | 2014 至退出五大联赛：梅西/C罗 × 联赛/欧冠/国家队，不分年累计 |
| `processed/career_category_coverage.csv` | 6 | 20 | 生涯累计的 xG/xA、推进、突破覆盖率与来源说明 |

`coverage_audit.csv` 在 `data/` 目录而不是 `processed/`，记录 80 个候选赛季/赛事的场次、预期场次、是否完整、是否纳入及原因。

## 连续赛季专题数据

该专题的窗口和口径：

- **西甲**：2014/15、2015/16、2016/17、2017/18 连续 4 季；同窗口再汇总。
- **欧冠**：2014/15–2017/18 连续 4 季；同窗口再汇总。
- **世界杯**：2014、2018、2022 连续 3 届；同窗口再汇总。

来源与覆盖：

| 赛事 | 基础 G/A/分钟 | xG/xA | 推进/组织 | 突破 |
|---|---|---|---|---|
| 西甲 | Understat 逐季 | Understat 4/4 | Understat xGChain/xGBuildup 4/4；FBref PrgP/PrgC 仅 2017/18 | WhoScored 每场成功过人折算；FBref take-on 仅 2017/18 |
| 欧冠 | Sofascore 逐季 | **0/4 不可得** | Sofascore 对方半场成功传球作为代理；无 PrgP/PrgC | Sofascore 成功过人/成功率 4/4 |
| 世界杯 | 2014 Sofascore；2018/22 StatsBomb | **2/3**（2018、2022） | StatsBomb PrgP/PrgC 2018/2022；2014 不可得 | 三届皆有；2018/22 用 StatsBomb，2014 用 Sofascore；对方半场传球三届均 Sofascore |

缺失处理：

- 欧冠 4 季的逐球员公开源没有 xG/xA；`xg`、`xa` 及对应比率保持空值，不补 0，不用其他赛事或自建模型硬填。
- 世界杯 2014 没有 xG/xA 与 progressive 数据；`continuous_player_windows.csv` 的 WC 窗口保留总 G/A，但 `goals_in_xg_window` / `assists_in_xa_window` 只统计 2018+2022，`xg_coverage` / `xa_coverage` 为 `2/3`。
- 西甲 `progressive_passes` / `progressive_carries` 只在 2017/18 取 FBref 精确分项；窗口的 `progression_coverage` 为 `1/4`。其余 3 季保留 xGChain/xGBuildup（Understat）作为推进参与指标。
- 西甲成功过人/90 由 WhoScored 每场成功过人、出场数和实际分钟折算；只有 2017/18 有 FBref 尝试/成功过人明细。因此多数西甲赛季不显示过人成功率，避免用成功数反推尝试数。
- WhoScored/Kaggle 的最早赛季为 2009/10，但 xG/xA 从 2014/15 才有；为保持高阶指标连续，本专题窗口从 2014/15 开始。更早赛季可以另做基础产出表，不纳入本表的 xG/xA 比率。

主要字段：

- 身份与时间：`player`, `player_zh`, `competition`, `competition_zh`, `season`, `season_order`, `team`, `position`, `matches`, `minutes`。
- 产出：`goals`, `assists`, `xg`, `xa`, `goals_minus_xg`, `goals_per_xg`, `goals_minus_xg_per_xg`, `assists_minus_xa`, `assists_per_xa`, `assists_minus_xa_per_xa`, `goals_per90`, `assists_per90`, `xg_per90`, `xa_per90`, `shots`。其中 `goals_minus_xg_per_xg` 和 `assists_minus_xa_per_xa` 分别是 `(G−xG)/xG`、`(A−xA)/xA` 的相对偏差率，xG/xA 为 0 或缺失时留空。
- 推进/组织：`xg_chain`, `xg_buildup`, `xg_chain_per90`, `xg_buildup_per90`, `key_passes`, `key_passes_per90`, `progressive_passes`, `progressive_passes_per90`, `progressive_carries`, `progressive_carries_per90`, `opposition_half_passes`, `opposition_half_passes_per90`。
- 突破/传球：`dribbles_completed`, `dribbles_attempted`, `dribbles_per90`, `dribbles_per_match`, `dribble_success_pct`, `passes_per_match`, `pass_success_pct`, `through_balls_per_match`。
- 来源与覆盖：`source_goals`, `source_xg`, `source_xa`, `source_progression`, `source_dribbles`, `notes`；窗口文件另有 `window`, `xg_coverage`, `xa_coverage`, `progression_coverage`, `goals_in_xg_window`, `assists_in_xa_window`。

### xG 模型口径

- 目标：`is_goal`。
- 特征：射门位置/距离/角度、身体部位、技术、射门类型、压力、首次触球、折射、单刀、争顶、补射、freeze-frame 防守者/门将特征等。
- 验证：5 折 **按 match 分组**的交叉验证，防止同一场比赛的射门泄漏到训练/验证。
- 留出：**2022 世界杯 64 场 / 1,453 次射门**不参与训练，作为完整赛事留出；`shots_with_xg.csv` 的 `split` 为 `train` / `test`，`xg_source` 标记 OOF、holdout 或 StatsBomb 提供值。
- 模型选择按 CV log loss，当前选择 Logistic Regression；`xg_best` 是选中模型在对应行的预测值，`xg_best_model` 记录模型名。
- 训练池为 1,505 场 / 38,330 次射门；其中包含 2022 年之后的赛事，因此不是时间截断预测。详见 [`README.md`](../README.md) 和 [`results/model_selection.json`](../results/model_selection.json)。

## 生涯累计专题数据（2014 至退出五大联赛）

- `career_category_totals.csv`：梅西/C罗 × 联赛、欧冠、国家队，每类一行、不再按赛季拆分；时间范围从 2014/15（国家队从 2014）到两人各自退出五大联赛。联赛合并各自实际效力过的五大联赛；欧冠合并各自然季；国家队只合并公开完整赛事。
- `career_category_coverage.csv`：同一行的 `xg_coverage` / `xa_coverage` / `progression_coverage` / `dribbles_coverage` 和 `source_*`、`notes`，记录哪些赛季/届有数据、哪些缺失。
- 联赛来源：Understat 提供 9 季 G/A/xG/xA/xGChain/xGBuildup；FBref 只覆盖 2017/18–2022/23 的 PrgP/PrgC 和 take-on；2014/15–2016/17 成功过人由 WhoScored 每场成功过人 × 出场数估算。联赛 PrgP/PrgC 的 90 分钟均值分母是 6 季分钟，不是 9 季。
- 欧冠来源：Kaggle UCL 2003–2026 球员逐季/逐场表（SofaScore 口径）。累计 G/A/出场/分钟/射门/传球/关键传球/大机会/过人可用；xG/xA 与 PrgP/PrgC 无公开来源，相关字段留空；传球和关键传球只作组织生产代理。
- 国家队来源：2018、2022 世界杯和 C罗 2020 欧洲杯用 StatsBomb（xG/xA、PrgP/PrgC 只有这些赛事有）；2014 世界杯用 SofaScore 基础统计，无 xG/xA/progressive。国家队 G/A 合计不等于全部国际比赛：未含欧洲杯 2016、美洲杯 2015/2016/2019/2021、欧国联、预选赛和友谊赛。
- 比率口径：`G/xG = goals_in_xg_window / xg`，`A/xA = assists_in_xa_window / xa`；`goals_minus_xg`、`assists_minus_xa` 和相对偏差率只按有覆盖的同一窗口计算。国家队 2014 的进球/助攻不在 xG/xA 窗口内，因此不能用全段 G/A 去解释国家队比率。
- 成功率与计数：`dribble_success_pct` 只在有成功 / 尝试过人数时计算（2017/18–2022/23 联赛、欧冠逐场、国家队全部届）；2014/15–2016/17 联赛只有估算成功数，不反推成功率。

## 强队对手数据（联赛前四）

“强队”定义为**对手在其所属联赛的当赛季最终前四**：按 Understat 逐场结果重算积分榜，按积分、净胜球、进球数排序；欧冠对手映射到其联赛的当季前四。西甲覆盖 2014/15–2017/18（每季每队 6 场强队比赛，4 季 24 场），欧冠强队分层覆盖 2016/17–2017/18。

- `strong_opponents_laliga_seasons.csv` / `strong_opponents_ucl_seasons.csv`：逐季 2 人 × 全部对手/前四；字段包括 `tier`（`all`/`top4`）、`matches_with_shot_or_assist`（欧冠为 `matches_with_goal_or_assist`）、`strong_opponent_matches`、`share_*` 占比、`G-xG`、`A-xA` 和 `goals_per_xg` / `assists_per_xa` 及相对偏差率。
- `strong_opponents_laliga_windows.csv` / `strong_opponents_ucl_windows.csv`：窗口合计；窗口内强队占比按窗口分子/分母重算，不是逐季占比相加。
- `strong_opponents_laliga_advanced_2015_16.csv`：StatsBomb 2015/16 西甲高阶补充，包含 `progressive_passes`、`progressive_carries`、`dribbles_completed`/`attempted`、`key_passes`、`xa` 等；与 Understat 的 xG/xA 不跨来源相加。
- `strong_opponents_laliga_matches_2015_16.csv`：2015/16 强队逐场 11 行（梅西 5 场、C罗 6 场）。
- 欧冠 2014/15–2015/16 没有本地逐场球员进球/助攻表，`tier=top4` 的 G/A/xG/xA 和场次字段留空；2016/17–2017/18 的 G/A 来自 Kaggle Excel 的 `matches`、`goals` 工作表；欧冠没有逐球员 xG/xA，始终留空。
- 西甲强队字段的 `matches_with_shot_or_assist` 来自 Understat 射门表，不是总出场/首发；欧冠的 `matches_with_goal_or_assist` 来自逐场进球/助攻表，同样不是总出场。

详细口径、前四名单和逐季表见 [`docs/strong_opponents.md`](../docs/strong_opponents.md)。

## 关键字段

### 射门表

- `location_x`, `location_y`: StatsBomb 120×80 坐标，进攻方向为 x 增大。
- `distance`: 到球门中心 `(120, 40)` 的欧氏距离。
- `angle_deg`: 射门点到两根门柱 `(120, 36)`、`(120, 44)` 所张的角度。
- `statsbomb_xg`: StatsBomb 提供的 xG。
- `is_goal`, `is_penalty`, `shots_on_target`: 进球、点球、射正标记。
- `key_pass_event_id`, `key_pass_player_id`: 助攻射门的关键传球事件和传球者。
- `has_freeze_frame`, `ff_*`: 射门瞬间 freeze-frame 的可用性、防守者/队友是否在射门-球门三角内、最近防守者距离、门将位置等。
- `scope_*` 和 `scopes`: 场次所属的分类口径。

### 球员-比赛表

- `minutes`: 该场实际在场时间，由 lineup 的 `from`/`to` 区间求和；加时赛延伸到比赛结束，点球大战排除。
- `started`: 是否首发；`position` 是 lineup 的原始位置；`position_group` 归并为 `GK` / `DF` / `MF` / `FW`。
- **传球/推进**：`passes`, `passes_completed`, `passes_under_pressure`, `passes_completed_under_pressure`, `progressive_passes`（向前至少 10 个坐标单位）, `final_third_passes`（终点 `x >= 80`）, `passes_into_box`, `crosses`, `switches`, `through_balls`, `shot_assists`, `cut_backs`, `assists`。
- **持球**：`carries`, `carries_under_pressure`, `progressive_carries`（向前至少 10）, `carries_final_third`, `carries_into_box`, `dribbles_attempted`, `dribbles_completed`。
- **终结/创造**：`shots`, `goals`, `shots_on_target`, `penalties`, `penalty_goals`, `npg`, `xg`, `npxg`, `key_passes`, `xa`。
- **压迫/防守**：`pressures`, `counterpresses`, `ball_recoveries`, `ball_receipts`, `tackles`, `tackles_won`, `interceptions`, `interceptions_won`, `blocks`, `clearances`, `headed_clearances`, `dribbled_past`, `aerials_lost`, `fouls_won`, `fouls_committed`, `dispossessed`, `miscontrols`。
- **门将**：`gk_saves`, `gk_goals_conceded`, `gk_claims`, `gk_punches`, `gk_sweeper_actions`, `gk_smothers`, `gk_shots_faced`。
- **其他**：`box_actions` 是球员所有事件中位置落在对方禁区（`x >= 102`, `18 <= y <= 62`）的记录数，包含射门、传球、带球、压迫等，不等同于“触球次数”；`turnovers` = `dispossessed` + `miscontrols`，不含传球失误；`yellow_cards` / `red_cards` 来自事件中的牌。

### 球员聚合与对比表

`player_scope_stats.csv` 每名球员/scope 一行；`player_season_stats.csv` 只保留 10 个完整赛季/赛事；`player_overall_stats.csv` 保留类别和总体口径。

- 原始总量：进球、助攻、射门、xG、xGA/xA、推进传球、推进带球、过人、禁区动作等。
- `p90_*`: 每 90 分钟值，统一按实际出场分钟计算。
- `xg_best` / `npxg_best` / `xa_best`: 用本项目 xG 模型替代 StatsBomb xG 后计算的 xG、非点球 xG 和 xA；同时保留 StatsBomb 的 `xg` / `npxg` / `xa`。
- `goals_minus_xg`、`npg_minus_npxg`: 实际产出减期望产出；正数表示高于期望。
- `pass_pct`、`pass_under_pressure_pct`、`dribble_pct`、`shot_assist_pct`、`cross_pct`、`pass_into_box_pct`、`tackle_pct`、`xg_per_shot`、`npxg_per_shot` 等派生指标。
- `player_percentile_profile.csv` 中的 `raw_percentile` 是“同位置同分钟门槛球员中不高于该值的比例”；`better_percentile` 对越低越好的指标做了反转，`higher = better`。

`player_comparison_common.csv` 用于直接对比：只保留 Messi / Ronaldo 在同一 scope 都有数据的行（当前 7 个 scope：西甲、2018 世界杯、2022 世界杯、联赛、世界杯、国家队其他、总体），排除 Euro 2020、Euro 2024、Copa 2024 等只有一名球员有数据的单边 scope。

## 可复现步骤

在仓库根目录运行（PowerShell 示例）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/download_data.py --kind events
python src/download_data.py --kind lineups
python src/build_selection.py
python src/build_dataset.py
python src/train_xg.py
python src/analyze_players.py
python src/build_continuous_comparison.py
python src/build_strong_opponents.py
python src/validate.py
```

`src/download_data.py` 使用 jsDelivr 镜像下载 StatsBomb 原始 JSON；如果某个镜像不可用，会自动重试其他镜像。当前下载顺序为 gcore → fastly → cdn，已有且能解析的 JSON 会跳过。`src/build_selection.py` 从 StatsBomb 的 competitions/seasons/matches 文件重建 `selected_matches.json`，并生成 `data/coverage_audit.csv`；不再手动添加国家德比或单场欧冠样本。

连续专题脚本的可复现边界：`src/build_continuous_comparison.py` 读取下列本地外部原始快照，它们未提交到仓库（`.gitignore` 排除了这些路径）；克隆后可以直接使用已提交的 `data/processed/continuous_*.csv` 与图表，若要重跑脚本则需先补齐这些文件：

- `data/understat_kaggle/understats/La_Liga/player.csv`
- `data/understat_kaggle/understats/La_Liga/shot_data.csv`（强队专题按对手拆分射门/xG）
- `data/understat_kaggle/understats/La_Liga/match_info.csv`（强队专题重算积分榜和对手）
- `data/kaggle_datasets/cbxkgl__uefa-champions-league-2016-2022-data.zip`（强队专题读取 `matches`、`goals` 工作表）
- `data/kaggle_datasets/suwadith__europes-top-5-league-player-stats.zip`
- `data/kaggle_datasets/emrey3lmaz/Top5_League_Players_2017to2024_dataset.csv`
- `data/raw/continuous/sofascore/` 下的 14 个 JSON：8 个欧冠逐季 JSON（`ucl_2014-15_*.json` 等，4 季 × 2 人）和 6 个世界杯 JSON（2014/2018/2022 × 2 人）。2018/2022 世界杯的 G/A、xG/xA、PrgP/PrgC 使用已提交的 StatsBomb 聚合表 `player_scope_stats.csv`，但对方半场成功传球仍从 Sofascore JSON 读取。

当前验证输出：

```text
OK: 1569 matches, 39783 shots, 4042 goals, 44665 player-match rows
OK: scopes={'scope_laliga_2015_16': 380, ..., 'scope_champions_league': 0, ..., 'scope_overall': 1569}
OK: selected player xG model = Logistic Regression
OK: continuous comparison = 22 season rows, 6 windows; UCL xG/xA remains unavailable
OK: strong opponents = 16 La Liga season rows, 4 La Liga windows, 16 UCL season rows; UCL 2014/15-2015/16 strong split unavailable
```

（实际输出会完整打印 15 个 scope 的字典，这里中间部分用省略号表示。）
