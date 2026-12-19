# 数据说明

## 来源

所有事件和阵容信息来自 **StatsBomb Open Data**（`hudl/open-data`）。发布或转载基于这些数据的分析时，请按 StatsBomb 的要求注明数据来源为 StatsBomb；数据条款与 logo 见 [StatsBomb Media Pack](https://statsbomb.com/media-pack/)。

仓库不提交原始 JSON，只提交处理后的 CSV。`src/download_data.py` 会根据 `data/selected_matches.json` 下载原始事件和阵容文件。

## 样本选择

`data/selected_matches.json` 是 110 场比赛的清单，三个 scope 可以重叠：

| scope | 含义 | 场次 |
|---|---|---:|
| `laliga_2015_16` | 2015/16 西甲中 Barcelona 或 Real Madrid 的全部比赛 | 74 |
| `clasico` | 2009/10–2017/18 西甲 El Clásico（包括 2015/16 的两场） | 18 |
| `world_cup` | 2018、2022 世界杯中 Argentina 或 Portugal 的全部比赛 | 20 |
| 并集 | 去重后的 110 场 | 110 |

2015/16 的两场国家德比同时属于 `laliga_2015_16` 和 `clasico`。因此：

- `laliga_2015_16` 的 74 场 = Barcelona 38 场 + Real Madrid 38 场 − 两场共同比赛；
- `clasico` 的 18 场 = 9 个赛季 × 每季 2 场；
- `world_cup` 的 20 场 = 2018 年 8 场 + 2022 年 12 场。

所有点球大战（StatsBomb `period == 5`）都从统计中排除；加时赛（period 3、4）保留。两场加时/点球大战比赛是 `3869321`（Netherlands–Argentina）和 `3869685`（Argentina–France）。

## 处理后的文件

| 文件 | 行数 | 内容 |
|---|---:|---|
| `processed/matches.csv` | 110 | 每场比赛的日期、赛事、球队、scope 标记、加时/点球大战标记、事件数/射门数/进球数 |
| `processed/shots.csv` | 2,958 | 每次射门的坐标、距离、角度、身体部位、技术、结果、StatsBomb xG、freeze-frame 特征、关键传球信息 |
| `processed/player_match_stats.csv` | 3,083 | 每名球员每场的分钟和动作计数；分钟来自 lineup 位置区间，点球大战不计入 |
| `processed/shots_with_xg.csv` | 2,958 | `shots.csv` + 5 折 match-grouped OOF 预测（`xg_logistic`、`xg_rf`、`xg_hgb`、`xg_dummy`）和 `xg_best` |
| `processed/player_comparison.csv` | 12 | Messi / Ronaldo 在 6 个 scope 下的总量和 per-90 指标 |
| `processed/scope_metadata.csv` | 6 | 各 scope 的场次、射门、进球、日期范围 |

`shots_with_xg.csv` 里的 `xg_best` 是按 5 折 match-grouped CV 的 log loss 选出的逻辑回归 OOF 预测；`split` 标记时间切分（`< 2019-01-01` 为 train，2022 世界杯为 test），但球员分析使用的是 OOF 预测，不是时间 holdout 的预测。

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
- `started`: 是否首发。
- 传球/推进：`progressive_passes` 为完成且向前推进至少 10 个坐标单位的传球；`final_third_passes` 为终点 `x >= 80` 的完成传球；`passes_into_box` 为终点在禁区内。
- 持球：`progressive_carries` 为向前推进至少 10 个单位的 carry；`carries_into_box` 为终点在禁区内。
- 其他：`box_actions` 是球员所有事件中位置落在对方禁区（`x >= 102`, `18 <= y <= 62`）的记录数，包含射门、传球、带球、压迫等，不等同于“触球次数”。
- `npg`: 非点球进球；`npxg`: 非点球 xG；`xa`: 关键传球所对应射门的 StatsBomb xG 之和；`key_passes` 是关键传球事件数（去重到一次传球事件）。
- `turnovers`: `Dispossessed` + `Miscontrol` 事件数，不含传球失误。

### 球员对比表

`player_comparison.csv` 中每个球员/scope 一行，包含：

- 原始总量：进球、助攻、射门、xG、xGA/xA、推进传球、推进带球、过人、禁区动作等；
- `p90_*`: 每 90 分钟值，统一按实际出场分钟计算；
- `xa_best`: 用我们选出的 `xg_best` 替代 StatsBomb xG 计算的 xA；
- `goals_minus_xg`、`npg_minus_npxg`: 实际产出减期望产出；
- `pass_pct`、`dribble_pct`、`xg_per_shot`、`npxg_per_shot` 等派生指标。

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

`src/download_data.py` 使用 jsDelivr 镜像下载 StatsBomb 原始 JSON；如果某个镜像不可用，会自动重试其他镜像。已有的有效 JSON 会跳过。
