# 2014+ 指标源提取

本目录是 `D:/足球/Football/src/build_career_2014_present.py` 的输入，只保留梅西/C罗 2014 年以来的相关行。原始比赛/赛季 JSON 仍保存在仓库外的 `D:/足球/sofascore_data`。

| 文件 | 行数 | 来源 | 用途 |
|---|---:|---|---|
| `understat_messi_ronaldo_2014_2022.csv` | 19 | Understat 球员赛季表 | 五大联赛赛季 xG、xA、xGChain、xGBuildup；2014/15–2022/23 |
| `fbref_messi_ronaldo_2017_2023.csv` | 13 | FBref 球员赛季进阶表 | 联赛 PrgC、PrgP、Take-Ons、Expected xG/xA；2017/18–2022/23 |
| `whoscored_messi_ronaldo_2014_2019.csv` | 10 | WhoScored/Kaggle 球员赛季表 | 2014/15 西甲成功过人估算（`apps_total × dribbles_per_game`） |
| `statsbomb_messi_ronaldo_2014_2026.csv` | 103 | StatsBomb Open Data 逐场统计 | 2015/16 西甲、2018/2022 世界杯、欧洲杯、美洲杯的逐场 xG/xA、progressive、带球 |
| `statsbomb_2018_world_cup_messi_ronaldo.csv` | 16 | StatsBomb Open Data | 2018 世界杯逐场校验样本，不参与主构建 |

筛选原则：

- 球员限定为 Lionel Messi 与 Cristiano Ronaldo。
- 只保留比赛日期或赛季起始年在 2014 年及以后的行。
- 赛事限定为联赛（五大联赛、MLS、沙特联）、欧冠、世界杯、欧洲杯、美洲杯等当前口径会用到的比赛。
- 没有数据的字段保留为空，不做插值；具体覆盖和来源以 `../processed/career_coverage.csv` 为准。

source 解释：

- Understat 的 xG/xA/xGChain/xGBuildup 是模型估计值，按赛季汇总后进入总计；它们与 StatsBomb、SofaScore 的 xG 不是同一模型。
- FBref 的 PrgC/PrgP 用于推进指标；Expected_xG/Expected_xA 虽已提取，但没有进入当前 xG/xA 来源优先级，不参与总计，仅用于 README 的模型比较。
- StatsBomb 的 2015/16 西甲 xG/xA 在同组被 Understat 优先覆盖；当前实际使用的是该组的推进指标。
- WhoScored 只用于 2014/15 西甲成功过人估算，不用于其他赛季或 xG/xA。
- StatsBomb 的逐场 xG/xA 用于 2018/2022 世界杯、2024 美洲杯、2020/2024 欧洲杯等；2015/16 西甲只用于推进指标。
