# 足球高阶数据项目：完整赛季、分类统计与中文结果

这个项目用 **StatsBomb Open Data** 的逐事件数据，统计**所有拥有完整赛季/完整赛事**的男子成年比赛；把**联赛、欧冠、世界杯、国家队其他比赛**严格分开，同时保留**完整赛季/赛事**明细和**总体**口径，并生成中文图表与中文报告。

当前纳入 **10 个完整赛季/赛事、1,569 场比赛、39,783 次射门、4,042 个进球、44,665 行球员出场统计（3,868 名球员、92 列指标）**。

> 重要边界：这是 **StatsBomb 开放数据中可获得的完整赛事**，不是现实世界中所有赛季。欧冠在 Open Data 中没有完整赛季（每个赛季只有 1 场决赛），因此欧冠保留分类但统计为 0，不用单场决赛冒充完整赛季。

> 连续生涯专题：梅西与 C罗的 **2014/15–2017/18 连续 4 季西甲/欧冠**，以及 **2014–2022 连续 3 届世界杯**，单独见 [`docs/continuous_comparison.md`](docs/continuous_comparison.md)。该专题使用 Understat、WhoScored、FBref、Sofascore 的外部公开数据，补齐 G/xG、A/xA、推进与突破；它不与上面的 StatsBomb 完整赛季池混算。

> 强队专题：同一连续窗口内，再按**对手当赛季联赛最终前四**拆分，见 [`docs/strong_opponents.md`](docs/strong_opponents.md)。西甲覆盖 2014/15–2017/18，欧冠强队分层覆盖 2016/17–2017/18；欧冠 2014/15–2015/16 无逐场球员进球/助攻表，强队行留空。

## 数据口径

### 分类口径

| 分类 | scope | 场次 | 射门 | 进球 | 状态 |
|---|---|---:|---:|---:|---|
| 联赛（完整赛季合计） | `league` | 1,255 | 32,161 | 3,294 | 4 个完整联赛赛季 |
| 欧冠 | `champions_league` | 0 | 0 | 0 | Open Data 无完整赛季，不统计 |
| 世界杯（完整赛事合计） | `world_cup` | 128 | 3,120 | 326 | 2018 + 2022 |
| 国家队其他比赛 | `national_team_other` | 186 | 4,502 | 422 | 2020/2024 欧洲杯、2024 美洲杯、2023 非洲杯 |
| 总体 | `overall` | 1,569 | 39,783 | 4,042 | 以上比赛按 `match_id` 去重 |

### 完整赛季/完整赛事明细

纳入条件：Open Data 中该 `competition / season` 的男子成年比赛场次**等于该赛事官方完整场次**；只有 1 场或部分场次的赛事不进入统计。

| 赛季/赛事 | scope | 场次 | 射门 | 进球 |
|---|---|---:|---:|---:|
| 2015/16 西甲 | `laliga_2015_16` | 380 | 9,168 | 1,014 |
| 2015/16 英超 | `premier_league_2015_16` | 380 | 9,908 | 988 |
| 2015/16 意甲 | `serie_a_2015_16` | 380 | 9,998 | 951 |
| 2021/22 印度超级联赛 | `indian_super_league_2021_22` | 115 | 3,087 | 341 |
| 2018 世界杯 | `world_cup_2018` | 64 | 1,667 | 157 |
| 2022 世界杯 | `world_cup_2022` | 64 | 1,453 | 169 |
| 2020 欧洲杯 | `euro_2020` | 51 | 1,251 | 131 |
| 2024 欧洲杯 | `euro_2024` | 51 | 1,316 | 107 |
| 2024 美洲杯 | `copa_america_2024` | 32 | 751 | 69 |
| 2023 非洲杯 | `afcon_2023` | 52 | 1,184 | 115 |

完整覆盖审计见 [`data/coverage_audit.csv`](data/coverage_audit.csv)：80 个候选赛季/赛事中 10 个完整并纳入，70 个排除；欧冠 18 个赛季均为每季 1 场决赛，全部排除。统计规则、文件字段和覆盖边界见 [`data/README.md`](data/README.md)。

## 高阶指标

每名球员的**出场时间**由阵容事件重建，带上场/下场时间的替补按真实在场分钟计算；点球与运动战分开；xG/xA 同时保留 StatsBomb 提供值和本项目模型值。核心字段（详见 [`data/README.md`](data/README.md)）：

- 进攻：进球、运动战进球（NPG）、助攻、射门、射正、点球、xG、npxG、xA、关键传球、射门创造传球。
- 传球：总传球、成功传球、推进传球、进入进攻三区、传入禁区、传中、转移、压力下传球成功率。
- 持球：带球次数、推进带球、禁区内触球/动作、被侵犯、丢球、失误停球。
- 防守/对抗：抢断、拦截、封堵、解围、压迫、反压迫、争顶失败、地面对抗成功率。
- 效率：转化率、每脚射门 xG/npxG、传球成功率、带球成功率、每 90 分钟各项指标。

xG 模型使用 **5 折按比赛分组的交叉验证**，Logistic Regression 在 log loss 上优于随机森林、HGB 和先验基线；2022 世界杯作为**完整赛事留出**（不参与训练）。注意：训练池包含 2022 年之后的数据，因此这是**赛事留出**，不是严格时间反事实预测。

| 模型 | 验证/测试口径 | log loss | Brier | AUC | ECE |
|---|---|---:|---:|---:|---:|
| 先验基线 | 5 折 CV | 0.3275 | 0.0909 | 0.4818 | 0.0073 |
| 随机森林 | 5 折 CV | 0.2493 | 0.0708 | 0.8288 | 0.0067 |
| HistGradientBoosting | 5 折 CV | 0.2503 | 0.0709 | 0.8277 | 0.0091 |
| Logistic Regression（选中） | 5 折 CV | 0.2472 | 0.0702 | 0.8314 | 0.0047 |
| Logistic Regression（选中） | 2022 世界杯留出 | 0.2635 | 0.0764 | 0.8479 | 0.0164 |
| StatsBomb xG 外部基线 | 2022 世界杯留出 | 0.2715 | 0.0781 | 0.8299 | 0.0131 |

模型性能接近 StatsBomb 提供值，且测试集指标弱于交叉验证（0.2635 vs 0.2472），说明跨赛事泛化仍有下降，不能把模型 xG 当作客观真值。完整结果见 [`results/model_metrics.csv`](results/model_metrics.csv)、[`results/test_metric_confidence_intervals.csv`](results/test_metric_confidence_intervals.csv) 和 [`results/model_selection.json`](results/model_selection.json)。

## 中文结果与图表

- 完整中文分析报告：[`docs/analysis.md`](docs/analysis.md)
- 连续赛季/连续世界杯专题：[`docs/continuous_comparison.md`](docs/continuous_comparison.md)
- 2014 至退出五大联赛累计专题：[`docs/career_totals.md`](docs/career_totals.md)
- 面对联赛前四（强队）专题：[`docs/strong_opponents.md`](docs/strong_opponents.md)
- 数据集与字段说明：[`data/README.md`](data/README.md)
- 完整覆盖审计：[`data/coverage_audit.csv`](data/coverage_audit.csv)

| 图表 | 内容 |
|---|---|
| [`figures/model_comparison.png`](figures/model_comparison.png) | 2022 世界杯测试集模型 log loss / Brier 对比 |
| [`figures/calibration.png`](figures/calibration.png) | 2022 世界杯预测校准曲线 |
| [`figures/feature_importance.png`](figures/feature_importance.png) | xG 模型特征重要性 |
| [`figures/season_xg_comparison.png`](figures/season_xg_comparison.png) | 各完整赛季/赛事与类别 xG 对数损失，自建模型 vs StatsBomb |
| [`figures/player_laliga_goals_xg.png`](figures/player_laliga_goals_xg.png) | 2015/16 西甲梅西 vs C罗实际产出与预期产出 |
| [`figures/player_per90_laliga.png`](figures/player_per90_laliga.png) | 2015/16 西甲梅西 vs C罗每 90 分钟指标 |
| [`figures/player_percentile_profile.png`](figures/player_percentile_profile.png) | 梅西/C罗 2015/16 西甲前锋池百分位画像 |
| [`figures/player_scope_stability.png`](figures/player_scope_stability.png) | 梅西/C罗在各分类口径下的每 90 分钟表现 |
| [`figures/continuous_laliga_xg_goals.png`](figures/continuous_laliga_xg_goals.png) | 西甲连续 4 季：实际进球/预期进球、实际助攻/预期助攻 |
| [`figures/continuous_laliga_progression.png`](figures/continuous_laliga_progression.png) | 西甲连续 4 季：推进、组织、突破与 2017/18 精确推进 |
| [`figures/continuous_ucl.png`](figures/continuous_ucl.png) | 欧冠连续 4 季：进球、助攻、突破与推进代理 |
| [`figures/continuous_worldcup.png`](figures/continuous_worldcup.png) | 世界杯连续 3 届：产出、xG/xA、推进与突破 |
| [`figures/career_totals.png`](figures/career_totals.png) | 2014 起至退出五大联赛：联赛累计 G/xG、A/xA、推进与突破 |
| [`figures/career_categories.png`](figures/career_categories.png) | 联赛、欧冠、国家队生涯累计对比 |
| [`figures/strong_opponents.png`](figures/strong_opponents.png) | 面对联赛前四：西甲 G/xG、A/xA 与欧冠强队进球/助攻占比 |

## 关键结果

### 2015/16 西甲：梅西 vs C罗

两人都完整覆盖该赛季，以下为**每 90 分钟**，括号内为赛季总计：

| 指标 | 梅西 | C罗 |
|---|---:|---:|
| 出场/首发 | 33 / 31 | 36 / 36 |
| 分钟 | 2,806.3 | 3,276.9 |
| 进球（NPG） | 26（23） | 35（29） |
| 助攻 | 15 | 10 |
| 射门 / 射正 | 158 / 75 | 228 / 97 |
| 非点球 xG/90（自建模型） | 0.52 | 0.67 |
| NPG − npxG（自建模型） | +6.74 | +4.60 |
| xA/90（自建模型） | 0.41 | 0.16 |
| 关键传球/90 | 2.37 | 1.21 |
| 推进传球/90 | 12.12 | 2.61 |
| 传入禁区/90 | 6.16 | 1.51 |
| 进攻三区传球/90 | 26.39 | 10.96 |
| 带球成功/90 | 5.74 | 1.48 |
| 禁区内动作/90 | 18.86 | 23.89 |

### 连续赛季与连续世界杯（梅西 vs C罗）

- 西甲 2014/15–2017/18 连续 4 季：梅西 140 球 / 118.83 xG（1.18，相对偏差 (G−xG)/xG=+0.18）、55 助攻 / 62.54 xA（0.88，(A−xA)/xA=−0.12）；C罗 134 球 / 127.31 xG（1.05，+0.05）、38 助攻 / 32.32 xA（1.18，+0.18）。梅西的 xGChain/90 为 1.41、C罗 1.18；成功过人/90 为 4.52 vs 1.28。
- 欧冠 2014/15–2017/18 连续 4 季：梅西 39 场 33 球 10 助攻，C罗 50 场 53 球 15 助攻；该窗口公开逐球员数据没有 xG/xA，故 G/xG、A/xA 与相对偏差率均为空。
- 世界杯 2014/2018/2022 连续 3 届：梅西 18 场 12 球 5 助攻，C罗 12 场 6 球 1 助攻；2018+2022 有 xG/xA 的两届，梅西 8 球 / 7.91 xG（1.01，+0.01）、4 助攻 / 3.43 xA（1.16，+0.16），C罗 5 球 / 4.64 xG（1.08，+0.08）、0 助攻 / 0.43 xA（0.00，−1.00）。

完整逐季表、口径和限制见 [`docs/continuous_comparison.md`](docs/continuous_comparison.md)。

### 生涯累计（2014 至退出五大联赛，不分年）

- **联赛 2014/15–2022/23（各 9 季合并）**：梅西 301 场 253 球 126 助攻，219.9 xG / 129.8 xA，G/xG **1.15**、A/xA **0.97**；C罗 265 场 234 球 57 助攻，229.5 xG / 52.2 xA，G/xG **1.02**、A/xA **1.09**。联赛 PrgP/90 为 **10.35 vs 3.56**，PrgC/90 为 **5.56 vs 4.34**，成功过人/90 为 **4.38 vs 1.36**（推进/带球为 6 季 FBref 覆盖，过人为 3 季估算 + 6 季 FBref）。
- **欧冠 2014/15 起至各自最后一次出场**：梅西 77 场 62 球 22 助攻，C罗 80 场 73 球 19 助攻；公开逐球员数据没有 xG/xA 与 progressive，相关比率和推进字段留空，不补 0。
- **国家队 2014–2022（公开完整赛事，不分年）**：2014/2018/2022 世界杯，C罗另含 2020 欧洲杯；梅西 18 场 12 球 5 助攻，C罗 16 场 11 球 2 助攻。xG 覆盖窗口内梅西 8 球 / 7.9 xG（1.01）、C罗 10 球 / 9.5 xG（1.05）；2014 世界杯无 xG/xA，A/xA 只按覆盖赛事计算（梅西 1.16、C罗 0.60）。不包含欧洲杯 2016、美洲杯、欧国联、预选赛和友谊赛。

完整累计表、覆盖率和限制见 [`docs/career_totals.md`](docs/career_totals.md)。

### 面对联赛前四（强队拆分）

- 西甲 2014/15–2017/18 4 季，强队均为该赛季最终前四，每季各 6 场球队比赛、窗口 24 场：
  - 梅西：强队 14 球 / 12.93 xG（G/xG **1.08**）、6 助攻 / 9.26 xA（A/xA **0.65**）；全部对手为 140 球 / 118.83 xG（1.18）、55 助攻 / 62.54 xA（0.88）。
  - C罗：强队 15 球 / 17.70 xG（G/xG **0.85**）、0 助攻 / 2.13 xA（A/xA **0.00**）；全部对手为 134 球 / 127.31 xG（1.05）、38 助攻 / 32.32 xA（1.18）。
- 欧冠 2016/17–2017/18 两个赛季，强队为对手所属五大联赛当赛季最终前四：
  - 梅西强队 7 球 1 助攻（占该窗口全赛事 17 球 4 助攻的 **41.2% / 25.0%**）；C罗强队 22 球 3 助攻（占 27 球 8 助攻的 **81.5% / 37.5%**）。
  - 欧冠逐球员没有 xG/xA；2014/15–2015/16 也没有本地逐场进球/助攻表，强队行留空。
- StatsBomb 2015/16 西甲高阶补充：梅西对前四 5 场 348.5 分钟，2 球 / 0.97 xG、0 助攻 / 0.88 xA、PrgP 54 / PrgC 34；C罗对前四 6 场 553.9 分钟，1 球 / 1.90 xG、0 助攻 / 0.13 xA、PrgP 15 / PrgC 48。

完整口径、逐季表和逐场文件见 [`docs/strong_opponents.md`](docs/strong_opponents.md)。

### 分类口径（不混算）

`scope_metadata.csv` 保留 15 个 scope（含 0 场的欧冠）；有球员记录的是 14 个非空 scope。`player_comparison.csv` 保留每名球员各自有数据的 scope；`player_comparison_common.csv` 只保留**两名球员在同一 scope 都有数据**的行，避免 Euro 2020、Euro 2024、Copa 2024 等单边赛事进入直接对比。联赛、世界杯、国家队其他、总体不会互相混算；`overall` 是跨类别汇总，类别合计不能重复相加。

### 开放数据限制

- 只有事件数据，没有球员追踪/空间控制数据；压迫、推进、禁区内动作是事件代理指标，不是身体负荷或防守站位指标。
- 欧冠没有完整赛季；欧洲杯、美洲杯、非洲杯等只覆盖 Open Data 中的完整赛事，不能代表全部国家队比赛。
- 联赛质量、国家队强度、赛事规则不同；分类统计避免混算，但跨类别比较仍需要谨慎解释。
- 少数历史阵容没有完整分钟区间（23 条出场事件无法形成分钟区间，已跳过并审计）；点球大战不计入常规时间射门/进球。
- 小组赛样本与淘汰赛样本差异大；小样本 scope 的每 90 分钟值波动大，不能当稳定性结论。

## 复现

```powershell
D:\足球\.venv\Scripts\python.exe -X utf8 src\download_data.py --kind events
D:\足球\.venv\Scripts\python.exe -X utf8 src\download_data.py --kind lineups
D:\足球\.venv\Scripts\python.exe -X utf8 src\build_selection.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\build_dataset.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\train_xg.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\analyze_players.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\build_continuous_comparison.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\build_strong_opponents.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\build_career_totals.py
D:\足球\.venv\Scripts\python.exe -X utf8 src\validate.py
```

当前验证输出：

```text
OK: 1569 matches, 39783 shots, 4042 goals, 44665 player-match rows
OK: scopes={'scope_laliga_2015_16': 380, ..., 'scope_champions_league': 0, ..., 'scope_overall': 1569}
OK: selected player xG model = Logistic Regression
OK: continuous comparison = 22 season rows, 6 windows; UCL xG/xA remains unavailable
OK: strong opponents = 16 La Liga season rows, 4 La Liga windows, 16 UCL season rows; UCL 2014/15-2015/16 strong split unavailable
OK: career totals = 6 rows, 55 columns; UCL xG/xA remains unavailable
```

（实际输出会完整打印 15 个 scope 的字典，这里中间部分用省略号表示。）

连续专题、生涯累计专题和强队专题的 `data/processed/*.csv` 与图表已提交到仓库，可直接查看；重新运行这些构建脚本需要本地准备其外部原始快照（Understat、WhoScored/Kaggle、FBref、Sofascore、Kaggle UCL），这些原始快照不提交，路径见 [`data/README.md`](data/README.md) 的相关专题章节。

## 数据来源

StatsBomb Open Data：<https://github.com/statsbomb/open-data>。主项目只使用公开可下载的赛事事件与阵容文件；不包含 StatsBomb 未开放的私有数据。

连续生涯专题另外使用：Understat（2014/15–2017/18 西甲逐季球员 xG/xA/xGChain/xGBuildup）、WhoScored/Kaggle 球员统计（过人、传球、出场分钟）、FBref（2017/18 西甲精确 PrgP/PrgC/take-on）和 Sofascore（2014/15–2017/18 欧冠逐季球员统计、2014 世界杯基础统计）。生涯累计专题使用 Understat 五大联赛 2014/15–2022/23 球员赛季表、FBref Top 5 2017/18–2022/23 的 PrgP/PrgC/take-on、WhoScored 2014/15–2016/17 每场成功过人、Kaggle UCL 2003–2026（SofaScore）球员赛季/逐场表、StatsBomb 2018/2022 世界杯与 C罗 2020 欧洲杯，以及 SofaScore 2014 世界杯基础统计。强队专题额外使用 Understat `shot_data.csv`/`match_info.csv`（按对手分层）和欧冠 2016–2022 Kaggle Excel 的 `matches` / `goals` 工作表（仅 2016/17–2017/18 有逐场球员进球/助攻）。各来源的指标定义和缺失见 [`data/README.md`](data/README.md)。
