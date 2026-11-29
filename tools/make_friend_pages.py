"""Build the friend pages (adam/, ryann/, joe/, chris/) from the main index.html.

The main page keeps Dan's fixed Boston teams. Each friend page starts empty and
lets its viewer pick their own favorite teams, saved in that browser.
Run from the repo root: python3 tools/make_friend_pages.py
"""
import os, re

FRIENDS = [("adam", "Adam"), ("ryann", "Ryann"), ("joe", "Joe"), ("chris", "Chris")]
src = open("index.html", encoding="utf-8").read()

def rep(s, old, new, count=1):
    assert s.count(old) >= 1, "missing: " + old[:60]
    return s.replace(old, new) if count == 0 else s.replace(old, new, count)

def build(key, owner):
    s = src
    title = f"{owner}’s Sports Scores"
    s = rep(s, "<title>Boston Sports Gamecast</title>", f"<title>{title}</title>")
    s = rep(s, '<a class="brand" href="#home"><i></i>Gamecast</a>', f'<a class="brand" href="#home"><i></i>{owner}’s Scores</a>')
    s = re.sub(r'<nav class="chips" aria-label="My teams">.*?</nav>', '<nav class="chips" id="chips" aria-label="My teams"></nav>', s, flags=re.S)
    # Chips wrap freely here, since a friend may pick any number of teams.
    s = re.sub(r"@media \(max-width: 640px\) \{ \.chips \{[^\n]*\n",
               "@media (max-width: 640px) { .chips { margin-left: 0; width: 100%; } .chip { font-size: 12px; } }\n"
               ".pick { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px; }\n"
               ".pick label { display: flex; align-items: center; gap: 8px; padding: 7px 8px; border: 1px solid var(--line); border-radius: 8px; cursor: pointer; min-width: 0; }\n"
               ".pick label:has(input:checked) { border-color: var(--accent); background: var(--surface-2); }\n"
               ".pick label span { min-width: 0; line-height: 1.25; }\n"
               ".pick .logo { width: 22px; height: 22px; }\n"
               ".picks { display: grid; gap: 14px; }\n"
               ".savebar { position: sticky; bottom: 0; padding-block: 12px calc(12px + env(safe-area-inset-bottom, 0px)); background: var(--bg); display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }\n"
               ".btn { border: 0; background: var(--accent); color: var(--accent-ink); font-weight: 700; padding: 10px 18px; border-radius: 8px; cursor: pointer; }\n",
               s, count=1)
    teams_js = f'''const PAGE = {{ key: "{key}", owner: "{owner}" }};
const TKEY = "ss:" + PAGE.key + ":teams";
let TEAMS = {{}};
function loadTeams() {{
  TEAMS = {{}};
  let list = [];
  try {{ list = JSON.parse(store.get(TKEY) || "[]"); }} catch (e) {{}}
  if (!Array.isArray(list)) list = [];
  list.forEach(t => {{
    if (t && LEAGUES[t.lg] && /^\\d+$/.test(String(t.id))) TEAMS["team-" + t.lg + "-" + t.id] = {{
      lg: t.lg, id: String(t.id), abbr: String(t.abbr || ""), name: String(t.name || t.abbr || "Team"),
      color: /^[0-9a-f]{{6}}$/i.test(t.color || "") ? t.color : "8892a0" }};
  }});
  const n = document.getElementById("chips");
  const n0 = Object.keys(TEAMS).length;
  n.innerHTML = Object.entries(TEAMS).map(([k, t]) => `<a class="chip" href="#${{k}}"><b style="background:#${{t.color}}"></b>${{esc(t.name)}}</a>`).join("")
    + `<a class="chip" href="#myteams">${{n0 ? "Edit teams" : "+ Pick your teams"}}</a>`;
}}
const isMyTeam = (lg, tm) => Object.values(TEAMS).some(t => t.lg === lg && (t.id === String(tm?.id) || (t.abbr && t.abbr === tm?.abbreviation)));
'''
    s = re.sub(r"const TEAMS = \{.*?\n\};\nconst MY_ABBR = [^\n]*\n", lambda m: teams_js, s, count=1, flags=re.S)
    s = rep(s, "[a, h].some(x => x.team?.abbreviation === MY_ABBR[lg])", "[a, h].some(x => isMyTeam(lg, x.team))")
    s = rep(s, 'getJSON(base(lg) + "/teams/" + T.abbr)', 'getJSON(base(lg) + "/teams/" + (T.id || T.abbr))')
    s = rep(s, "const abbr = MY_ABBR[lg];", "const abbr = T.abbr;")
    s = rep(s, "c.team?.abbreviation === abbr ||", "(abbr && c.team?.abbreviation === abbr) ||")
    s = rep(s, 'store.get("gc:last")', 'store.get("ss:" + PAGE.key + ":last")')
    s = rep(s, 'if (LEAGUES[h] || TEAMS[h] || h === "home") store.set("gc:last", h);',
            'if (LEAGUES[h] || TEAMS[h] || h === "home") store.set("ss:" + PAGE.key + ":last", h);')
    s = rep(s, '  if (h === "home") return homeView(t);',
            '  if (h === "myteams") return pickView(t);\n  if (h === "home") return Object.keys(TEAMS).length ? homeView(t) : pickView(t);')
    s = rep(s, "<h1>My teams</h1>", f"<h1>{owner}’s teams</h1>", count=0)
    s = rep(s, "/* ---------- League scoreboard ---------- */", r'''/* ---------- Pick your teams ---------- */
async function pickView(t) {
  refresh = () => {};
  setActive("myteams");
  const head = `<div class="head"><h1>Pick your teams</h1><span class="sub">Tick your favorites in any league. They get their own buttons in the top bar.</span></div>`;
  main.innerHTML = head + loading(4);
  const lgs = Object.keys(LEAGUES);
  const lists = await Promise.all(lgs.map(lg => getJSON(base(lg) + "/teams?limit=50")
    .then(d => (d.sports?.[0]?.leagues?.[0]?.teams || []).map(x => x.team).filter(Boolean)).catch(() => null)));
  if (t !== token) return;
  if (lists.every(l => !l || !l.length)) { showError(new Error("Couldn't load the team lists."), () => pickView(t)); return; }
  const chosen = new Set(Object.keys(TEAMS));
  const sections = lgs.map((lg, i) => {
    const teams = (lists[i] || []).slice().sort((a, b) => String(a.displayName).localeCompare(String(b.displayName)));
    if (!teams.length) return "";
    return `<section class="panel"><h2>${LEAGUES[lg].label}</h2><div class="pick">${teams.map(tm => {
      const k = "team-" + lg + "-" + tm.id;
      return `<label for="pk-${esc(lg)}-${esc(tm.id)}"><input type="checkbox" id="pk-${esc(lg)}-${esc(tm.id)}" data-lg="${esc(lg)}" data-id="${esc(tm.id)}" data-abbr="${esc(tm.abbreviation)}" data-name="${esc(tm.shortDisplayName || tm.name || tm.displayName)}" data-color="${esc(tm.color || "")}"${chosen.has(k) ? " checked" : ""}>${logoImg(tm)}<span>${esc(tm.displayName)}</span></label>`;
    }).join("")}</div></section>`;
  }).join("");
  main.innerHTML = head + `<div class="picks">${sections}</div><div class="savebar"><button type="button" class="btn" data-act="save-teams">Save my teams</button><span class="stamp">Saved on this phone or computer only.</span></div>`;
}
main.addEventListener("click", e => {
  if (!e.target.closest('[data-act="save-teams"]')) return;
  const list = [...main.querySelectorAll(".pick input:checked")].map(i => ({ lg: i.dataset.lg, id: i.dataset.id, abbr: i.dataset.abbr, name: i.dataset.name, color: i.dataset.color }));
  store.set(TKEY, JSON.stringify(list));
  loadTeams();
  if (location.hash === "#home") route(); else location.hash = "#home";
});

/* ---------- League scoreboard ---------- */''')
    s = rep(s, "\nroute();\n</script>", "\nloadTeams();\nroute();\n</script>")
    s = rep(s, "Scores and play-by-play from ESPN's public feed. CBS Sports links open their site.",
            "Scores and play-by-play from ESPN's public feed. CBS Sports links open their site. Your teams are saved on this device.")
    os.makedirs(key, exist_ok=True)
    open(os.path.join(key, "index.html"), "w", encoding="utf-8").write(s)

for k, o in FRIENDS:
    build(k, o)
print("built", [k for k, _ in FRIENDS])
