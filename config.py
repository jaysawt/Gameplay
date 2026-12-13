import os
from pathlib import Path

# Base Directory Paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Cache & Watchlist File Paths
CACHE_FILE = DATA_DIR / "cache.json"
WATCHLIST_FILE = DATA_DIR / "watchlist.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

# Security / Login Configuration (No Database - Matched against code/settings)
SECRET_KEY = os.environ.get("FOOTBALL_APP_SECRET", "pro-football-analytics-secret-key-2026")
DEFAULT_ALLOWED_USERS = [
    "Jayesh",
    "Harish",
    "Gambler",
]

# Top 6 European Leagues Configuration (ESPN Public JSON API Slugs)
LEAGUES = {
    "eng.1": {
        "id": "eng.1",
        "name": "Premier League",
        "country": "England",
        "flag": "🏴󠁧󠁢󠁥󠁮󠁧󠁿",
        "badge_color": "#3d195b",
        "avg_goals_default": 2.85
    },
    "esp.1": {
        "id": "esp.1",
        "name": "LaLiga",
        "country": "Spain",
        "flag": "🇪🇸",
        "badge_color": "#ee8707",
        "avg_goals_default": 2.60
    },
    "ita.1": {
        "id": "ita.1",
        "name": "Serie A",
        "country": "Italy",
        "flag": "🇮🇹",
        "badge_color": "#008fd7",
        "avg_goals_default": 2.65
    },
    "ger.1": {
        "id": "ger.1",
        "name": "Bundesliga",
        "country": "Germany",
        "flag": "🇩🇪",
        "badge_color": "#d20515",
        "avg_goals_default": 3.15
    },
    "tur.1": {
        "id": "tur.1",
        "name": "Süper Lig",
        "country": "Turkey",
        "flag": "🇹🇷",
        "badge_color": "#e30a17",
        "avg_goals_default": 2.80
    },
    "ned.1": {
        "id": "ned.1",
        "name": "Eredivisie",
        "country": "Netherlands",
        "flag": "🇳🇱",
        "badge_color": "#002e62",
        "avg_goals_default": 3.10
    },
    "uefa.champions": {
        "id": "uefa.champions",
        "name": "Champions League",
        "country": "UEFA",
        "flag": "🏆",
        "badge_color": "#0e1e5b",
        "avg_goals_default": 2.95
    },
    "uefa.europa": {
        "id": "uefa.europa",
        "name": "Europa League",
        "country": "UEFA",
        "flag": "🟠",
        "badge_color": "#f37021",
        "avg_goals_default": 2.85
    },
    "uefa.europa.conf": {
        "id": "uefa.europa.conf",
        "name": "Conference League",
        "country": "UEFA",
        "flag": "🟢",
        "badge_color": "#00b140",
        "avg_goals_default": 2.80
    }
}

# ESPN Free Public API Base URLs (No API Key Required)
ESPN_STANDINGS_URL = "https://site.web.api.espn.com/apis/v2/sports/soccer/{league_id}/standings"
ESPN_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league_id}/scoreboard"
ESPN_TEAM_SCHEDULE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{league_id}/teams/{team_id}/schedule"

# Cache Duration in Seconds (Default: 15 minutes so it stays fast and fresh)
CACHE_TTL_SECONDS = 900

# Default Prediction Engine Weights
DEFAULT_MODEL_SETTINGS = {
    "season_weight": 0.60,        # 60% weight on full season Home/Away strength
    "form_weight": 0.40,          # 40% weight on last 5 games momentum
    "home_advantage_boost": 1.12, # 12% standard home xG boost
    "high_confidence_threshold": 65.0  # Threshold (%) for Value Bet / Banker Finder
}
