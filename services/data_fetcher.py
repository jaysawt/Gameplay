import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from config import (
    CACHE_FILE,
    CACHE_TTL_SECONDS,
    ESPN_SCOREBOARD_URL,
    ESPN_STANDINGS_URL,
    ESPN_TEAM_SCHEDULE_URL,
    LEAGUES,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


class CacheManager:
    """Simple local JSON file cache to keep the dashboard fast and avoid rate limits."""

    @staticmethod
    def _load_all() -> Dict[str, Any]:
        if not CACHE_FILE.exists():
            return {}
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    @staticmethod
    def _save_all(data: Dict[str, Any]) -> None:
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def get(cls, key: str, ttl: int = CACHE_TTL_SECONDS) -> Optional[Any]:
        store = cls._load_all()
        entry = store.get(key)
        if not entry:
            return None
        if time.time() - entry.get("timestamp", 0) > ttl:
            return None
        return entry.get("payload")

    @classmethod
    def set(cls, key: str, payload: Any) -> None:
        store = cls._load_all()
        store[key] = {
            "timestamp": time.time(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        cls._save_all(store)

    @classmethod
    def clear(cls) -> None:
        cls._save_all({})

    @classmethod
    def get_status(cls) -> Dict[str, Any]:
        store = cls._load_all()
        if not store:
            return {"entries": 0, "last_updated": "Never"}
        latest_ts = max((v.get("timestamp", 0) for v in store.values()), default=0)
        if latest_ts == 0:
            return {"entries": len(store), "last_updated": "Unknown"}
        dt = datetime.fromtimestamp(latest_ts).strftime("%Y-%m-%d %H:%M:%S")
        return {"entries": len(store), "last_updated": dt}


def _extract_stat(stats_list: List[Dict[str, Any]], names: List[str], default: float = 0.0) -> float:
    """Helper to extract a numeric stat from ESPN's standings stat array."""
    name_set = {n.lower() for n in names}
    for s in stats_list:
        s_name = str(s.get("name", "")).lower()
        s_type = str(s.get("type", "")).lower()
        s_abbr = str(s.get("abbreviation", "")).lower()
        if s_name in name_set or s_type in name_set or s_abbr in name_set:
            val = s.get("value")
            if val is not None:
                try:
                    return float(val)
                except (ValueError, TypeError):
                    pass
    return default


async def fetch_league_standings(league_id: str, force_refresh: bool = False) -> Dict[str, Any]:
    if league_id not in LEAGUES:
        raise ValueError(f"Unsupported league_id: {league_id}")

    cache_key = f"standings_{league_id}"
    if not force_refresh:
        cached = CacheManager.get(cache_key)
        if cached:
            return cached

    league_meta = LEAGUES[league_id]
    url = ESPN_STANDINGS_URL.format(league_id=league_id)

    try:
        async with httpx.AsyncClient(timeout=15.0, headers=HEADERS, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            raw = resp.json()
    except Exception as exc:
        fallback = CacheManager.get(cache_key, ttl=86400 * 30)
        if fallback:
            return fallback
        return {
            "league": league_meta,
            "season": "Current",
            "standings": [],
            "league_avg_goals": league_meta["avg_goals_default"],
            "error": str(exc),
        }

    entries = []
    children = raw.get("children", [])
    if children and isinstance(children, list):
        entries = children[0].get("standings", {}).get("entries", [])
    if not entries:
        entries = raw.get("standings", {}).get("entries", [])

    standings_table: List[Dict[str, Any]] = []
    total_goals = 0
    total_matches = 0

    for idx, entry in enumerate(entries, start=1):
        team_obj = entry.get("team", {})
        stats = entry.get("stats", [])

        team_id = str(team_obj.get("id", ""))
        team_name = team_obj.get("displayName") or team_obj.get("name") or f"Team {idx}"
        short_name = team_obj.get("shortDisplayName") or team_obj.get("abbreviation") or team_name
        logos = team_obj.get("logos", [])
        logo_url = logos[0].get("href", "") if logos else ""

        rank = int(_extract_stat(stats, ["rank", "rankchange"], default=idx))
        if rank <= 0:
            rank = idx

        gp = int(_extract_stat(stats, ["gamesplayed", "gp"], default=0))
        wins = int(_extract_stat(stats, ["wins", "w"], default=0))
        draws = int(_extract_stat(stats, ["ties", "draws", "d", "t"], default=0))
        losses = int(_extract_stat(stats, ["losses", "l"], default=0))
        gf = int(_extract_stat(stats, ["pointsfor", "goalsfor", "gf", "f"], default=0))
        ga = int(_extract_stat(stats, ["pointsagainst", "goalsagainst", "ga", "a"], default=0))
        gd = int(_extract_stat(stats, ["pointdifferential", "goaldifferential", "gd"], default=gf - ga))
        pts = int(_extract_stat(stats, ["points", "pts", "p"], default=wins * 3 + draws))

        home_gp = int(_extract_stat(stats, ["homegamesplayed"], default=0))
        home_w = int(_extract_stat(stats, ["homewins"], default=0))
        home_d = int(_extract_stat(stats, ["hometies", "homedraws"], default=0))
        home_l = int(_extract_stat(stats, ["homelosses"], default=0))
        home_gf = int(_extract_stat(stats, ["homepointsfor", "homegoalsfor"], default=0))
        home_ga = int(_extract_stat(stats, ["homepointsagainst", "homegoalsagainst"], default=0))

        away_gp = int(_extract_stat(stats, ["awaygamesplayed", "roadgamesplayed"], default=0))
        away_w = int(_extract_stat(stats, ["awaywins", "roadwins"], default=0))
        away_d = int(_extract_stat(stats, ["awayties", "roadties"], default=0))
        if home_gp == 0 and gp > 0:
            home_gp = max(1, gp // 2)
            away_gp = max(1, gp - home_gp)
            home_w = round(wins * 0.58)
            away_w = max(0, wins - home_w)
            home_d = draws // 2
            away_d = max(0, draws - home_d)
            home_l = max(0, home_gp - home_w - home_d)
            away_l = max(0, away_gp - away_w - away_d)
            home_gf = round(gf * 0.56)
            away_gf = max(0, gf - home_gf)
            home_ga = round(ga * 0.44)
            away_ga = max(0, ga - home_ga)

        ppg = round(pts / gp, 2) if gp > 0 else 0.0
        avg_gf = round(gf / gp, 2) if gp > 0 else 1.35
        avg_ga = round(ga / gp, 2) if gp > 0 else 1.35
        avg_total_goals = round((gf + ga) / gp, 2) if gp > 0 else 2.70

        total_goals += gf
        total_matches += gp

        note_obj = entry.get("note", {})
        zone_label = note_obj.get("description", "") if isinstance(note_obj, dict) else ""
        zone_color = note_obj.get("color", "") if isinstance(note_obj, dict) else ""

        standings_table.append(
            {
                "rank": rank,
                "team_id": team_id,
                "name": team_name,
                "short_name": short_name,
                "logo": logo_url,
                "gp": gp,
                "wins": wins,
                "draws": draws,
                "losses": losses,
                "gf": gf,
                "ga": ga,
                "gd": gd,
                "points": pts,
                "ppg": ppg,
                "avg_gf": avg_gf,
                "avg_ga": avg_ga,
                "avg_total_goals": avg_total_goals,
                "zone_label": zone_label,
                "zone_color": zone_color,
                "home_split": {
                    "gp": home_gp,
                    "w": home_w,
                    "d": home_d,
                    "l": home_l,
                    "gf": home_gf,
                    "ga": home_ga,
                    "record_str": f"{home_w}W-{home_d}D-{home_l}L",
                    "avg_gf": round(home_gf / home_gp, 2) if home_gp > 0 else avg_gf,
                    "avg_ga": round(home_ga / home_gp, 2) if home_gp > 0 else avg_ga,
                    "ppg": round((home_w * 3 + home_d) / home_gp, 2) if home_gp > 0 else ppg,
                },
                "away_split": {
                    "gp": away_gp,
                    "w": away_w,
                    "d": away_d,
                    "l": away_l,
                    "gf": away_gf,
                    "ga": away_ga,
                    "record_str": f"{away_w}W-{away_d}D-{away_l}L",
                    "avg_gf": round(away_gf / away_gp, 2) if away_gp > 0 else avg_gf,
                    "avg_ga": round(away_ga / away_gp, 2) if away_gp > 0 else avg_ga,
                    "ppg": round((away_w * 3 + away_d) / away_gp, 2) if away_gp > 0 else ppg,
                },
            }
        )

    standings_table.sort(key=lambda x: (x["rank"], -x["points"], -x["gd"]))

    actual_matches = total_matches / 2.0 if total_matches > 0 else 0
    league_avg_goals = (
        round(total_goals / actual_matches, 2)
        if actual_matches > 0
        else league_meta["avg_goals_default"]
    )

    result = {
        "league": league_meta,
        "season": raw.get("season", {}).get("displayName", "2024/25"),
        "standings": standings_table,
        "league_avg_goals": league_avg_goals,
        "total_teams": len(standings_table),
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }

    CacheManager.set(cache_key, result)
    return result
    
    return result


async def fetch_team_last_5_matches(
    league_id: str, team_id: str, team_name: str = "", force_refresh: bool = False
) -> Dict[str, Any]:
    if not team_id:
        return _empty_form_summary()

    cache_key = f"form_{league_id}_{team_id}"
    if not force_refresh:
        cached = CacheManager.get(cache_key)
        if cached:
            return cached

    url = ESPN_TEAM_SCHEDULE_URL.format(league_id=league_id, team_id=team_id)
    events = []

    try:
        async with httpx.AsyncClient(timeout=12.0, headers=HEADERS, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                data = resp.json()
                events = data.get("events", [])
    except Exception:
        pass

    completed_matches: List[Dict[str, Any]] = []

    for ev in events:
        competitions = ev.get("competitions", [])
        if not competitions:
            continue
        comp = competitions[0]
        status_type = comp.get("status", {}).get("type", {})
        is_completed = bool(status_type.get("completed", False)) or status_type.get("state") == "post"
        if not is_completed:
            continue

        competitors = comp.get("competitors", [])
        if len(competitors) < 2:
            continue

        our_comp = None
        opp_comp = None
        for c in competitors:
            c_id = str(c.get("id") or c.get("team", {}).get("id", ""))
            if c_id == str(team_id):
                our_comp = c
            else:
                opp_comp = c

        if not our_comp or not opp_comp:
            continue

        our_score = _parse_score(our_comp.get("score"))
        opp_score = _parse_score(opp_comp.get("score"))
        if our_score is None or opp_score is None:
            continue

        if our_score > opp_score:
            result_char = "W"
            points_earned = 3
        elif our_score == opp_score:
            result_char = "D"
            points_earned = 1
        else:
            result_char = "L"
            points_earned = 0

        is_home = our_comp.get("homeAway", "home") == "home"
        opp_name = (
            opp_comp.get("team", {}).get("shortDisplayName")
            or opp_comp.get("team", {}).get("displayName")
            or "Opponent"
        )
        match_date_raw = ev.get("date", "")
        match_date_short = match_date_raw[:10] if match_date_raw else ""

        completed_matches.append(
            {
                "date": match_date_short,
                "timestamp": match_date_raw,
                "result": result_char,
                "points": points_earned,
                "is_home": is_home,
                "venue": "H" if is_home else "A",
                "opponent": opp_name,
                "goals_for": our_score,
                "goals_against": opp_score,
                "scoreline": f"{our_score}-{opp_score}",
                "total_goals": our_score + opp_score,
                "btts": our_score > 0 and opp_score > 0,
                "over_2_5": (our_score + opp_score) > 2.5,
            }
        )

    completed_matches.sort(key=lambda x: x["timestamp"])
    last_5 = completed_matches[-5:]

    if not last_5:
        return _empty_form_summary()

    count = len(last_5)
    total_gf = sum(m["goals_for"] for m in last_5)
    total_ga = sum(m["goals_against"] for m in last_5)
    total_pts = sum(m["points"] for m in last_5)
    btts_count = sum(1 for m in last_5 if m["btts"])
    o25_count = sum(1 for m in last_5 if m["over_2_5"])
    wins_count = sum(1 for m in last_5 if m["result"] == "W")
    draws_count = sum(1 for m in last_5 if m["result"] == "D")
    losses_count = sum(1 for m in last_5 if m["result"] == "L")

    summary = {
        "matches": last_5,
        "form_sequence": [m["result"] for m in last_5],
        "form_string": "".join(m["result"] for m in last_5),
        "games_count": count,
        "wins": wins_count,
        "draws": draws_count,
        "losses": losses_count,
        "points": total_pts,
        "ppg": round(total_pts / count, 2),
        "avg_gf": round(total_gf / count, 2),
        "avg_ga": round(total_ga / count, 2),
        "btts_rate": round((btts_count / count) * 100, 1),
        "over_2_5_rate": round((o25_count / count) * 100, 1),
    }

    CacheManager.set(cache_key, summary)
    return summary

    CacheManager.set(cache_key, summary)
    return summary

def _parse_score(score_obj: Any) -> Optional[int]:
    if score_obj is None:
        return None
    if isinstance(score_obj, (int, float)):
        return int(score_obj)
    if isinstance(score_obj, str):
        try:
            return int(float(score_obj))
        except ValueError:
            return None
    if isinstance(score_obj, dict):
        val = score_obj.get("value")
        if val is not None:
            try:
                return int(float(val))
            except ValueError:
                pass
        disp = score_obj.get("displayValue")
        if disp is not None:
            try:
                return int(float(disp))
            except ValueError:
                pass
    return None


def _empty_form_summary() -> Dict[str, Any]:
    return {
        "matches": [],
        "form_sequence": [],
        "form_string": "N/A",
        "games_count": 0,
        "wins": 0,
        "draws": 0,
        "losses": 0,
        "points": 0,
        "ppg": 1.35,
        "avg_gf": 1.35,
        "avg_ga": 1.35,
        "btts_rate": 50.0,
        "over_2_5_rate": 50.0,
    }


async def _fetch_league_scoreboard_window(
    league_id: str, start_dt: datetime, end_dt: datetime, force_refresh: bool = False
) -> List[Dict[str, Any]]:
    date_range_param = f"{start_dt.strftime('%Y%m%d')}-{end_dt.strftime('%Y%m%d')}"
    cache_key = f"scoreboard_v2_{league_id}_{date_range_param}"

    if not force_refresh:
        cached = CacheManager.get(cache_key)
        if cached:
            return cached

    base_url = ESPN_SCOREBOARD_URL.format(league_id=league_id)
    url_with_dates = f"{base_url}?dates={date_range_param}&limit=100"
    league_meta = LEAGUES[league_id]
    fixtures: List[Dict[str, Any]] = []

    try:
        async with httpx.AsyncClient(timeout=15.0, headers=HEADERS, follow_redirects=True) as client:
            resp = await client.get(url_with_dates)
            events = resp.json().get("events", []) if resp.status_code == 200 else []

            # If date range returned 0 events (e.g. system clock set to 2026 or mid-week break),
            # fall back to ESPN's default active matchweek scoreboard for that league
            if not events:
                resp_default = await client.get(base_url)
                if resp_default.status_code == 200:
                    events = resp_default.json().get("events", [])

            for ev in events:
                parsed = _parse_scoreboard_event(ev, league_id, league_meta)
                if parsed:
                    fixtures.append(parsed)
    except Exception:
        pass

    if fixtures:
        CacheManager.set(cache_key, fixtures)
    return fixtures



def _parse_scoreboard_event(
    ev: Dict[str, Any], league_id: str, league_meta: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    competitions = ev.get("competitions", [])
    if not competitions:
        return None
    comp = competitions[0]
    status_type = comp.get("status", {}).get("type", {})
    state = status_type.get("state", "pre")

    competitors = comp.get("competitors", [])
    if len(competitors) < 2:
        return None

    home_c = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
    away_c = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

    home_team = home_c.get("team", {})
    away_team = away_c.get("team", {})

    kickoff_str = ev.get("date", "")
    try:
        kickoff_dt = datetime.fromisoformat(kickoff_str.replace("Z", "+00:00"))
    except Exception:
        kickoff_dt = datetime.now(timezone.utc)

    now_utc = datetime.now(timezone.utc)
    hours_until = round((kickoff_dt - now_utc).total_seconds() / 3600.0, 1)

    home_embedded_form = home_c.get("form", "")
    away_embedded_form = away_c.get("form", "")

    return {
        "match_id": str(ev.get("id", "")),
        "league_id": league_id,
        "league_name": league_meta["name"],
        "country": league_meta["country"],
        "flag": league_meta["flag"],
        "kickoff_utc": kickoff_dt.isoformat(),
        "kickoff_display": kickoff_dt.strftime("%a, %d %b • %H:%M UTC"),
        "hours_until": hours_until,
        "state": state,
        "status_detail": status_type.get("shortDetail", "Scheduled"),
        "venue": comp.get("venue", {}).get("fullName", ""),
        "home_team": {
            "id": str(home_team.get("id", "")),
            "name": home_team.get("displayName") or home_team.get("name", "Home"),
            "short_name": home_team.get("shortDisplayName") or home_team.get("name", "Home"),
            "logo": home_team.get("logo", ""),
            "embedded_form": home_embedded_form,
            "score": _parse_score(home_c.get("score")),
        },
        "away_team": {
            "id": str(away_team.get("id", "")),
            "name": away_team.get("displayName") or away_team.get("name", "Away"),
            "short_name": away_team.get("shortDisplayName") or away_team.get("name", "Away"),
            "logo": away_team.get("logo", ""),
            "embedded_form": away_embedded_form,
            "score": _parse_score(away_c.get("score")),
        },
    }


async def fetch_upcoming_fixtures(
    hours_ahead: int = 48,
    league_filter: Optional[str] = None,
    include_today_completed: bool = False,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    now_utc = datetime.now(timezone.utc)
    start_window = now_utc - timedelta(hours=6)
    query_end = now_utc + timedelta(days=8)

    target_leagues = [league_filter] if (league_filter and league_filter in LEAGUES) else list(LEAGUES.keys())

    tasks = [
        _fetch_league_scoreboard_window(lid, start_window, query_end, force_refresh=force_refresh)
        for lid in target_leagues
    ]
    results = await asyncio.gather(*tasks)

    all_fetched: List[Dict[str, Any]] = []
    for league_fixtures in results:
        for match in league_fixtures:
            all_fetched.append(match)

    all_fetched.sort(key=lambda m: m["kickoff_utc"])

    strict_window_matches = [
        m for m in all_fetched
        if m["state"] != "post" and -6.0 <= m["hours_until"] <= float(hours_ahead)
    ]

    auto_expanded = False
    selected_matches = strict_window_matches

    if not selected_matches:
        unplayed = [m for m in all_fetched if m["state"] != "post"]
        if unplayed:
            selected_matches = unplayed[:24]
            auto_expanded = True

    if not selected_matches and all_fetched:
        selected_matches = all_fetched[-24:]
        auto_expanded = True

    return {
        "requested_hours": hours_ahead,
        "strict_48h_count": len(strict_window_matches),
        "total_found_in_window": len(selected_matches),
        "auto_expanded_to_next_round": auto_expanded,
        "matches": selected_matches,
    }
