#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Add top-four opponent splits, key-goal timelines and per-90 metrics.

Run this after build_career_2014_present.py.  It uses the public ESPN soccer
API for league tables and goal timelines, and caches every HTTP response under
D:/足球/espn_cache.  The cached network layer is intentionally separate from
the repository's SofaScore raw data.
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
CACHE_DIR = Path("D:/足球/espn_cache")
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; football-data-audit/1.0)"}

LEAGUE_CODES = {
    "LaLiga": "esp.1",
    "Ligue 1": "fra.1",
    "Serie A": "ita.1",
    "Premier League": "eng.1",
    "MLS": "usa.1",
    "Saudi Pro League": "ksa.1",
    "UEFA Champions League": "uefa.champions",
    "FIFA World Cup": "fifa.world",
    "Copa América": "conmebol.america",
    "EURO": "uefa.euro",
    "EURO, Qualification": "uefa.euroq",
    "World Cup Qual. CONMEBOL": "fifa.worldq.conmebol",
    "World Cup Qual. UEFA": "fifa.worldq.uefa",
    "International Friendly Games": "fifa.friendly",
    "UEFA Nations League": "uefa.nations",
    "Confederations Cup": "fifa.confederations",
}
DOMESTIC_LEAGUES = {
    "LaLiga": "esp.1",
    "Premier League": "eng.1",
    "Serie A": "ita.1",
    "Bundesliga": "ger.1",
    "Ligue 1": "fra.1",
}
BIG_FIVE = ["LaLiga", "Premier League", "Serie A", "Bundesliga", "Ligue 1"]
TARGET_CATEGORIES = ["league", "champions_league", "world_cup", "national_other"]
CATEGORY_ZH = {
    "league": "联赛",
    "champions_league": "欧冠",
    "world_cup": "世界杯",
    "national_other": "国家队其他比赛",
    "national_team": "国家队合计",
    "overall": "全部赛事",
}
ESPN_PLAYER_IDS = {"messi": "45843", "ronaldo": "22774"}
PLAYER_NAMES = {"messi": "Lionel Messi", "ronaldo": "Cristiano Ronaldo"}

STOP_WORDS = {
    "fc", "cf", "afc", "sc", "club", "the", "de", "ac", "as", "ssc",
    "vfl", "sv", "sk", "bk", "if", "fk", "rcd", "ud", "ca", "cd", "rc",
    "aj", "ogc", "osc", "hsc", "losc",
}
TEAM_ALIASES = {
    "fc barcelona": "barcelona",
    "deportivo de a coruna": "deportivo",
    "deportivo a coruna": "deportivo",
    "deportivo la coruna": "deportivo",
    "deportivo alaves": "alaves",
    "girondins de bordeaux": "bordeaux",
    "girondins bordeaux": "bordeaux",
    "olympique lyonnais": "lyon",
    "olympique de marseille": "marseille",
    "olympique marseille": "marseille",
    "girondins de bordeaux": "bordeaux",
    "stade brestois": "brest",
    "stade brestois 29": "brest",
    "new york red bulls": "new york red bulls",
    "red bull new york": "new york red bulls",
    "los angeles fc": "los angeles",
    "lafc": "los angeles",
    "spezia calcio": "spezia",
    "wolverhampton": "wolverhampton wanderers",
    "wolverhampton wanderers": "wolverhampton wanderers",
    "paris saint germain": "paris saint germain",
    "al nassr": "al nassr",
    "al nasr": "al nassr",
    "al hilal": "al hilal",
    "al ittihad": "al ittihad",
    "inter miami cf": "inter miami",
    "inter miami": "inter miami",
    "bayern munchen": "bayern munich",
    "bayern munich": "bayern munich",
    "borussia m gladbach": "borussia monchengladbach",
    "borussia monchengladbach": "borussia monchengladbach",
    "bayer 04 leverkusen": "bayer leverkusen",
    "bayer leverkusen": "bayer leverkusen",
    "fc schalke 04": "schalke 04",
    "schalke 04": "schalke 04",
    "ac milan": "milan",
    "inter": "inter milan",
    "internazionale": "inter milan",
    "inter milan": "inter milan",
    "as roma": "roma",
    "ssc napoli": "napoli",
    "manchester city": "manchester city",
    "manchester united": "manchester united",
    "paris sg": "paris saint germain",
    "psg": "paris saint germain",
    "st louis city": "st louis city",
    "st louis city sc": "st louis city",
    "d c united": "dc united",
    "dc united": "dc united",
    "la galaxy": "la galaxy",
    "los angeles galaxy": "la galaxy",
    "korea republic": "south korea",
    "south korea": "south korea",
    "ir iran": "iran",
    "iran": "iran",
    "usa": "united states",
    "united states": "united states",
    "cote d ivoire": "ivory coast",
    "ivory coast": "ivory coast",
    "czech republic": "czechia",
    "czechia": "czechia",
    "republic of ireland": "ireland",
    "ireland": "ireland",
}


def num(value):
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def norm_team(name: object) -> str:
    if name is None or (isinstance(name, float) and math.isnan(name)):
        return ""
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [t for t in text.split() if t not in STOP_WORDS]
    text = " ".join(tokens)
    return TEAM_ALIASES.get(text, text)


def start_year(season: object) -> int | None:
    match = re.search(r"(\d{4})", str(season))
    return int(match.group(1)) if match else None


def parse_score(score: object) -> tuple[int, int] | None:
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return None
    match = re.search(r"(\d+)\s*-\s*(\d+)", str(score))
    return (int(match.group(1)), int(match.group(2))) if match else None


_thread = threading.local()


def session():
    if not hasattr(_thread, "session"):
        _thread.session = requests.Session()
        _thread.session.headers.update(HEADERS)
    return _thread.session


def cache_file(kind: str, key: str) -> Path:
    return CACHE_DIR / kind / f"{key}.json"


def read_cache(kind: str, key: str):
    path = cache_file(kind, key)
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if isinstance(data, dict) and data.get("_error"):
            return None
        return data
    return None


def fetch_json(kind: str, key: str, url: str, params: dict | None = None):
    cached = read_cache(kind, key)
    if cached is not None:
        return cached
    path = cache_file(kind, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    last_error = None
    for attempt in range(3):
        try:
            response = session().get(url, params=params, timeout=30)
            if response.status_code == 200:
                data = response.json()
                temp = path.with_name(f"{path.stem}.{threading.get_ident()}.tmp")
                temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                temp.replace(path)
                return data
            if response.status_code in (400, 404):
                temp = path.with_name(f"{path.stem}.{threading.get_ident()}.tmp")
                temp.write_text(json.dumps({"_error": response.status_code}), encoding="utf-8")
                temp.replace(path)
                return None
            last_error = f"HTTP {response.status_code}"
        except Exception as exc:  # network / JSON errors
            last_error = str(exc)
        time.sleep(1.0 + attempt)
    print(f"  request failed {kind}/{key}: {last_error}", flush=True)
    return None


def parallel_fetch(tasks, kind, label):
    """tasks: list of (cache_key, url, params)."""
    if not tasks:
        return
    print(f"{label}: {len(tasks)} requests", flush=True)
    done = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {
            pool.submit(fetch_json, kind, key, url, params): key
            for key, url, params in tasks
        }
        for future in as_completed(futures):
            future.result()
            done += 1
            if done % 50 == 0 or done == len(tasks):
                print(f"  {label} {done}/{len(tasks)}", flush=True)


def standings_url(code):
    return f"https://site.api.espn.com/apis/v2/sports/soccer/{code}/standings"


def scoreboard_url(code):
    return f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard"


def summary_url(code):
    return f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/summary"


def fetch_standings(keys):
    tasks = [
        (f"{code}_{season}", standings_url(code), {"season": season})
        for code, season in sorted(keys)
    ]
    parallel_fetch(tasks, "standings", "standings")


def season_end_date(data):
    value = (data.get("season") or {}).get("endDate")
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_standings(league_code, season, data):
    if not data or not data.get("children"):
        return None
    entries = []
    child_count = 0
    for child in data.get("children", []):
        rows = (child.get("standings") or {}).get("entries") or []
        if rows:
            child_count += 1
        entries.extend(rows)
    if not entries:
        return None
    parsed = []
    for entry in entries:
        stats = {s.get("name"): s.get("value") for s in entry.get("stats", [])}
        parsed.append({
            "name": (entry.get("team") or {}).get("displayName") or entry.get("name") or "",
            "rank": num(stats.get("rank")),
            "points": num(stats.get("points")),
            "wins": num(stats.get("wins")),
            "goal_diff": num(stats.get("pointDifferential")),
            "goals_for": num(stats.get("pointsFor")),
        })
    # MLS publishes two conference tables.  The project's "league top four" is
    # the combined overall table, so sort those entries across conferences.
    if league_code == "usa.1" or child_count > 1:
        parsed.sort(key=lambda r: (
            -(r["points"] if r["points"] is not None else -1),
            -(r["wins"] if r["wins"] is not None else -1),
            -(r["goal_diff"] if r["goal_diff"] is not None else -1),
            -(r["goals_for"] if r["goals_for"] is not None else -1),
            r["name"],
        ))
        for i, row in enumerate(parsed, 1):
            row["rank"] = i
    else:
        # Keep ESPN's official rank for single-table leagues, including
        # head-to-head tie-breakers which points/GD alone would not resolve.
        if any(r["rank"] is None for r in parsed):
            parsed.sort(key=lambda r: (
                -(r["points"] if r["points"] is not None else -1),
                -(r["wins"] if r["wins"] is not None else -1),
                -(r["goal_diff"] if r["goal_diff"] is not None else -1),
                r["name"],
            ))
            for i, row in enumerate(parsed, 1):
                row["rank"] = i
    teams = {}
    for row in parsed:
        key = norm_team(row["name"])
        if key:
            teams[key] = row
    end = season_end_date(data)
    return {
        "season": season,
        "season_name": (data.get("season") or {}).get("displayName"),
        "provisional": bool(end and end > datetime.now(timezone.utc)),
        "children": child_count,
        "teams": teams,
    }


def standings_lookup(parsed, opponent):
    key = norm_team(opponent)
    row = parsed["teams"].get(key)
    if row:
        return row
    # Conservative fuzzy fallback for accent/abbreviation variants.  Only
    # accept one unambiguous close name; otherwise leave the team unmatched.
    if not key:
        return None
    close = []
    for candidate in parsed["teams"]:
        if abs(len(candidate) - len(key)) > 4:
            continue
        common = len(set(candidate.split()) & set(key.split()))
        if common == 0:
            continue
        if candidate in key or key in candidate:
            close.append(candidate)
    if len(close) == 1:
        return parsed["teams"][close[0]]
    return None


def event_info(event):
    competition = (event.get("competitions") or [{}])[0]
    sides = {}
    for competitor in competition.get("competitors", []):
        side = competitor.get("homeAway")
        team = competitor.get("team") or {}
        if side in {"home", "away"}:
            sides[side] = {
                "id": str(team.get("id") or competitor.get("id") or ""),
                "name": team.get("displayName") or team.get("name") or "",
                "score": int(competitor.get("score")) if str(competitor.get("score", "")).strip().lstrip("-").isdigit() else None,
            }
    return sides


def find_event(row, events):
    row_score = parse_score(row.get("score"))
    team_key = norm_team(row.get("team"))
    opponent_key = norm_team(row.get("opponent"))
    if not team_key:
        return None
    candidates = []
    for event in events or []:
        sides = event_info(event)
        if set(sides) != {"home", "away"}:
            continue
        keys = {side: norm_team(info["name"]) for side, info in sides.items()}
        matched_sides = [side for side, key in keys.items() if key == team_key]
        if not matched_sides:
            continue
        # Prefer the same home/away side when the source layout agrees.
        side_bonus = 1 if row.get("home_away") in matched_sides else 0
        # SofaScore stores score including a penalty shootout for shootout
        # games (for example 7-5 after a 3-3 draw).  ESPN's scoreboard score
        # is the normal/extra-time score, so score equality is a preference,
        # not a hard requirement here.  Date + team + opponent identifies the
        # match; the later goal-count check catches a wrong mapping.
        score_match = False
        if row_score is not None and sides["home"]["score"] is not None and sides["away"]["score"] is not None:
            score_match = (sides["home"]["score"], sides["away"]["score"]) == row_score
        opponent_bonus = 1 if opponent_key and any(key == opponent_key for key in keys.values()) else 0
        candidates.append((opponent_bonus + side_bonus + (1 if score_match else 0), str(event.get("id")), event))
    if not candidates:
        return None
    candidates.sort(key=lambda x: (-x[0], x[1]))
    return candidates[0][2]


def fetch_scoreboards(keys):
    tasks = [
        (f"{code}_{date}", scoreboard_url(code), {"dates": date})
        for code, date in sorted(keys)
    ]
    parallel_fetch(tasks, "scoreboard", "scoreboards")


def scoreboard_events(code, date):
    data = read_cache("scoreboard", f"{code}_{date}") or {}
    return data.get("events") or []


def summary_loaded(code, event_id):
    return read_cache("summary", f"{code}_{event_id}")


def parse_summary(summary, player_key, player_side, row_score):
    if not summary or not summary.get("keyEvents"):
        return None, "timeline_no_key_events"
    header = (summary.get("header") or {}).get("competitions") or []
    if not header:
        return None, "timeline_no_header"
    sides = {}
    for competitor in header[0].get("competitors", []):
        side = competitor.get("homeAway")
        team = competitor.get("team") or {}
        if side in {"home", "away"}:
            sides[side] = {"id": str(team.get("id") or competitor.get("id") or ""), "name": team.get("displayName") or ""}
    if set(sides) != {"home", "away"} or player_side not in sides:
        return None, "timeline_no_player_team"
    player_team_id = sides[player_side]["id"]
    opponent_side = "away" if player_side == "home" else "home"
    opponent_team_id = sides[opponent_side]["id"]
    score = {player_team_id: 0, opponent_team_id: 0}
    counts = {
        "timeline_player_goals": 0,
        "equalizing_goals": 0,
        "go_ahead_goals": 0,
        "key_goals": 0,
        "key_goals_broad": 0,
        "goals_while_trailing": 0,
        "goals_while_tied": 0,
    }
    seen = set()
    for event in summary.get("keyEvents", []):
        if not event.get("scoringPlay") or event.get("shootout"):
            continue
        event_key = event.get("id")
        if event_key in seen:
            continue
        seen.add(event_key)
        team_id = str(((event.get("team") or {}).get("id")) or "")
        if team_id not in score:
            continue
        before = score[player_team_id] - score[opponent_team_id]
        score[team_id] += 1
        after = score[player_team_id] - score[opponent_team_id]
        participants = event.get("participants") or []
        if not participants:
            continue
        athlete = (participants[0].get("athlete") or {})
        athlete_id = str(athlete.get("id") or "")
        athlete_name = norm_team(athlete.get("displayName"))
        is_player = athlete_id == ESPN_PLAYER_IDS.get(player_key) or athlete_name == norm_team(PLAYER_NAMES.get(player_key))
        event_type = ((event.get("type") or {}).get("type") or "").lower()
        if not is_player or "own-goal" in event_type or "own goal" in event_type:
            continue
        counts["timeline_player_goals"] += 1
        if before < 0:
            counts["goals_while_trailing"] += 1
            counts["key_goals_broad"] += 1
        elif before == 0:
            counts["goals_while_tied"] += 1
            counts["key_goals_broad"] += 1
        if before < 0 and after == 0:
            counts["equalizing_goals"] += 1
            counts["key_goals"] += 1
        elif before == 0 and after > 0:
            counts["go_ahead_goals"] += 1
            counts["key_goals"] += 1
    final_score = (score[sides["home"]["id"]], score[sides["away"]["id"]])
    return {"counts": counts, "final_score": final_score}, "ok"


def fetch_summaries(rows, event_lookup):
    tasks = []
    for _, row in rows.iterrows():
        found = event_lookup.get(row.name)
        if not found:
            continue
        code, event_id = found
        tasks.append((
            f"{code}_{event_id}",
            summary_url(code),
            {"event": event_id},
        ))
    # Deduplicate (the same Clasico can appear for both players).
    unique = {}
    for key, url, params in tasks:
        unique[key] = (key, url, params)
    parallel_fetch(list(unique.values()), "summary", "match summaries")


def aggregate_strong(rows, player_key, category, scope_label, player_zh, include_season=False):
    if len(rows) == 0:
        return None
    fields = [
        "matches", "minutes", "goals", "assists", "shots", "key_passes",
        "passes", "passes_completed", "big_chances_created",
        "dribbles_completed", "dribbles_attempted",
        "xg_event", "xa_event", "progressive_carries_event",
    ]
    out = {
        "player_key": player_key,
        "player": rows.iloc[0]["player"],
        "player_zh": player_zh,
        "scope": "2014_present_top4",
        "strong_scope": scope_label,
        "category": category,
        "category_zh": CATEGORY_ZH[category],
        "opponent_definition": "联赛当赛季最终前四" if category == "league" else "对手所属五大联赛当赛季最终前四",
        "competitions": "; ".join(sorted({str(r["tournament"]) for _, r in rows.iterrows()})),
        "first_match_date": rows["date"].min(),
        "last_match_date": rows["date"].max(),
    }
    out["matches"] = int(len(rows))
    for field in fields[1:]:
        vals = pd.to_numeric(rows[field], errors="coerce").dropna()
        out[field] = float(vals.sum()) if len(vals) else None
    out["minutes_covered_matches"] = int(rows["minutes"].notna().sum())
    out["goals_covered_matches"] = int(rows["goals"].notna().sum())
    out["assists_covered_matches"] = int(rows["assists"].notna().sum())
    for metric in ["xg_event", "xa_event", "progressive_carries_event"]:
        covered = rows[metric].notna()
        out[f"{metric}_matches"] = int(covered.sum())
        out[f"{metric}_minutes"] = float(pd.to_numeric(rows.loc[covered, "minutes"], errors="coerce").sum()) if covered.any() else 0.0
    for field in ["goals", "assists", "shots", "key_passes", "passes", "passes_completed",
                  "big_chances_created", "dribbles_completed", "dribbles_attempted"]:
        out[f"{field}_per90"] = (out[field] / out["minutes"] * 90) if out[field] is not None and out["minutes"] else None
    for metric in ["xg_event", "xa_event", "progressive_carries_event"]:
        minutes = out[f"{metric}_minutes"]
        out[f"{metric}_per90"] = (out[metric] / minutes * 90) if out[metric] is not None and minutes else None
    out["pass_accuracy"] = (out["passes_completed"] / out["passes"]) if out["passes"] and out["passes_completed"] is not None else None
    out["dribble_success_rate"] = (out["dribbles_completed"] / out["dribbles_attempted"]) if out["dribbles_attempted"] and out["dribbles_completed"] is not None else None
    out["xg_event_coverage"] = out["xg_event_matches"] / out["matches"] if out["matches"] else None
    out["xa_event_coverage"] = out["xa_event_matches"] / out["matches"] if out["matches"] else None
    out["progressive_carries_event_coverage"] = out["progressive_carries_event_matches"] / out["matches"] if out["matches"] else None
    out["minutes_coverage"] = out["minutes_covered_matches"] / out["matches"] if out["matches"] else None
    if include_season:
        out["season"] = rows.iloc[0]["season"]
        out["tournament"] = rows.iloc[0]["tournament"]
        out["season_id"] = rows.iloc[0]["season_id"]
    return out


def aggregate_key_goals(rows, player_key, category, player_zh, include_season=False):
    if len(rows) == 0:
        return None
    evaluated = rows["key_goal_status"].isin(["ok", "no_goals"])
    eval_rows = rows[evaluated]
    out = {
        "player_key": player_key,
        "player": rows.iloc[0]["player"],
        "player_zh": player_zh,
        "scope": "2014_present",
        "category": category,
        "category_zh": CATEGORY_ZH[category],
        "competitions": "; ".join(sorted({str(r["tournament"]) for _, r in rows.iterrows()})),
        "first_match_date": rows["date"].min(),
        "last_match_date": rows["date"].max(),
        "matches": int(len(rows)),
        "minutes": float(pd.to_numeric(rows["minutes"], errors="coerce").sum()) if rows["minutes"].notna().any() else None,
        "goals": float(pd.to_numeric(rows["goals"], errors="coerce").sum()) if rows["goals"].notna().any() else None,
        "key_goal_evaluated_matches": int(evaluated.sum()),
        "key_goal_evaluated_goals": float(pd.to_numeric(eval_rows["goals"], errors="coerce").sum()) if len(eval_rows) else 0.0,
        "key_goal_minutes": float(pd.to_numeric(eval_rows["minutes"], errors="coerce").sum()) if len(eval_rows) else 0.0,
    }
    for field in ["key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
                  "goals_while_trailing", "goals_while_tied"]:
        vals = pd.to_numeric(eval_rows[field], errors="coerce").dropna()
        out[field] = float(vals.sum()) if len(vals) else None
    out["key_goal_matches"] = int((pd.to_numeric(eval_rows["key_goals"], errors="coerce").fillna(0) > 0).sum()) if len(eval_rows) else 0
    out["key_goal_coverage_matches"] = out["key_goal_evaluated_matches"] / out["matches"] if out["matches"] else None
    out["key_goal_coverage_goals"] = (out["key_goal_evaluated_goals"] / out["goals"]) if out["goals"] else None
    out["key_goal_minutes_coverage"] = (out["key_goal_minutes"] / out["minutes"]) if out["minutes"] else None
    for field in ["key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
                  "goals_while_trailing", "goals_while_tied"]:
        out[f"{field}_per90"] = (out[field] / out["key_goal_minutes"] * 90) if out.get(field) is not None and out["key_goal_minutes"] else None
    out["key_goal_share"] = (out["key_goals"] / out["key_goal_evaluated_goals"]) if out["key_goal_evaluated_goals"] else None
    out["key_goal_share_broad"] = (out["key_goals_broad"] / out["key_goal_evaluated_goals"]) if out["key_goal_evaluated_goals"] else None
    if include_season:
        out["season"] = rows.iloc[0]["season"]
        out["tournament"] = rows.iloc[0]["tournament"]
        out["season_id"] = rows.iloc[0]["season_id"]
    return out


def main():
    matches = pd.read_csv(PROCESSED / "career_match_log.csv")
    totals = pd.read_csv(PROCESSED / "career_totals.csv")
    group_totals = pd.read_csv(PROCESSED / "career_group_totals.csv")

    # ------------------------------------------------------------------
    # 1. League tables: domestic top four, plus big-five tables for UCL.
    # ------------------------------------------------------------------
    needed_standings = set()
    for _, row in matches.iterrows():
        year = start_year(row.get("season"))
        if year is None:
            continue
        if row["category"] == "league" and row["tournament"] in LEAGUE_CODES:
            code = LEAGUE_CODES[row["tournament"]]
            if code not in {"uefa.champions"}:
                needed_standings.add((code, year))
        elif row["category"] == "champions_league":
            for league in BIG_FIVE:
                needed_standings.add((DOMESTIC_LEAGUES[league], year))
    fetch_standings(needed_standings)
    parsed_standings = {}
    for code, year in sorted(needed_standings):
        data = read_cache("standings", f"{code}_{year}")
        parsed = parse_standings(code, year, data)
        if parsed:
            # Every input to this script has already passed is_complete_season.
            # The standings snapshot is therefore final, even when the data
            # provider's administrative endDate is later than the last match
            # (MLS 2026: final 2026-12-18, ESPN endDate 2026-12-31).
            parsed["provisional"] = False
            parsed_standings[(code, year)] = parsed

    def top4_for_league(league_name, year, opponent):
        code = LEAGUE_CODES.get(league_name) or DOMESTIC_LEAGUES.get(league_name)
        parsed = parsed_standings.get((code, year)) if code else None
        if not parsed:
            return None, "standings_unavailable", None, None
        row = standings_lookup(parsed, opponent)
        if not row:
            return None, "team_not_in_standings", None, parsed["provisional"]
        return row, "top4" if row["rank"] <= 4 else "not_top4", parsed, parsed["provisional"]

    top4_league_col = []
    top4_rank_col = []
    top4_flag_col = []
    top4_scope_col = []
    top4_status_col = []
    top4_provisional_col = []
    for _, row in matches.iterrows():
        year = start_year(row.get("season"))
        row_league = None
        row_rank = None
        row_flag = False
        scope = "not_applicable"
        status = "not_applicable"
        provisional = None
        if row["category"] == "league":
            scope = "league_top4"
            row_league = row["tournament"]
            if year is None:
                status = "standings_unavailable"
            else:
                found, status, parsed, provisional = top4_for_league(row["tournament"], year, row["opponent"])
                if found:
                    row_rank = found["rank"]
                    row_flag = bool(row_rank is not None and row_rank <= 4)
                elif parsed is not None:
                    provisional = parsed["provisional"]
        elif row["category"] == "champions_league":
            scope = "big_five_top4"
            if year is None:
                status = "standings_unavailable"
            else:
                found_any = False
                for league in BIG_FIVE:
                    parsed = parsed_standings.get((DOMESTIC_LEAGUES[league], year))
                    if not parsed:
                        continue
                    team = standings_lookup(parsed, row["opponent"])
                    if team:
                        found_any = True
                        row_league = league
                        row_rank = team["rank"]
                        row_flag = bool(row_rank is not None and row_rank <= 4)
                        status = "top4" if row_flag else "not_top4"
                        provisional = parsed["provisional"]
                        break
                if not found_any:
                    status = "not_big_five" if any(
                        (DOMESTIC_LEAGUES[league], year) in parsed_standings for league in BIG_FIVE
                    ) else "standings_unavailable"
        top4_league_col.append(row_league)
        top4_rank_col.append(row_rank)
        top4_flag_col.append(row_flag)
        top4_scope_col.append(scope)
        top4_status_col.append(status)
        top4_provisional_col.append(provisional)
    matches["opponent_league"] = top4_league_col
    matches["opponent_league_rank"] = top4_rank_col
    matches["is_top4_opponent"] = top4_flag_col
    matches["top4_scope"] = top4_scope_col
    matches["top4_status"] = top4_status_col
    matches["top4_provisional"] = top4_provisional_col

    # ------------------------------------------------------------------
    # 2. Key-goal timelines for all matches in which the player scored.
    #    A no-goal match is a known zero; it needs no timeline request.
    # ------------------------------------------------------------------
    goal_rows = matches[pd.to_numeric(matches["goals"], errors="coerce").fillna(0) > 0].copy()
    goal_rows["code"] = goal_rows["tournament"].map(LEAGUE_CODES)
    goal_rows = goal_rows[goal_rows["code"].notna()].copy()
    date_keys = {(row["code"], str(row["date"]).replace("-", "")) for _, row in goal_rows.iterrows()}
    fetch_scoreboards(date_keys)

    def match_goal_rows(rows, current_lookup):
        lookup = {}
        unresolved = []
        for idx, row in rows.iterrows():
            if idx in current_lookup:
                lookup[idx] = current_lookup[idx]
                continue
            code = row["code"]
            date = str(row["date"]).replace("-", "")
            event = find_event(row, scoreboard_events(code, date))
            if event is None:
                unresolved.append(idx)
            else:
                lookup[idx] = (code, str(event["id"]))
        return lookup, unresolved

    event_lookup, unresolved = match_goal_rows(goal_rows, {})
    if unresolved:
        fallback_keys = set()
        for idx in unresolved:
            row = goal_rows.loc[idx]
            base = datetime.fromisoformat(str(row["date"])).date()
            for delta in (-1, 1):
                fallback_keys.add((row["code"], (base + timedelta(days=delta)).strftime("%Y%m%d")))
        fetch_scoreboards(fallback_keys)
        # Retry each unresolved row against its ±1 day scoreboards.
        still = []
        for idx in unresolved:
            row = goal_rows.loc[idx]
            code = row["code"]
            base = datetime.fromisoformat(str(row["date"])).date()
            found = None
            for delta in (-1, 1):
                day = (base + timedelta(days=delta)).strftime("%Y%m%d")
                event = find_event(row, scoreboard_events(code, day))
                if event is not None:
                    found = (code, str(event["id"]))
                    break
            if found:
                event_lookup[idx] = found
            else:
                still.append(idx)
        unresolved = still

    fetch_summaries(goal_rows, event_lookup)

    new_cols = [
        "key_goal_status", "espn_event_id", "espn_score", "timeline_player_goals",
        "key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
        "goals_while_trailing", "goals_while_tied", "key_goal_evaluated",
        "timeline_score_matches",
    ]
    for col in new_cols:
        if col in matches.columns:
            matches.drop(columns=col, inplace=True)
        matches[col] = None

    for idx, row in matches.iterrows():
        goals = num(row.get("goals"))
        if goals is None:
            matches.at[idx, "key_goal_status"] = "goals_missing"
            matches.at[idx, "key_goal_evaluated"] = False
            continue
        if goals == 0:
            matches.at[idx, "key_goal_status"] = "no_goals"
            for col in ["key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
                        "goals_while_trailing", "goals_while_tied", "timeline_player_goals"]:
                matches.at[idx, col] = 0
            matches.at[idx, "key_goal_evaluated"] = True
            continue
        found = event_lookup.get(idx)
        if not found:
            matches.at[idx, "key_goal_status"] = "timeline_match_not_found"
            matches.at[idx, "key_goal_evaluated"] = False
            continue
        code, event_id = found
        matches.at[idx, "espn_event_id"] = event_id
        summary = summary_loaded(code, event_id)
        if summary is None:
            matches.at[idx, "key_goal_status"] = "timeline_unavailable"
            matches.at[idx, "key_goal_evaluated"] = False
            continue
        row_side = row.get("home_away") if row.get("home_away") in {"H", "A"} else None
        side = "home" if row_side == "H" else "away" if row_side == "A" else None
        if side is None:
            # Fallback when SofaScore omitted the venue marker.
            comps = ((summary.get("header") or {}).get("competitions") or [{}])[0]
            for competitor in comps.get("competitors", []):
                if norm_team(((competitor.get("team") or {}).get("displayName"))) == norm_team(row["team"]):
                    side = competitor.get("homeAway")
                    break
        row_score = parse_score(row.get("score"))
        parsed, status = parse_summary(summary, row["player_key"], side, row_score)
        if parsed is None:
            matches.at[idx, "key_goal_status"] = status
            matches.at[idx, "key_goal_evaluated"] = False
            continue
        counts = parsed["counts"]
        matches.at[idx, "espn_score"] = f"{parsed['final_score'][0]}-{parsed['final_score'][1]}"
        for col, value in counts.items():
            matches.at[idx, col] = value
        goal_count_matches = int(counts["timeline_player_goals"]) == int(goals)
        score_matches = (row_score is None) or (parsed["final_score"] == row_score)
        matches.at[idx, "timeline_score_matches"] = bool(score_matches) if row_score is not None else None
        if not goal_count_matches:
            matches.at[idx, "key_goal_status"] = "timeline_goal_count_mismatch"
            matches.at[idx, "key_goal_evaluated"] = False
        else:
            # Goal count, not the displayed score, is the attribution check.
            # A score mismatch is normally a penalty-shootout aggregate in
            # SofaScore.  It remains visible via timeline_score_matches.
            matches.at[idx, "key_goal_status"] = "ok"
            matches.at[idx, "key_goal_evaluated"] = True

    # ------------------------------------------------------------------
    # 3. Aggregates.
    # ------------------------------------------------------------------
    strong_rows = []
    strong_group_rows = []
    for player_key in ["messi", "ronaldo"]:
        for category in ["league", "champions_league"]:
            subset = matches[
                (matches["player_key"] == player_key)
                & (matches["category"] == category)
                & (matches["is_top4_opponent"] == True)  # noqa: E712
            ]
            if len(subset):
                strong_rows.append(aggregate_strong(
                    subset, player_key, category,
                    "league_top4" if category == "league" else "big_five_top4",
                    "梅西" if player_key == "messi" else "C罗",
                ))
                for (season, tournament), group in subset.groupby(["season", "tournament"], sort=True):
                    strong_group_rows.append(aggregate_strong(
                        group, player_key, category,
                        "league_top4" if category == "league" else "big_five_top4",
                        "梅西" if player_key == "messi" else "C罗",
                        include_season=True,
                    ))

    strong_df = pd.DataFrame([r for r in strong_rows if r])
    strong_group_df = pd.DataFrame([r for r in strong_group_rows if r])
    if len(strong_df):
        strong_df = strong_df.sort_values(["player_key", "category"]).reset_index(drop=True)
    if len(strong_group_df):
        strong_group_df = strong_group_df.sort_values(["player_key", "category", "season"]).reset_index(drop=True)

    key_rows = []
    key_group_rows = []
    for player_key in ["messi", "ronaldo"]:
        player_rows = matches[matches["player_key"] == player_key]
        for category in TARGET_CATEGORIES:
            subset = player_rows[player_rows["category"] == category]
            if len(subset):
                key_rows.append(aggregate_key_goals(
                    subset, player_key, category, "梅西" if player_key == "messi" else "C罗",
                ))
                for (season, tournament), group in subset.groupby(["season", "tournament"], sort=True):
                    key_group_rows.append(aggregate_key_goals(
                        group, player_key, category, "梅西" if player_key == "messi" else "C罗",
                        include_season=True,
                    ))
        nat = player_rows[player_rows["category"].isin(["world_cup", "national_other"])]
        if len(nat):
            key_rows.append(aggregate_key_goals(nat, player_key, "national_team", "梅西" if player_key == "messi" else "C罗"))
        if len(player_rows):
            key_rows.append(aggregate_key_goals(player_rows, player_key, "overall", "梅西" if player_key == "messi" else "C罗"))

    key_df = pd.DataFrame([r for r in key_rows if r])
    key_group_df = pd.DataFrame([r for r in key_group_rows if r])
    if len(key_df):
        order = {cat: i for i, cat in enumerate(["league", "champions_league", "world_cup", "national_other", "national_team", "overall"])}
        key_df["_order"] = key_df["category"].map(order)
        key_df = key_df.sort_values(["player_key", "_order"]).drop(columns="_order").reset_index(drop=True)
    if len(key_group_df):
        key_group_df = key_group_df.sort_values(["player_key", "category", "season", "tournament"]).reset_index(drop=True)

    # Merge key-goal metrics into the main category totals so one table can
    # compare goals, xG, assists and key goals side by side.
    key_columns = [c for c in key_df.columns if c not in {
        "player_key", "player", "player_zh", "scope", "category", "category_zh",
        "competitions", "first_match_date", "last_match_date", "matches", "minutes", "goals",
    }]
    for col in key_columns:
        if col in totals.columns:
            totals.drop(columns=col, inplace=True)
    totals = totals.merge(
        key_df[["player_key", "category"] + key_columns],
        on=["player_key", "category"], how="left", validate="one_to_one",
    )

    # Save in an order that keeps the original dataset usable on its own.
    matches.to_csv(PROCESSED / "career_match_log.csv", index=False, encoding="utf-8-sig")
    totals.to_csv(PROCESSED / "career_totals.csv", index=False, encoding="utf-8-sig")
    strong_df.to_csv(PROCESSED / "career_strong_totals.csv", index=False, encoding="utf-8-sig")
    strong_group_df.to_csv(PROCESSED / "career_strong_group_totals.csv", index=False, encoding="utf-8-sig")
    key_df.to_csv(PROCESSED / "career_key_goal_totals.csv", index=False, encoding="utf-8-sig")
    key_group_df.to_csv(PROCESSED / "career_key_goal_group_totals.csv", index=False, encoding="utf-8-sig")

    print(f"matches enriched: {len(matches)}")
    print(f"strong totals: {len(strong_df)}; strong groups: {len(strong_group_df)}")
    print(f"key-goal totals: {len(key_df)}; key-goal groups: {len(key_group_df)}")
    print("top4 status counts:")
    print(matches["top4_status"].value_counts().to_string())
    print("key goal status counts:")
    print(matches["key_goal_status"].value_counts().to_string())
    print("\nstrong totals:")
    print(strong_df[[
        "player_zh", "category_zh", "matches", "minutes", "goals_per90", "assists_per90",
        "xg_event_per90", "xa_event_per90", "key_passes_per90",
    ]].to_string(index=False) if len(strong_df) else "(none)")
    print("\nkey-goal totals:")
    print(key_df[[
        "player_zh", "category_zh", "goals", "key_goals", "key_goals_per90",
        "key_goal_share", "key_goal_coverage_goals",
    ]].to_string(index=False))


if __name__ == "__main__":
    main()
