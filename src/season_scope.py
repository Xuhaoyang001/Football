#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Season-completeness rules for the 2014-present data snapshot.

The snapshot is taken on 2026-12-25.  A competition-season is retained only
when the whole season has finished by that date.  The 2026 MLS season ended
with MLS Cup on 2026-12-18 and is complete.  Calendar-year friendly-game
buckets are intentionally treated conservatively: the year must be strictly
earlier than the snapshot year because such matches can still be arranged
through 31 December.
"""
from __future__ import annotations

from datetime import date


AS_OF_DATE = date(2026, 12, 25)


def season_end_year(season: object) -> int | None:
    """Return the ending year of a SofaScore/FBref-style season label."""
    label = str(season).strip()
    if not label:
        return None
    if "/" in label:
        parts = label.split("/")
        if len(parts) < 2:
            return None
        suffix = parts[1]
        try:
            if len(suffix) == 2:
                return 2000 + int(suffix)
            return int(suffix[:4])
        except ValueError:
            return None
    try:
        return int(label[:4])
    except ValueError:
        return None


def is_complete_season(category: str, tournament: str, season: object) -> bool:
    """Whether a competition-season is complete in the 2026-12-25 snapshot.

    * Split-year seasons (``2025/26``) must have ended in or before 2026.
    * Calendar-year friendly-games seasons must be earlier than 2026.
    * World Cup, continental finals and qualifiers labelled by their tournament
      year through 2026 are complete by the snapshot date.
    """
    label = str(season).strip()
    end_year = season_end_year(label)
    if end_year is None:
        return False
    if "/" in label:
        return end_year <= AS_OF_DATE.year
    if tournament in {"International Friendly Games", "Club Friendly Games"}:
        return end_year < AS_OF_DATE.year
    return end_year <= AS_OF_DATE.year
