# xG 模型数据文件

本目录的模型使用 StatsBomb Open Data 的 10 个完整男子成年赛事，共 1,569 场比赛、39,783 次射门。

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
