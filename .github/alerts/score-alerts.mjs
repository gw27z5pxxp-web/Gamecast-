// Score alerts for Dan's teams, sent to his phone through the ntfy app.
// Runs on GitHub Actions (see .github/workflows/score-alerts.yml).
//
// What it sends:
//   Patriots, Celtics, Bruins: game start, end of every quarter/period, final.
//   Red Sox: final score only.
//
// No database: every alert carries a hidden marker in its tap-through link,
// and before sending we read the topic's last 12 hours of messages from ntfy
// to see what was already sent. So retries and overlapping runs never repeat.

const TOPIC = process.env.NTFY_TOPIC;
const NTFY = (process.env.NTFY_SERVER || "https://ntfy.sh").replace(/\/$/, "");
const DRY = process.env.DRY_RUN === "1";
const POLL_MS = 45_000;
const IDLE_MS = 8 * 60_000; // between checks when no game is near
// Each run lasts up to this long, then the workflow starts the next one.
const MAX_RUN_MS = Number(process.env.MAX_MINUTES || 320) * 60_000;
// Keep watching even when no game is on (the run hands off to the next one).
const KEEP_GOING = process.env.KEEP_GOING === "1";
const LEAD_MS = 45 * 60_000; // start watching this long before a game
const ESPN = "https://site.api.espn.com/apis/site/v2/sports";

const TEAMS = [
  { name: "Patriots", path: "football/nfl", id: "17", emoji: "🏈", unit: "quarter", periods: 4, everyPeriod: true },
  { name: "Celtics", path: "basketball/nba", id: "2", emoji: "🏀", unit: "quarter", periods: 4, everyPeriod: true },
  { name: "Bruins", path: "hockey/nhl", id: "1", emoji: "🏒", unit: "period", periods: 3, everyPeriod: true },
  { name: "Red Sox", path: "baseball/mlb", id: "2", emoji: "⚾", unit: "inning", periods: 9, everyPeriod: false },
];

const ord = (n) => n + (["th", "st", "nd", "rd"][(n % 100 >> 3) ^ 1 && n % 10] || "th");

function periodLabel(team, k) {
  if (k > team.periods) {
    const ot = k - team.periods;
    return ot === 1 ? "overtime" : `${ord(ot)} overtime`;
  }
  if (team.unit === "quarter" && k === 2) return "halftime";
  return `end of the ${ord(k)} ${team.unit}`;
}

// fetch with retries: GitHub's runners sometimes fail the first connection.
async function fetchRetry(url, opts = {}, tries = 4) {
  for (let i = 1; ; i++) {
    try {
      return await fetch(url, { ...opts, signal: AbortSignal.timeout(20_000) });
    } catch (e) {
      if (i >= tries) throw e;
      console.log(`retry ${i} ${new URL(url).host}: ${e.cause?.code || e.message}`);
      await new Promise((r) => setTimeout(r, 2000 * i));
    }
  }
}

async function getJSON(url) {
  const r = await fetchRetry(url, { headers: { "user-agent": "score-alerts" } });
  if (!r.ok) throw new Error(`${r.status} ${url}`);
  return r.json();
}

// Markers of alerts already sent in the last 12 hours (ntfy's cache window).
async function sentMarkers() {
  if (DRY) return new Set(globalThis.__sent || []);
  const r = await fetchRetry(`${NTFY}/${encodeURIComponent(TOPIC)}/json?poll=1&since=12h`);
  if (!r.ok) throw new Error(`ntfy read ${r.status}`);
  const set = new Set();
  for (const line of (await r.text()).split("\n")) {
    if (!line.trim()) continue;
    try {
      const m = JSON.parse(line);
      const hit = /#alert=([\w.-]+)/.exec(m.click || "");
      if (hit) set.add(hit[1]);
    } catch {}
  }
  return set;
}

async function send({ title, message, click, marker, tags }) {
  const body = {
    topic: TOPIC,
    title,
    message,
    click: `${click}#alert=${marker}`,
    tags,
    priority: 4,
  };
  if (DRY) {
    (globalThis.__sent ||= []).push(marker);
    console.log("WOULD SEND", JSON.stringify(body));
    return;
  }
  const r = await fetchRetry(NTFY, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`ntfy send ${r.status}: ${await r.text()}`);
  console.log("sent:", title, "|", message);
}

function sides(team, comp) {
  const us = comp.competitors.find((c) => String(c.team?.id) === team.id || String(c.id) === team.id);
  const them = comp.competitors.find((c) => c !== us);
  return { us, them };
}
const nm = (c) => c.team?.shortDisplayName || c.team?.name || c.team?.abbreviation || "Opponent";
const score = (c) => Number(c.score ?? 0);
// Score after period k, from the per-period line scores.
const scoreAfter = (c, k) =>
  (c.linescores || []).slice(0, k).reduce((s, l) => s + Number(l.value ?? l.displayValue ?? 0), 0);

// Returns true if this game still needs watching.
async function checkGame(team, ev, sent, now) {
  const comp = ev.competitions?.[0];
  if (!comp) return false;
  const { us, them } = sides(team, comp);
  if (!us || !them) return false;
  const st = comp.status || ev.status;
  const state = st.type?.state; // pre | in | post
  const name = st.type?.name || "";
  const start = Date.parse(ev.date);
  const id = ev.id;
  const click = ev.links?.find((l) => l.rel?.includes("summary"))?.href || ev.links?.[0]?.href ||
    `https://www.espn.com/${team.path.split("/")[1]}/game/_/gameId/${id}`;
  const vs = `${team.name} ${us.homeAway === "home" ? "vs" : "at"} ${nm(them)}`;
  const line = (a, b) => `${team.name} ${a}, ${nm(them)} ${b}`;

  if (state === "pre") return start - now < LEAD_MS;
  if (name.includes("POSTPONED") || name.includes("CANCELED") || name.includes("SUSPENDED")) return false;

  if (state === "in") {
    if (team.everyPeriod) {
      const m = `${id}.start`;
      if (!sent.has(m)) {
        const tv = (comp.broadcasts || []).flatMap((b) => b.names || []).join(", ");
        await send({ title: `${team.emoji} ${vs} has started`, message: tv ? `On ${tv}` : "Game on!",
          click, marker: m, tags: ["loudspeaker"] });
      }
      // Periods finished so far. Only the latest one is sent, so a late start
      // doesn't fire a burst of old updates.
      const p = Number(st.period || 0);
      const breakNow = /END_PERIOD|HALFTIME|INTERMISSION/.test(name);
      const done = breakNow ? p : p - 1;
      if (done >= 1 && !sent.has(`${id}.p${done}`)) {
        const a = breakNow ? score(us) : scoreAfter(us, done);
        const b = breakNow ? score(them) : scoreAfter(them, done);
        const label = periodLabel(team, done);
        await send({ title: `${team.emoji} ${line(a, b)}`,
          message: label[0].toUpperCase() + label.slice(1), click, marker: `${id}.p${done}`, tags: ["stopwatch"] });
      }
    }
    return true;
  }

  if (state === "post") {
    // Only announce finals for games that started in the last 10 hours, so an
    // old result still showing on ESPN's scoreboard is never re-sent.
    const m = `${id}.final`;
    if (!sent.has(m) && now - start < 10 * 3600_000) {
      const a = score(us), b = score(them);
      let extra = (st.type?.shortDetail || "").replace(/^Final\/?/i, "").trim();
      if (team.unit === "inning" && /^\d+$/.test(extra)) extra = `${extra} innings`;
      const result = us.winner || a > b ? `${team.name} win` : a === b ? "Tie" : `${team.name} lose`;
      await send({ title: `${team.emoji} Final: ${line(a, b)}`,
        message: extra ? `${result} (${extra})` : result, click, marker: m,
        tags: [us.winner || a > b ? "tada" : "checkered_flag"] });
    }
    return false;
  }
  return false;
}

async function pass(fetchBoard = (t) => getJSON(`${ESPN}/${t.path}/scoreboard`)) {
  const sent = await sentMarkers();
  const now = Date.now();
  let watching = false;
  for (const team of TEAMS) {
    try {
      const board = await fetchBoard(team);
      for (const ev of board.events || []) {
        const ours = ev.competitions?.[0]?.competitors?.some((c) => String(c.team?.id ?? c.id) === team.id);
        if (ours && (await checkGame(team, ev, sent, now))) watching = true;
      }
    } catch (e) {
      console.log(`${team.name}: ${e.message}`);
      watching ||= globalThis.__wasWatching; // a hiccup mid-game shouldn't end the watch
    }
  }
  globalThis.__wasWatching = watching;
  return watching;
}

async function main() {
  if (!TOPIC) throw new Error("NTFY_TOPIC is not set");
  if (process.argv.includes("--test")) {
    await send({ title: "🏆 Score alerts are on", message: "You'll get Patriots, Celtics and Bruins starts and period scores, and Red Sox finals.",
      click: "https://gw27z5pxxp-web.github.io/Gamecast-/", marker: `test.${Date.now()}`, tags: ["white_check_mark"] });
    return;
  }
  const began = Date.now();
  let failures = 0;
  while (true) {
    let watching;
    try {
      watching = await pass();
    } catch (e) {
      // ntfy unreachable this round: skip sending (avoids repeats) and try again.
      console.log("pass failed:", e.cause?.code || e.message);
      watching = globalThis.__wasWatching || ++failures < 4;
      if (watching) failures = Math.min(failures, 3);
    }
    if (!watching && !KEEP_GOING) { console.log("No game on or about to start. Done."); break; }
    const wait = watching ? POLL_MS : IDLE_MS;
    if (Date.now() - began + wait > MAX_RUN_MS) { console.log("Time limit reached; handing off to the next run."); break; }
    await new Promise((r) => setTimeout(r, wait));
  }
}

export { pass, TEAMS };
if (import.meta.url === `file://${process.argv[1]}`) main().catch((e) => { console.error(e); process.exit(1); });
