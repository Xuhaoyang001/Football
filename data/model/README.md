# xG 模型数据文件

本目录包含两套 xG 射门数据：原始 StatsBomb 10 个完整男子成年赛事的基准样本，以及扩展的 5 大联赛连续完整赛季 + 完整国家队赛事样本。

| 路径 | 内容 |
|---|---|
| `selected_matches.json` | 纳入模型的 1,569 场比赛清单，含比赛、赛事、赛季和范围标识 |
| `raw/events/`、`raw/lineups/` | 下载后的 StatsBomb 原始事件与阵容 JSON，各 1,569 个文件；不纳入 Git |
| `processed/matches.csv` | 1,569 场比赛一行，含日期、赛事、赛季、主客队、范围标记、加时/点球标记、事件数与射门数 |
| `processed/shots.csv` | 39,783 次射门一行，含比赛/球员/球队、位置与距离、定格帧防守人/门将特征、身体部位、射门方式、是否进球、StatsBomb xG 等 65 列 |
| `processed/player_match_stats.csv` | 44,665 条球员-比赛统计，共 92 列：出场、传球、带球、射门、进球、xG/xA、防守动作、门将动作等 |
| `processed/shots_with_xg.csv` | 在 `shots.csv` 基础上增加各候选模型的逐射门预测，共 73 列 |

`processed/` 下文件由 `src/build_dataset.py` 与 `src/train_xg.py` 生成，原始 JSON 与这些 CSV 不纳入 Git。重新生成时，先运行 `src/download_data.py` 下载原始数据，再运行上述两个脚本。

## 范围字段

`matches.csv`、`shots.csv` 和 `player_match_stats.csv` 都带范围标记：

- 单个赛事：`scope_laliga_2015_16`、`scope_premier_league_2015_16`、`scope_serie_a_2015_16`、`scope_indian_super_league_2021_22`、`scope_world_cup_2018`、`scope_world_cup_2022`、`scope_euro_2020`、`scope_euro_2024`、`scope_copa_america_2024`、`scope_afcon_2023`；
- 分类：`scope_league`、`scope_champions_league`、`scope_world_cup`、`scope_national_team_other`、`scope_overall`；
- `scopes` 是当前行所属范围的拼接文本，布尔标记列便于直接筛选。

## 逐射门预测字段

`shots_with_xg.csv` 中的 `statsbomb_xg` 是 StatsBomb 供应商数值；`xg_logistic`、`xg_rf`、`xg_hgb`、`xg_dummy` 分别是逻辑回归、随机森林、直方梯度提升和先验进球率基准的预测概率；`xg_best` 是选中的逻辑回归预测，`xg_best_model` 为 `logistic`。

`xg_source` 说明预测的生成方式：

- `train_pool_oof`：该场属于训练池，使用未见过该场的 5 折分组交叉验证 out-of-fold 预测；
- `2022_world_cup_holdout`：该场属于完全留出的 2022 世界杯，使用只由训练池拟合的模型预测。

因此可在 `shots_with_xg.csv` 中按 2022 世界杯筛选复现 `results/model_metrics.csv` 的留出集指标；模型评估、图表与比较说明见仓库根目录 [README.md](../../README.md#xg-射门模型与结果数据)。

## 扩展跨来源样本

扩展样本合并两套公开数据；两类供应商 xG 数值分别保存在 `xg_provider` 和 `statsbomb_xg` 中，不把不同模型的供应商 xG 当作同一模型的预测，也不用供应商 xG 作为训练目标。

### 输入与清单

| 路径 | 内容 |
|---|---|
| `competitions_available.json` | StatsBomb Open Data 的男足赛事目录快照，`src/download_extended_xg.py` 用它筛选完整国际赛事 |
| `extended_selected_matches.json` | 纳入统计的 314 场 StatsBomb 国际比赛清单：2018、2022 世界杯和 4 个完整国家队杯赛 |
| `raw/events/` | StatsBomb 事件 JSON；扩展样本的国际赛事和原始 StatsBomb 基准共用同一事件目录，不纳入 Git |
| `raw/extended_match_lists/` | StatsBomb 国际赛事比赛列表缓存，不纳入 Git |
| `processed/league_shots.csv` | Understat 5 大联赛 46 个完整赛季的原始射门表：16,666 场、421,077 次射门；保留乌龙球标记 `is_own_goal`（1,366 次） |
| `processed/statsbomb_international_shots.csv` | StatsBomb 完整国际赛事射门表：314 场、7,622 次射门；含 `edition_complete=1`、`period`、`statsbomb_xg` 等字段 |

#### 联赛范围（46 个完整赛季）

| 联赛 | 赛季 | 场次 | 原始射门 |
|---|---|---:|---:|
| 英超 | 2014/15–2023/24（10 季） | 3,800 | 97,046 |
| 西甲 | 2014/15–2023/24（10 季） | 3,800 | 90,135 |
| 意甲 | 2014/15–2023/24（10 季） | 3,800 | 100,205 |
| 德甲 | 2014/15–2023/24（10 季） | 3,060 | 79,583 |
| 法甲 | 2017/18–2023/24（6 季） | 2,206 | 54,108 |
| **合计** | **46 季** | **16,666** | **421,077** |

完整赛季按“该赛季赛制的全部场次均已赛完”判定。**法甲 2019/20 因疫情提前结束，仅赛 279/380 场，整季不纳入射门表和覆盖表**；法甲 2023/24 为 18 队赛制、306/306 场，属于完整赛季并保留。法甲 2018/19 和意甲 2019/20 各缺的 1 场从第二份 Understat 快照修补。每个保留赛季的场次、射门数、来源快照和完整性见 [`results/xg_extended/extended_league_coverage.csv`](../../results/xg_extended/extended_league_coverage.csv)。

#### 国际赛事范围（6 个完整赛事）

| 赛事 | 赛季 | 场次 | 射门 | 进球 |
|---|---|---:|---:|---:|
| 2018 世界杯 | 2018 | 64 | 1,667 | 157 |
| 2022 世界杯 | 2022 | 64 | 1,453 | 169 |
| 欧洲杯 | 2020 | 51 | 1,251 | 131 |
| 欧洲杯 | 2024 | 51 | 1,316 | 107 |
| 美洲杯 | 2024 | 32 | 751 | 69 |
| 非洲杯 | 2023 | 52 | 1,184 | 115 |
| **合计** | **6 个赛事** | **314** | **7,622** | **748** |

StatsBomb 目录中 1958、1962、1970、1974、1986、1990 世界杯只有少量比赛，是不完整赛事；扩展脚本在下载前按 `edition_complete` 过滤，不把这些部分样本混入模型。详细覆盖见 [`extended_world_cup_coverage.csv`](../../results/xg_extended/extended_world_cup_coverage.csv) 和 [`extended_national_team_other_coverage.csv`](../../results/xg_extended/extended_national_team_other_coverage.csv)。

### 建模表与逐射门预测

`processed/extended_shots_with_xg.csv` 是本地生成的逐射门总表，仅使用以下共同特征：`distance`、`angle_deg`、`abs_y`、`body_part`、`play_type`。建模时排除联赛乌龙球，因此：

- Understat 可建模射门：421,077 − 1,366 = **419,711**；原始 `league_shots.csv` 保留乌龙球行供审计；
- StatsBomb 国际赛事：**7,622**；
- 合计 **427,333 次射门、45,756 个进球**，来自 **16,980 场比赛、52 个完整赛季/赛事**。

`extended_shots_with_xg.csv` 中，`xg_logistic`、`xg_rf`、`xg_hgb`、`xg_dummy` 是四类候选模型的预测概率；`xg_best` 是按训练池 5 折分组交叉验证 log loss 选出的模型预测。`xg_provider` 是供应商原始 xG：联赛取 Understat，国际赛事取 StatsBomb，仅用于外部基线比较。`xg_source` 为 `training_pool_oof`（训练池、按比赛分组 OOF）或 `2022_world_cup_holdout`（2022 世界杯完全留出）；`cv_fold` 记录训练池折号，留出集为 `-1`。

`results/xg_extended/` 保存模型比较指标、分范围指标、分赛事指标、留出集预测、bootstrap 区间、校准表与置换特征重要性；`figures/xg_extended/` 保存对应的四张中文图。数据生成与模型运行顺序见仓库根目录的 [复现](../../README.md#复现) 与 [xG 射门模型与结果数据](../../README.md#xg-射门模型与结果数据) 两节。
