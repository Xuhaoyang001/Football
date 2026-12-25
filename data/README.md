# 数据字典

本目录只包含 2014 至今的梅西/C罗数据。流程脚本见 [`../src/`](../src/)，总体口径见 [`../README.md`](../README.md)。

**完整赛季口径**：数据快照截至 2026-12-25；`processed/` 的逐场、分组、强队、关键球和 `clean/` 四源表均只保留此时已经完整结束的赛事-赛季。与主表同口径，赛季不能仅按自然年判断，必须看赛事-赛季的结束状态。因此梅西/C罗合计 1,167 场（剔除 4 个进行中的生涯赛事-赛季，共 22 场；梅西的 MLS 2026 已确认于 12 月 18 日结束并保留），SofaScore 清洗表 136 行（142 条原始快照先去重 1 条，再剔除 5 个未完整结束的赛事-赛季）。所有行均为赛季最终口径，`top4_provisional` 保留但本快照全为 0。

## 文件

| 文件 | 行数 | 粒度 |
|---|---:|---|
| `processed/career_totals.csv` | 12 | 球员 × 六种口径（联赛、欧冠、世界杯、国家队其他比赛、国家队合计、全部赛事），含关键球列 |
| `processed/career_group_totals.csv` | 93 | 球员 × 赛事 × 完整赛季 |
| `processed/career_match_log.csv` | 1,167 | 球员 × 比赛，含强队标记和关键球判定 |
| `processed/career_coverage.csv` | 93 | 球员 × 赛事 × 完整赛季的来源与覆盖审计 |
| `processed/career_strong_totals.csv` | 4 | 球员 × 联赛/欧冠强队 |
| `processed/career_strong_group_totals.csv` | 43 | 球员 × 强队口径 × 赛事/完整赛季 |
| `processed/career_key_goal_totals.csv` | 12 | 球员 × 六种口径的关键球 |
| `processed/career_key_goal_group_totals.csv` | 93 | 球员 × 赛事 × 完整赛季的关键球 |
| `sources/*.csv` | 5 个文件 | 进入构建脚本的 2014+ 指标源筛选结果 |
| `clean/sofascore_player_seasons.csv` | 136 | 球员 × 赛事 × 完整赛季 × 球队（SofaScore 原始赛季快照清洗） |
| `clean/understat_player_seasons.csv` | 19 | 球员 × 联赛 × 赛季 × 球队 |
| `clean/fbref_player_seasons.csv` | 13 | 球员 × 联赛 × 赛季 × 球队 |
| `clean/whoscored_player_seasons.csv` | 10 | 球员 × 联赛 × 赛季 × 球队 |
| `clean/manifest.json` | — | 清洗表行数、来源 URL、快照日期与访问限制 |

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

关键球（与 `career_key_goal_totals.csv` 对应行一致）：

- `key_goal_evaluated_matches`, `key_goal_evaluated_goals`, `key_goal_minutes`：可用于判定的场次、进球和分钟。
- `key_goal_matches`：至少有一个严格关键球的场次；`key_goal_coverage_matches` / `key_goal_coverage_goals` / `key_goal_minutes_coverage`：可判定场次、进球、分钟占总量的比例。
- `key_goals`, `equalizing_goals`, `go_ahead_goals`, `key_goals_broad`, `goals_while_trailing`, `goals_while_tied`。
- `key_goal_evaluated_goals`, `key_goal_minutes`, `key_goals_per90`, `key_goal_share`, `key_goals_broad_per90`, `key_goal_share_broad`。

## career_group_totals.csv

粒度是“球员 × 赛事 × 赛季”。包含以下额外字段：

- `tournament`, `season`, `season_id`, `first_match_date`, `last_match_date`。
- `base_source`, `dribble_override`。
- `event_stats_matches`：有 SofaScore 逐场统计的场次数。
- 基础、xG/xA、推进、过人的全部计数、窗口和来源列；字段名与 `career_totals.csv` 一致，并包含 `goals_minus_xg`、`goals_minus_xg_per_xg`、`assists_minus_xa`、`assists_minus_xa_per_xa`；不含汇总层面才有的覆盖比率和其他 per-90 列。
- `dribbles_completed_source`, `dribbles_attempted_source`：分别记录成功过人和尝试过人的来源；`dribbles_source` 是概括性的来源标签。
- 2014/15 西甲两组 `dribble_override=True`，成功过人来自 WhoScored 估算，尝试过人为空。

## career_strong_totals.csv / career_strong_group_totals.csv

- `scope` 为 `2014_present_top4`；`category` 仍是原始类别（仅 `league` 或 `champions_league`），`strong_scope` 标识强队口径。
- `strong_scope` / `opponent_definition`：联赛前四或欧冠五大联赛前四的判定说明。
- `matches`, `minutes`, `goals`, `assists`, `shots`, `key_passes`, `passes`, `passes_completed`, `big_chances_created`, `dribbles_completed`, `dribbles_attempted`。
- `xg_event`, `xa_event`, `progressive_carries_event`：来自 SofaScore 逐场事件，不是 `career_totals.csv` 的 xG/xA 主来源。
- `xg_event_matches`, `xg_event_minutes`, `xa_event_matches`, `xa_event_minutes`, `progressive_carries_event_matches`, `progressive_carries_event_minutes`：各自的覆盖窗口。
- `goals_per90`, `assists_per90`, `shots_per90`, `key_passes_per90`, `passes_per90`, `passes_completed_per90`, `big_chances_created_per90`, `dribbles_completed_per90`, `dribbles_attempted_per90`, `xg_event_per90`, `xa_event_per90`, `progressive_carries_event_per90`。
- `pass_accuracy`, `dribble_success_rate`, `xg_event_coverage`, `xa_event_coverage`, `progressive_carries_event_coverage`, `minutes_coverage`。
- 分组文件额外带 `season`, `tournament`, `season_id`；当前 43 行，均为完整赛季。逐场的 `top4_provisional` 字段保留用于兼容；本快照没有进行中赛季，全部为 0。

## career_key_goal_totals.csv / career_key_goal_group_totals.csv

- `category`：六种口径；`category_zh` 为中文名。
- `key_goal_evaluated_matches`, `key_goal_evaluated_goals`, `key_goal_minutes`：进入判定的场次、进球和分钟。
- `key_goals` = `equalizing_goals` + `go_ahead_goals`；`key_goals_broad` = `goals_while_trailing` + `goals_while_tied`。
- `key_goal_matches`：有严格关键球的场次；`key_goal_coverage_matches` / `key_goal_coverage_goals` / `key_goal_minutes_coverage`：可判定场次、进球、分钟占总量的比例。
- `key_goals_per90`, `equalizing_goals_per90`, `go_ahead_goals_per90`, `key_goals_broad_per90`, `goals_while_trailing_per90`, `goals_while_tied_per90`；每分钟按 `key_goal_minutes`。
- `key_goal_share`, `key_goal_share_broad`：严格/广义关键球占可判定进球的比例。
- 分组文件额外带 `season`, `tournament`, `season_id`；当前 93 行，均为完整赛季。

## career_match_log.csv

逐场数据（SofaScore）：

- 身份与时间：`player_key`, `player`, `player_zh`, `match_id`, `date`, `season`, `season_id`, `category`, `category_zh`, `tournament`。
- 比赛信息：`team`, `opponent`, `home_away`（`H`/`A`）, `score`, `result`（`W`/`D`/`L`）, `status_description`。
- 表现：`minutes`, `rating`, `goals`, `assists`, `shots`, `key_passes`, `passes`, `passes_completed`, `big_chances_created`, `dribbles_completed`, `dribbles_attempted`。
- 逐场高阶：`xg_event`, `xa_event`, `progressive_carries_event`。这些是 SofaScore 事件字段；赛季级 xG/xA（如 Understat、StatsBomb）只进入分组/总计，不倒推分配到逐场。
- 强队判定：`opponent_league`, `opponent_league_rank`, `is_top4_opponent`, `top4_scope`, `top4_status`, `top4_provisional`。`top4_status` 取 `top4` / `not_top4` / `not_big_five` / `not_applicable`。
- 关键球判定：`key_goal_status`, `espn_event_id`, `espn_score`, `timeline_player_goals`, `key_goals`, `equalizing_goals`, `go_ahead_goals`, `key_goals_broad`, `goals_while_trailing`, `goals_while_tied`, `key_goal_evaluated`, `timeline_score_matches`。`key_goal_status` 取 `ok` / `no_goals` / `goals_missing` / `timeline_goal_count_mismatch`；`key_goal_evaluated=1` 才进入关键球汇总。
- `timeline_score_matches=0` 表示 ESPN 时间线比分和 SofaScore 的最终比分不一致；点球大战时 SofaScore 可能把点球计入比分，而 ESPN 使用常规/加时比分。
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

强队排名和关键球时间线来自 ESPN 公开接口，缓存默认位于 `D:/足球/espn_cache`，不在仓库内；ESPN 不提供 xG/xA 模型。关键球的逐场判定状态见 `career_match_log.csv` 的 `key_goal_status`。

## clean/ 四源清洗表

`data/clean/` 中每个来源一张表，均只包含 2014 年及以后、且截至 2026-12-25 已经完整结束的梅西/C罗赛事-赛季记录。输出使用 UTF-8 with BOM；空单元格表示来源未提供该统计，不表示 0。所有表均保留 `source`, `player_key`, `player`；SofaScore 和 WhoScored 表另含 `player_zh`。赛季用 `season`（跨年赛季如 `2014/15`）和 `season_start`（起始年，如 `2014`）表示。

### sofascore_player_seasons.csv

- 数据来源：本机保存的 SofaScore 球员赛季原始 JSON，覆盖 2014–2026 年已完整结束的赛季，包含生涯主表四类赛事以外的完整赛季；`in_career_scope` 可筛回主表使用的 `league` / `champions_league` / `world_cup` / `national_other`，其他赛事记为 `other`。
- 身份与范围：`sofascore_player_id`, `category`, `category_zh`, `tournament`, `tournament_id`, `season_id`, `team`, `team_id`。
- 统计列：`appearances`, `starts`, `minutes`, `goals`, `assists`, `penalty_goals`, `shots`, `shots_on_target`, `key_passes`, `big_chances_created`, `expected_goals`, `expected_assists`, `expected_goals_on_target`, `total_passes`, `accurate_passes`, `pass_accuracy_pct`, `successful_dribbles`, `attempted_dribbles`, `dribble_success_pct`, `touches`, `average_rating`, `total_rating`, `rating_matches`, `yellow_cards`, `red_cards`。
- 清洗：赛季标签由原始 `year/name` 统一；同一球员、赛事、赛季、球队有多个缓存快照时保留出场/分钟更完整的一条（当前 142 条原始快照先去重 1 条，再剔除 5 个未完整结束的赛事-赛季，得到 136 行）；不把空值填成 0。整组剔除的五行是：C罗 沙特联 2026/27、C罗 欧国联 2026/27、C罗 亚冠精英联赛 2026/27、C罗 沙特超级杯 2026/27、梅西 俱乐部友谊赛 2026。梅西的 MLS 2026 在 MLS Cup 于 12 月 18 日结束后已确认完整并保留。

### understat_player_seasons.csv

- 以 `data/sources/understat_messi_ronaldo_2014_2022.csv` 为输入，覆盖 2014/15–2022/23 五大联赛赛季。
- 列：`source`, `player_key`, `player`, `understat_player_id`, `league`, `season_start`, `season`, `team`, `matches`, `minutes`, `goals`, `assists`, `shots`, `key_passes`, `xg`, `xa`, `xg_chain`, `xg_buildup`。
- 原文件字段 `xG`, `xA`, `xGChain`, `xGBuildup` 分别改名为 `xg`, `xa`, `xg_chain`, `xg_buildup`；`time` 改名为 `minutes`。同一联赛赛季有转会时可能对应不同球队，因此一行是球员-联赛-赛季-球队。

### fbref_player_seasons.csv

- 以 `data/sources/fbref_messi_ronaldo_2017_2023.csv` 为输入，覆盖 2017/18–2022/23 五大联赛赛季。
- 列：`source`, `player_key`, `player`, `league`, `league_raw`, `season_start`, `season`, `team`, `position`, `matches`, `starts`, `minutes`, `goals`, `assists`, `xg`, `xa`, `progressive_carries`, `progressive_passes`, `carries`, `progressive_carry_distance`, `take_ons_attempted`, `take_ons_successful`, `take_on_success_pct`。
- 清洗：源文件的 `season_start` 格式有误（如 `1717` 对应 `2017/18`、`1818` 对应 `2018/19`），不使用它；按 `season` 代码重新计算（`1718`→`2017/18`、`2021`→`2020/21`、`2122`→`2021/22` 等）。`take_on_success_pct` 由成功次数/尝试次数派生，分母为 0 时留空。

### whoscored_player_seasons.csv

- 以 `data/sources/whoscored_messi_ronaldo_2014_2019.csv` 为输入，覆盖 2014/15–2018/19 五大联赛赛季。
- 列：`source`, `player_key`, `player`, `player_zh`, `league`, `season_start`, `season`, `team`, `apps_raw`, `appearances`（由原始 `apps_total` 得来）, `starts`, `substitute_appearances`, `minutes`, `goals`, `assists`, `shots_per_game`, `key_passes_per_game`, `dribbles_per_game`, `fouled_per_game`, `offsides_per_game`, `dispossessed_per_game`, `bad_control_per_game`, `rating`。
- 这些是赛季总计与场均值；场均字段不乘以出场数，是否可作为成功过人估算仅在生涯构建脚本中单独处理并标注来源。

### manifest.json

记录生成时间、四站首页/球员页 URL、保存的快照类型、行数与赛季范围。`sources.*.live_status` 记录 2026-12-24 在线检查的访问限制：Understat 维护占位页、FBref Cloudflare 人机验证、WhoScored Cloudflare 挑战/间歇访问、SofaScore 页面可开但接口 403。清洗表没有声称当天重新抓到完整历史数据。
