# 数据说明

## 来源

所有事件和阵容信息来自 **StatsBomb Open Data**（`hudl/open-data`）。发布或转载基于这些数据的分析时，请按 StatsBomb 的要求注明数据来源为 StatsBomb；数据条款与 logo 见 [StatsBomb Media Pack](https://statsbomb.com/media-pack/)。

仓库不提交原始 JSON，只提交处理后的 CSV。`src/download_data.py` 会根据 `data/selected_matches.json` 下载原始事件和阵容文件；已有且能解析的 JSON 会跳过。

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

`coverage_audit.csv` 在 `data/` 目录而不是 `processed/`，记录 80 个候选赛季/赛事的场次、预期场次、是否完整、是否纳入及原因。

### xG 模型口径

- 目标：`is_goal`。
- 特征：射门位置/距离/角度、身体部位、技术、射门类型、压力、首次触球、折射、单刀、争顶、补射、freeze-frame 防守者/门将特征等。
- 验证：5 折 **按 match 分组**的交叉验证，防止同一场比赛的射门泄漏到训练/验证。
- 留出：**2022 世界杯 64 场 / 1,453 次射门**不参与训练，作为完整赛事留出；`shots_with_xg.csv` 的 `split` 为 `train` / `test`，`xg_source` 标记 OOF、holdout 或 StatsBomb 提供值。
- 模型选择按 CV log loss，当前选择 Logistic Regression；`xg_best` 是选中模型在对应行的预测值，`xg_best_model` 记录模型名。
- 训练池为 1,505 场 / 38,330 次射门；其中包含 2022 年之后的赛事，因此不是时间截断预测。详见 [`README.md`](../README.md) 和 [`results/model_selection.json`](../results/model_selection.json)。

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
python src/validate.py
```

`src/download_data.py` 使用 jsDelivr 镜像下载 StatsBomb 原始 JSON；如果某个镜像不可用，会自动重试其他镜像。当前下载顺序为 gcore → fastly → cdn，已有且能解析的 JSON 会跳过。`src/build_selection.py` 从 StatsBomb 的 competitions/seasons/matches 文件重建 `selected_matches.json`，并生成 `data/coverage_audit.csv`；不再手动添加国家德比或单场欧冠样本。

当前验证输出：

```text
OK: 1569 matches, 39783 shots, 4042 goals, 44665 player-match rows
OK: scopes={'scope_laliga_2015_16': 380, ..., 'scope_champions_league': 0, ..., 'scope_overall': 1569}
OK: selected player xG model = Logistic Regression
```

（实际输出会完整打印 15 个 scope 的字典，这里中间部分用省略号表示。）
