import asyncio
import json
import math
from typing import Any, Dict, List, Optional, Tuple

from config import (
    DEFAULT_ALLOWED_USERS,
    DEFAULT_MODEL_SETTINGS,
    LEAGUES,
    SETTINGS_FILE,
    WATCHLIST_FILE,
)
from services.data_fetcher import (
    fetch_league_standings,
    fetch_team_last_5_matches,
    fetch_upcoming_fixtures,
)


class SettingsManager:
    """Manages configurable prediction weights & allowed usernames in data/settings.json."""

    @staticmethod
    def load() -> Dict[str, Any]:
        default_payload = {
            "allowed_users": list(DEFAULT_ALLOWED_USERS),
            "model": dict(DEFAULT_MODEL_SETTINGS),
        }
        if not SETTINGS_FILE.exists():
            SettingsManager.save(default_payload)
            return default_payload
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if "allowed_users" not in data:
                    data["allowed_users"] = list(DEFAULT_ALLOWED_USERS)
                if "model" not in data:
                    data["model"] = dict(DEFAULT_MODEL_SETTINGS)
                return data
        except Exception:
            return default_payload

    @staticmethod
    def save(data: Dict[str, Any]) -> None:
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


class WatchlistManager:
    """Manages saved betting predictions / watchlist in data/watchlist.json."""

    @staticmethod
    def get_all() -> List[Dict[str, Any]]:
        if not WATCHLIST_FILE.exists():
            return []
        try:
            with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    @staticmethod
    def save_all(items: List[Dict[str, Any]]) -> None:
        try:
            with open(WATCHLIST_FILE, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    @classmethod
    def add_item(cls, item: Dict[str, Any]) -> List[Dict[str, Any]]:
        items = cls.get_all()
        item_id = f"{item.get('match_id', '')}_{item.get('picked_market', '')}"
        item["id"] = item_id
        if not any(x.get("id") == item_id for x in items):
            items.insert(0, item)
            cls.save_all(items)
        return items

    @classmethod
    def update_status(cls, item_id: str, status: str) -> List[Dict[str, Any]]:
        items = cls.get_all()
        for x in items:
            if x.get("id") == item_id:
                x["status"] = status
        cls.save_all(items)
        return items

    @classmethod
    def remove_item(cls, item_id: str) -> List[Dict[str, Any]]:
        items = [x for x in cls.get_all() if x.get("id") != item_id]
        cls.save_all(items)
        return items


def _poisson_prob(lmbda: float, k: int) -> float:
    if lmbda <= 0:
        return 1.0 if k == 0 else 0.0
    return (math.exp(-lmbda) * (lmbda ** k)) / math.factorial(k)



def _compute_poisson_markets(lambda_home: float, lambda_away: float) -> Dict[str, Any]:
    max_goals = 6
    home_win_prob = 0.0
    draw_prob = 0.0
    away_win_prob = 0.0
    btts_yes_prob = 0.0
    over_1_5_prob = 0.0
    over_2_5_prob = 0.0
    over_3_5_prob = 0.0

    scorelines: List[Tuple[str, float]] = []

    for h in range(max_goals + 1):
        p_h = _poisson_prob(lambda_home, h)
        for a in range(max_goals + 1):
            p_a = _poisson_prob(lambda_away, a)
            p_score = p_h * p_a
            scorelines.append((f"{h}-{a}", p_score))

            if h > a:
                home_win_prob += p_score
            elif h == a:
                draw_prob += p_score
            else:
                away_win_prob += p_score

            if h > 0 and a > 0:
                btts_yes_prob += p_score

            total_g = h + a
            if total_g >= 2:
                over_1_5_prob += p_score
            if total_g >= 3:
                over_2_5_prob += p_score
            if total_g >= 4:
                over_3_5_prob += p_score

    total_matrix_prob = home_win_prob + draw_prob + away_win_prob
    if total_matrix_prob > 0:
        home_win_prob /= total_matrix_prob
        draw_prob /= total_matrix_prob
        away_win_prob /= total_matrix_prob
        btts_yes_prob /= total_matrix_prob
        over_1_5_prob /= total_matrix_prob
        over_2_5_prob /= total_matrix_prob
        over_3_5_prob /= total_matrix_prob

    scorelines.sort(key=lambda x: x[1], reverse=True)
    top_scorelines = [
        {"score": s, "probability": round((p / total_matrix_prob) * 100, 1)}
        for s, p in scorelines[:3]
    ]

    hw_pct = round(home_win_prob * 100, 1)
    dr_pct = round(draw_prob * 100, 1)
    aw_pct = round(away_win_prob * 100, 1)

    btts_yes_pct = round(btts_yes_prob * 100, 1)
    btts_no_pct = round(100.0 - btts_yes_pct, 1)

    o15_pct = round(over_1_5_prob * 100, 1)
    u15_pct = round(100.0 - o15_pct, 1)
    o25_pct = round(over_2_5_prob * 100, 1)
    u25_pct = round(100.0 - o25_pct, 1)
    o35_pct = round(over_3_5_prob * 100, 1)
    u35_pct = round(100.0 - o35_pct, 1)

    return {
        "1x2": {
            "home_win": hw_pct,
            "draw": dr_pct,
            "away_win": aw_pct,
            "1x": round(hw_pct + dr_pct, 1),
            "x2": round(dr_pct + aw_pct, 1),
        },
        "btts": {
            "yes": btts_yes_pct,
            "no": btts_no_pct,
            "recommendation": "BTTS - Yes" if btts_yes_pct >= 53.0 else "BTTS - No",
            "confidence": max(btts_yes_pct, btts_no_pct),
        },
        "goals": {
            "over_1_5": o15_pct,
            "under_1_5": u15_pct,
            "over_2_5": o25_pct,
            "under_2_5": u25_pct,
            "over_3_5": o35_pct,
            "under_3_5": u35_pct,
            "recommendation": "Over 2.5" if o25_pct >= 52.5 else "Under 2.5",
            "confidence": max(o25_pct, u25_pct),
        },
        "top_scorelines": top_scorelines,
    }



def _calculate_expected_goals(
    home_standings: Dict[str, Any],
    away_standings: Dict[str, Any],
    home_form: Dict[str, Any],
    away_form: Dict[str, Any],
    league_avg_goals: float,
    model_cfg: Dict[str, Any],
) -> Tuple[float, float]:
    season_w = float(model_cfg.get("season_weight", 0.60))
    form_w = float(model_cfg.get("form_weight", 0.40))
    home_boost = float(model_cfg.get("home_advantage_boost", 1.12))

    avg_team_goals = max(0.85, league_avg_goals / 2.0)

    home_split = home_standings.get("home_split", {})
    away_split = away_standings.get("away_split", {})

    h_season_gf = float(home_split.get("avg_gf") or home_standings.get("avg_gf") or avg_team_goals)
    h_season_ga = float(home_split.get("avg_ga") or home_standings.get("avg_ga") or avg_team_goals)

    a_season_gf = float(away_split.get("avg_gf") or away_standings.get("avg_gf") or avg_team_goals)
    a_season_ga = float(away_split.get("avg_ga") or away_standings.get("avg_ga") or avg_team_goals)

    h_att_season = h_season_gf / avg_team_goals
    h_def_season = h_season_ga / avg_team_goals
    a_att_season = a_season_gf / avg_team_goals
    a_def_season = a_season_ga / avg_team_goals

    lambda_h_season = avg_team_goals * h_att_season * a_def_season * home_boost
    lambda_a_season = avg_team_goals * a_att_season * h_def_season

    h_form_gf = float(home_form.get("avg_gf", avg_team_goals))
    h_form_ga = float(home_form.get("avg_ga", avg_team_goals))
    a_form_gf = float(away_form.get("avg_gf", avg_team_goals))
    a_form_ga = float(away_form.get("avg_ga", avg_team_goals))

    h_form_ppg = float(home_form.get("ppg", 1.35))
    a_form_ppg = float(away_form.get("ppg", 1.35))
    h_momentum = 1.0 + ((h_form_ppg - 1.35) * 0.08)
    a_momentum = 1.0 + ((a_form_ppg - 1.35) * 0.08)

    lambda_h_form = ((h_form_gf + a_form_ga) / 2.0) * h_momentum * (home_boost ** 0.5)
    lambda_a_form = ((a_form_gf + h_form_ga) / 2.0) * a_momentum

    lambda_home = (season_w * lambda_h_season) + (form_w * lambda_h_form)
    lambda_away = (season_w * lambda_a_season) + (form_w * lambda_a_form)

    lambda_home = round(max(0.35, min(3.85, lambda_home)), 2)
    lambda_away = round(max(0.35, min(3.85, lambda_away)), 2)

    return lambda_home, lambda_away



def _build_match_recommendations_and_insights(
    home_name: str,
    away_name: str,
    home_standings: Dict[str, Any],
    away_standings: Dict[str, Any],
    home_form: Dict[str, Any],
    away_form: Dict[str, Any],
    markets: Dict[str, Any],
    lambda_home: float,
    lambda_away: float,
) -> Dict[str, Any]:
    m1x2 = markets["1x2"]
    hw = m1x2["home_win"]
    dr = m1x2["draw"]
    aw = m1x2["away_win"]

    if hw >= 54.0 and hw > aw:
        result_verdict = f"{home_name} Win (1)"
        result_code = "1"
        result_conf = hw
    elif aw >= 52.0 and aw > hw:
        result_verdict = f"{away_name} Win (2)"
        result_code = "2"
        result_conf = aw
    elif abs(hw - aw) <= 9.0 and dr >= 25.0:
        result_verdict = "Draw / Tight Contest (X)"
        result_code = "X"
        result_conf = max(dr, 50.0)
    elif hw >= aw:
        result_verdict = f"{home_name} or Draw (1X)"
        result_code = "1X"
        result_conf = m1x2["1x"]
    else:
        result_verdict = f"{away_name} or Draw (X2)"
        result_code = "X2"
        result_conf = m1x2["x2"]

    candidates = [
        {"market": "1X2", "pick": f"{home_name} Win (1)", "prob": hw},
        {"market": "1X2", "pick": f"{away_name} Win (2)", "prob": aw},
        {"market": "Goals", "pick": "Over 2.5 Goals", "prob": markets["goals"]["over_2_5"]},
        {"market": "Goals", "pick": "Under 2.5 Goals", "prob": markets["goals"]["under_2_5"]},
        {"market": "BTTS", "pick": "BTTS - Yes", "prob": markets["btts"]["yes"]},
        {"market": "BTTS", "pick": "BTTS - No", "prob": markets["btts"]["no"]},
        {"market": "Goals", "pick": "Over 1.5 Goals", "prob": markets["goals"]["over_1_5"] * 0.88},
    ]
    best_candidate = max(candidates, key=lambda c: c["prob"])
    best_bet_prob = (
        markets["goals"]["over_1_5"]
        if best_candidate["pick"] == "Over 1.5 Goals"
        else best_candidate["prob"]
    )

    insights: List[str] = []
    h_rank = home_standings.get("rank", "-")
    a_rank = away_standings.get("rank", "-")
    h_pts = home_standings.get("points", 0)
    a_pts = away_standings.get("points", 0)
    insights.append(
        f"Standings Gap: {home_name} (#{h_rank}, {h_pts} pts) hosts {away_name} (#{a_rank}, {a_pts} pts)."
    )

    h_w5 = home_form.get("wins", 0)
    a_w5 = away_form.get("wins", 0)
    insights.append(
        f"Last 5 Form: {home_name} ({home_form.get('form_string', 'N/A')}, {h_w5}/5 wins, {home_form.get('avg_gf', 0)} GF/g) vs "
        f"{away_name} ({away_form.get('form_string', 'N/A')}, {a_w5}/5 wins, {away_form.get('avg_gf', 0)} GF/g)."
    )

    h_split = home_standings.get("home_split", {})
    a_split = away_standings.get("away_split", {})
    insights.append(
        f"Home/Away Split: {home_name} at home ({h_split.get('record_str', 'N/A')}, {h_split.get('ppg', 0)} PPG) vs "
        f"{away_name} away ({a_split.get('record_str', 'N/A')}, {a_split.get('ppg', 0)} PPG)."
    )

    total_xg = round(lambda_home + lambda_away, 2)
    insights.append(
        f"Expected Goals (xG): {home_name} {lambda_home} - {lambda_away} {away_name} (Total xG: {total_xg})."
    )

    return {
        "result_verdict": result_verdict,
        "result_code": result_code,
        "result_confidence": round(result_conf, 1),
        "best_bet": {
            "market": best_candidate["market"],
            "pick": best_candidate["pick"],
            "probability": round(best_bet_prob, 1),
        },
        "insights": insights,


def _find_team_in_standings(
    standings_list: List[Dict[str, Any]], team_id: str, team_name: str
) -> Dict[str, Any]:
    for row in standings_list:
        if str(row.get("team_id", "")) == str(team_id) and team_id:
            return row
    name_lower = team_name.lower()
    for row in standings_list:
        if row.get("name", "").lower() == name_lower or row.get("short_name", "").lower() == name_lower:
            return row
    return {
        "rank": "-",
        "team_id": team_id,
        "name": team_name,
        "points": 0,
        "ppg": 1.35,
        "avg_gf": 1.35,
        "avg_ga": 1.35,
        "home_split": {"record_str": "N/A", "avg_gf": 1.45, "avg_ga": 1.20, "ppg": 1.50},
        "away_split": {"record_str": "N/A", "avg_gf": 1.20, "avg_ga": 1.45, "ppg": 1.15},
    }


async def analyse_single_match(
    match: Dict[str, Any],
    standings_map: Dict[str, Dict[str, Any]],
    model_cfg: Dict[str, Any],
    force_refresh: bool = False,
) -> Dict[str, Any]:
    league_id = match["league_id"]
    league_data = standings_map.get(league_id, {})
    standings_list = league_data.get("standings", [])
    league_avg_goals = float(league_data.get("league_avg_goals", 2.75))

    home_info = match["home_team"]
    away_info = match["away_team"]

    home_st = _find_team_in_standings(standings_list, home_info["id"], home_info["name"])
    away_st = _find_team_in_standings(standings_list, away_info["id"], away_info["name"])

    home_form, away_form = await asyncio.gather(
        fetch_team_last_5_matches(league_id, home_info["id"], home_info["name"], force_refresh=force_refresh),
        fetch_team_last_5_matches(league_id, away_info["id"], away_info["name"], force_refresh=force_refresh),
    )

    if not home_form.get("form_sequence") and home_info.get("embedded_form"):
        seq = [c for c in str(home_info["embedded_form"]).upper() if c in ("W", "D", "L")][-5:]
        if seq:
            home_form["form_sequence"] = seq
            home_form["form_string"] = "".join(seq)
            home_form["wins"] = seq.count("W")
            home_form["draws"] = seq.count("D")
            home_form["losses"] = seq.count("L")

    if not away_form.get("form_sequence") and away_info.get("embedded_form"):
        seq = [c for c in str(away_info["embedded_form"]).upper() if c in ("W", "D", "L")][-5:]
        if seq:
            away_form["form_sequence"] = seq
            away_form["form_string"] = "".join(seq)
            away_form["wins"] = seq.count("W")
            away_form["draws"] = seq.count("D")
            away_form["losses"] = seq.count("L")

    lambda_home, lambda_away = _calculate_expected_goals(
        home_st, away_st, home_form, away_form, league_avg_goals, model_cfg
    )
    markets = _compute_poisson_markets(lambda_home, lambda_away)
    recs = _build_match_recommendations_and_insights(
        home_info["name"],
        away_info["name"],
        home_st,
        away_st,
        home_form,
        away_form,
        markets,
        lambda_home,
        lambda_away,
    )

    return {
        **match,
        "home_standings": home_st,
        "away_standings": away_st,
        "home_form": home_form,
        "away_form": away_form,
        "xg": {
            "home": lambda_home,
            "away": lambda_away,
            "total": round(lambda_home + lambda_away, 2),
        },
        "markets": markets,
        "prediction": recs,
    }

    }


async def analyse_upcoming_matches(
    hours_ahead: int = 48,
    league_filter: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    settings = SettingsManager.load()
    model_cfg = settings.get("model", DEFAULT_MODEL_SETTINGS)
    threshold = float(model_cfg.get("high_confidence_threshold", 65.0))

    upcoming_data = await fetch_upcoming_fixtures(
        hours_ahead=hours_ahead, league_filter=league_filter, force_refresh=force_refresh
    )
    raw_matches = upcoming_data.get("matches", [])

    active_leagues = list({m["league_id"] for m in raw_matches})
    if not active_leagues:
        active_leagues = [league_filter] if (league_filter and league_filter in LEAGUES) else list(LEAGUES.keys())

    standings_results = await asyncio.gather(
        *[fetch_league_standings(lid, force_refresh=force_refresh) for lid in active_leagues]
    )
    standings_map = {lid: st for lid, st in zip(active_leagues, standings_results)}

    analysed_matches = await asyncio.gather(
        *[
            analyse_single_match(m, standings_map, model_cfg, force_refresh=force_refresh)
            for m in raw_matches
        ]
    )

    value_bets = []
    for m in analysed_matches:
        bb = m["prediction"]["best_bet"]
        if bb["probability"] >= threshold:
            value_bets.append(
                {
                    "match_id": m["match_id"],
                    "league_id": m["league_id"],
                    "league_name": m["league_name"],
                    "flag": m["flag"],
                    "kickoff_display": m["kickoff_display"],
                    "home_team": m["home_team"]["name"],
                    "away_team": m["away_team"]["name"],
                    "home_logo": m["home_team"]["logo"],
                    "away_logo": m["away_team"]["logo"],
                    "market": bb["market"],
                    "pick": bb["pick"],
                    "probability": bb["probability"],
                    "top_scoreline": m["markets"]["top_scorelines"][0]["score"]
                    if m["markets"]["top_scorelines"]
                    else "1-1",
                    "key_reason": m["prediction"]["insights"][1]
                    if len(m["prediction"]["insights"]) > 1
                    else m["prediction"]["insights"][0],
                }
            )

    value_bets.sort(key=lambda x: x["probability"], reverse=True)

    return {
        "requested_hours": hours_ahead,
        "strict_48h_count": upcoming_data.get("strict_48h_count", 0),
        "total_analysed": len(analysed_matches),
        "auto_expanded_to_next_round": upcoming_data.get("auto_expanded_to_next_round", False),
        "matches": analysed_matches,
        "value_bets": value_bets,
        "confidence_threshold": threshold,
    }


async def simulate_custom_match(
    home_league_id: str,
    home_team_id: str,
    away_league_id: str,
    away_team_id: str,
) -> Dict[str, Any]:
    settings = SettingsManager.load()
    model_cfg = settings.get("model", DEFAULT_MODEL_SETTINGS)

    home_league_st, away_league_st = await asyncio.gather(
        fetch_league_standings(home_league_id),
        fetch_league_standings(away_league_id),
    )

    home_st = _find_team_in_standings(home_league_st.get("standings", []), home_team_id, "Home Team")
    away_st = _find_team_in_standings(away_league_st.get("standings", []), away_team_id, "Away Team")

    home_form, away_form = await asyncio.gather(
        fetch_team_last_5_matches(home_league_id, home_team_id, home_st.get("name", "")),
        fetch_team_last_5_matches(away_league_id, away_team_id, away_st.get("name", "")),
    )

    avg_g = (
        float(home_league_st.get("league_avg_goals", 2.75))
        + float(away_league_st.get("league_avg_goals", 2.75))
    ) / 2.0

    lambda_home, lambda_away = _calculate_expected_goals(
        home_st, away_st, home_form, away_form, avg_g, model_cfg
    )
    markets = _compute_poisson_markets(lambda_home, lambda_away)
    recs = _build_match_recommendations_and_insights(
        home_st.get("name", "Home"),
        away_st.get("name", "Away"),
        home_st,
        away_st,
        home_form,
        away_form,
        markets,
        lambda_home,
        lambda_away,
    )

    return {
        "match_id": f"sim_{home_team_id}_{away_team_id}",
        "league_name": "Custom H2H Simulation",
        "home_team": {
            "id": home_team_id,
            "name": home_st.get("name", "Home"),
            "logo": home_st.get("logo", ""),
            "league_name": LEAGUES.get(home_league_id, {}).get("name", ""),
        },
        "away_team": {
            "id": away_team_id,
            "name": away_st.get("name", "Away"),
            "logo": away_st.get("logo", ""),
            "league_name": LEAGUES.get(away_league_id, {}).get("name", ""),
        },
        "home_standings": home_st,
        "away_standings": away_st,
        "home_form": home_form,
        "away_form": away_form,
        "xg": {
            "home": lambda_home,
            "away": lambda_away,
            "total": round(lambda_home + lambda_away, 2),
        },
        "markets": markets,
        "prediction": recs,
    }

