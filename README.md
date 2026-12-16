# ProFootball Analytics

ProFootball Analytics is a local FastAPI dashboard for viewing European football standings and generating statistical match predictions.

It combines live ESPN standings and fixture data with:

- 48-hour upcoming match analysis
- 1X2, BTTS, and over/under Poisson probabilities
- Top scoreline predictions
- Value bet and banker recommendations
- Custom head-to-head match simulation
- Live league standings with home and away splits
- A saved watchlist with Win, Loss, and Pending statuses
- PDF export for watchlist entries
- Configurable prediction weights and authorized usernames

> Predictions are statistical estimates for informational purposes only. They are not guaranteed outcomes or financial advice.

## Features

- Local username-gate authentication with signed, seven-day session cookies
- Nine supported leagues and competitions
- Live data from ESPN public JSON endpoints
- 15-minute local JSON cache with stale-cache fallback
- Last-five-match form summaries
- Configurable season/form weighting and home advantage
- JSON-backed settings, cache, and watchlist storage
- Responsive Tailwind-based dashboard

## Supported Competitions

| Competition | ESPN League ID |
|---|---|
| Premier League | `eng.1` |
| LaLiga | `esp.1` |
| Serie A | `ita.1` |
| Bundesliga | `ger.1` |
| Süper Lig | `tur.1` |
| Eredivisie | `ned.1` |
| UEFA Champions League | `uefa.champions` |
| UEFA Europa League | `uefa.europa` |
| UEFA Conference League | `uefa.europa.conf` |

## Requirements

- Python 3.10 or newer
- Internet access for ESPN data and browser-loaded frontend assets
- A modern web browser

## Installation

From the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell script execution is disabled, activate the environment with Command Prompt instead:

```bat
.venv\Scripts\activate.bat
```

## Configuration

Set a secret key for signed session cookies before starting the application:

```powershell
$env:FOOTBALL_APP_SECRET="replace-with-a-long-random-secret"
```

The default development secret is used when `FOOTBALL_APP_SECRET` is not set. Override it in every deployed or shared environment.

Default usernames are:

- `Jayesh`
- `Harish`
- `Gambler`

Additional users and prediction-model settings can be changed from the dashboard's **Admin Panel** or directly in [data/settings.json](data/settings.json).

## Running the App

```powershell
python app.py
```

The app starts on <http://127.0.0.1:8000>.

Alternative startup command:

```powershell
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/login>, enter an authorized username, and continue to the dashboard.

## Project Structure

```text
app.py                 FastAPI routes and session authentication
config.py              Paths, league settings, API URLs, and defaults
requirements.txt       Python dependencies
data/
  cache.json           Live-data cache
  settings.json        Users and model settings
  watchlist.json       Saved watchlist entries
services/
  data_fetcher.py      ESPN data fetching and cache management
  predictor.py         Form calculations, Poisson markets, and analysis
static/
  css/styles.css       Custom styles
  js/app.js            Dashboard behavior and API calls
templates/
  dashboard.html       Main application interface
  login.html           Login page
```

## Dashboard Modules

- **Analyse:** Scan fixtures ahead by 12 to 240 hours and filter by league.
- **Value Bets / Bankers:** View high-confidence statistical recommendations.
- **H2H Simulator:** Simulate a match between two selected teams.
- **Watchlist:** Save predictions, update their status, delete entries, or export to PDF.
- **Standings:** Inspect overall, home, and away league tables.
- **Admin:** Adjust model weights, home advantage, confidence thresholds, users, and cache.

## API Overview

All API routes require a valid signed login cookie.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/leagues` | List configured leagues |
| `GET` | `/api/standings/{league_id}` | Fetch a league table |
| `GET` | `/api/team-form/{league_id}/{team_id}` | Fetch a team's last-five form |
| `GET` | `/api/analyse` | Analyse upcoming matches |
| `POST` | `/api/simulate` | Simulate a custom match |
| `GET` | `/api/watchlist` | Read watchlist entries |
| `POST` | `/api/watchlist` | Add a watchlist entry |
| `PATCH` | `/api/watchlist/{item_id}` | Update entry status |
| `DELETE` | `/api/watchlist/{item_id}` | Delete an entry |
| `GET` | `/api/admin/settings` | Read settings and cache status |
| `POST` | `/api/admin/settings` | Save settings |
| `POST` | `/api/admin/clear-cache` | Clear the data cache |

Interactive API documentation is available while the app is running at:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

## Data and Caching

ESPN responses are cached locally in [data/cache.json](data/cache.json) for 15 minutes by default. Force-refresh controls are available in the dashboard for standings and analysis.

If a live ESPN request fails, the application may fall back to cached data or return empty standings with an error payload.

## Development Notes

- The login system has no database and is intended for local or small trusted deployments.
- Session cookies are signed, HTTP-only cookies and expire after seven days.
- The frontend uses Tailwind CSS and jsPDF through CDNs, so some UI and PDF features require CDN connectivity.
- No ESPN API key is required.
