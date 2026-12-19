# 数据说明

## 来源

所有事件和阵容信息来自 **StatsBomb Open Data**（`hudl/open-data`）。发布或转载基于这些数据的分析时，请按 StatsBomb 的要求注明数据来源为 StatsBomb；数据条款与 logo 见 [StatsBomb Media Pack](https://statsbomb.com/media-pack/)。

仓库不提交原始 JSON，只提交处理后的 CSV。`src/download_data.py` 会根据 `data/selected_matches.json` 下载原始事件和阵容文件；已有且能解析的 JSON 会跳过。

## 样本选择

`data/selected_matches.json` 是 **1,284 场**比赛的清单。统计口径同时提供“完整赛季/完整赛事”和跨赛季聚合：

| scope | 含义 | 场次 | 射门 | 进球 |
|---|---|---:|---:|---:|
| `laliga_2015_16` | 2015/16 西甲完整赛季（20 队 380 场） | 380 | 9,168 | 1,014 |
| `premier_league_2015_16` | 2015/16 英超完整赛季（20 队 380 场） | 380 | 9,908 | 988 |
| `serie_a_2015_16` | 2015/16 意甲完整赛季（20 队 380 场） | 380 | 9,998 | 951 |
| `complete_season` | 2015/16 三大联赛合计 | 1,140 | 29,074 | 2,953 |
| `world_cup_2018` | 2018 世界杯完整赛事（64 场） | 64 | 1,667 | 157 |
| `world_cup_2022` | 2022 世界杯完整赛事（64 场） | 64 | 1,453 | 169 |
| `world_cup` | 2018 + 2022 世界杯合计 | 128 | 3,120 | 326 |
| `clasico` | 2009/10–2017/18 西甲 El Clásico（9 个赛季 × 2 场） | 18 | 484 | 62 |
| `overall` | 以上所有比赛去重后的总体 | 1,284 | 32,618 | 3,334 |

说明：

- `complete_season` 只包含三个**完整联赛赛季**，不包含国家德比补充样本和世界杯。
- `clasico` 的 18 场中有 2 场（2015/16）也属于 `laliga_2015_16`，因此各 scope 不能直接相加；`overall` 是去重后的并集。
- 国家德比中 2009/10–2014/15、2016/17–2017/18 的比赛只作为补充 `clasico` scope，不标成完整赛季；`complete_season` 只包含 2015/16 的三大联赛。
- 所有点球大战（StatsBomb `period == 5`）都从统计中排除；加时赛（period 3、4）保留。共 10 场加时、9 场点球大战。
- 12 个缺少 lineup 的事件行在解析时被跳过；所有 1,284 场比赛都有有效的事件 JSON 和阵容 JSON。
- 最终生成 35,842 条 `player_match_stats` 行（只保留实际出场分钟 > 0 的球员），覆盖 2,499 名球员、85 列。

## 处理后的文件

| 文件 | 行数 | 内容 |
|---|---:|---|
| `processed/matches.csv` | 1,284 | 每场比赛的日期、赛事、球队、scope 标记、加时/点球大战标记、事件数/射门数/进球数 |
| `processed/shots.csv` | 32,618 | 每次射门的坐标、距离、角度、身体部位、技术、结果、StatsBomb xG、freeze-frame 特征、关键传球信息 |
| `processed/player_match_stats.csv` | 35,842 | 每名球员每场的分钟、位置和 60+ 项高阶动作计数 |
| `processed/shots_with_xg.csv` | 32,618 | `shots.csv` + 5 折 match-grouped OOF 预测和 `xg_best` |
| `processed/scope_metadata.csv` | 9 | 各 scope 的场次、射门、进球、日期范围 |
| `processed/player_scope_stats.csv` | 8,232 | 全样本球员在各 scope 的聚合和派生指标 |
| `processed/player_season_stats.csv` | 2,924 | 5 个完整赛季/赛事的球员聚合 |
| `processed/player_overall_stats.csv` | 5,308 | 4 个聚合 scope（`overall`、`complete_season`、`world_cup`、`clasico`）的球员聚合 |
| `processed/player_comparison.csv` | 14 | Messi / Ronaldo 在 7 个有出场 scope 的对比（156 列） |
| `processed/player_percentile_profile.csv` | 42 | Messi / Ronaldo 在 La Liga 2015/16 前锋池（>=900 分钟，84 人）的 21 项百分位 |

`shots_with_xg.csv` 中的 `xg_best` 按 5 折 match-grouped CV 的 log loss 选择（本数据选中逻辑回归）。`split` 标记时间切分（`< 2019-01-01` 为 train，2022 世界杯为 test）；球员分析使用 OOF 预测，2022 世界杯使用时间外 holdout 预测。

## 关键字段

### 射门表

- `location_x`, `location_y`: StatsBomb 120×80 坐标，进攻方向为 x 增大。
- `distance`: 到球门中心 `(120, 40)` 的欧氏距离。
- `angle_deg`: 射门点到两根门柱 `(120, 36)`、`(120, 44)` 所张的角度。
- `statsbomb_xg`: StatsBomb 提供的 xG。
- `is_goal`, `is_penalty`, `shots_on_target`: 进球、点球、射正标记。
- `key_pass_event_id`, `key_pass_player_id`: 助攻射门的关键传球事件和传球者。
- `has_freeze_frame`, `ff_*`: 射门瞬间 freeze-frame 的可用性、防守者/队友是否在射门-球门三角内、最近防守者距离、门将位置等。

### 球员-比赛表

- `minutes`: 该场实际在场时间，由 lineup 的 `from`/`to` 区间求和；加时赛延伸到比赛结束，点球大战排除。
- `started`: 是否首发；`position` 是 lineup 的原始位置；`position_group` 归并为 `GK` / `DF` / `MF` / `FW`。
- **传球/推进**：`passes`, `passes_completed`, `passes_under_pressure`, `passes_completed_under_pressure`, `progressive_passes`（向前至少 10 个坐标单位）, `final_third_passes`（终点 `x >= 80`）, `passes_into_box`, `crosses`, `switches`, `through_balls`, `shot_assists`, `cut_backs`, `assists`。
- **持球**：`carries`, `carries_under_pressure`, `progressive_carries`（向前至少 10）, `carries_final_third`, `carries_into_box`, `dribbles_attempted`, `dribbles_completed`。
- **终结/创造**：`shots`, `goals`, `shots_on_target`, `penalties`, `penalty_goals`, `npg`, `xg`, `npxg`, `key_passes`, `xa`。
- **压迫/防守**：`pressures`, `counterpresses`, `ball_recoveries`, `ball_receipts`, `tackles`, `tackles_won`, `interceptions`, `interceptions_won`, `blocks`, `clearances`, `headed_clearances`, `dribbled_past`, `aerials_lost`, `fouls_won`, `fouls_committed`, `dispossessed`, `miscontrols`。
- **门将**：`gk_saves`, `gk_goals_conceded`, `gk_claims`, `gk_punches`, `gk_sweeper_actions`, `gk_smothers`, `gk_shots_faced`。
- **其他**：`box_actions` 是球员所有事件中位置落在对方禁区（`x >= 102`, `18 <= y <= 62`）的记录数，包含射门、传球、带球、压迫等，不等同于“触球次数”；`turnovers` = `dispossessed` + `miscontrols`，不含传球失误；`yellow_cards` / `red_cards` 来自事件中的牌。

### 球员对比表

`player_comparison.csv` 中每个球员/scope 一行，包含：

- 原始总量：进球、助攻、射门、xG、xGA/xA、推进传球、推进带球、过人、禁区动作等；
- `p90_*`: 每 90 分钟值，统一按实际出场分钟计算；
- `xa_best`: 用我们选出的 `xg_best` 替代 StatsBomb xG 计算的 xA；
- `goals_minus_xg`、`npg_minus_npxg`: 实际产出减期望产出；
- `pass_pct`、`pass_under_pressure_pct`、`dribble_pct`、`shot_assist_pct`、`cross_pct`、`pass_into_box_pct`、`tackle_pct`、`xg_per_shot`、`npxg_per_shot` 等派生指标；
- `player_percentile_profile.csv` 中的 `raw_percentile` 是“同位置同分钟门槛球员中不高于该值的比例”；`better_percentile` 对越低越好的指标做了反转，`higher = better`。

## 可复现步骤

在仓库根目录运行（PowerShell 示例）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/download_data.py
python src/build_dataset.py
python src/train_xg.py
python src/analyze_players.py
python src/validate.py
```

`src/download_data.py` 使用 jsDelivr 镜像下载 StatsBomb 原始 JSON；如果某个镜像不可用，会自动重试其他镜像。当前下载顺序为 gcore → fastly → cdn，已有且能解析的 JSON 会跳过。`src/build_selection.py` 可以从 StatsBomb 的 season 文件重建 `selected_matches.json`，并额外抓取 2009/10–2017/18 的 El Clásico。
