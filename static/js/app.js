// ProFootball Analytics & Betting Prediction Engine - Frontend Controller

let currentActiveView = "analyse"; // 'analyse', 'standings', 'bankers', 'simulator', 'watchlist', 'admin'
let currentLeagueId = "eng.1";
let currentStandingsData = null;
let currentStandingsTab = "overall"; // 'overall', 'home', 'away'
let currentAnalyseHours = 48;
let latestAnalysisPayload = null;
let cachedLeagueTeams = {};

document.addEventListener("DOMContentLoaded", () => {
    switchModule("analyse");
    refreshWatchlistCount();
    loadSimulatorTeams("home");
    loadSimulatorTeams("away");
});

function showToast(message) {
    const toast = document.getElementById("toast-notification");
    if (!toast) return;
    toast.textContent = message;
    toast.classList.remove("hidden");
    setTimeout(() => {
        toast.classList.add("hidden");
    }, 3200);
}

function clearNavHighlights() {
    const navButtons = document.querySelectorAll("aside nav button");
    navButtons.forEach((btn) => btn.classList.remove("nav-item-active"));
}

function hideAllViews() {
    const views = [
        "view-analyse",
        "view-standings",
        "view-bankers",
        "view-simulator",
        "view-watchlist",
        "view-admin",
    ];
    views.forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.classList.add("hidden");
    });
}

function switchModule(moduleName) {
    currentActiveView = moduleName;
    clearNavHighlights();
    hideAllViews();

    const navBtn = document.getElementById(`nav-module-${moduleName}`);
    if (navBtn) navBtn.classList.add("nav-item-active");

    const viewEl = document.getElementById(`view-${moduleName}`);
    if (viewEl) viewEl.classList.remove("hidden");

    const titleEl = document.getElementById("header-title");
    const subEl = document.getElementById("header-subtitle");

    if (moduleName === "analyse") {
        titleEl.textContent = "48-Hour Match Analyser & Prediction Engine";
        subEl.textContent =
            "Win/Draw/Loss (1X2) • BTTS • Over/Under 1.5, 2.5, 3.5 • Last 5 Games W/D/L • Home/Away Splits";
        loadAnalyseModule(false);
    } else if (moduleName === "bankers") {
        titleEl.textContent = "Value Bets & High-Confidence Banker Finder";
        subEl.textContent =
            "Top statistical probability picks ranked across all 6 European leagues";
        if (latestAnalysisPayload) {
            renderBankersView(latestAnalysisPayload);
        } else {
            loadAnalyseModule(false);
        }
    } else if (moduleName === "simulator") {
        titleEl.textContent = "Custom Head-to-Head Match Simulator";
        subEl.textContent =
            "Simulate any two clubs across Europe using Poisson xG & Last 5 Form";
    } else if (moduleName === "watchlist") {
        titleEl.textContent = "Bet Slip & Prediction Watchlist Tracker";
        subEl.textContent = "Manage your saved predictions and track Win / Loss performance";
        loadWatchlistView();
    } else if (moduleName === "admin") {
        titleEl.textContent = "Admin Panel Settings & Model Calibration";
        subEl.textContent =
            "Adjust Season vs. Form weights, Home Advantage boost, and authorized usernames";
    }
}

async function selectLeagueStandings(leagueId, forceRefresh = false) {
    currentActiveView = "standings";
    currentLeagueId = leagueId;
    clearNavHighlights();
    hideAllViews();

    const navBtn = document.getElementById(`nav-league-${leagueId}`);
    if (navBtn) navBtn.classList.add("nav-item-active");

    const viewEl = document.getElementById("view-standings");
    if (viewEl) viewEl.classList.remove("hidden");

    const tbody = document.getElementById("standings-table-body");
    tbody.innerHTML = `
        <tr>
            <td colspan="13" class="py-12 text-center text-gray-400">
                <div class="inline-flex items-center gap-2 text-sm font-semibold text-indigo-300">
                    <span>⏳</span>
                    <span>Fetching live league table & Home/Away splits...</span>
                </div>
            </td>
        </tr>
    `;

    try {
        const resp = await fetch(`/api/standings/${leagueId}?refresh=${forceRefresh}`);
        const data = await resp.json();
        currentStandingsData = data;
        cachedLeagueTeams[leagueId] = data.standings || [];

        document.getElementById("header-title").textContent = `${data.league.flag} ${data.league.country} • ${data.league.name} Standings`;
        document.getElementById("header-subtitle").textContent = `Season ${data.season} • Live Points, Goal Difference, Home/Away Splits & Last 5 Form`;

        document.getElementById("standings-league-flag").textContent = data.league.flag;
        document.getElementById("standings-league-title").textContent = `${data.league.country} — ${data.league.name}`;
        document.getElementById("standings-league-meta").textContent = `Season ${data.season} • League Avg Goals/Match: ${data.league_avg_goals} • Updated: ${data.updated_at || "Live"}`;

        renderStandingsTable();
    } catch (err) {
        tbody.innerHTML = `
            <tr>
                <td colspan="13" class="py-10 text-center text-rose-400">
                    Failed to load standings: ${err.message}
                </td>
            </tr>
        `;
    }
}


function switchStandingsTab(tabMode) {
    currentStandingsTab = tabMode;
    ["overall", "home", "away"].forEach((t) => {
        const btn = document.getElementById(`tab-st-${t}`);
        if (!btn) return;
        if (t === tabMode) {
            btn.className = "px-3.5 py-1.5 rounded-lg text-xs font-bold bg-indigo-600 text-white";
        } else {
            btn.className = "px-3.5 py-1.5 rounded-lg text-xs font-semibold text-gray-400 hover:text-white";
        }
    });
    renderStandingsTable();
}

function renderStandingsTable() {
    if (!currentStandingsData || !currentStandingsData.standings) return;
    const tbody = document.getElementById("standings-table-body");
    const rows = [...currentStandingsData.standings];

    if (currentStandingsTab === "home") {
        rows.sort((a, b) => (b.home_split.w * 3 + b.home_split.d) - (a.home_split.w * 3 + a.home_split.d));
    } else if (currentStandingsTab === "away") {
        rows.sort((a, b) => (b.away_split.w * 3 + b.away_split.d) - (a.away_split.w * 3 + a.away_split.d));
    }

    if (rows.length === 0) {
        tbody.innerHTML = `<tr><td colspan="13" class="py-8 text-center text-gray-400">No standings data available.</td></tr>`;
        return;
    }

    tbody.innerHTML = rows
        .map((team, idx) => {
            const sp = currentStandingsTab === "home" ? team.home_split : currentStandingsTab === "away" ? team.away_split : null;
            const gp = sp ? sp.gp : team.gp;
            const w = sp ? sp.w : team.wins;
            const d = sp ? sp.d : team.draws;
            const l = sp ? sp.l : team.losses;
            const gf = sp ? sp.gf : team.gf;
            const ga = sp ? sp.ga : team.ga;
            const gd = sp ? gf - ga : team.gd;
            const pts = sp ? w * 3 + d : team.points;
            const ppg = sp ? sp.ppg : team.ppg;
            const avgGf = sp ? sp.avg_gf : team.avg_gf;
            const avgGa = sp ? sp.avg_ga : team.avg_ga;
            const displayRank = sp ? idx + 1 : team.rank;

            let rankBadgeClass = "bg-gray-800 text-gray-300";
            if (displayRank <= 4) rankBadgeClass = "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30";
            else if (displayRank >= rows.length - 2) rankBadgeClass = "bg-rose-500/20 text-rose-300 border border-rose-500/30";

            const logoHtml = team.logo
                ? `<img src="${team.logo}" alt="${team.name}" class="w-6 h-6 object-contain" />`
                : `<span class="w-6 h-6 rounded-full bg-gray-700 inline-flex items-center justify-center text-[10px] font-bold">${team.name.slice(0, 2)}</span>`;

            const safeName = team.name.replace(/'/g, "\\'");

            return `
                <tr class="hover:bg-white/[0.03] transition">
                    <td class="py-3 px-4">
                        <span class="w-6 h-6 rounded-md inline-flex items-center justify-center text-[11px] font-bold ${rankBadgeClass}">
                            ${displayRank}
                        </span>
                    </td>
                    <td class="py-3 px-4">
                        <div class="flex items-center gap-2.5">
                            ${logoHtml}
                            <div>
                                <p class="font-bold text-white leading-tight">${team.name}</p>
                                ${team.zone_label && currentStandingsTab === "overall" ? `<p class="text-[10px] text-indigo-400">${team.zone_label}</p>` : ""}
                            </div>
                        </div>
                    </td>
                    <td class="py-3 px-3 text-center text-gray-300">${gp}</td>
                    <td class="py-3 px-3 text-center font-semibold text-emerald-400">${w}</td>
                    <td class="py-3 px-3 text-center font-semibold text-amber-400">${d}</td>
                    <td class="py-3 px-3 text-center font-semibold text-rose-400">${l}</td>
                    <td class="py-3 px-3 text-center text-gray-300">${gf}</td>
                    <td class="py-3 px-3 text-center text-gray-300">${ga}</td>
                    <td class="py-3 px-3 text-center font-semibold ${gd > 0 ? "text-emerald-400" : gd < 0 ? "text-rose-400" : "text-gray-400"}">
                        ${gd > 0 ? "+" + gd : gd}
                    </td>
                    <td class="py-3 px-3 text-center font-mono text-indigo-300">${ppg}</td>
                    <td class="py-3 px-3 text-center text-gray-400">${avgGf} / ${avgGa}</td>
                    <td class="py-3 px-4 text-center font-extrabold text-sm text-white">${pts}</td>
                    <td class="py-3 px-4 text-right">
                        <button
                            onclick="openTeamFormModal('${currentLeagueId}', '${team.team_id}', '${safeName}')"
                            class="px-2.5 py-1 rounded-lg bg-indigo-500/15 hover:bg-indigo-500/30 border border-indigo-500/30 text-indigo-300 text-[11px] font-semibold transition"
                        >
                            Inspect Last 5 →
                        </button>
                    </td>
                </tr>
            `;
        })
        .join("");
}




async function openTeamFormModal(leagueId, teamId, teamName) {
    const modal = document.getElementById("team-form-modal");
    const title = document.getElementById("modal-team-name");
    const body = document.getElementById("modal-team-body");

    title.textContent = `${teamName} — Last 5 Games Form`;
    body.innerHTML = `<div class="py-8 text-center text-indigo-300 font-semibold">⏳ Loading last 5 completed matches...</div>`;
    modal.classList.remove("hidden");
    modal.classList.add("flex");

    try {
        const resp = await fetch(`/api/team-form/${leagueId}/${teamId}`);
        const form = await resp.json();
        renderTeamFormModalContent(form);
    } catch (err) {
        body.innerHTML = `<div class="py-6 text-center text-rose-400">Error loading form: ${err.message}</div>`;
    }
}

function closeTeamFormModal() {
    const modal = document.getElementById("team-form-modal");
    modal.classList.add("hidden");
    modal.classList.remove("flex");
}

function renderFormBadgesHtml(sequence) {
    if (!sequence || sequence.length === 0) {
        return `<span class="text-[11px] text-gray-500">No recent data</span>`;
    }
    return sequence
        .map((char) => `<span class="form-badge form-${char}">${char}</span>`)
        .join("");
}

function renderTeamFormModalContent(form) {
    const body = document.getElementById("modal-team-body");
    if (!form.matches || form.matches.length === 0) {
        body.innerHTML = `<p class="text-gray-400 py-4 text-center">No completed matches returned for this club.</p>`;
        return;
    }

    const badges = renderFormBadgesHtml(form.form_sequence);
    const matchRows = form.matches
        .slice()
        .reverse()
        .map(
            (m) => `
            <div class="p-3 rounded-xl bg-gray-900/90 border border-white/10 flex items-center justify-between">
                <div class="flex items-center gap-3">
                    <span class="form-badge form-${m.result}">${m.result}</span>
                    <div>
                        <p class="font-bold text-white">${m.venue === "H" ? "vs" : "@"} ${m.opponent}</p>
                        <p class="text-[10px] text-gray-400">${m.date} • ${m.venue === "H" ? "Home" : "Away"}</p>
                    </div>
                </div>
                <div class="text-right">
                    <span class="px-2.5 py-1 rounded-lg bg-gray-800 font-mono font-bold text-white">${m.scoreline}</span>
                    <p class="text-[10px] text-gray-400 mt-0.5">${m.btts ? "BTTS Yes" : "BTTS No"} • ${m.over_2_5 ? "O2.5" : "U2.5"}</p>
                </div>
            </div>
        `
        )
        .join("");

    body.innerHTML = `
        <div class="p-3.5 rounded-xl bg-indigo-500/10 border border-indigo-500/25 flex items-center justify-between">
            <div>
                <p class="text-[11px] text-gray-400">Form Sequence (Oldest → Newest)</p>
                <div class="flex items-center gap-1.5 mt-1">${badges}</div>
            </div>
            <div class="text-right">
                <p class="text-xs font-bold text-white">${form.points} pts (${form.ppg} PPG)</p>
                <p class="text-[11px] text-emerald-400">Avg: ${form.avg_gf} GF / ${form.avg_ga} GA</p>
                <p class="text-[10px] text-gray-400">BTTS: ${form.btts_rate}% • O2.5: ${form.over_2_5_rate}%</p>
            </div>
        </div>
        <div class="space-y-2 max-h-72 overflow-y-auto pr-1">
            ${matchRows}
        </div>
    `;
}

// ==========================================
// 48-HOUR MATCH ANALYSER MODULE
// ==========================================

function setAnalyseWindow(hours) {
    currentAnalyseHours = hours;
    [48, 72, 168].forEach((h) => {
        const btn = document.getElementById(`btn-win-${h}`);
        if (!btn) return;
        if (h === hours) {
            btn.className = "px-3.5 py-1.5 rounded-xl text-xs font-bold bg-indigo-600 text-white shadow";
        } else {
            btn.className = "px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-gray-800/80 text-gray-300 hover:text-white";
        }
    });
    loadAnalyseModule(false);
}

async function loadAnalyseModule(forceRefresh = false) {
    const container = document.getElementById("analyse-matches-container");
    const leagueFilter = document.getElementById("analyse-league-filter")?.value || "";

    container.innerHTML = `
        <div class="col-span-full glass-card rounded-2xl p-12 text-center border border-white/10">
            <div class="inline-flex flex-col items-center gap-3">
                <span class="text-3xl animate-spin">⚽</span>
                <p class="text-sm font-bold text-indigo-300">
                    Analysing upcoming European fixtures, Last 5 Games W/D/L & Poisson probabilities...
                </p>
                <p class="text-xs text-gray-400">
                    Scanning England, Spain, Italy, Germany, Turkey & Netherlands in parallel
                </p>
            </div>
        </div>
    `;

    try {
        const url = `/api/analyse?hours=${currentAnalyseHours}&league_id=${encodeURIComponent(leagueFilter)}&refresh=${forceRefresh}`;
        const resp = await fetch(url);
        const data = await resp.json();
        latestAnalysisPayload = data;

        updateDashboardKpis(data);
        renderAnalyseMatches(data);
        renderBankersView(data);
    } catch (err) {
        container.innerHTML = `
            <div class="col-span-full glass-card rounded-2xl p-8 text-center text-rose-400">
                Failed to run match analysis: ${err.message}
            </div>
        `;
    }
}

function updateDashboardKpis(data) {
    document.getElementById("kpi-total-matches").textContent = data.total_analysed || 0;
    document.getElementById("kpi-window-note").textContent = data.auto_expanded_to_next_round
        ? "Next Scheduled Round (Auto-Expanded)"
        : `Next ${data.requested_hours} Hours Window`;

    const vbCount = (data.value_bets || []).length;
    document.getElementById("kpi-value-count").textContent = vbCount;
    document.getElementById("sidebar-48h-badge").textContent = data.total_analysed || 0;
    document.getElementById("sidebar-bankers-badge").textContent = vbCount;

    if (data.value_bets && data.value_bets.length > 0) {
        const top = data.value_bets[0];
        document.getElementById("kpi-top-pick").textContent = `${top.home_team} vs ${top.away_team}`;
        document.getElementById("kpi-top-pick-sub").textContent = `${top.pick} (${top.probability}% confidence)`;
    } else if (data.matches && data.matches.length > 0) {
        const first = data.matches[0];
        const bb = first.prediction.best_bet;
        document.getElementById("kpi-top-pick").textContent = `${first.home_team.name} vs ${first.away_team.name}`;
        document.getElementById("kpi-top-pick-sub").textContent = `${bb.pick} (${bb.probability}%)`;
    } else {
        document.getElementById("kpi-top-pick").textContent = "No upcoming matches";
        document.getElementById("kpi-top-pick-sub").textContent = "Try expanding time window to 7 days";
    }
}

function renderAnalyseMatches(data) {
    const banner = document.getElementById("analyse-expanded-banner");
    if (data.auto_expanded_to_next_round) {
        banner.classList.remove("hidden");
    } else {
        banner.classList.add("hidden");
    }

    const container = document.getElementById("analyse-matches-container");
    const matches = data.matches || [];

    if (matches.length === 0) {
        container.innerHTML = `
            <div class="col-span-full glass-card rounded-2xl p-10 text-center border border-white/10">
                <p class="text-base font-bold text-white">No fixtures found in this window</p>
                <p class="text-xs text-gray-400 mt-1">Click "Next 7 Days (Full Round)" above to inspect upcoming matchweek fixtures.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = matches.map((m) => buildMatchPredictionCardHtml(m)).join("");
}



function buildMatchPredictionCardHtml(m) {
    const m1x2 = m.markets["1x2"];
    const btts = m.markets.btts;
    const goals = m.markets.goals;
    const pred = m.prediction;
    const bb = pred.best_bet;

    const homeBadges = renderFormBadgesHtml(m.home_form.form_sequence);
    const awayBadges = renderFormBadgesHtml(m.away_form.form_sequence);

    const homeLogo = m.home_team.logo
        ? `<img src="${m.home_team.logo}" class="w-8 h-8 object-contain" alt="" />`
        : `<div class="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center text-xs font-bold">${m.home_team.name.slice(0, 2)}</div>`;

    const awayLogo = m.away_team.logo
        ? `<img src="${m.away_team.logo}" class="w-8 h-8 object-contain" alt="" />`
        : `<div class="w-8 h-8 rounded-full bg-emerald-500/20 flex items-center justify-center text-xs font-bold">${m.away_team.name.slice(0, 2)}</div>`;

    const topScoresHtml = (m.markets.top_scorelines || [])
        .map(
            (s) => `
            <span class="px-2.5 py-1 rounded-lg bg-gray-900 border border-white/10 text-[11px] font-mono">
                <strong class="text-white">${s.score}</strong> <span class="text-indigo-400">(${s.probability}%)</span>
            </span>
        `
        )
        .join("");

    const insightsHtml = (pred.insights || [])
        .map((line) => `<li class="text-[11px] text-gray-300 flex items-start gap-1.5"><span class="text-indigo-400">•</span><span>${line}</span></li>`)
        .join("");

    const safeHome = m.home_team.name.replace(/'/g, "\\'");
    const safeAway = m.away_team.name.replace(/'/g, "\\'");
    const safeLeague = (m.league_name || "European League").replace(/'/g, "\\'");
    const safeKickoff = (m.kickoff_display || "Upcoming").replace(/'/g, "\\'");
    const safePick = bb.pick.replace(/'/g, "\\'");

    return `
        <div class="glass-card glass-card-hover rounded-2xl p-5 border border-white/10 flex flex-col justify-between space-y-4">
            <div class="flex items-center justify-between border-b border-white/10 pb-3">
                <div class="flex items-center gap-2">
                    <span class="text-base">${m.flag || "⚽"}</span>
                    <span class="text-xs font-bold text-gray-200">${m.country ? m.country + " • " : ""}${m.league_name}</span>
                </div>
                <div class="flex items-center gap-2">
                    <span class="text-[11px] text-gray-400 font-medium">${m.kickoff_display || "Simulation"}</span>
                    ${
                        m.hours_until !== undefined
                            ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                  m.hours_until <= 48
                                      ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                                      : "bg-indigo-500/20 text-indigo-300"
                              }">${m.hours_until > 0 ? "in " + m.hours_until + "h" : "Live / Today"}</span>`
                            : ""
                    }
                </div>
            </div>

            <div class="grid grid-cols-11 items-center gap-2 py-1">
                <div class="col-span-5 flex flex-col items-start space-y-1.5">
                    <div class="flex items-center gap-2.5">
                        ${homeLogo}
                        <div>
                            <p class="text-sm font-extrabold text-white leading-tight">${m.home_team.name}</p>
                            <p class="text-[10px] text-gray-400">Rank #${m.home_standings.rank} • ${m.home_standings.points} pts</p>
                        </div>
                    </div>
                    <div class="flex items-center gap-1 pt-1" title="Last 5 Completed Matches (Oldest to Newest)">
                        ${homeBadges}
                    </div>
                    <p class="text-[10px] text-gray-400">
                        Last 5 Avg: <span class="text-emerald-400 font-semibold">${m.home_form.avg_gf} GF</span> / <span class="text-rose-400">${m.home_form.avg_ga} GA</span>
                    </p>
                </div>

                <div class="col-span-1 flex flex-col items-center justify-center">
                    <span class="text-[10px] font-bold uppercase text-gray-500">xG</span>
                    <div class="px-2 py-1 rounded-lg bg-gray-900 border border-white/10 text-xs font-mono font-bold text-indigo-300 mt-0.5">
                        ${m.xg.home} : ${m.xg.away}
                    </div>
                </div>

                <div class="col-span-5 flex flex-col items-end text-right space-y-1.5">
                    <div class="flex items-center justify-end gap-2.5">
                        <div>
                            <p class="text-sm font-extrabold text-white leading-tight">${m.away_team.name}</p>
                            <p class="text-[10px] text-gray-400">Rank #${m.away_standings.rank} • ${m.away_standings.points} pts</p>
                        </div>
                        ${awayLogo}
                    </div>
                    <div class="flex items-center justify-end gap-1 pt-1" title="Last 5 Completed Matches (Oldest to Newest)">
                        ${awayBadges}
                    </div>
                    <p class="text-[10px] text-gray-400">
                        Last 5 Avg: <span class="text-emerald-400 font-semibold">${m.away_form.avg_gf} GF</span> / <span class="text-rose-400">${m.away_form.avg_ga} GA</span>
                    </p>
                </div>
            </div>

            <div class="p-3.5 rounded-xl bg-gray-900/90 border border-white/10 space-y-2">
                <div class="flex justify-between text-xs font-bold">
                    <span class="text-indigo-400">1 • Home (${m1x2.home_win}%)</span>
                    <span class="text-amber-400">X • Draw (${m1x2.draw}%)</span>
                    <span class="text-emerald-400">2 • Away (${m1x2.away_win}%)</span>
                </div>
                <div class="w-full h-2.5 rounded-full bg-gray-800 overflow-hidden flex">
                    <div style="width: ${m1x2.home_win}%" class="bg-indigo-500 h-full"></div>
                    <div style="width: ${m1x2.draw}%" class="bg-amber-500 h-full"></div>
                    <div style="width: ${m1x2.away_win}%" class="bg-emerald-500 h-full"></div>
                </div>
            </div>

            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
                <div class="p-2.5 rounded-xl bg-gray-900/75 border border-white/10">
                    <p class="text-[10px] text-gray-400 uppercase font-bold">BTTS (Yes / No)</p>
                    <p class="text-xs font-extrabold mt-1 ${btts.yes >= 53 ? "text-emerald-400" : "text-gray-200"}">
                        Yes ${btts.yes}% <span class="text-gray-500 font-normal">/ ${btts.no}%</span>
                    </p>
                </div>
                <div class="p-2.5 rounded-xl bg-gray-900/75 border border-white/10">
                    <p class="text-[10px] text-gray-400 uppercase font-bold">Over / Under 1.5</p>
                    <p class="text-xs font-extrabold mt-1 text-indigo-300">
                        O ${goals.over_1_5}% <span class="text-gray-500 font-normal">/ U ${goals.under_1_5}%</span>
                    </p>
                </div>
                <div class="p-2.5 rounded-xl bg-gray-900/75 border border-white/10">
                    <p class="text-[10px] text-gray-400 uppercase font-bold">Over / Under 2.5</p>
                    <p class="text-xs font-extrabold mt-1 ${goals.over_2_5 >= 53 ? "text-emerald-400" : "text-amber-300"}">
                        O ${goals.over_2_5}% <span class="text-gray-500 font-normal">/ U ${goals.under_2_5}%</span>
                    </p>
                </div>
                <div class="p-2.5 rounded-xl bg-gray-900/75 border border-white/10">
                    <p class="text-[10px] text-gray-400 uppercase font-bold">Over / Under 3.5</p>
                    <p class="text-xs font-extrabold mt-1 text-gray-200">
                        O ${goals.over_3_5}% <span class="text-gray-500 font-normal">/ U ${goals.under_3_5}%</span>
                    </p>
                </div>
            </div>

            <div class="space-y-2 pt-1">
                <div class="flex flex-wrap items-center justify-between gap-2">
                    <span class="text-[11px] font-bold text-gray-400">Most Likely Scorelines:</span>
                    <div class="flex items-center gap-1.5">${topScoresHtml}</div>
                </div>
                <ul class="space-y-1 bg-gray-900/50 p-3 rounded-xl border border-white/5">
                    ${insightsHtml}
                </ul>
            </div>

            <div class="pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-3">
                <div class="flex items-center gap-2">
                    <span class="px-2.5 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-extrabold">
                        ★ Best Pick: ${bb.pick} (${bb.probability}%)
                    </span>
                    <span class="px-2.5 py-1 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-xs font-bold">
                        1X2: ${pred.result_verdict}
                    </span>
                </div>

                <button
                    onclick="addPickToWatchlist('${m.match_id}', '${safeLeague}', '${safeHome}', '${safeAway}', '${safeKickoff}', '${safePick}', ${bb.probability})"
                    class="px-3 py-1.5 rounded-xl bg-amber-500/15 hover:bg-amber-500/30 border border-amber-500/30 text-amber-300 text-xs font-bold transition"
                >
                    + Save to Watchlist
                </button>
            </div>
        </div>
    `;
}



// ==========================================
// BONUS MODULE 1: VALUE BETS / BANKERS VIEW
// ==========================================

function renderBankersView(data) {
    const pill = document.getElementById("bankers-threshold-pill");
    if (pill && data.confidence_threshold) {
        pill.textContent = `Threshold: ≥ ${data.confidence_threshold}%`;
    }

    const container = document.getElementById("bankers-list-container");
    if (!container) return;

    const vbs = data.value_bets || [];
    if (vbs.length === 0) {
        container.innerHTML = `
            <div class="col-span-full glass-card rounded-2xl p-10 text-center border border-white/10">
                <p class="text-sm font-bold text-white">No fixtures currently exceed the ${data.confidence_threshold || 65}% banker threshold</p>
                <p class="text-xs text-gray-400 mt-1">You can lower the confidence threshold in Admin Panel Settings or expand the time window to 7 Days.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = vbs
        .map((vb, idx) => {
            const safeHome = vb.home_team.replace(/'/g, "\\'");
            const safeAway = vb.away_team.replace(/'/g, "\\'");
            const safeLeague = vb.league_name.replace(/'/g, "\\'");
            const safeKickoff = vb.kickoff_display.replace(/'/g, "\\'");
            const safePick = vb.pick.replace(/'/g, "\\'");

            return `
                <div class="glass-card glass-card-hover rounded-2xl p-5 border border-emerald-500/25 flex flex-col justify-between space-y-4">
                    <div class="flex items-center justify-between">
                        <span class="px-2.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 text-[11px] font-extrabold">
                            #${idx + 1} Value Banker • ${vb.probability}%
                        </span>
                        <span class="text-xs text-gray-400">${vb.flag} ${vb.league_name}</span>
                    </div>

                    <div>
                        <p class="text-base font-extrabold text-white">${vb.home_team} vs ${vb.away_team}</p>
                        <p class="text-[11px] text-gray-400 mt-0.5">${vb.kickoff_display}</p>
                    </div>

                    <div class="p-3 rounded-xl bg-gray-900/90 border border-white/10 flex items-center justify-between">
                        <div>
                            <p class="text-[10px] uppercase font-bold text-gray-400">Recommended Market (${vb.market})</p>
                            <p class="text-sm font-extrabold text-emerald-400 mt-0.5">${vb.pick}</p>
                        </div>
                        <div class="text-right">
                            <p class="text-[10px] text-gray-400">Top Scoreline</p>
                            <p class="text-xs font-mono font-bold text-white mt-0.5">${vb.top_scoreline}</p>
                        </div>
                    </div>

                    <p class="text-[11px] text-gray-300 leading-relaxed">
                        💡 ${vb.key_reason}
                    </p>

                    <button
                        onclick="addPickToWatchlist('${vb.match_id}', '${safeLeague}', '${safeHome}', '${safeAway}', '${safeKickoff}', '${safePick}', ${vb.probability})"
                        class="w-full py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-bold transition"
                    >
                        + Add Banker to Watchlist
                    </button>
                </div>
            `;
        })
        .join("");
}



// ==========================================
// BONUS MODULE 3: CUSTOM H2H MATCH SIMULATOR
// ==========================================

async function loadSimulatorTeams(side) {
    const leagueSelect = document.getElementById(`sim-${side}-league`);
    const teamSelect = document.getElementById(`sim-${side}-team`);
    if (!leagueSelect || !teamSelect) return;

    const leagueId = leagueSelect.value;
    teamSelect.innerHTML = `<option value="">Loading clubs...</option>`;

    try {
        let teams = cachedLeagueTeams[leagueId];
        if (!teams) {
            const resp = await fetch(`/api/standings/${leagueId}`);
            const data = await resp.json();
            teams = data.standings || [];
            cachedLeagueTeams[leagueId] = teams;
        }

        if (teams.length === 0) {
            teamSelect.innerHTML = `<option value="">No clubs found</option>`;
            return;
        }

        teamSelect.innerHTML = teams
            .map((t, i) => `<option value="${t.team_id}" ${side === "away" && i === 1 ? "selected" : ""}>#${t.rank} ${t.name} (${t.points} pts)</option>`)
            .join("");
    } catch (err) {
        teamSelect.innerHTML = `<option value="">Error loading clubs</option>`;
    }
}

async function runCustomSimulation() {
    const homeLeagueId = document.getElementById("sim-home-league").value;
    const homeTeamId = document.getElementById("sim-home-team").value;
    const awayLeagueId = document.getElementById("sim-away-league").value;
    const awayTeamId = document.getElementById("sim-away-team").value;

    if (!homeTeamId || !awayTeamId) {
        showToast("⚠️ Please select both a Home and Away club.");
        return;
    }

    const container = document.getElementById("simulator-result-container");
    container.innerHTML = `
        <div class="glass-card rounded-2xl p-10 text-center border border-white/10">
            <p class="text-sm font-bold text-indigo-300">⚡ Running Poisson xG & Last 5 Form Simulation...</p>
        </div>
    `;

    try {
        const resp = await fetch("/api/simulate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                home_league_id: homeLeagueId,
                home_team_id: homeTeamId,
                away_league_id: awayLeagueId,
                away_team_id: awayTeamId,
            }),
        });
        const simMatch = await resp.json();
        container.innerHTML = buildMatchPredictionCardHtml(simMatch);
    } catch (err) {
        container.innerHTML = `<div class="p-6 text-center text-rose-400">Simulation failed: ${err.message}</div>`;
    }
}

// ==========================================
// BONUS MODULE 4: BET SLIP / WATCHLIST TRACKER
// ==========================================

async function refreshWatchlistCount() {
    try {
        const resp = await fetch("/api/watchlist");
        const data = await resp.json();
        updateWatchlistCounters(data.items || []);
    } catch (e) {}
}

function updateWatchlistCounters(items) {
    const count = items.length;
    document.getElementById("sidebar-watchlist-count").textContent = count;
    document.getElementById("kpi-watchlist-total").textContent = count;

    const won = items.filter((x) => x.status === "Won").length;
    const lost = items.filter((x) => x.status === "Lost").length;
    const settled = won + lost;
    const wrText = settled > 0 ? `${Math.round((won / settled) * 100)}% Hit Rate (${won}W - ${lost}L)` : "Track your bet slip";
    document.getElementById("kpi-watchlist-winrate").textContent = wrText;
}

async function addPickToWatchlist(matchId, leagueName, homeTeam, awayTeam, kickoffDisplay, pickedMarket, probability) {
    try {
        const resp = await fetch("/api/watchlist", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                match_id: String(matchId),
                league_name: leagueName,
                home_team: homeTeam,
                away_team: awayTeam,
                kickoff_display: kickoffDisplay,
                picked_market: pickedMarket,
                probability: Number(probability),
                status: "Pending",
            }),
        });
        const data = await resp.json();
        updateWatchlistCounters(data.items || []);
        showToast(`✅ Saved "${homeTeam} vs ${awayTeam} — ${pickedMarket}" to Watchlist!`);
    } catch (err) {
        showToast(`❌ Failed to save pick: ${err.message}`);
    }
}

async function loadWatchlistView() {
    const container = document.getElementById("watchlist-items-container");
    container.innerHTML = `<div class="p-8 text-center text-gray-400">Loading saved picks...</div>`;
    try {
        const resp = await fetch("/api/watchlist");
        const data = await resp.json();
        const items = data.items || [];
        updateWatchlistCounters(items);
        renderWatchlistItems(items);
    } catch (err) {
        container.innerHTML = `<div class="p-8 text-center text-rose-400">Error loading watchlist</div>`;
    }
}

function renderWatchlistItems(items) {
    const container = document.getElementById("watchlist-items-container");
    const summary = document.getElementById("watchlist-stats-summary");

    const won = items.filter((x) => x.status === "Won").length;
    const lost = items.filter((x) => x.status === "Lost").length;
    const pending = items.filter((x) => x.status === "Pending").length;

    if (summary) {
        summary.innerHTML = `
            <span class="px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-300 font-bold">Pending: ${pending}</span>
            <span class="px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 font-bold">Won: ${won}</span>
            <span class="px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-300 font-bold">Lost: ${lost}</span>
        `;
    }

    if (items.length === 0) {
        container.innerHTML = `
            <div class="glass-card rounded-2xl p-10 text-center border border-white/10">
                <p class="text-sm font-bold text-white">Your Bet Slip Watchlist is empty</p>
                <p class="text-xs text-gray-400 mt-1">Click "+ Save to Watchlist" on any match prediction card in the Analyser or Banker Finder.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = items
        .map((item) => {
            let statusColor = "bg-amber-500/20 text-amber-300 border-amber-500/30";
            if (item.status === "Won") statusColor = "bg-emerald-500/20 text-emerald-300 border-emerald-500/30";
            if (item.status === "Lost") statusColor = "bg-rose-500/20 text-rose-300 border-rose-500/30";

            const safeId = item.id.replace(/'/g, "\\'");

            return `
                <div class="glass-card rounded-2xl p-4 border border-white/10 flex flex-wrap items-center justify-between gap-4">
                    <div class="space-y-1">
                        <div class="flex items-center gap-2">
                            <span class="px-2 py-0.5 rounded text-[10px] font-bold border ${statusColor}">${item.status}</span>
                            <span class="text-xs text-gray-400">${item.league_name} • ${item.kickoff_display}</span>
                        </div>
                        <p class="text-sm font-extrabold text-white">${item.home_team} vs ${item.away_team}</p>
                        <p class="text-xs font-bold text-indigo-300">
                            Pick: <span class="text-emerald-400">${item.picked_market}</span> (${item.probability}% model confidence)
                        </p>
                    </div>

                    <div class="flex items-center gap-2">
                        <button onclick="updateWatchlistItemStatus('${safeId}', 'Won')" class="px-2.5 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/30 text-emerald-300 text-xs font-bold transition">
                            ✓ Mark Won
                        </button>
                        <button onclick="updateWatchlistItemStatus('${safeId}', 'Lost')" class="px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/30 text-rose-300 text-xs font-bold transition">
                            ✕ Mark Lost
                        </button>
                        <button onclick="deleteWatchlistItem('${safeId}')" class="px-2.5 py-1 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white text-xs transition">
                            🗑️
                        </button>
                    </div>
                </div>
            `;
        })
        .join("");
}

async function updateWatchlistItemStatus(itemId, status) {
    try {
        const resp = await fetch(`/api/watchlist/${encodeURIComponent(itemId)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status }),
        });
        if (!resp.ok) throw new Error("Server error");
        const data = await resp.json();
        updateWatchlistCounters(data.items || []);
        renderWatchlistItems(data.items || []);
        showToast(`✅ Marked pick as ${status}!`);
    } catch (err) {
        showToast("Failed to update status");
    }
}

async function deleteWatchlistItem(itemId) {
    try {
        const resp = await fetch(`/api/watchlist/${encodeURIComponent(itemId)}`, {
            method: "DELETE",
        });
        const data = await resp.json();
        updateWatchlistCounters(data.items || []);
        renderWatchlistItems(data.items || []);
        showToast("🗑️ Removed pick from Watchlist");
    } catch (err) {
        showToast("Failed to delete item");
    }
}

async function exportWatchlistToPdf() {
    try {
        const resp = await fetch("/api/watchlist");
        const data = await resp.json();
        const items = data.items || [];

        if (items.length === 0) {
            showToast("⚠️ Your Watchlist is empty! Save at least one pick before exporting to PDF.");
            return;
        }

        if (!window.jspdf || !window.jspdf.jsPDF) {
            showToast("❌ PDF library failed to load. Check your internet connection.");
            return;
        }

        const { jsPDF } = window.jspdf;
        const doc = new jsPDF({ orientation: "landscape", unit: "pt", format: "a4" });

        const won = items.filter((x) => x.status === "Won").length;
        const lost = items.filter((x) => x.status === "Lost").length;
        const pending = items.filter((x) => x.status === "Pending").length;
        const settled = won + lost;
        const hitRate = settled > 0 ? `${Math.round((won / settled) * 100)}%` : "N/A";
        const nowStr = new Date().toLocaleString();

        // Dark Header Banner
        doc.setFillColor(17, 24, 39);
        doc.rect(0, 0, doc.internal.pageSize.getWidth(), 82, "F");

        doc.setTextColor(255, 255, 255);
        doc.setFontSize(18);
        doc.setFont("helvetica", "bold");
        doc.text("ProFootball AI • Bet Slip & Watchlist Report", 40, 36);

        doc.setTextColor(156, 163, 175);
        doc.setFontSize(10);
        doc.setFont("helvetica", "normal");
        doc.text(`Generated: ${nowStr}   |   Total Picks: ${items.length}   |   Won: ${won}   |   Lost: ${lost}   |   Pending: ${pending}   |   Hit Rate: ${hitRate}`, 40, 58);

        // Build Table Rows
        const tableRows = items.map((item, idx) => [
            idx + 1,
            item.league_name || "-",
            `${item.home_team} vs ${item.away_team}`,
            item.kickoff_display || "-",
            item.picked_market || "-",
            `${item.probability}%`,
            item.status || "Pending",
        ]);

        doc.autoTable({
            startY: 100,
            head: [["#", "Competition / League", "Matchup (Home vs Away)", "Kickoff (UTC)", "Recommended Pick", "Confidence", "Status"]],
            body: tableRows,
            theme: "grid",
            headStyles: {
                fillColor: [79, 70, 229],
                textColor: [255, 255, 255],
                fontStyle: "bold",
                fontSize: 10,
            },
            bodyStyles: {
                fontSize: 9.5,
                textColor: [31, 41, 55],
            },
            alternateRowStyles: {
                fillColor: [243, 244, 246],
            },
            didParseCell: function (cellData) {
                if (cellData.section === "body" && cellData.column.index === 6) {
                    const statusVal = cellData.cell.raw;
                    cellData.cell.styles.fontStyle = "bold";
                    if (statusVal === "Won") {
                        cellData.cell.styles.textColor = [5, 150, 105];
                    } else if (statusVal === "Lost") {
                        cellData.cell.styles.textColor = [225, 29, 72];
                    } else {
                        cellData.cell.styles.textColor = [217, 119, 6];
                    }
                }
            },
        });

        const dateSlug = new Date().toISOString().slice(0, 10);
        doc.save(`ProFootball_Watchlist_${dateSlug}.pdf`);
        showToast("📄 Watchlist PDF exported successfully!");
    } catch (err) {
        showToast(`❌ Failed to export PDF: ${err.message}`);
    }
}

// ==========================================
// ADMIN SETTINGS & LIVE REFRESH CONTROLS
// ==========================================

function syncWeightSliders(seasonVal) {
    const s = parseInt(seasonVal, 10) || 60;
    const f = 100 - s;
    document.getElementById("lbl-season-weight").textContent = `${s}%`;
    document.getElementById("lbl-form-weight").textContent = `${f}%`;
    document.getElementById("inp-form-weight").value = f;
}

async function saveAdminSettings() {
    const seasonPct = parseInt(document.getElementById("inp-season-weight").value, 10) || 60;
    const formPct = 100 - seasonPct;
    const homeBoost = parseFloat(document.getElementById("inp-home-boost").value) || 1.12;
    const confThresh = parseFloat(document.getElementById("inp-conf-threshold").value) || 65.0;
    const rawUsers = document.getElementById("inp-allowed-users").value || "jayes, admin, analyst";
    const userList = rawUsers
        .split(",")
        .map((u) => u.trim())
        .filter(Boolean);

    try {
        const resp = await fetch("/api/admin/settings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                allowed_users: userList,
                season_weight: seasonPct / 100.0,
                form_weight: formPct / 100.0,
                home_advantage_boost: homeBoost,
                high_confidence_threshold: confThresh,
            }),
        });
        if (resp.ok) {
            showToast("✅ Admin Settings saved! Recalculating predictions...");
            await loadAnalyseModule(false);
        }
    } catch (err) {
        showToast(`❌ Error saving settings: ${err.message}`);
    }
}

async function clearServerCache() {
    try {
        const resp = await fetch("/api/admin/clear-cache", { method: "POST" });
        const data = await resp.json();
        const meta = document.getElementById("admin-cache-meta");
        if (meta && data.cache_status) {
            meta.textContent = `Cached Entries: ${data.cache_status.entries} • Last Updated: ${data.cache_status.last_updated}`;
        }
        showToast("🗑️ Local JSON Cache cleared!");
    } catch (err) {
        showToast("Failed to clear cache");
    }
}

function forceRefreshCurrentView() {
    showToast("🔄 Fetching fresh live data from ESPN endpoints...");
    if (currentActiveView === "standings") {
        selectLeagueStandings(currentLeagueId, true);
    } else {
        loadAnalyseModule(true);
    }
}
