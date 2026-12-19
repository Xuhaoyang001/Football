# Messi vs Ronaldo：基于 StatsBomb 事件数据的高阶指标分析

本报告使用 StatsBomb Open Data 的事件级数据，先构建射门和球员-比赛数据表，再比较三个自建 xG 模型与 StatsBomb 提供的 xG，最后分析 Lionel Messi 与 Cristiano Ronaldo 在精选比赛中的产出、创造和推进表现。

> 数据范围是**精选比赛**，不是两名球员的完整职业生涯。所有结论都应放在对应 scope 内理解。

## 一页结论

- **La Liga 2015/16（主样本）**：Ronaldo 的进球产量更高（35 球、29 个非点球进球、228 次射门），Messi 的直接创造更强（15 次助攻、11.53 xA、74 次关键传球）。按每 90 分钟计算，Ronaldo 的非点球进球略高（0.80 vs 0.74），Messi 的 xA 明显更高（0.37 vs 0.16）。
- **风格差异**：Messi 在推进传球（12.12 vs 2.61 /90）、禁区内传球（6.16 vs 1.51 /90）、成功过人（5.74 vs 1.48 /90）和持球推进（7.31 vs 5.60 /90）上优势明显；Ronaldo 的射门（6.26 vs 5.07 /90）、禁区内动作（23.89 vs 18.86 /90）和非点球 xG（0.68 vs 0.51 /90）更高。
- **效率**：两人都高于各自的 xG；Messi 的非点球进球减非点球 xG 为 +7.22，Ronaldo 为 +4.08（StatsBomb xG 口径）。Messi 的射门转化率也更高，但这部分受角色、球队和样本选择影响。
- **跨样本**：在 El Clásico 和世界杯样本中，Messi 的 xA/90 仍然高于 Ronaldo；非点球进球/90 则在不同样本间互有高低，世界杯样本尤其小。
- **xG 模型**：5 折 match-grouped CV 中逻辑回归最好（log loss 0.2930）；在 2022 世界杯时间外测试中，自建模型里 HistGradientBoosting 最好（0.3157），StatsBomb xG 为 0.3093，三者差异的置信区间重叠。本项目按预先设定的 CV 规则选择逻辑回归生成球员级 OOF xG/xA。

## 1. 数据与口径

### 1.1 比赛范围

| scope | 含义 | 场次 | 射门 | 进球 | 日期范围 |
|---|---|---:|---:|---:|---|
| `laliga_2015_16` | 2015/16 西甲中 Barcelona 或 Real Madrid 的全部比赛 | 74 | 2,069 | 271 | 2015-08-23 至 2016-05-14 |
| `clasico` | 2009/10–2017/18 西甲 El Clásico | 18 | 484 | 62 | 2009-11-29 至 2018-05-06 |
| `world_cup` | 2018、2022 世界杯中 Argentina 或 Portugal 的全部比赛 | 20 | 465 | 67 | 2018-06-15 至 2022-12-18 |
| 全部去重 | 以上三个 scope 的并集 | 110 | 2,958 | 393 | 2009-11-29 至 2022-12-18 |

- 2015/16 的两场国家德比同时属于 `laliga_2015_16` 和 `clasico`，所以三个 scope 的场次不能直接相加。
- `laliga_2015_16` 的 74 场 = Barcelona 38 场 + Real Madrid 38 场 − 两场共同比赛。
- 所有点球大战（period 5）均排除；两场加时/点球大战比赛为 `3869321`（Netherlands–Argentina）和 `3869685`（Argentina–France），加时赛保留。
- 共生成 3,083 条 player-match 行（仅包含实际出场分钟 > 0 的球员）。Messi 在全部样本中有 60 条，Ronaldo 有 61 条。

### 1.2 关键定义

- **分钟**：由 StatsBomb lineup 的 position `from`/`to` 区间求和；`to=null` 视为到比赛结束；点球大战不计入。
- **非点球进球（NPG）**：进球中排除点球。
- **xG / npxG**：StatsBomb `statsbomb_xg`，以及排除点球后的非点球 xG。
- **我们的 xG（`xg_best`）**：由 `src/train_xg.py` 生成的 5 折 match-grouped OOF 预测；`xa_best` 是关键传球所对应射门的 `xg_best` 之和。
- **推进传球**：完成传球且终点比起点向前至少 10 个 StatsBomb 坐标单位。
- **推进带球**：carry 终点比起点向前至少 10 个单位。
- **禁区内动作**：球员事件位置满足 `x >= 102` 且 `18 <= y <= 62` 的记录数；包含射门、传球、带球、压迫等，不等同于触球次数。
- **xA**：关键传球所对应射门的 xG 之和。主表中的 xA 使用 StatsBomb xG，`xa_best` 使用我们模型的 xG。
- **关键传球**：去重到一次传球事件的 shot key pass；`xa` 仍会把同一关键传球产生的多次射门都计入。

## 2. xG 模型比较

### 2.1 特征与评估设计

- 特征：17 个数值特征 + 3 个类别特征（`shot_type`、`body_part`、`technique`）。数值特征包括距离、射门角度、到球门中线的横向距离、是否在压力下、是否第一次触球、是否偏转、是否单刀、是否争顶获胜、是否空门、是否带球后射门、是否折射，以及 freeze-frame 中的防守者/队友位置特征。
- 缺失值：数值特征用训练折中位数填充，并加缺失指示；类别特征用训练折众数填充。
- 模型：Logistic Regression（C=3）、Random Forest（500 棵树，`min_samples_leaf=10`）、HistGradientBoosting（100 轮，学习率 0.03，`max_leaf_nodes=15`）和 Base rate。
- 5 折 `GroupKFold`：按 `match_id` 分组，同一场比赛的所有射门始终在同一个 fold，避免同场射门造成的泄漏。
- 时间外测试：以 2019-01-01 为切点，训练集为切点之前的 98 场 / 2,695 次射门 / 353 个进球；测试集是 2022 世界杯的 12 场 / 263 次射门 / 40 个进球。2018 世界杯在训练集中。
- StatsBomb xG 作为外部参考基线：它不是在本地样本上训练的，因此不是与自建模型完全同条件的比较。

### 2.2 指标

| 模型 | CV log loss | CV Brier | CV AUC | 2022 test log loss | test Brier | test AUC | test ECE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Logistic Regression | **0.2930** | 0.0865 | 0.8336 | 0.3185 | 0.0896 | 0.8268 | 0.0558 |
| Random Forest | 0.3010 | 0.0889 | 0.8230 | 0.3197 | 0.0903 | 0.8146 | 0.0478 |
| HistGradientBoosting | 0.3068 | 0.0905 | 0.8112 | 0.3157 | 0.0907 | 0.8168 | 0.0425 |
| Base rate (prior) | 0.3925 | 0.1154 | 无意义* | 0.4282 | 0.1294 | 0.5000 | 0.0211 |
| StatsBomb xG (provider) | — | — | — | **0.3093** | 0.0885 | 0.8391 | 0.0337 |

\* Base rate 每个 fold 的先验略有不同，导致 OOF 预测并非常数，AUC 数值没有解释意义；它的 log loss/Brier 才能反映基准水平。

时间外测试的 bootstrap 95% 置信区间：

| 模型 | test log loss (95% CI) | test Brier (95% CI) |
|---|---|---:|
| Logistic Regression | 0.3185 (0.2351–0.4068) | 0.0896 (0.0644–0.1149) |
| Random Forest | 0.3197 (0.2403–0.4025) | 0.0903 (0.0654–0.1164) |
| HistGradientBoosting | 0.3157 (0.2386–0.3966) | 0.0907 (0.0664–0.1167) |
| StatsBomb xG (provider) | 0.3093 (0.2266–0.3939) | 0.0885 (0.0627–0.1154) |
| Base rate (prior) | 0.4282 (0.3490–0.5145) | 0.1294 (0.0985–0.1631) |

**解读：**

1. 在 5 折 match-grouped CV 上，三个自建模型都明显优于先验基准；逻辑回归最低（0.2930），Random Forest 次之（0.3010），HistGradientBoosting 为 0.3068。
2. 在 2022 世界杯测试集上，HistGradientBoosting 在自建模型中最好（0.3157），但仍略高于 StatsBomb 的 0.3093。263 次射门、40 个进球的测试样本很小，各模型 log loss 的置信区间大幅度重叠，不能据此宣称某个模型显著更好。
3. 因此，本项目按预先设定的规则（CV log loss 最低）选择逻辑回归，用于生成球员级 OOF xG/xA；同时保留 StatsBomb xG 作为对照。球员表同时展示两套口径，避免把模型差异误当成球员差异。
4. 第 2 步的选择规则没有使用 2022 测试集，但测试集本身仍然只有一场赛事级别的样本量，结果应视为诊断而非最终排名。

![xG model comparison](../figures/model_comparison.png)

![Calibration on the 2022 World Cup holdout](../figures/calibration.png)

### 2.3 特征重要性

以下 permutation importance 在 2022 世界杯 holdout 上、以训练集（<2019）拟合的逻辑回归为对象计算，指标为 log loss 的下降；重复 10 次：

| 特征 | 平均重要性 | 标准差 |
|---|---:|---:|
| `distance` | 0.1336 | 0.0292 |
| `ff_opponents_in_cone` | 0.0413 | 0.0096 |
| `body_part` | 0.0267 | 0.0081 |
| `follows_dribble` | 0.0187 | 0.0195 |
| `ff_gk_x` | 0.0186 | 0.0092 |
| `angle_deg` | 0.0149 | 0.0048 |
| `ff_teammates_in_cone` | 0.0138 | 0.0057 |
| `has_freeze_frame` | 0.0130 | 0.0055 |

距离是最重要的特征；freeze-frame 中的“射门路径上有多少防守者”“门将横向位置”和“射门角度”也排在前列。`follows_dribble` 的平均重要性不低，但标准差很大，说明在 263 次测试射门上不稳定。排列重要性是模型诊断，不是因果效应。

![Permutation importance](../figures/feature_importance.png)

## 3. Messi vs Ronaldo：La Liga 2015/16 主样本

选 2015/16 西甲作为主样本，是因为它同时包含两人的完整俱乐部赛季（各 38 场球队比赛），样本量最大、比赛环境最接近。两人在该赛季的直接比较如下。

### 3.1 总量与期望产出

| 指标 | Lionel Messi | Cristiano Ronaldo |
|---|---:|---:|
| 出场（首发） | 33（31） | 36（36） |
| 分钟 | 2,806.3 | 3,276.9 |
| 进球 | 26 | 35 |
| 非点球进球 | 23 | 29 |
| 助攻 | 15 | 10 |
| 射门 | 158 | 228 |
| 射正 | 75 | 97 |
| 点球进球（主罚） | 3（7） | 6（9） |
| StatsBomb xG | 21.26 | 31.97 |
| StatsBomb npxG | 15.78 | 24.92 |
| StatsBomb xA | 11.53 | 5.69 |
| 我们的 `xg_best` | 22.85 | 33.63 |
| 我们的 `npxg_best` | 19.10 | 27.41 |
| 我们的 `xa_best` | 14.90 | 7.11 |

- Ronaldo 多打了约 470 分钟，总进球多 9 个；但按每 90 分钟看，差距缩小为 0.80 vs 0.74 个非点球进球。
- 两人的点球占比都不低：Messi 7 次主罚进 3 球，Ronaldo 9 次主罚进 6 球。这也是后文同时报告总进球与 NPG 的原因。
- 两套 xG 口径下方向一致：Ronaldo 的 xG/npxG 更高，Messi 的 xA 更高；我们的模型给出的 xA 略高于 StatsBomb，但差距很大（14.90 vs 7.11），不影响风格判断。

### 3.2 每 90 分钟的风格指标

| 指标（每 90 分钟） | Lionel Messi | Cristiano Ronaldo |
|---|---:|---:|
| 进球 | 0.83 | 0.96 |
| 非点球进球 | 0.74 | 0.80 |
| 助攻 | 0.48 | 0.27 |
| 射门 | 5.07 | 6.26 |
| 射正 | 2.41 | 2.66 |
| StatsBomb xG | 0.68 | 0.88 |
| StatsBomb npxG | 0.51 | 0.68 |
| StatsBomb xA | 0.37 | 0.16 |
| 关键传球 | 2.37 | 1.21 |
| 推进传球 | 12.12 | 2.61 |
| 进入前场三区的传球 | 26.39 | 10.96 |
| 传入禁区 | 6.16 | 1.51 |
| 推进带球 | 7.31 | 5.60 |
| 带球进入禁区 | 4.49 | 4.20 |
| 成功过人 | 5.74 | 1.48 |
| 过人成功率 | 74.3% | 56.8% |
| 禁区内动作 | 18.86 | 23.89 |
| 失误/被断（turnovers） | 3.88 | 2.91 |
| 传球成功率 | 80.2% | 76.6% |

**主要发现：**

1. **终结端：Ronaldo 更偏高产射手。** 他的射门/90 高 24%（6.26 vs 5.07），禁区内动作/90 高 27%（23.89 vs 18.86），xG/90 和非点球 xG/90 都更高；非点球进球/90 也略高（0.80 vs 0.74）。这不是单纯由点球造成的。
2. **创造端：Messi 的优势更明显。** 他的 xA/90 是 Ronaldo 的约 2.4 倍（0.37 vs 0.16），关键传球/90 接近两倍（2.37 vs 1.21）；推进传球/90 约 4.6 倍（12.12 vs 2.61），传入禁区/90 约 4.1 倍（6.16 vs 1.51）。
3. **持球与推进：Messi 承担更多组织和突破任务。** 他的推进带球/90 为 7.31（Ronaldo 5.60），成功过人/90 为 5.74（Ronaldo 1.48），过人成功率 74.3%（Ronaldo 56.8%）；两人带球进入禁区的频率相近（4.49 vs 4.20），说明 Ronaldo 的“禁区动作”更多来自无球进入禁区后的射门/接球，而 Messi 更多通过持球和传球制造机会。此处“禁区内动作”包含射门、传球、带球、压迫等事件，不是触球数。
4. **效率：两人都高于期望产出。** 按 StatsBomb xG，Messi 的非点球进球 − 非点球 xG 为 +7.22，Ronaldo 为 +4.08；按我们的模型，分别为 +3.90 和 +1.59（Messi 23 − 19.10，Ronaldo 29 − 27.41）。Messi 的射门转化率也更高（26/158 = 16.5% vs 35/228 = 15.4%；非点球口径 23/151 = 15.2% vs 29/219 = 13.2%）。不过，这些差值没有做对手强度、比赛状态和角色调整，不能当作稳定的“射术排名”。

![Messi vs Ronaldo per 90, La Liga 2015/16](../figures/player_per90_laliga.png)

![Goals vs expected output, La Liga 2015/16](../figures/player_laliga_goals_xg.png)

## 4. 跨样本比较

| scope | 球员 | 出场 | 首发 | 分钟 | 进球 | NPG | 助攻 | StatsBomb xG | NPG/90 | xA/90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| La Liga 2015/16 | Messi | 33 | 31 | 2,806.3 | 26 | 23 | 15 | 21.26 | 0.74 | 0.37 |
| La Liga 2015/16 | Ronaldo | 36 | 36 | 3,276.9 | 35 | 29 | 10 | 31.97 | 0.80 | 0.16 |
| El Clásico 2009/10–2017/18 | Messi | 18 | 17 | 1,623.2 | 12 | 8 | 6 | 8.89 | 0.44 | 0.27 |
| El Clásico 2009/10–2017/18 | Ronaldo | 18 | 17 | 1,546.4 | 9 | 6 | 1 | 9.32 | 0.35 | 0.06 |
| World Cup 2018 + 2022 | Messi | 11 | 11 | 1,112.6 | 8 | 4 | 4 | 7.91 | 0.32 | 0.28 |
| World Cup 2018 + 2022 | Ronaldo | 9 | 7 | 686.0 | 5 | 3 | 0 | 4.64 | 0.39 | 0.06 |
| 全部去重样本 | Messi | 60 | 58 | 5,414.2 | 46 | 35 | 25 | 37.77 | 0.58 | 0.33 |
| 全部去重样本 | Ronaldo | 61 | 58 | 5,325.3 | 48 | 37 | 11 | 45.24 | 0.63 | 0.12 |

- **El Clásico**：18 场直接对话中，Messi 12 球 6 助攻，Ronaldo 9 球 1 助攻；Messi 的 NPG/90（0.44 vs 0.35）和 xA/90（0.27 vs 0.06）都更高。StatsBomb xG 反而是 Ronaldo 略高（9.32 vs 8.89），这使 Messi 的“实际产出 − xG”优势更突出。直接对话样本仍然只有 18 场。
- **世界杯**：Messi 8 球 4 助攻（4 个点球进球），Ronaldo 5 球 0 助攻（2 个点球进球）；按 NPG/90 是 Ronaldo 略高（0.39 vs 0.32），但 Messi 的 xA/90 为 0.28 vs 0.06。世界杯总样本只有 20 场，两名球员的球队走到不同阶段，比赛数和分钟也不同，不能把差异全部归因于个人。
- **全部去重样本**：总进球 46 vs 48、助攻 25 vs 11，NPG/90 0.58 vs 0.63，xA/90 0.33 vs 0.12。它只是这 110 场的描述性汇总，不是职业生涯累计。

### 世界杯分届拆分

| 届次 | 球员 | 出场 | 进球 | 助攻 | 分钟 |
|---|---|---:|---:|---:|---:|
| 2018 | Messi | 4 | 1 | 1 | 378.7 |
| 2018 | Ronaldo | 4 | 4 | 0 | 383.2 |
| 2022 | Messi | 7 | 7 | 3 | 733.9 |
| 2022 | Ronaldo | 5 | 1 | 0 | 302.8 |

- 2018 年 Ronaldo 的 4 球包括对 Spain 的帽子戏法；2022 年他只有 5 次出场、3 次首发、302.8 分钟。
- 2022 年 Messi 的 7 球中有 4 个点球；世界杯总样本的“进球/90”因此对点球和球队晋级路径都很敏感。

![Messi vs Ronaldo across scopes](../figures/player_scope_stability.png)

## 5. 局限与不要过度解读的地方

1. **不是生涯数据。** 样本只包括 2015/16 西甲、2009/10–2017/18 西甲国家德比，以及 2018/2022 世界杯中 Argentina/Portugal 的比赛；没有欧冠、国王杯、其他联赛或其他赛季。
2. **样本量和选择偏差。** La Liga 2015/16 是单赛季，El Clásico 只有 18 场，世界杯只有 20 场（Ronaldo 在 2022 年只出场 5 次）。两名球员的球队、对手、出场时间和战术角色不同，样本不是随机对照。
3. **xG 模型与统计不确定性。** 自建模型在 263 次射门的时间外测试中，与 StatsBomb 的差异不显著（置信区间重叠）；球员级 xG/xA 使用 OOF 预测，仍会继承模型误差。我们没有为球员级指标计算置信区间，也没有做多重比较校正。
4. **定义依赖。** “推进”采用 ≥10 个坐标单位的阈值；“禁区内动作”是所有事件位置在对方禁区的计数，包含多种事件类型；xA 会把一次关键传球产生的多次射门都相加。这些定义会改变绝对数值，但不改变本文的主要方向（Ronaldo 的终结/射门更多，Messi 的创造/推进更多）。
5. **事件数据本身。** StatsBomb 事件数据不包含 tracking 数据，无法完整衡量无球跑动、防守站位和压迫质量；`pressures`、`ball_recoveries` 等也不能替代完整的防守评估。
6. **点球。** 总进球包含点球，NPG 排除点球；点球主罚次数和命中率会改变总进球比较，因此本报告同时展示两者。
7. **不能从描述性数据推出“谁更强”。** 更合理的结论是：在这组精选比赛中，两人的进攻分工不同——Ronaldo 更集中在射门与禁区终结，Messi 更多地承担创造、推进和持球突破。

## 6. 复现与文件

### 脚本

| 脚本 | 作用 |
|---|---|
| `src/download_data.py` | 按 `data/selected_matches.json` 下载 StatsBomb 原始 events/lineups JSON 到 `data/raw/` |
| `src/build_dataset.py` | 解析 JSON，生成 matches、shots、player_match_stats |
| `src/train_xg.py` | 训练和比较 xG 模型，生成 OOF 预测、指标、校准表和特征重要性 |
| `src/analyze_players.py` | 构建 Messi/Ronaldo 的 scope 对比表和图表 |
| `src/validate.py` | 检查行数、进球/射门总计、scope 标记、球员分钟和输出文件 |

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

### 主要输出

- 模型指标：`results/model_metrics.csv`、`results/test_metric_confidence_intervals.csv`、`results/feature_importance.csv`、`results/calibration.csv`
- 模型选择：`results/model_selection.json`
- 射门级预测：`data/processed/shots_with_xg.csv`
- 球员对比：`data/processed/player_comparison.csv`、`data/processed/scope_metadata.csv`
- 图表：`figures/` 下的 6 张 PNG

## 数据来源与署名

<p><img src="../figures/statsbomb_logo.jpg" alt="StatsBomb" width="96"></p>

数据来源为 **StatsBomb Open Data**。StatsBomb 的公开数据条款要求，在发布、分享或分发基于该数据的研究、分析或洞察时，注明数据来源为 StatsBomb，并使用其 logo；官方 logo 可从 [StatsBomb Media Pack](https://statsbomb.com/media-pack/) 获取。本项目仅用于公开数据分析与研究展示，不包含 StatsBomb 的专有追踪数据。
