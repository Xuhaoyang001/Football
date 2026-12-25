#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build the Messi / Ronaldo 2014-present dataset.

Sources
-------
* SofaScore raw event / season dumps in D:/足球/sofascore_data
* Curated season-level xG, progressive and dribble extracts in data/sources/

The output deliberately contains only 2014-01-01 onwards, finished matches
played for the four target competition groups:
league, champions_league, world_cup, national_other.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from season_scope import AS_OF_DATE, is_complete_season

ROOT = Path(__file__).resolve().parents[1]
SOFA_BASE = Path("D:/足球/sofascore_data")
SOURCE_DIR = ROOT / "data" / "sources"
PROCESSED = ROOT / "data" / "processed"
MIN_TS = datetime(2014, 1, 1, tzinfo=timezone.utc).timestamp()

PLAYERS = {
    "messi": {"player": "Lionel Messi", "player_zh": "梅西"},
    "ronaldo": {"player": "Cristiano Ronaldo", "player_zh": "C罗"},
}
CATEGORY_ZH = {
    "league": "联赛",
    "champions_league": "欧冠",
    "world_cup": "世界杯",
    "national_other": "国家队其他比赛",
    "national_team": "国家队合计",
    "overall": "全部赛事",
}
TARGET_CATEGORIES = ["league", "champions_league", "world_cup", "national_other"]

CATEGORY = {
    "LaLiga": "league",
    "Ligue 1": "league",
    "Serie A": "league",
    "Premier League": "league",
    "MLS": "league",
    "Saudi Pro League": "league",
    "UEFA Champions League": "champions_league",
    "FIFA World Cup": "world_cup",
    "Copa América": "national_other",
    "EURO": "national_other",
    "EURO, Qualification": "national_other",
    "World Cup Qual. CONMEBOL": "national_other",
    "World Cup Qual. UEFA": "national_other",
    "International Friendly Games": "national_other",
    "UEFA Nations League": "national_other",
    "Confederations Cup": "national_other",
    "Finalissima": "national_other",
}
OTHER_CLUB = {
    "Club Friendly Games", "MLS Preseason", "International Champions Cup",
    "Riyadh Season Cup", "Joan Gamper Trophy", "Copa del Rey", "Coupe de France",
    "Coppa Italia", "FA Cup", "US Open Cup", "King's Cup", "Saudi Super Cup",
    "Saudi King Cup", "Supercopa de España", "Supercoppa Italiana", "Super Cup",
    "Trophée des Champions", "UEFA Europa League", "UEFA Super Cup",
    "AFC Champions League Elite", "AFC Champions League Two",
    "Arab Club Champions Cup", "CONCACAF Champions Cup", "Leagues Cup",
    "Campeones Cup", "FIFA Club World Cup",
}
for _name in OTHER_CLUB:
    CATEGORY[_name] = "other"

BASE_EVENT_FIELDS = {
    "goals": ("goals", "goals"),
    "assists": ("goalAssist", "assists"),
    "shots": ("totalShots", None),
    "key_passes": ("keyPass", None),
    "passes": ("totalPass", None),
    "passes_completed": ("accuratePass", None),
    "big_chances_created": ("bigChanceCreated", None),
}
BASE_SEASON_FIELDS = {
    "goals": "goals",
    "assists": "assists",
    "shots": "totalShots",
    "key_passes": "keyPasses",
    "passes": "totalPasses",
    "passes_completed": "accuratePasses",
    "big_chances_created": "bigChancesCreated",
}
SUM_FIELDS = [
    "matches", "starts", "starts_covered_matches", "minutes",
    "minutes_covered_matches", "goals", "goals_covered_matches",
    "assists", "assists_covered_matches", "shots", "key_passes", "passes",
    "passes_completed", "big_chances_created",
    "xg", "xg_matches", "xg_minutes", "goals_xg_window",
    "xa", "xa_matches", "xa_minutes", "assists_xa_window",
    "xg_chain", "xg_chain_matches", "xg_chain_minutes",
    "xg_buildup", "xg_buildup_matches", "xg_buildup_minutes",
    "progressive_carries", "progressive_carries_matches",
    "progressive_carries_minutes", "progressive_passes",
    "progressive_passes_matches", "progressive_passes_minutes",
    "dribbles_completed", "dribbles_attempted", "dribbles_matches",
    "dribbles_minutes",
]


def num(v):
    """Return a float or None; reject NaN / infinities."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def sum_or_none(values):
    vals = [num(v) for v in values]
    vals = [v for v in vals if v is not None]
    return sum(vals) if vals else None


def add_xg_finishing_fields(out):
    """Add over/under-performance values using the covered xG/xA window."""
    for observed_field, expected_field, label in [
        ("goals_xg_window", "xg", "goals"),
        ("assists_xa_window", "xa", "assists"),
    ]:
        observed = num(out.get(observed_field))
        expected = num(out.get(expected_field))
        if observed is None or expected is None:
            out[f"{label}_minus_{expected_field}"] = None
            out[f"{label}_minus_{expected_field}_per_{expected_field}"] = None
            continue
        difference = observed - expected
        out[f"{label}_minus_{expected_field}"] = difference
        out[f"{label}_minus_{expected_field}_per_{expected_field}"] = (
            difference / expected if expected != 0 else None
        )


def start_year(label):
    try:
        return int(str(label)[:4])
    except (TypeError, ValueError):
        return None


def season_label(event):
    y = str(event.get("season", {}).get("year", "") or "")
    name = str(event.get("season", {}).get("name", "") or "")
    if "/" in y:
        parts = y.split("/")[:2]
        a, b = parts[0], parts[1]
        if len(a) == 2:
            a = "20" + a
        if len(b) == 2:
            b = b
        else:
            b = b[-2:]
        return f"{a}/{b}"
    if name:
        years = re.findall(r"(?:19|20)\d{2}", name)
        if years:
            return years[-1]
    return y


def season_label_from_start(year):
    return f"{year}/{str(year + 1)[-2:]}"


def load_events(player):
    evs = {}
    maps = {k: {} for k in ["playedForTeamMap", "statisticsMap", "onBenchMap", "incidentsMap"]}
    files = sorted(glob.glob(str(SOFA_BASE / "events" / f"{player}_*.json")))
    for path in files:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        for e in d.get("events", []):
            evs[e["id"]] = e
        for k in maps:
            v = d.get(k)
            if isinstance(v, dict):
                maps[k].update(v)
    return evs, maps


def load_event_stats(player):
    out = {}
    for path in glob.glob(str(SOFA_BASE / "event_stats" / player / "*.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        if isinstance(d.get("statistics"), dict):
            out[int(os.path.basename(path).split(".")[0])] = d["statistics"]
    return out


def load_season_files(player):
    """Return {season_id: [(team_id, payload), ...]}."""
    out = defaultdict(list)
    for path in glob.glob(str(SOFA_BASE / "seasons" / f"{player}_*.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        parts = os.path.basename(path).replace(".json", "").split("_")
        if len(parts) != 3:
            continue
        try:
            team_id, season_id = int(parts[1]), int(parts[2])
        except ValueError:
            continue
        out[season_id].append((team_id, d))
    return out


def load_sources():
    understat = pd.read_csv(SOURCE_DIR / "understat_messi_ronaldo_2014_2022.csv")
    fbref = pd.read_csv(SOURCE_DIR / "fbref_messi_ronaldo_2017_2023.csv")
    whoscored = pd.read_csv(SOURCE_DIR / "whoscored_messi_ronaldo_2014_2019.csv")
    statsbomb = pd.read_csv(SOURCE_DIR / "statsbomb_messi_ronaldo_2014_2026.csv")

    under_map = {}
    for row in understat.to_dict("records"):
        year = int(row["year"])
        key = (row["player_key"], row["league"], season_label_from_start(year))
        under_map[key] = {
            "matches": num(row.get("games")),
            "minutes": num(row.get("time")),
            "goals": num(row.get("goals")),
            "assists": num(row.get("assists")),
            "xg": num(row.get("xG")),
            "xa": num(row.get("xA")),
            "xg_chain": num(row.get("xGChain")),
            "xg_buildup": num(row.get("xGBuildup")),
        }

    fbref_map = {}
    league_map = {
        "ESP-La Liga": "LaLiga",
        "FRA-Ligue 1": "Ligue 1",
        "ITA-Serie A": "Serie A",
        "ENG-Premier League": "Premier League",
    }
    for row in fbref.to_dict("records"):
        # The export stores the season code as e.g. 1718 and season_start as
        # 1717.  Convert the season code to the real starting year; a bare
        # int("1717") would otherwise produce a label such as 1717/18.
        season_code = str(row.get("season", "")).strip()
        if len(season_code) == 4 and season_code.isdigit():
            season_start = 2000 + int(season_code[:2])
        else:
            season_start = int(row["season_start"])
        label = season_label_from_start(season_start)
        key = (row["player_key"], league_map.get(row["league"], row["league"]), label)
        fbref_map[key] = {
            "matches": num(row.get("Playing Time_MP")),
            "minutes": num(row.get("Playing Time_Min")),
            "progressive_carries": num(row.get("Progression_PrgC")),
            "progressive_passes": num(row.get("Progression_PrgP")),
            "take_ons_attempted": num(row.get("Take-Ons_Att")),
            "take_ons_successful": num(row.get("Take-Ons_Succ")),
            "xg": num(row.get("Expected_xG")),
            "xa": num(row.get("Expected_xA")),
        }

    whoscored_map = {}
    for row in whoscored.to_dict("records"):
        key = (row["player_key"], row["league"], str(row["season"]))
        whoscored_map[key] = {
            "apps_total": num(row.get("apps_total")),
            "dribbles_per_game": num(row.get("dribbles_per_game")),
        }

    def sb_label(comp, season):
        s = str(season)
        if "/" in s:
            parts = s.split("/")
            a = parts[0]
            if len(a) == 4:
                return f"{a}/{parts[1][-2:]}"
        # 2018 / 2022 / 2024 / 2020
        try:
            return str(int(float(s)))
        except ValueError:
            return s

    sb_map = {}
    sb_groups = defaultdict(list)
    comp_map = {
        "La Liga": ("league", "LaLiga"),
        "FIFA World Cup": ("world_cup", "FIFA World Cup"),
        "Copa America": ("national_other", "Copa América"),
        "UEFA Euro": ("national_other", "EURO"),
    }
    for row in statsbomb.to_dict("records"):
        if str(row.get("match_date", "")) < "2014-01-01":
            continue
        mapping = comp_map.get(row.get("competition"))
        if not mapping:
            continue
        cat, tournament = mapping
        label = sb_label(row.get("competition"), row.get("season"))
        sb_groups[(row["player_key"], cat, tournament, label)].append(row)
    for key, rows in sb_groups.items():
        sb_map[key] = {
            "matches": len(rows),
            "minutes": sum_or_none([r.get("minutes") for r in rows]),
            "goals": sum_or_none([r.get("goals") for r in rows]),
            "assists": sum_or_none([r.get("assists") for r in rows]),
            "xg": sum_or_none([r.get("xg") for r in rows]),
            "xa": sum_or_none([r.get("xa") for r in rows]),
            "progressive_carries": sum_or_none([r.get("progressive_carries") for r in rows]),
            "progressive_passes": sum_or_none([r.get("progressive_passes") for r in rows]),
        }
    return under_map, fbref_map, whoscored_map, sb_map


def group_base(events, maps, stats, season_payload):
    """Aggregate one competition-season group.

    events: [(event_id, event, team_id, stat, incident), ...] (non-bench only)
    """
    sf = (season_payload or {}).get("statistics") or {}
    sf = sf if isinstance(sf, dict) else {}
    matches = len(events)

    def event_minutes(stat):
        m = num(stat.get("minutesPlayed"))
        if m is not None:
            return m
        return None

    minutes_values = []
    for eid, e, team_id, stat, incident in events:
        m = event_minutes(stat)
        if m is None:
            sm = maps["statisticsMap"].get(str(eid)) or {}
            m = num(sm.get("minutesPlayed"))
        if m is not None:
            minutes_values.append(m)
    ev_minutes = sum_or_none(minutes_values)

    sf_minutes = num(sf.get("minutesPlayed"))
    minutes = sf_minutes if sf_minutes is not None else ev_minutes
    starts = num(sf.get("matchesStarted")) if sf else None

    base_source = "SofaScore event stats" if not sf else "SofaScore season file"
    used_event_fallback = False

    base = {}
    for out_key, (ev_key, inc_key) in BASE_EVENT_FIELDS.items():
        sf_val = num(sf.get(BASE_SEASON_FIELDS[out_key])) if sf else None
        if sf_val is not None:
            base[out_key] = sf_val
        else:
            vals = []
            for eid, e, team_id, stat, incident in events:
                v = num(stat.get(ev_key))
                if v is None and inc_key:
                    v = num((incident or {}).get(inc_key))
                if v is not None:
                    vals.append(v)
            if vals:
                total = sum(vals)
                # Some older SofaScore event feeds contain a placeholder
                # totalShots=0 for every match.  A zero-shot player-season is
                # not credible and this field is not usable there; keep it
                # empty rather than reporting a fake zero.
                if out_key == "shots" and total == 0:
                    base[out_key] = None
                else:
                    base[out_key] = total
            else:
                base[out_key] = None
            if sf:
                used_event_fallback = True
    if sf and used_event_fallback:
        base_source = "SofaScore season file + event fallback"

    # coverage of goals / assists
    def coverage_count(output_key, ev_key, inc_key):
        if sf and num(sf.get(BASE_SEASON_FIELDS[output_key])) is not None:
            return matches
        cnt = 0
        for eid, e, team_id, stat, incident in events:
            v = num(stat.get(ev_key))
            if v is None and inc_key:
                v = num((incident or {}).get(inc_key))
            if v is not None:
                cnt += 1
        return cnt

    goals_covered = coverage_count("goals", "goals", "goals")
    assists_covered = coverage_count("assists", "goalAssist", "assists")

    # dribbles: season file first, event fallback, plus the known 2014/15 issue
    sf_dc = num(sf.get("successfulDribbles")) if sf else None
    sf_da = num(sf.get("totalContest")) if sf else None

    def event_sum_window(ev_key):
        vals, mins = [], []
        for eid, e, team_id, stat, incident in events:
            v = num(stat.get(ev_key))
            if v is not None:
                vals.append(v)
                m = num(stat.get("minutesPlayed"))
                if m is None:
                    sm = maps["statisticsMap"].get(str(eid)) or {}
                    m = num(sm.get("minutesPlayed"))
                if m is not None:
                    mins.append(m)
        return (sum(vals) if vals else None, len(vals), sum_or_none(mins))

    ev_dc, ev_dc_matches, ev_dc_minutes = event_sum_window("wonContest")
    ev_da, ev_da_matches, ev_da_minutes = event_sum_window("totalContest")

    if sf_dc is not None:
        dribbles_completed = sf_dc
        dribbles_completed_source = "SofaScore season file"
        dribbles_completed_matches = matches
        dribbles_completed_minutes = minutes
    elif ev_dc is not None:
        dribbles_completed = ev_dc
        dribbles_completed_source = "SofaScore event stats"
        dribbles_completed_matches = ev_dc_matches
        dribbles_completed_minutes = ev_dc_minutes
    else:
        dribbles_completed = None
        dribbles_completed_source = None
        dribbles_completed_matches = 0
        dribbles_completed_minutes = None

    if sf_da is not None:
        dribbles_attempted = sf_da
        dribbles_attempted_source = "SofaScore season file"
    elif ev_da is not None:
        dribbles_attempted = ev_da
        dribbles_attempted_source = "SofaScore event stats"
    else:
        dribbles_attempted = None
        dribbles_attempted_source = None

    # For these two groups the event feed records every contest as 0. Override
    # only the completed count with a clearly-labelled WhoScored derived value.
    dribbles_source = dribbles_completed_source or dribbles_attempted_source
    if sf_dc is not None and sf_da is not None:
        dribbles_source = "SofaScore season file"

    return {
        "base": base,
        "base_source": base_source,
        "matches": matches,
        "minutes": minutes,
        "minutes_covered_matches": len(minutes_values) if sf_minutes is None else matches,
        "starts": starts,
        "starts_covered_matches": matches if starts is not None else 0,
        "event_stats_matches": sum(1 for _, _, _, stat, _ in events if stat),
        "goals_covered_matches": goals_covered,
        "assists_covered_matches": assists_covered,
        "dribbles_completed": dribbles_completed,
        "dribbles_attempted": dribbles_attempted,
        "dribbles_source": dribbles_source,
        "dribbles_matches": max(dribbles_completed_matches, 0),
        "dribbles_minutes": dribbles_completed_minutes,
        "dribbles_completed_source": dribbles_completed_source,
        "dribbles_attempted_source": dribbles_attempted_source,
    }


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    under_map, fbref_map, whoscored_map, sb_map = load_sources()

    match_rows = []
    group_rows = []
    coverage_rows = []

    for player_key, names in PLAYERS.items():
        evs, maps = load_events(player_key)
        stats = load_event_stats(player_key)
        season_files = load_season_files(player_key)

        groups = defaultdict(list)
        for eid, event in evs.items():
            status = event.get("status") or {}
            if status.get("type") != "finished":
                continue
            ts = num(event.get("startTimestamp")) or 0
            if ts < MIN_TS:
                continue
            tournament = event.get("tournament", {}).get("uniqueTournament", {}).get("name")
            cat = CATEGORY.get(tournament)
            if cat not in TARGET_CATEGORIES:
                continue
            label = season_label(event)
            if cat in {"league", "champions_league"}:
                sy = start_year(label)
                if sy is None or sy < 2014:
                    continue
            if maps["onBenchMap"].get(str(eid)):
                continue
            stat = stats.get(eid) or {}
            incident = maps["incidentsMap"].get(str(eid)) or {}
            if not isinstance(incident, dict):
                incident = {}
            team_id = maps["playedForTeamMap"].get(str(eid))
            groups[(cat, tournament, label)].append((eid, event, team_id, stat, incident))

        # Only complete competition-seasons belong in the 2014-present tables.
        # The four groups removed by this snapshot are Ronaldo Saudi Pro
        # League 2026/27, Ronaldo UEFA Nations League 2026/27, and both
        # players' calendar-year 2026 international friendlies. Messi's
        # 2026 MLS season finished on 2026-12-18 and is retained.
        excluded_groups = [
            key for key in groups
            if not is_complete_season(key[0], key[1], key[2])
        ]
        for key in excluded_groups:
            groups.pop(key, None)
        if excluded_groups:
            print(
                f"{player_key}: excluded incomplete seasons:",
                "; ".join(f"{c}/{t}/{s}" for c, t, s in sorted(excluded_groups)),
            )

        for (cat, tournament, label), events in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][2], kv[0][1])):
            # Season file selection: prefer the team that actually played.
            sids = {e.get("season", {}).get("id") for _, e, _, _, _ in events}
            sids.discard(None)
            sid = next(iter(sids)) if len(sids) == 1 else None
            team_ids = {team_id for _, _, team_id, _, _ in events if team_id is not None}
            candidates = season_files.get(sid, []) if sid is not None else []
            chosen = None
            for team_id, payload in candidates:
                if team_id in team_ids:
                    chosen = payload
                    break
            if chosen is None and candidates:
                chosen = candidates[0][1]

            gb = group_base(events, maps, stats, chosen)
            sf = (chosen or {}).get("statistics") or {}
            sf = sf if isinstance(sf, dict) else {}

            # ----- xG / xA source selection -----
            ev_xg_rows, ev_xa_rows = [], []
            for eid, event, team_id, stat, incident in events:
                if num(stat.get("expectedGoals")) is not None:
                    m = num(stat.get("minutesPlayed"))
                    if m is None:
                        m = num((maps["statisticsMap"].get(str(eid)) or {}).get("minutesPlayed"))
                    g = num(stat.get("goals"))
                    if g is None:
                        g = num(incident.get("goals"))
                    ev_xg_rows.append((num(stat.get("expectedGoals")), m, g))
                if num(stat.get("expectedAssists")) is not None:
                    m = num(stat.get("minutesPlayed"))
                    if m is None:
                        m = num((maps["statisticsMap"].get(str(eid)) or {}).get("minutesPlayed"))
                    a = num(stat.get("goalAssist"))
                    if a is None:
                        a = num(incident.get("assists"))
                    ev_xa_rows.append((num(stat.get("expectedAssists")), m, a))

            def event_metric(rows):
                if not rows:
                    return None
                return {
                    "matches": len(rows),
                    "minutes": sum_or_none([m for _, m, _ in rows]),
                    "value": sum(v for v, _, _ in rows),
                    "window": sum_or_none([w for _, _, w in rows]),
                }

            ev_xg = event_metric(ev_xg_rows)
            ev_xa = event_metric(ev_xa_rows)

            under = under_map.get((player_key, tournament, label))
            sb = sb_map.get((player_key, cat, tournament, label))
            sf_xg = num(sf.get("expectedGoals")) if sf else None
            sf_xa = num(sf.get("expectedAssists")) if sf else None
            sf_matches = num(sf.get("appearances")) if sf else None
            sf_minutes = num(sf.get("minutesPlayed")) if sf else None
            sf_goals = num(sf.get("goals")) if sf else None
            sf_assists = num(sf.get("assists")) if sf else None

            xg_candidates = []
            xa_candidates = []
            if under:
                xg_candidates.append(("Understat", under["xg"], under["matches"], under["minutes"], under["goals"]))
                xa_candidates.append(("Understat", under["xa"], under["matches"], under["minutes"], under["assists"]))
            if sb:
                xg_candidates.append(("StatsBomb", sb["xg"], sb["matches"], sb["minutes"], sb["goals"]))
                xa_candidates.append(("StatsBomb", sb["xa"], sb["matches"], sb["minutes"], sb["assists"]))
            if sf:
                xg_candidates.append(("SofaScore season file", sf_xg, sf_matches, sf_minutes, sf_goals))
                xa_candidates.append(("SofaScore season file", sf_xa, sf_matches, sf_minutes, sf_assists))
            if ev_xg:
                xg_candidates.append(("SofaScore event stats", ev_xg["value"], ev_xg["matches"], ev_xg["minutes"], ev_xg["window"]))
            if ev_xa:
                xa_candidates.append(("SofaScore event stats", ev_xa["value"], ev_xa["matches"], ev_xa["minutes"], ev_xa["window"]))

            def pick(candidates):
                for source, value, matches, minutes, window in candidates:
                    if value is not None:
                        return {
                            "source": source,
                            "value": value,
                            "matches": matches,
                            "minutes": minutes,
                            "window": window,
                        }
                return {"source": None, "value": None, "matches": 0, "minutes": None, "window": None}

            xg_pick = pick(xg_candidates)
            xa_pick = pick(xa_candidates)

            # ----- progressive source selection -----
            fb = fbref_map.get((player_key, tournament, label))
            event_pc_vals = []
            event_pc_mins = []
            for eid, event, team_id, stat, incident in events:
                v = num(stat.get("progressiveBallCarriesCount"))
                if v is not None:
                    event_pc_vals.append(v)
                    m = num(stat.get("minutesPlayed"))
                    if m is None:
                        m = num((maps["statisticsMap"].get(str(eid)) or {}).get("minutesPlayed"))
                    if m is not None:
                        event_pc_mins.append(m)

            def pick_prog(field, allow_event):
                if fb and num(fb.get(field)) is not None:
                    return {
                        "source": "FBref",
                        "value": num(fb.get(field)),
                        "matches": fb["matches"],
                        "minutes": fb["minutes"],
                    }
                if sb and num(sb.get(field)) is not None:
                    return {
                        "source": "StatsBomb",
                        "value": num(sb.get(field)),
                        "matches": sb["matches"],
                        "minutes": sb["minutes"],
                    }
                if allow_event and event_pc_vals:
                    return {
                        "source": "SofaScore event stats",
                        "value": sum(event_pc_vals),
                        "matches": len(event_pc_vals),
                        "minutes": sum_or_none(event_pc_mins),
                    }
                return {"source": None, "value": None, "matches": 0, "minutes": None}

            prog_c = pick_prog("progressive_carries", True)
            prog_p = pick_prog("progressive_passes", False)

            # 2014/15 LaLiga dribble override
            if cat == "league" and tournament == "LaLiga" and label == "2014/15":
                ws = whoscored_map.get((player_key, "LaLiga", "2014/15"))
                if ws and ws.get("apps_total") is not None and ws.get("dribbles_per_game") is not None:
                    gb["dribbles_completed"] = ws["apps_total"] * ws["dribbles_per_game"]
                    gb["dribbles_attempted"] = None
                    gb["dribbles_source"] = "WhoScored estimate (apps × dribbles/game)"
                    gb["dribbles_completed_source"] = gb["dribbles_source"]
                    gb["dribbles_attempted_source"] = None
                    gb["dribbles_matches"] = gb["matches"]
                    gb["dribbles_minutes"] = gb["minutes"]
                    dribble_override = True
                else:
                    dribble_override = False
            else:
                dribble_override = False

            row = {
                "player_key": player_key,
                "player": names["player"],
                "player_zh": names["player_zh"],
                "category": cat,
                "category_zh": CATEGORY_ZH[cat],
                "tournament": tournament,
                "season": label,
                "season_id": sid,
                "base_source": gb["base_source"],
                "dribble_override": dribble_override,
                "first_match_date": min(
                    datetime.fromtimestamp(num(e.get("startTimestamp")) or 0, tz=timezone.utc).date().isoformat()
                    for _, e, _, _, _ in events
                ),
                "last_match_date": max(
                    datetime.fromtimestamp(num(e.get("startTimestamp")) or 0, tz=timezone.utc).date().isoformat()
                    for _, e, _, _, _ in events
                ),
            }
            row.update(gb["base"])
            row.update({
                "matches": gb["matches"],
                "minutes": gb["minutes"],
                "minutes_covered_matches": gb["minutes_covered_matches"],
                "starts": gb["starts"],
                "starts_covered_matches": gb["starts_covered_matches"],
                "event_stats_matches": gb["event_stats_matches"],
                "goals_covered_matches": gb["goals_covered_matches"],
                "assists_covered_matches": gb["assists_covered_matches"],
                "xg": xg_pick["value"],
                "xg_source": xg_pick["source"],
                "xg_matches": xg_pick["matches"],
                "xg_minutes": xg_pick["minutes"],
                "goals_xg_window": xg_pick["window"],
                "xa": xa_pick["value"],
                "xa_source": xa_pick["source"],
                "xa_matches": xa_pick["matches"],
                "xa_minutes": xa_pick["minutes"],
                "assists_xa_window": xa_pick["window"],
                "xg_chain": under["xg_chain"] if under else None,
                "xg_buildup": under["xg_buildup"] if under else None,
                "xg_chain_source": "Understat" if under else None,
                "xg_buildup_source": "Understat" if under else None,
                "xg_chain_matches": under["matches"] if under else 0,
                "xg_chain_minutes": under["minutes"] if under else None,
                "xg_buildup_matches": under["matches"] if under else 0,
                "xg_buildup_minutes": under["minutes"] if under else None,
                "progressive_carries": prog_c["value"],
                "progressive_carries_source": prog_c["source"],
                "progressive_carries_matches": prog_c["matches"],
                "progressive_carries_minutes": prog_c["minutes"],
                "progressive_passes": prog_p["value"],
                "progressive_passes_source": prog_p["source"],
                "progressive_passes_matches": prog_p["matches"],
                "progressive_passes_minutes": prog_p["minutes"],
                "dribbles_completed": gb["dribbles_completed"],
                "dribbles_attempted": gb["dribbles_attempted"],
                "dribbles_source": gb["dribbles_source"],
                "dribbles_completed_source": gb["dribbles_completed_source"],
                "dribbles_attempted_source": gb["dribbles_attempted_source"],
                "dribbles_matches": gb["dribbles_matches"],
                "dribbles_minutes": gb["dribbles_minutes"],
            })
            add_xg_finishing_fields(row)
            group_rows.append(row)

            notes = []
            if cat == "league" and tournament == "LaLiga" and label == "2014/15":
                notes.append("2014/15 LaLiga dribbles: WhoScored apps × dribbles/game estimate; event dribble feed unreliable")
            if not sf:
                notes.append("No SofaScore season file; base totals from event stats/incidents")
            if not xg_pick["source"]:
                notes.append("xG unavailable")
            if not xa_pick["source"]:
                notes.append("xA unavailable")
            if gb["event_stats_matches"] < gb["matches"] and not sf:
                notes.append(f"event stats only {gb['event_stats_matches']}/{gb['matches']} matches")
            coverage_rows.append({
                "player_key": player_key,
                "player": names["player"],
                "player_zh": names["player_zh"],
                "category": cat,
                "category_zh": CATEGORY_ZH[cat],
                "tournament": tournament,
                "season": label,
                "matches": gb["matches"],
                "minutes": gb["minutes"],
                "starts": gb["starts"],
                "event_stats_matches": gb["event_stats_matches"],
                "base_source": gb["base_source"],
                "xg_source": xg_pick["source"],
                "xg_matches": xg_pick["matches"],
                "xg_minutes": xg_pick["minutes"],
                "xa_source": xa_pick["source"],
                "xa_matches": xa_pick["matches"],
                "xa_minutes": xa_pick["minutes"],
                "progressive_carries_source": prog_c["source"],
                "progressive_carries_matches": prog_c["matches"],
                "progressive_carries_minutes": prog_c["minutes"],
                "progressive_passes_source": prog_p["source"],
                "progressive_passes_matches": prog_p["matches"],
                "progressive_passes_minutes": prog_p["minutes"],
                "dribbles_source": gb["dribbles_source"],
                "dribbles_matches": gb["dribbles_matches"],
                "dribbles_minutes": gb["dribbles_minutes"],
                "notes": "; ".join(notes),
            })

            # ----- match log row -----
            for eid, event, team_id, stat, incident in events:
                home = event.get("homeTeam", {}) or {}
                away = event.get("awayTeam", {}) or {}
                home_id, away_id = home.get("id"), away.get("id")
                if team_id is not None and team_id == home_id:
                    team_name, opponent, home_away = home.get("name"), away.get("name"), "H"
                elif team_id is not None and team_id == away_id:
                    team_name, opponent, home_away = away.get("name"), home.get("name"), "A"
                else:
                    team_name, opponent, home_away = None, None, ""
                hs = (event.get("homeScore") or {}).get("current")
                as_ = (event.get("awayScore") or {}).get("current")
                score = f"{hs}-{as_}" if hs is not None and as_ is not None else None
                result = None
                if hs is not None and as_ is not None and team_name:
                    own = hs if home_away == "H" else as_
                    opp = as_ if home_away == "H" else hs
                    result = "W" if own > opp else "D" if own == opp else "L"
                minutes = num(stat.get("minutesPlayed"))
                if minutes is None:
                    minutes = num((maps["statisticsMap"].get(str(eid)) or {}).get("minutesPlayed"))
                rating = num((maps["statisticsMap"].get(str(eid)) or {}).get("rating"))
                if rating is None:
                    rating = num(stat.get("rating"))
                goals = num(stat.get("goals"))
                if goals is None:
                    goals = num(incident.get("goals"))
                assists = num(stat.get("goalAssist"))
                if assists is None:
                    assists = num(incident.get("assists"))
                dribbles_completed = num(stat.get("wonContest"))
                dribbles_attempted = num(stat.get("totalContest"))
                if dribble_override:
                    dribbles_completed = None
                    dribbles_attempted = None
                match_rows.append({
                    "player_key": player_key,
                    "player": names["player"],
                    "player_zh": names["player_zh"],
                    "match_id": eid,
                    "date": datetime.fromtimestamp(num(event.get("startTimestamp")) or 0, tz=timezone.utc).date().isoformat(),
                    "season": label,
                    "season_id": sid,
                    "category": cat,
                    "category_zh": CATEGORY_ZH[cat],
                    "tournament": tournament,
                    "team": team_name,
                    "opponent": opponent,
                    "home_away": home_away,
                    "score": score,
                    "result": result,
                    "status_description": (event.get("status") or {}).get("description"),
                    "minutes": minutes,
                    "rating": rating,
                    "goals": goals,
                    "assists": assists,
                    "shots": num(stat.get("totalShots")),
                    "key_passes": num(stat.get("keyPass")),
                    "passes": num(stat.get("totalPass")),
                    "passes_completed": num(stat.get("accuratePass")),
                    "big_chances_created": num(stat.get("bigChanceCreated")),
                    "dribbles_completed": dribbles_completed,
                    "dribbles_attempted": dribbles_attempted,
                    "xg_event": num(stat.get("expectedGoals")),
                    "xa_event": num(stat.get("expectedAssists")),
                    "progressive_carries_event": num(stat.get("progressiveBallCarriesCount")),
                })

    # ---------- aggregate category / national-team / overall totals ----------
    total_rows = []

    def aggregate(player_key, category, rows):
        if not rows:
            return None
        out = {
            "player_key": player_key,
            "player": rows[0]["player"],
            "player_zh": rows[0]["player_zh"],
            "scope": "2014_present",
            "category": category,
            "category_zh": CATEGORY_ZH[category],
            "competitions": "; ".join(sorted({r["tournament"] for r in rows})),
            "competition_seasons": len({(r["tournament"], r["season"]) for r in rows}),
            "first_match_date": min(r["first_match_date"] for r in rows),
            "last_match_date": max(r["last_match_date"] for r in rows),
        }
        for field in SUM_FIELDS:
            vals = [num(r.get(field)) for r in rows]
            vals = [v for v in vals if v is not None]
            out[field] = sum(vals) if vals else None
        for field in ["xg_source", "xa_source", "progressive_carries_source", "progressive_passes_source", "dribbles_source", "base_source"]:
            vals = sorted({str(r.get(field)) for r in rows if r.get(field)})
            out[field] = "; ".join(vals) if vals else None

        # rates and coverage
        m = out.get("matches") or 0
        mins = out.get("minutes")
        out["matches"] = m
        out["xg_coverage"] = (out["xg_matches"] / m) if m and out.get("xg_matches") is not None else None
        out["xa_coverage"] = (out["xa_matches"] / m) if m and out.get("xa_matches") is not None else None
        out["xg_minute_coverage"] = (out["xg_minutes"] / mins) if mins and out.get("xg_minutes") is not None else None
        out["xa_minute_coverage"] = (out["xa_minutes"] / mins) if mins and out.get("xa_minutes") is not None else None
        out["starts_coverage"] = (out["starts_covered_matches"] / m) if m else None
        out["minutes_coverage"] = (out["minutes_covered_matches"] / m) if m else None
        out["goals_coverage"] = (out["goals_covered_matches"] / m) if m else None
        out["assists_coverage"] = (out["assists_covered_matches"] / m) if m else None
        for metric in ["xg", "xa"]:
            window = out.get("goals_xg_window" if metric == "xg" else "assists_xa_window")
            val = out.get(metric)
            out[f"{metric}_per90"] = (val / out[f"{metric}_minutes"] * 90) if val is not None and out.get(f"{metric}_minutes") else None
            if val and window is not None:
                out["goals_per_xg" if metric == "xg" else "assists_per_xa"] = window / val
            else:
                out["goals_per_xg" if metric == "xg" else "assists_per_xa"] = None
        add_xg_finishing_fields(out)
        for field, denominator in [
            ("goals", "minutes"), ("assists", "minutes"), ("shots", "minutes"),
            ("key_passes", "minutes"), ("passes", "minutes"),
            ("passes_completed", "minutes"), ("big_chances_created", "minutes"),
            ("progressive_carries", "progressive_carries_minutes"),
            ("progressive_passes", "progressive_passes_minutes"),
            ("dribbles_completed", "dribbles_minutes"),
        ]:
            out[f"{field}_per90"] = (out[field] / out[denominator] * 90) if out.get(field) is not None and out.get(denominator) else None
        out["pass_accuracy"] = (out["passes_completed"] / out["passes"]) if out.get("passes") and out.get("passes_completed") is not None else None
        out["dribble_success_rate"] = (out["dribbles_completed"] / out["dribbles_attempted"]) if out.get("dribbles_attempted") and out.get("dribbles_completed") is not None else None
        out["progressive_carries_coverage"] = (out["progressive_carries_matches"] / m) if m and out.get("progressive_carries_matches") is not None else None
        out["progressive_passes_coverage"] = (out["progressive_passes_matches"] / m) if m and out.get("progressive_passes_matches") is not None else None
        out["dribbles_coverage"] = (out["dribbles_matches"] / m) if m and out.get("dribbles_matches") is not None else None
        return out

    for player_key, names in PLAYERS.items():
        rows = [r for r in group_rows if r["player_key"] == player_key]
        for cat in TARGET_CATEGORIES:
            agg = aggregate(player_key, cat, [r for r in rows if r["category"] == cat])
            if agg:
                total_rows.append(agg)
        nat = aggregate(player_key, "national_team", [r for r in rows if r["category"] in {"world_cup", "national_other"}])
        if nat:
            total_rows.append(nat)
        overall = aggregate(player_key, "overall", rows)
        if overall:
            total_rows.append(overall)

    # reorder rows: per player league, UCL, WC, national other, national team, overall
    order = {cat: i for i, cat in enumerate(["league", "champions_league", "world_cup", "national_other", "national_team", "overall"])}
    total_rows.sort(key=lambda r: (r["player_key"], order[r["category"]]))
    group_rows.sort(key=lambda r: (r["player_key"], order.get(r["category"], 99), r["season"], r["tournament"]))
    coverage_rows.sort(key=lambda r: (r["player_key"], order.get(r["category"], 99), r["season"], r["tournament"]))
    match_rows.sort(key=lambda r: (r["player_key"], r["date"], r["match_id"]))

    totals_df = pd.DataFrame(total_rows)
    groups_df = pd.DataFrame(group_rows)
    coverage_df = pd.DataFrame(coverage_rows)
    matches_df = pd.DataFrame(match_rows)

    # human-friendly rounding
    round_cols = [c for c in totals_df.columns if c not in {"player_key", "player", "player_zh", "scope", "category", "category_zh", "competitions", "xg_source", "xa_source", "progressive_carries_source", "progressive_passes_source", "dribbles_source", "base_source", "first_match_date", "last_match_date"}]
    for c in round_cols:
        if pd.api.types.is_numeric_dtype(totals_df[c]):
            totals_df[c] = totals_df[c].round(4)
    for c in groups_df.columns:
        if pd.api.types.is_numeric_dtype(groups_df[c]):
            groups_df[c] = groups_df[c].round(4)

    totals_df.to_csv(PROCESSED / "career_totals.csv", index=False, encoding="utf-8-sig")
    groups_df.to_csv(PROCESSED / "career_group_totals.csv", index=False, encoding="utf-8-sig")
    coverage_df.to_csv(PROCESSED / "career_coverage.csv", index=False, encoding="utf-8-sig")
    matches_df.to_csv(PROCESSED / "career_match_log.csv", index=False, encoding="utf-8-sig")

    print(f"matches: {len(matches_df)}")
    print(f"groups: {len(groups_df)}")
    print(f"totals rows: {len(totals_df)}")
    print(totals_df[["player_zh", "category_zh", "matches", "goals", "assists", "xg", "xa"]].to_string(index=False))
    print("\ncoverage rows:", len(coverage_df))


if __name__ == "__main__":
    main()
