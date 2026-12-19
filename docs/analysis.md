# Messi vs Ronaldo：基于 StatsBomb 事件数据的高阶指标分析

## 摘要

本项目使用 StatsBomb Open Data 的 **1,284 场比赛**，构建了射门级特征表、85 列的球员-比赛高阶数据表，以及按完整赛季、完整赛事和总体样本分层的聚合表。数据覆盖 **2015/16 西甲、英超、意甲三个完整联赛赛季**、**2018 与 2022 两届完整世界杯**，以及 **18 场 2009/10–2017/18 西甲 El Clásico**。

分析对象是 Lionel Messi 与 Cristiano Ronaldo。项目比较两人的终结、创造、推进、持球和防守参与，训练并比较三个自建 xG 模型，同时以 StatsBomb 官方 xG 作为外部基线。

核心结论：

- 在完整的 **2015/16 西甲 380 场**样本中，Ronaldo 出场更多、进球更多：35 球 vs 26 球，29 个非点球进球 vs 23 个；按每 90 分钟，非点球进球为 0.80 vs 0.74。
- Messi 在创造和推进指标上明显更高：15 次助攻 vs 10 次，xA/90 0.37 vs 0.16，推进传球/90 12.12 vs 2.61，成功过人/90 5.74 vs 1.48，传入禁区/90 6.16 vs 1.51。
- Ronaldo 更集中在射门和禁区动作：射门/90 6.26 vs 5.07，禁区内动作/90 23.89 vs 18.86，非点球 xG/90 0.68 vs 0.51。
- 在 **84 名西甲 2015/16 前锋（≥900 分钟）**中，Messi 的 xA/90、传入禁区/90、成功过人/90、推进传球/90 处于第 99–100 百分位；Ronaldo 的射门/90 为第 100 百分位，非点球 xG/90 为第 99 百分位。
- xG 模型在 5 折、按比赛分组的交叉验证中以逻辑回归最好（log loss 0.2450）；在完整的 2022 世界杯时间外测试（64 场、1,453 次射门）中，逻辑回归 log loss 为 0.2638，StatsBomb xG 为 0.2715，两者置信区间重叠，不能据此宣称自建模型优于 StatsBomb。
- 在 El Clásico 和世界杯样本中，Messi 的 xA/90 仍高于 Ronaldo；非点球进球/90 随样本变化，不能由小样本外推到职业生涯。

> 样本不是两人的完整职业生涯。所有数字都应解释为对应 scope 内的观测结果，而不是对“谁更强”的因果或绝对判断。

---

## 1. 数据范围与口径

### 1.1 比赛 scope

`data/selected_matches.json` 是唯一比赛清单；每场比赛可以同时属于多个 scope，`scope_overall` 是去重后的并集。

| scope | 内容 | 场次 | 射门 | 进球 | 日期范围 |
|---|---|---:|---:|---:|---|
| `laliga_2015_16` | 2015/16 西甲完整赛季 | 380 | 9,168 | 1,014 | 2015-08-21–2016-05-15 |
| `premier_league_2015_16` | 2015/16 英超完整赛季 | 380 | 9,908 | 988 | 2015-08-08–2016-05-17 |
| `serie_a_2015_16` | 2015/16 意甲完整赛季 | 380 | 9,998 | 951 | 2015-08-22–2016-05-15 |
| `complete_season` | 三大联赛 2015/16 合计 | 1,140 | 29,074 | 2,953 | 2015-08-08–2016-05-17 |
| `world_cup_2018` | 2018 世界杯完整赛事 | 64 | 1,667 | 157 | 2018-06-14–2018-07-15 |
| `world_cup_2022` | 2022 世界杯完整赛事 | 64 | 1,453 | 169 | 2022-11-20–2022-12-18 |
| `world_cup` | 2018 + 2022 世界杯合计 | 128 | 3,120 | 326 | 2018-06-14–2022-12-18 |
| `clasico` | 2009/10–2017/18 西甲 El Clásico | 18 | 484 | 62 | 2009-11-29–2018-05-06 |
| `overall` | 去重后的全部比赛 | 1,284 | 32,618 | 3,334 | 2009-11-29–2022-12-18 |

说明：

- 2015/16 的三个联赛都包含 **380 场**，因此 `complete_season` 是 1,140 场，不是抽样。
- 18 场 El Clásico 中有 2 场落在 2015/16 西甲，另有 16 场作为历史对照加入；`overall` 不重复计算这 2 场。
- 2022 世界杯有 64 场，且 **没有进入模型选择或训练**，只作为时间外测试集。
- 保留加时赛（10 场）；排除点球大战（9 场）中的点球事件；点球大战的进球不计入比赛进球。
- 清洗结果：1,284 个比赛文件全部可解析；球员-比赛行只保留 `minutes > 0` 的 35,842 行；有 12 条球员事件缺少 lineup 映射而被跳过，不影响比赛、射门、进球和球员分钟总计。

### 1.2 高阶字段

`data/processed/player_match_stats.csv` 有 **85 列**，玩家-比赛粒度。主要字段：

- 出场：`appearances`、`starts`、`minutes`、`position_group`、`position`。
- 终结：`goals`、`npg`、`penalties`、`penalty_goals`、`assists`、`shots`、`shots_on_target`、`key_passes`、`xg`、`npxg`、`xa`、`xg_best`、`npxg_best`、`xa_best`。
- 传球：`passes`、`passes_completed`、`passes_under_pressure`、`passes_completed_under_pressure`、`progressive_passes`、`final_third_passes`、`passes_into_box`、`crosses`、`switches`、`through_balls`。
- 组织与持球：`shot_assists`、`cut_backs`、`progressive_carries`、`carries_into_box`、`dribbles_attempted`、`dribbles_completed`。
- 压迫和防守：`pressures`、`counterpresses`、`tackles`、`tackles_won`、`interceptions`、`blocks`、`clearances`、`aerials_lost`、`fouls_committed`、`dispossessed`、`miscontrols`、`turnovers`。
- 派生率：`p90_*`、`pass_pct`、`pass_under_pressure_pct`、`dribble_pct`、`tackle_pct`、`shot_conversion`、`box_actions_p90`、`touch_p90` 等。

定义约定：

- `npg` 是非点球进球：`goals - penalty_goals`。
- `pass_pct` 是完成传球占全部传球的比例；`pass_under_pressure_pct` 是受压时完成传球占受压传球的比例。
- `progressive_passes` 采用 StatsBomb 的位置推进判定，避免把横传或回传误计为推进。
- `passes_into_box`、`box_actions` 基于事件坐标；`box_actions` 包含禁区内的传球、持球、射门等动作，具体构成见 `build_dataset.py`。
- `xa` 是把一次传球所创造的射门的 xG 加总；`xa_best` 使用自建模型的 xG。一次传球制造多个射门时，xA 会在每个射门上分别累加，因此 xA 不是“唯一一次机会”的互斥计数。
- `pressures`、`blocks`、`interceptions` 等是事件级计数，不等价于基于追踪数据的压迫次数或防守站位数。

### 1.3 百分位和位置分组

- 位置分组来自 StatsBomb lineup 的 `position_group`：GK、DF、MF、FW。
- Messi/Ronaldo 的百分位只在 **La Liga 2015/16 前锋（`position_group == FW` 且 `minutes >= 900`）** 中计算；同赛季共有 **84 名**符合条件的前锋。
- 百分位越高表示在该组内该指标越高；对于“越少越好”的指标（如 `dispossessed_p90`、`miscontrols_p90`、`aerials_lost_p90`、`fouls_committed_p90`），图中标注了向下箭头，解释时应把“较低百分位”理解为更少的发生次数。

---

## 2. xG 模型比较

### 2.1 设计和特征

训练池：

- 2015/16 西甲、英超、意甲完整赛季；
- 2018 世界杯完整赛事；
- 总计 **1,220 场、31,165 次射门**。

测试集：

- 2022 世界杯完整赛事，**64 场、1,453 次射门**；
- 测试集从未参与训练或模型选择。

评估：

- 5 折 `GroupKFold`，按 `match_id` 分组，保证同一场比赛的射门只出现在一个 fold；
- 逻辑回归、Random Forest、HistGradientBoosting 和先验基准（Base rate）；
- 指标为 log loss（越低越好）、Brier score（越低越好）、AUC（越高越好）和 ECE（校准误差，越低越好）；
- 另外用 2,000 次 bootstrap 给出 2022 测试集 log loss 和 Brier 的 95% 百分位置信区间。

特征（17 个数值 + 3 个类别 = 20 个）：

- 距离与角度：`distance`、`angle_deg`、`abs_y`；
- freeze-frame：是否有 freeze-frame、防守者在射门锥形内的数量、队友在锥形内的数量、最近防守者距离、防守者距离球门、门将位置（`ff_gk_distance_to_goal`、`ff_gk_x`）；
- 射门情形：`under_pressure`、`first_time`、`deflected`、`one_on_one`、`aerial_won`、`open_goal`、`follows_dribble`；
- 类别：`shot_type`、`body_part`、`technique`。

缺失值用中位数（数值）或众数（类别）填补，数值特征标准化；类别特征 one-hot。StatsBomb xG 是外部基线，不是在本训练集上训练的模型。

### 2.2 模型指标

| 模型 | CV log loss | CV Brier | CV AUC | CV ECE | 2022 log loss | 2022 Brier | 2022 AUC | 2022 ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | **0.2450** | **0.0697** | **0.8369** | **0.0046** | **0.2638** | **0.0765** | **0.8475** | **0.0110** |
| Random Forest | 0.2470 | 0.0703 | 0.8348 | 0.0068 | 0.2702 | 0.0772 | 0.8299 | 0.0145 |
| HistGradientBoosting | 0.2475 | 0.0702 | 0.8338 | 0.0087 | 0.2654 | 0.0763 | 0.8381 | 0.0185 |
| Base rate (prior) | 0.3285 | 0.0912 | 0.4935 | — | 0.3607 | 0.1030 | 0.5000 | 0.0148 |
| StatsBomb xG (provider) | — | — | — | — | 0.2715 | 0.0781 | 0.8299 | 0.0131 |

2022 测试集的 95% bootstrap 置信区间：

| 模型 | log loss (95% CI) | Brier (95% CI) |
|---|---|---|
| Logistic Regression | 0.2638 (0.2326–0.2934) | 0.0765 (0.0661–0.0865) |
| Random Forest | 0.2702 (0.2383–0.3022) | 0.0772 (0.0665–0.0876) |
| HistGradientBoosting | 0.2654 (0.2352–0.2952) | 0.0763 (0.0658–0.0863) |
| Base rate (prior) | 0.3607 (0.3246–0.3967) | 0.1030 (0.0898–0.1162) |
| StatsBomb xG (provider) | 0.2715 (0.2398–0.3029) | 0.0781 (0.0675–0.0885) |

解读：

1. 三个训练模型都显著优于先验基准；按 5 折 CV log loss，逻辑回归最好，Random Forest 和 HistGradientBoosting 差距很小。
2. 在 2022 世界杯时间外测试中，逻辑回归的 log loss 最低；StatsBomb xG 是 0.2715。但两者的 95% 置信区间明显重叠，不能把 0.0077 的差异当作稳定的统计优势。
3. 逻辑回归的参数化形式简单、校准较好，因此在当前特征集下选为 `xg_best` 的生成模型。`results/model_selection.json` 中的 `best_model` 为 `logistic`。
4. StatsBomb xG 由外部模型生成，训练数据和特征不可见；它是一个有用的外部参照，但与自建模型不是严格同条件比较。
5. 训练和测试样本集中在 2015/16 的三大联赛及 2018/2022 世界杯，不等于所有联赛、所有年代的一般性能；2022 测试集只有 64 场，区间较宽。

相关文件：`results/model_metrics.csv`、`results/model_selection.json`、`results/test_metric_confidence_intervals.csv`、`results/model_metrics_by_scope.csv`、`results/calibration.csv`。

### 2.3 特征重要性

对最终逻辑回归在 2022 测试集上做 permutation importance（10 次重复，报告均值 ± 标准差）；这只反映该模型在该测试集上的预测依赖，不是因果效应。

| 特征 | 重要性（均值 ± 标准差） |
|---|---:|
| `distance` | 0.0907 ± 0.0054 |
| `ff_gk_x` | 0.0244 ± 0.0033 |
| `body_part` | 0.0152 ± 0.0009 |
| `angle_deg` | 0.0131 ± 0.0018 |
| `shot_type` | 0.0108 ± 0.0010 |
| `ff_opponents_in_cone` | 0.0104 ± 0.0027 |
| `deflected` | 0.0102 ± 0.0022 |
| `ff_nearest_opponent` | 0.0084 ± 0.0023 |

距离是最主要的信号；门将位置（`ff_gk_x`）、身体部位、角度和射门类型其次。完整表见 `results/feature_importance.csv`。

![xG model comparison](figures/model_comparison.png)

![xG calibration](figures/calibration.png)

![xG feature importance](figures/feature_importance.png)

按赛季/赛事的 xG log loss 对比：

![xG log loss by season / competition](figures/season_xg_comparison.png)

各 scope 的 log loss 汇总见 `results/model_metrics_by_scope.csv`；图中说明了在不同比赛样本上自建逻辑回归与 StatsBomb xG 的差距并不一致，世界杯样本尤其应结合样本量解读。

---

## 3. La Liga 2015/16：Messi vs Ronaldo

### 3.1 总量和效率

范围：完整的 2015/16 西甲 380 场；两人只计算其所在球队的联赛比赛。

| 指标 | Lionel Messi | Cristiano Ronaldo |
|---|---:|---:|
| 出场 / 首发 | 33 / 31 | 36 / 36 |
| 分钟 | 2,806.3 | 3,276.9 |
| 进球 | 26 | 35 |
| 非点球进球（NPG） | 23 | 29 |
| 助攻 | 15 | 10 |
| 射门 | 158 | 228 |
| 射正 | 75 | 97 |
| 点球 / 点球进球 | 7 / 3 | 9 / 6 |
| StatsBomb xG | 21.26 | 31.97 |
| StatsBomb npxG | 15.78 | 24.92 |
| StatsBomb xA | 11.53 | 5.69 |
| 自建 xG（`xg_best`） | 20.39 | 30.47 |
| 自建 npxG（`npxg_best`） | 16.53 | 24.13 |
| 自建 xA（`xa_best`） | 12.72 | 5.78 |
| 关键传球 | 74 | 44 |
| 每 90 分钟 NPG | 0.74 | 0.80 |
| 每 90 分钟 xA（StatsBomb） | 0.37 | 0.16 |
| 每 90 分钟自建 xA | 0.41 | 0.16 |

读法：

- Ronaldo 多出场约 470 分钟，因此总量上的进球和射门领先；按每 90 分钟，非点球进球仍略高（0.80 vs 0.74）。
- 点球差异影响总进球对比：Ronaldo 9 次点球、6 个点球进球；Messi 7 次点球、3 个点球进球。因此报告同时给出 NPG 和 npxG，避免把点球差异混入开放比赛终结。
- 两人的进球都高于 StatsBomb xG；Messi 的 NPG 减 npxG 为 **+7.22**，Ronaldo 为 **+4.08**。用自建模型时分别为 **+6.47** 和 **+4.87**。这是单赛季观测，不能直接解释为稳定的“射术优势”。
- Messi 的 xA 是 Ronaldo 的约 2 倍（11.53 vs 5.69），与助攻、关键传球和推进传球的差异一致。

### 3.2 高阶率指标

下列率均按每 90 分钟或百分比计算；“Messi / Ronaldo”列中前者为 Messi。

| 指标 | Messi | Ronaldo | 方向 |
|---|---:|---:|---|
| 非点球进球/90 | 0.74 | 0.80 | Ronaldo 略高 |
| 非点球 xG/90 | 0.51 | 0.68 | Ronaldo 更高 |
| xA/90（StatsBomb） | 0.37 | 0.16 | Messi 更高 |
| 射门/90 | 5.07 | 6.26 | Ronaldo 更高 |
| 射正/90 | 2.41 | 2.66 | Ronaldo 更高 |
| 关键传球/90 | 2.37 | 1.21 | Messi 更高 |
| 传球/90 | 61.77 | 31.47 | Messi 更多 |
| 推进传球/90 | 12.12 | 2.61 | Messi 更高 |
| 前场三区传球/90 | 26.39 | 10.96 | Messi 更高 |
| 传入禁区/90 | 6.16 | 1.51 | Messi 更高 |
| 传中/90 | 1.15 | 1.59 | Ronaldo 更高 |
| 直塞/90 | 3.43 | 0.16 | Messi 更高 |
| 射门助攻/90 | 1.89 | 0.93 | Messi 更高 |
| 推进持球/90 | 7.31 | 5.60 | Messi 更高 |
| 禁区动作/90 | 18.86 | 23.89 | Ronaldo 更高 |
| 成功过人/90 | 5.74 | 1.48 | Messi 更高 |
| 过人成功率 | 74.3% | 56.8% | Messi 更高 |
| 失误/丢球/90 | 3.88 | 2.91 | Ronaldo 更少 |
| 被抢断/90 | 2.73 | 1.29 | Ronaldo 更少 |
| 传球成功率 | 80.2% | 76.6% | Messi 更高 |
| 受压传球成功率 | 83.8% | 66.0% | Messi 更高 |
| xG/次射门 | 0.135 | 0.140 | 接近 |
| 射门转化率（进球/射门） | 16.5% | 15.4% | 接近 |
| 压迫/90 | 6.13 | 4.70 | Messi 更多 |
| 反抢/90 | 2.79 | 1.68 | Messi 更多 |
| 抢断成功/90 | 0.29 | 0.22 | 接近 |
| 拦截/90 | 0.22 | 0.22 | 接近 |
| 封堵/90 | 0.35 | 0.55 | Ronaldo 更多 |
| 解围/90 | 0.00 | 0.38 | Ronaldo 更多 |
| 空中对抗失败/90 | 0.35 | 1.29 | Messi 更少 |

这些指标的叙事是清楚的：Ronaldo 的射门量、禁区内动作和非点球 xG 更高；Messi 在创造、推进、持球、受压传球和过人方面更高。两者是不同进攻角色，而不是同一指标的简单高低。

### 3.3 百分位画像

对比池：La Liga 2015/16 的 84 名前锋（`position_group == FW`，`minutes >= 900`）。图中每个指标都是百分位，越高表示该指标越高；向下箭头表示“越少越好”的指标。

![Messi vs Ronaldo percentile profile](figures/player_percentile_profile.png)

关键百分位：

- Messi：xA/90 第 99、传入禁区/90 第 100、成功过人/90 第 100、推进传球/90 第 100、受压传球成功率第 100；射门/90 第 99，非点球进球/90 第 94。
- Ronaldo：射门/90 第 100、非点球 xG/90 第 99、NPG/90 第 95；xA/90 第 60、推进传球/90 第 33。
- 两人的防守事件百分位普遍较低（例如压迫、抢断、解围），这在边锋/前锋池中是正常现象，不能据此判断防守好坏；`clearances/90` 为 0 的百分位也是事件数据中的真实值。

相关文件：`data/processed/player_percentile_profile.csv`、`figures/player_percentile_profile.png`。

![Messi vs Ronaldo per 90](figures/player_per90_laliga.png)

![Messi vs Ronaldo goals vs xG](figures/player_laliga_goals_xg.png)

---

## 4. 跨 scope 对比

下表把同一名球员放到不同 scope 中；`overall` 是去重后的全样本，不是职业生涯总量。`world_cup` 为 2018 + 2022 合计。`complete_season` 对 Messi/Ronaldo 来说等于 `laliga_2015_16`，因为两人没有 2015/16 英超或意甲出场。

| scope | 球员 | 出场 | 分钟 | 进球 | NPG | 射门 | StatsBomb xG | NPG/90 | xA/90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| La Liga 2015/16 | Messi | 33 | 2,806.3 | 26 | 23 | 158 | 21.26 | 0.74 | 0.37 |
| La Liga 2015/16 | Ronaldo | 36 | 3,276.9 | 35 | 29 | 228 | 31.97 | 0.80 | 0.16 |
| El Clásico 2009/10–2017/18 | Messi | 18 | 1,623.2 | 12 | 8 | 61 | 8.89 | 0.44 | 0.27 |
| El Clásico 2009/10–2017/18 | Ronaldo | 18 | 1,546.4 | 9 | 6 | 85 | 9.32 | 0.35 | 0.06 |
| World Cup 2018 | Messi | 4 | 378.7 | 1 | 1 | 18 | 1.88 | 0.24 | 0.24 |
| World Cup 2018 | Ronaldo | 4 | 383.2 | 4 | 3 | 22 | 2.70 | 0.70 | 0.08 |
| World Cup 2022 | Messi | 7 | 733.9 | 7 | 3 | 32 | 6.03 | 0.37 | 0.30 |
| World Cup 2022 | Ronaldo | 5 | 302.8 | 1 | 0 | 11 | 1.94 | 0.00 | 0.03 |
| World Cup 2018 + 2022 | Messi | 11 | 1,112.6 | 8 | 4 | 50 | 7.91 | 0.32 | 0.28 |
| World Cup 2018 + 2022 | Ronaldo | 9 | 686.0 | 5 | 3 | 33 | 4.64 | 0.39 | 0.06 |
| Overall | Messi | 60 | 5,414.2 | 46 | 35 | 264 | 37.77 | 0.58 | 0.33 |
| Overall | Ronaldo | 61 | 5,325.3 | 48 | 37 | 339 | 45.24 | 0.63 | 0.12 |

观察：

1. **xG 与进球**：Messi 在 La Liga 的 26 球高于 StatsBomb xG 21.26；Clásico 12 球高于 8.89；2022 世界杯 7 球高于 6.03。Ronaldo 在 2018 世界杯 4 球高于 2.70；但在 2022 世界杯只有 1 球，xG 为 1.94。
2. **点球拆分**：2022 世界杯 Messi 的 7 球包含 4 个点球进球（5 次点球），所以 NPG 为 3；Ronaldo 的 2022 唯一进球来自点球。跨样本比较时必须同时看 NPG 和总进球。
3. **创造**：Messi 的 xA/90 在所有列出的 scope 中都高于 Ronaldo；在世界杯两个样本中差距尤其大（2022：0.30 vs 0.03；2018：0.24 vs 0.08）。
4. **样本量**：Clásico 只有 18 场，世界杯单届只有 4–7 场，球员 rate 的随机波动很大；这些结果适合描述“该 scope 的记录”，不适合当成稳定能力估计。
5. **跨 scope 权重不同**：`overall` 中两人的 xA/90 高于 La Liga 单赛季，是因为加入了 16 场额外 Clásico 和世界杯样本，且各 scope 的比赛/分钟权重不同；不要把 `overall` 当作职业生涯。

![Messi vs Ronaldo across scopes](figures/player_scope_stability.png)

逐 scope 的完整字段见 `data/processed/player_comparison.csv`；全 scope 聚合见 `data/processed/player_scope_stats.csv`；每个 scope 的场次/射门/进球见 `data/processed/scope_metadata.csv`。

---

## 5. 2022 世界杯

| 球员 | 出场 | 分钟 | 进球 | 非点球进球 | 点球进球 | StatsBomb xG | npxG | xA |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Messi | 7 | 733.9 | 7 | 3 | 4 | 6.03 | 2.11 | 2.45 |
| Ronaldo | 5 | 302.8 | 1 | 0 | 1 | 1.94 | 1.16 | 0.11 |

Messi 的进球高度依赖点球（7 球中 4 个点球），但 NPG 仍有 3 个；其 xA 和 xA/90 在样本中高于 Ronaldo。Ronaldo 只出场 5 次、302.8 分钟，进球来自点球，样本较小。

---

## 6. 局限

1. **不是职业生涯数据**：只覆盖 2015/16 三大联赛完整赛季、2018/2022 世界杯和 18 场西甲 El Clásico；没有其他联赛赛季、欧冠、国王杯或更早/更晚赛季的完整覆盖。`overall` 也不能当作 Messi/Ronaldo 生涯总计。
2. **scope 的权重不同**：`overall` 中 2015/16 三大联赛场次占多数，世界杯和 Clásico 场次少；球员 rate 会受出场分钟和对手/比赛权重影响。
3. **xG 的外部有效性**：模型训练集中于 2015/16 欧洲三大联赛和 2018 世界杯；2022 世界杯是时间外测试，只有 64 场。StatsBomb xG 的训练数据、特征和版本未公开，且置信区间重叠，不能宣称自建模型更优。
4. **观测性数据，不是因果**：球员的队友、对手、球队战术、角色和上场时间都不同；本报告不把差异解释为“能力因果”。百分位只提供同位置、同赛季、同分钟门槛下的相对位置。
5. **事件数据的边界**：没有追踪数据；`pressures`、`blocks`、`interceptions` 等是事件标注计数，不能完整刻画防守站位、压迫强度和空间控制。不同比赛的事件标注质量也可能有差异。
6. **定义敏感**：`progressive_passes`、`passes_into_box`、`box_actions`、`xa` 都依赖事件坐标和阈值；换事件源、换阈值会改变数值。`xa` 在一次传球制造多次射门时会重复累加，应与“机会数”区分。
7. **点球和比赛状态**：点球会明显改变总进球；领先/落后的比赛脚本也会影响射门和传球分布。本报告同时给出 NPG、npxG 和总量，但不做比赛状态调整。
8. **统计不确定性**：球员层面的 rate 没有逐一做显著性检验或多重比较校正；本报告用描述性对比，不把单赛季或单届世界杯的差异当成稳定结论。
9. **missing rows**：构建球员表时有 12 条事件行因缺少 lineup 映射被跳过；所有比赛、射门、进球和球员分钟的总计已通过 `validate.py` 校验。

---

## 7. 复现与文件

### 7.1 命令

```powershell
python src/build_selection.py
python src/download_data.py
python src/build_dataset.py
python src/train_xg.py
python src/analyze_players.py
python src/validate.py
```

`build_selection.py` 用于重建比赛清单；`download_data.py` 默认会补齐缺失的 events/lineups JSON（支持 `--retries`、`--timeout`、`--workers`）。仓库不提交 StatsBomb 原始 JSON，只提交 `data/processed/` 下的处理结果。

`validate.py` 的通过输出：

```text
OK: 1284 matches, 32618 shots, 3334 goals, 35842 player-match rows
OK: scopes={...}
OK: selected player xG model = Logistic Regression
```

### 7.2 主要输出

| 文件 | 内容 |
|---|---|
| `data/selected_matches.json` | 1,284 场比赛的 scope 清单 |
| `data/processed/matches.csv` | 比赛级总计、scope 标记 |
| `data/processed/shots.csv` | 32,618 次射门的原始和特征列 |
| `data/processed/player_match_stats.csv` | 35,842 行 × 85 列球员-比赛高阶表 |
| `data/processed/player_scope_stats.csv` | 球员 × scope 聚合 |
| `data/processed/player_season_stats.csv` | 球员 × scope × 赛季聚合 |
| `data/processed/player_overall_stats.csv` | 球员 × 聚合 scope（overall/complete_season/world_cup/clasico） |
| `data/processed/player_comparison.csv` | Messi/Ronaldo 的 scope 对比 |
| `data/processed/player_percentile_profile.csv` | 百分位对比表 |
| `data/processed/shots_with_xg.csv` | 射门 + 三种自建模型/StatsBomb xG 对比预测 |
| `results/model_metrics.csv` | xG 模型 CV 和 2022 测试指标 |
| `results/test_metric_confidence_intervals.csv` | 2022 测试集指标 bootstrap CI |
| `results/feature_importance.csv` | permutation importance |
| `results/calibration.csv` | 校准分箱 |
| `results/model_selection.json` | 被选中的 xG 模型和训练/测试元数据 |
| `figures/` | 8 张 PNG 图 + StatsBomb logo |

### 7.3 数据来源与署名

数据来源为 **StatsBomb Open Data**。StatsBomb 的公开数据条款要求在发布、分享或分发基于该数据的研究、分析或洞察时注明数据来源为 StatsBomb，并使用其 logo；官方 logo 可从 [StatsBomb Media Pack](https://statsbomb.com/media-pack/) 获取。本项目不包含 StatsBomb 的专有追踪数据，只使用公开的事件级数据。
