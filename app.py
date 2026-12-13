from typing import Any, Dict, List, Optional
from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pydantic import BaseModel

from config import (
    DEFAULT_ALLOWED_USERS,
    LEAGUES,
    SECRET_KEY,
    STATIC_DIR,
    TEMPLATES_DIR,
)
from services.data_fetcher import (
    CacheManager,
    fetch_league_standings,
    fetch_team_last_5_matches,
)
from services.predictor import (
    SettingsManager,
    WatchlistManager,
    analyse_upcoming_matches,
    simulate_custom_match,
)

# Ensure template and static directories exist before mounting
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "css").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "js").mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="ProFootball Analytics & Betting Prediction Engine",
    description="Local European Football Standings, Last-5 Form & 48h Poisson Prediction Suite",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Session token signer (No database needed)
SESSION_COOKIE_NAME = "pf_auth_token"
signer = URLSafeTimedSerializer(SECRET_KEY)


def get_allowed_usernames() -> List[str]:
    """Returns lowercase list of valid usernames from code defaults + admin settings."""
    settings = SettingsManager.load()
    configured = settings.get("allowed_users", DEFAULT_ALLOWED_USERS)
    combined = set(u.strip().lower() for u in DEFAULT_ALLOWED_USERS if u.strip())
    for u in configured:
        if isinstance(u, str) and u.strip():
            combined.add(u.strip().lower())
    return sorted(combined)


def get_current_user(request: Request) -> Optional[str]:
    """Validates signed session cookie and checks if username is allowed."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    try:
        username = signer.loads(token, max_age=86400 * 7)  # 7 days local session
        if isinstance(username, str) and username.lower() in get_allowed_usernames():
            return username
    except (BadSignature, SignatureExpired):
        return None
    return None


def require_user_api(request: Request) -> str:
    """API guard that raises 401 if not logged in."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized. Please log in first.")
    return user


# ==========================================
# 1. AUTHENTICATION & PAGE ROUTES
# ==========================================

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None},
    )


@app.post("/login", response_class=HTMLResponse)
async def login_submit(request: Request, username: str = Form(...)):
    cleaned = username.strip()
    allowed = get_allowed_usernames()

    if not cleaned or cleaned.lower() not in allowed:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": f"Access Denied: Username '{cleaned}' is not authorized in system code."
            },
            status_code=401,
        )

    token = signer.dumps(cleaned)
    response = RedirectResponse(url="/", status_code=302)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        max_age=86400 * 7,
        samesite="lax",
    )
    return response


@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


@app.get("/", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)

    settings = SettingsManager.load()
    cache_status = CacheManager.get_status()

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "username": user,
            "leagues": LEAGUES,
            "settings": settings,
            "cache_status": cache_status,
        },
    )


# ==========================================
# 2. FOOTBALL DATA & PREDICTION API ROUTES
# ==========================================

@app.get("/api/leagues")
async def api_get_leagues(request: Request):
    require_user_api(request)
    return {"leagues": LEAGUES}


@app.get("/api/standings/{league_id}")
async def api_get_standings(
    league_id: str,
    request: Request,
    refresh: bool = Query(False, description="Force refresh from live ESPN API"),
):
    require_user_api(request)
    if league_id not in LEAGUES:
        raise HTTPException(status_code=404, detail=f"League '{league_id}' not found.")
    data = await fetch_league_standings(league_id, force_refresh=refresh)
    return JSONResponse(content=data)


@app.get("/api/team-form/{league_id}/{team_id}")
async def api_get_team_form(
    league_id: str,
    team_id: str,
    request: Request,
    refresh: bool = Query(False),
):
    require_user_api(request)
    if league_id not in LEAGUES:
        raise HTTPException(status_code=404, detail=f"League '{league_id}' not found.")
    data = await fetch_team_last_5_matches(league_id, team_id, force_refresh=refresh)
    return JSONResponse(content=data)


@app.get("/api/analyse")
async def api_analyse_matches(
    request: Request,
    hours: int = Query(48, ge=12, le=240, description="Hours ahead to scan (default 48)"),
    league_id: Optional[str] = Query(None, description="Optional league filter"),
    refresh: bool = Query(False, description="Force live refresh"),
):
    require_user_api(request)
    league_filter = league_id if (league_id and league_id in LEAGUES) else None
    data = await analyse_upcoming_matches(
        hours_ahead=hours,
        league_filter=league_filter,
        force_refresh=refresh,
    )
    return JSONResponse(content=data)


class SimulateRequest(BaseModel):
    home_league_id: str
    home_team_id: str
    away_league_id: str
    away_team_id: str


@app.post("/api/simulate")
async def api_simulate_match(payload: SimulateRequest, request: Request):
    require_user_api(request)
    if payload.home_league_id not in LEAGUES or payload.away_league_id not in LEAGUES:
        raise HTTPException(status_code=400, detail="Invalid league ID selected.")
    result = await simulate_custom_match(
        home_league_id=payload.home_league_id,
        home_team_id=payload.home_team_id,
        away_league_id=payload.away_league_id,
        away_team_id=payload.away_team_id,
    )
    return JSONResponse(content=result)


# ==========================================
# 3. WATCHLIST / BET SLIP TRACKER ROUTES
# ==========================================

class WatchlistItemPayload(BaseModel):
    match_id: str
    league_name: str
    home_team: str
    away_team: str
    kickoff_display: str
    picked_market: str
    probability: float
    status: str = "Pending"


class WatchlistStatusUpdate(BaseModel):
    status: str


@app.get("/api/watchlist")
async def api_get_watchlist(request: Request):
    require_user_api(request)
    return {"items": WatchlistManager.get_all()}


@app.post("/api/watchlist")
async def api_add_watchlist(payload: WatchlistItemPayload, request: Request):
    require_user_api(request)
    items = WatchlistManager.add_item(payload.model_dump())
    return {"items": items}


@app.patch("/api/watchlist/{item_id:path}")
async def api_update_watchlist_status(
    item_id: str, payload: WatchlistStatusUpdate, request: Request
):
    require_user_api(request)
    items = WatchlistManager.update_status(item_id, payload.status)
    return {"items": items}


@app.delete("/api/watchlist/{item_id:path}")
async def api_delete_watchlist_item(item_id: str, request: Request):
    require_user_api(request)
    items = WatchlistManager.remove_item(item_id)
    return {"items": items}


# ==========================================
# 4. ADMIN PANEL SETTINGS & CACHE CONTROLS
# ==========================================

class AdminSettingsPayload(BaseModel):
    allowed_users: List[str]
    season_weight: float
    form_weight: float
    home_advantage_boost: float
    high_confidence_threshold: float


@app.get("/api/admin/settings")
async def api_get_admin_settings(request: Request):
    require_user_api(request)
    return {
        "settings": SettingsManager.load(),
        "cache_status": CacheManager.get_status(),
    }


@app.post("/api/admin/settings")
async def api_save_admin_settings(payload: AdminSettingsPayload, request: Request):
    user = require_user_api(request)
    cleaned_users = [u.strip().lower() for u in payload.allowed_users if u.strip()]
    # Always preserve the currently logged-in user so they cannot lock themselves out
    if user.lower() not in cleaned_users:
        cleaned_users.append(user.lower())

    total_w = payload.season_weight + payload.form_weight
    if total_w <= 0:
        sw, fw = 0.60, 0.40
    else:
        sw = round(payload.season_weight / total_w, 2)
        fw = round(1.0 - sw, 2)

    new_settings = {
        "allowed_users": sorted(set(cleaned_users)),
        "model": {
            "season_weight": sw,
            "form_weight": fw,
            "home_advantage_boost": round(max(1.0, min(1.35, payload.home_advantage_boost)), 2),
            "high_confidence_threshold": round(
                max(20.0, min(95.0, payload.high_confidence_threshold)), 1
            ),
        },
    }
    SettingsManager.save(new_settings)
    return {"status": "saved", "settings": new_settings}


@app.post("/api/admin/clear-cache")
async def api_clear_cache(request: Request):
    require_user_api(request)
    CacheManager.clear()
    return {
        "status": "cleared",
        "cache_status": CacheManager.get_status(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)


