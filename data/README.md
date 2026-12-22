# 数据字典

本目录只包含 2014 至今的梅西/C罗数据。流程脚本见 [`../src/`](../src/)，总体口径见 [`../README.md`](../README.md)。

## 文件

| 文件 | 行数 | 粒度 |
|---|---:|---|
| `processed/career_totals.csv` | 12 | 球员 × 六种口径（联赛、欧冠、世界杯、国家队其他比赛、国家队合计、全部赛事） |
| `processed/career_group_totals.csv` | 97 | 球员 × 赛事 × 赛季 |
| `processed/career_match_log.csv` | 1,189 | 球员 × 比赛 |
| `processed/career_coverage.csv` | 97 | 球员 × 赛事 × 赛季的来源与覆盖审计 |
| `sources/*.csv` | 5 个文件 | 进入构建脚本的 2014+ 指标源筛选结果 |

CSV 使用 UTF-8 with BOM；空单元格表示缺少数据，不是 0。`match_id` 和 `season_id` 是 SofaScore 的原始 ID。

## career_totals.csv

身份与范围：

- `player_key`, `player`, `player_zh`：`messi`/`ronaldo`、英文名、中文名。
- `scope`：固定为 `2014_present`。
- `category`, `category_zh`：`league` / `champions_league` / `world_cup` / `national_other` / `national_team` / `overall`。
- `competitions`、`competition_seasons`、`first_match_date`、`last_match_date`：该口径覆盖的赛事清单、赛事-赛季数、首末比赛日期。

基础与来源覆盖：

- `matches`, `starts`, `starts_covered_matches`, `minutes`, `minutes_covered_matches`。
- `goals`, `goals_covered_matches`, `assists`, `assists_covered_matches`。
- `shots`, `key_passes`, `passes`, `passes_completed`, `big_chances_created`。
- `base_source`：基础统计来自 SofaScore 赛季文件、逐场事件或两者回退的组合。
- `goals_coverage` / `assists_coverage` / `starts_coverage` / `minutes_coverage`：有相应记录的场次比例。

xG / xA 与来源窗口：

- `xg`, `xg_matches`, `xg_minutes`, `goals_xg_window`：xG 合计、xG 覆盖场次数、覆盖场次分钟数、同一批覆盖场次中的实际进球。
- `xa`, `xa_matches`, `xa_minutes`, `assists_xa_window`：同上，对应助攻。
- `xg_source`, `xa_source`：使用的来源；混合来源用分号分隔。
- `xg_chain`, `xg_buildup` 及对应的 `*_matches`, `*_minutes`, `*_source`：Understat 的 xGChain / xGBuildup；没有 Understat 覆盖时为空。
- `xg_coverage` / `xa_coverage`、`xg_minute_coverage` / `xa_minute_coverage`：按场次或分钟计覆盖率。
- `xg_per90`, `xa_per90`：按各自的 `xg_minutes` / `xa_minutes` 折算。
- `goals_per_xg`, `assists_per_xa`, `goals_minus_xg`, `assists_minus_xa`：只使用 `goals_xg_window` / `assists_xa_window`，不是用全段进球/助攻除以部分覆盖的 xG/xA。
- `goals_minus_xg_per_xg = (goals_xg_window - xg) / xg`，`assists_minus_xa_per_xa = (assists_xa_window - xa) / xa`：终结/助攻相对期望值的归一化差；覆盖窗口内分母为 0 时留空。

推进与过人：

- `progressive_carries`, `progressive_carries_matches`, `progressive_carries_minutes`, `progressive_carries_source`。
- `progressive_passes`, `progressive_passes_matches`, `progressive_passes_minutes`, `progressive_passes_source`。
- `dribbles_completed`, `dribbles_attempted`, `dribbles_matches`, `dribbles_minutes`, `dribbles_source`。
- `progressive_carries_coverage`, `progressive_passes_coverage`, `dribbles_coverage`。

比率：

- `goals_per90`, `assists_per90`, `shots_per90`, `key_passes_per90`, `passes_per90`, `passes_completed_per90`, `big_chances_created_per90`, `progressive_carries_per90`, `progressive_passes_per90`, `dribbles_completed_per90`。
- `pass_accuracy = passes_completed / passes`。
- `dribble_success_rate = dribbles_completed / dribbles_attempted`；没有尝试数时为空的场次，不反推尝试数。

## career_group_totals.csv

粒度是“球员 × 赛事 × 赛季”。包含以下额外字段：

- `tournament`, `season`, `season_id`, `first_match_date`, `last_match_date`。
- `base_source`, `dribble_override`。
- `event_stats_matches`：有 SofaScore 逐场统计的场次数。
- 基础、xG/xA、推进、过人的全部计数、窗口和来源列；字段名与 `career_totals.csv` 一致，并包含 `goals_minus_xg`、`goals_minus_xg_per_xg`、`assists_minus_xa`、`assists_minus_xa_per_xa`；不含汇总层面才有的覆盖比率和其他 per-90 列。
- `dribbles_completed_source`, `dribbles_attempted_source`：分别记录成功过人和尝试过人的来源；`dribbles_source` 是概括性的来源标签。
- 2014/15 西甲两组 `dribble_override=True`，成功过人来自 WhoScored 估算，尝试过人为空。

## career_match_log.csv

逐场数据（SofaScore）：

- 身份与时间：`player_key`, `player`, `player_zh`, `match_id`, `date`, `season`, `season_id`, `category`, `category_zh`, `tournament`。
- 比赛信息：`team`, `opponent`, `home_away`（`H`/`A`）, `score`, `result`（`W`/`D`/`L`）, `status_description`。
- 表现：`minutes`, `rating`, `goals`, `assists`, `shots`, `key_passes`, `passes`, `passes_completed`, `big_chances_created`, `dribbles_completed`, `dribbles_attempted`。
- 逐场高阶：`xg_event`, `xa_event`, `progressive_carries_event`。这些是 SofaScore 事件字段；赛季级 xG/xA（如 Understat、StatsBomb）只进入分组/总计，不倒推分配到逐场。
- 缺少 SofaScore 逐场事件的少数国家队比赛，逐场字段留空；赛事-赛季总计在有赛季文件时仍使用赛季文件。

## career_coverage.csv

与 `career_group_totals.csv` 一一对应，用于审计：

- `matches`, `minutes`, `starts`, `event_stats_matches`。
- `base_source`、`xg_source`、`xa_source`、`progressive_carries_source`、`progressive_passes_source`、`dribbles_source`。
- 各指标的 `*_matches`, `*_minutes`。
- `notes`：例如 2014/15 西甲过人情算、“No SofaScore season file”、“event stats only x/y matches”、“xG unavailable”等。

## sources/

- `understat_messi_ronaldo_2014_2022.csv`：19 行，联赛赛季 xG/xA/xGChain/xGBuildup。
- `fbref_messi_ronaldo_2017_2023.csv`：13 行，联赛赛季 PrgC/PrgP/Take-Ons/Expected xG/xA。
- `statsbomb_messi_ronaldo_2014_2026.csv`：103 行，统计池内赛事的逐场 xG/xA/progressive。
- `statsbomb_2018_world_cup_messi_ronaldo.csv`：16 行，2018 世界杯逐场校验样本。
- `whoscored_messi_ronaldo_2014_2019.csv`：10 行，含 2014/15 西甲成功过人估算依据。

这些文件只保留进入本项目 2014+ 口径的球员与赛事；原始 SofaScore JSON 不在仓库内，默认位于 `D:/足球/sofascore_data`。
