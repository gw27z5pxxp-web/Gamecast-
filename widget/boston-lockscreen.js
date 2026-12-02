// BOSTON_WIDGET: Boston scores for the iPhone lock screen (Scriptable app).
// Shows the score only while a Patriots, Celtics, Bruins or Red Sox game is
// live; otherwise the widget stays blank. Tapping it opens the dashboard.
// Data: ESPN's public feed (same as the dashboard).

const DASHBOARD = "https://gw27z5pxxp-web.github.io/Gamecast-/";
const ESPN = "https://site.api.espn.com/apis/site/v2/sports";
const TEAMS = [
  { name: "Patriots", short: "Pats", abbr: "NE", path: "football/nfl", id: "17", emoji: "🏈" },
  { name: "Celtics", short: "Celts", abbr: "BOS", path: "basketball/nba", id: "2", emoji: "🏀" },
  { name: "Bruins", short: "Bruins", abbr: "BOS", path: "hockey/nhl", id: "1", emoji: "🏒" },
  { name: "Red Sox", short: "Sox", abbr: "BOS", path: "baseball/mlb", id: "2", emoji: "⚾" },
];
const FINAL_KEEP_MS = 14 * 3600e3; // show a final score for 14 hours
const AHEAD_MS = 21 * 86400e3; // ignore next games more than 3 weeks away

async function getJSON(url) {
  const r = new Request(url);
  r.timeoutInterval = 15;
  return await r.loadJSON();
}

const scoreOf = (c) => {
  const s = c && c.score;
  if (s == null) return "";
  if (typeof s === "object") return String(s.displayValue ?? s.value ?? "");
  return String(s);
};

function toGame(team, ev) {
  const comp = ev && ev.competitions && ev.competitions[0];
  if (!comp || !comp.competitors) return null;
  const us = comp.competitors.find((c) => String(c.id) === team.id || String(c.team && c.team.id) === team.id);
  const them = comp.competitors.find((c) => c !== us);
  if (!us || !them) return null;
  const st = comp.status || ev.status || {};
  const type = st.type || {};
  return {
    team,
    state: type.state || "pre", // pre | in | post
    detail: type.shortDetail || type.detail || "",
    postponed: /postponed|canceled|cancelled|suspended/i.test(type.name || type.description || ""),
    date: new Date(ev.date || comp.date),
    home: us.homeAway === "home",
    opp: (them.team && them.team.abbreviation) || "OPP",
    usLogo: logoUrl(team, us),
    themLogo: logoUrl(team, them),
    us: scoreOf(us),
    them: scoreOf(them),
  };
}

// Small team logo from ESPN's image server.
function logoUrl(team, c) {
  const abbr = (c.team && c.team.abbreviation) || "";
  const src = (c.team && (c.team.logo || (c.team.logos && c.team.logos[0] && c.team.logos[0].href))) ||
    `https://a.espncdn.com/i/teamlogos/${team.path.split("/")[1]}/500/${abbr.toLowerCase()}.png`;
  const path = src.replace(/^https?:\/\/a\.espncdn\.com/, "");
  return path.startsWith("/i/") ? `https://a.espncdn.com/combiner/i?img=${path}&w=60&h=60` : src;
}

// Tries the small resized logo first, then the full-size one.
async function loadImage(url) {
  const full = decodeURIComponent((/[?&]img=([^&]+)/.exec(url) || [])[1] || "");
  for (const u of [url, full && "https://a.espncdn.com" + full]) {
    if (!u) continue;
    try {
      const r = new Request(u);
      r.timeoutInterval = 10;
      return await r.loadImage();
    } catch (e) {}
  }
  return null;
}

async function gameFor(team) {
  // Today's scoreboard first: freshest live score.
  try {
    const board = await getJSON(`${ESPN}/${team.path}/scoreboard`);
    for (const ev of board.events || []) {
      const g = toGame(team, ev);
      if (g) return g;
    }
  } catch (e) {}
  // Otherwise the team's next game.
  try {
    const t = await getJSON(`${ESPN}/${team.path}/teams/${team.id}`);
    const ev = t.team && t.team.nextEvent && t.team.nextEvent[0];
    return toGame(team, ev);
  } catch (e) {}
  return null;
}

function timeText(d) {
  let h = d.getHours();
  const m = d.getMinutes();
  const ap = h < 12 ? "a" : "p";
  h = h % 12 || 12;
  return m ? `${h}:${String(m).padStart(2, "0")}${ap}` : `${h}${ap}`;
}

function dayText(d, now) {
  const a = new Date(now); a.setHours(0, 0, 0, 0);
  const b = new Date(d); b.setHours(0, 0, 0, 0);
  const days = Math.round((b - a) / 86400e3);
  if (days === 0) return "Today";
  if (days === 1) return "Tmrw";
  if (days < 7) return ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getDay()];
  return `${d.getMonth() + 1}/${d.getDate()}`;
}

const vs = (g) => (g.home ? "vs " : "@ ") + g.opp;

// Live clock text, shortened: "2nd 5:32", "Half", "Top 7th".
function liveText(g) {
  return g.detail
    .replace(/ - /g, " ")
    .replace(/Halftime/i, "Half")
    .replace(/End of /i, "End ")
    .replace(/(\d)(st|nd|rd|th) (Quarter|Period|Inning)/i, "$1$2")
    .trim();
}

function line(g, now) {
  if (g.state === "in") return `${g.team.abbr} ${g.us}-${g.them} ${g.opp} · ${liveText(g)}`;
  if (g.state === "post") {
    const u = Number(g.us), t = Number(g.them);
    const res = u > t ? "W" : u < t ? "L" : "T";
    return `${g.team.emoji} ${res} ${g.us}-${g.them} ${vs(g)}`;
  }
  if (g.postponed) return `${g.team.emoji} Ppd ${vs(g)}`;
  return `${g.team.emoji} ${dayText(g.date, now)} ${timeText(g.date)} ${vs(g)}`;
}

function shortLine(g, now) {
  if (g.state === "in") return `${g.team.emoji} ${g.us}-${g.them}`;
  if (g.state === "post") return `${g.team.emoji} ${g.us}-${g.them} F`;
  return `${g.team.emoji} ${timeText(g.date)}`;
}

function pick(games, now) {
  const rank = (g) => (g.state === "in" ? 0 : g.state === "post" ? 1 : 2);
  return games
    .filter((g) => g)
    .filter((g) => (g.state === "post" ? now - g.date < FINAL_KEEP_MS : g.state === "in" || g.date - now < AHEAD_MS))
    .sort((a, b) => rank(a) - rank(b) || (rank(a) === 1 ? b.date - a.date : a.date - b.date));
}

async function build() {
  const now = new Date();
  const family = config.widgetFamily || "accessoryRectangular";
  const all = pick(await Promise.all(TEAMS.map(gameFor)), now);
  const games = all.filter((g) => g.state === "in"); // live games only
  const w = new ListWidget();
  w.url = DASHBOARD;

  if (family === "accessoryInline") {
    w.addText(games.length ? line(games[0], now) : " ");
  } else if (family === "accessoryCircular") {
    const g = games[0];
    if (g) w.addAccessoryWidgetBackground = true;
    if (g) {
      const top = w.addText(g.team.emoji);
      top.font = Font.systemFont(16);
      top.centerAlignText();
      const t = w.addText(shortLine(g, now).replace(/^\S+ /, ""));
      t.font = Font.boldSystemFont(12);
      t.minimumScaleFactor = 0.6;
      t.centerAlignText();
    }
  } else {
    // Rectangular (the main lock screen size): logo, team and score for
    // each side, then the game clock. Two games at once share the space.
    const shown = games.slice(0, 2);
    const big = shown.length === 1;
    const logo = big ? 20 : 15;
    const font = big ? 17 : 13;
    for (const g of shown) {
      const [a, b] = await Promise.all([loadImage(g.usLogo), loadImage(g.themLogo)]);
      const row = w.addStack();
      row.layoutHorizontally();
      row.centerAlignContent();
      const side = (img, abbr, score) => {
        if (img) {
          const i = row.addImage(img);
          i.imageSize = new Size(logo, logo);
          row.addSpacer(3);
        }
        const t = row.addText(`${abbr} ${score}`);
        t.font = Font.boldSystemFont(font);
        t.lineLimit = 1;
        t.minimumScaleFactor = 0.6;
      };
      side(a, g.team.abbr, g.us);
      row.addSpacer(big ? 10 : 6);
      side(b, g.opp, g.them);
      if (!big) {
        row.addSpacer(6);
        const c = row.addText(liveText(g));
        c.font = Font.mediumSystemFont(12);
        c.lineLimit = 1;
        c.minimumScaleFactor = 0.6;
      }
      row.addSpacer();
      if (big) {
        w.addSpacer(2);
        const c = w.addText(`${g.team.name} · ${liveText(g)}`);
        c.font = Font.mediumSystemFont(13);
        c.lineLimit = 1;
        c.minimumScaleFactor = 0.7;
      }
    }
  }

  // Ask iOS to refresh often during live games (iOS decides the real timing).
  const live = games.some((g) => g.state === "in");
  const soon = all.some((g) => g.state === "pre" && g.date - now < 3600e3);
  w.refreshAfterDate = new Date(Date.now() + (live || soon ? 5 : 30) * 60e3);
  return w;
}

const widget = await build();
if (config.runsInWidget || config.runsInAccessoryWidget) {
  Script.setWidget(widget);
} else if (widget.presentAccessoryRectangular) {
  await widget.presentAccessoryRectangular();
} else {
  await widget.presentSmall();
}
Script.complete();
