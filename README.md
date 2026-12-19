# Football · Messi vs Ronaldo 高阶数据分析

基于 **StatsBomb Open Data** 的 110 场精选比赛，构建射门级特征表和球员-比赛表，比较 3 个自建 xG 模型与 StatsBomb xG，并分析 Lionel Messi 与 Cristiano Ronaldo 的终结、创造和推进表现。

> 这是精选比赛样本，不是两人的完整职业生涯数据。

## 核心发现

- **La Liga 2015/16（主样本）**：Ronaldo 35 球、29 个非点球进球、228 次射门；Messi 26 球、23 个非点球进球、158 次射门。按每 90 分钟，Ronaldo 的非点球进球略高（0.80 vs 0.74）。
- **Messi 的创造和推进优势明显**：15 次助攻 vs 10 次；StatsBomb xA 11.53 vs 5.69；xA/90 0.37 vs 0.16；推进传球/90 12.12 vs 2.61；成功过人/90 5.74 vs 1.48。
- **Ronaldo 更集中在射门和禁区终结**：射门/90 6.26 vs 5.07；禁区内动作/90 23.89 vs 18.86；非点球 xG/90 0.68 vs 0.51。
- **xG 模型**：5 折 match-grouped CV 中逻辑回归最好（log loss 0.2930）；2022 世界杯时间外测试中 HistGradientBoosting 最好（0.3157），StatsBomb xG 为 0.3093，差异的置信区间重叠。
- **跨样本**：El Clásico 和世界杯样本中 Messi 的 xA/90 仍高于 Ronaldo；非点球进球/90 则随样本变化。

详细信息、表格和限制说明见 **[完整分析报告](docs/analysis.md)**。

![Messi vs Ronaldo per 90, La Liga 2015/16](figures/player_per90_laliga.png)

## 项目内容

| 部分 | 内容 |
|---|---|
| 数据 | 110 场比赛、2,958 次射门、393 个进球、3,083 条球员-比赛行 |
| 特征 | 射门距离/角度、身体部位、技术、freeze-frame 防守者与门将位置等 20 个特征 |
| 模型 | Logistic Regression、Random Forest、HistGradientBoosting、Base rate；StatsBomb xG 作为外部基线 |
| 分析 | Messi / Ronaldo 在 La Liga 2015/16、El Clásico、2018/2022 世界杯等 scope 下的总量与 per-90 指标 |
| 验证 | `src/validate.py` 检查行数、进球/射门总计、scope 标记、球员分钟和输出文件 |

## 目录结构

```text
Football/
├─ data/
│  ├─ selected_matches.json       # 110 场比赛清单与 scope
│  ├─ README.md                   # 数据字典与选择逻辑
│  └─ processed/                  # 处理后的 CSV（不提交原始 JSON）
├─ docs/
│  └─ analysis.md                 # 完整中文分析报告
├─ figures/                       # xG 模型与球员对比图
├─ results/                       # 模型指标、校准表、特征重要性
├─ src/
│  ├─ download_data.py            # 下载 StatsBomb 原始 events/lineups
│  ├─ build_dataset.py            # 解析 JSON，生成数据表
│  ├─ train_xg.py                 # 训练/比较 xG 模型
│  ├─ analyze_players.py          # Messi/Ronaldo 对比
│  └─ validate.py                 # 数据完整性检查
├─ requirements.txt
└─ .gitignore
```

## 快速复现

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

`src/download_data.py` 会从 jsDelivr 镜像下载 StatsBomb Open Data 的 events/lineups JSON 到 `data/raw/`。仓库只提交处理后的 CSV，因此克隆后需要先下载原始数据再运行 `build_dataset.py`。`validate.py` 最后应输出：

```text
OK: 110 matches, 2,958 shots, 393 goals, 3,083 player-match rows
OK: Messi 60 matches / 46 goals / 25 assists; Ronaldo 61 / 48 / 11 in the selected sample
OK: selected player xG model = Logistic Regression
```

## 数据与署名

<p><img src="figures/statsbomb_logo.jpg" alt="StatsBomb" width="96"></p>

数据来源为 **StatsBomb Open Data**。StatsBomb 的公开数据条款要求在发布、分享或分发基于该数据的研究、分析或洞察时注明数据来源为 StatsBomb，并使用其 logo；官方 logo 可从 [StatsBomb Media Pack](https://statsbomb.com/media-pack/) 获取。

本仓库不包含 StatsBomb 的专有追踪数据，仅使用公开的事件级数据。模型和指标的复现细节见 [docs/analysis.md](docs/analysis.md)。
