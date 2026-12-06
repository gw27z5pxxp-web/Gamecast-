"""Stamp a new version and build the friend pages (adam/, ryann/, joe/, chris/) from the main index.html.

The main page keeps Dan's fixed Boston teams. Each friend page starts empty and
lets its viewer pick their own favorite teams, saved in that browser.
Run from the repo root: python3 tools/make_friend_pages.py
"""
import os, re

import json, time
STAMP = time.strftime("%Y%m%d%H%M%S", time.gmtime())
root = open("index.html", encoding="utf-8").read()
root = re.sub(r'const BUILD = "[^"]*";', f'const BUILD = "{STAMP}";', root, count=1)
open("index.html", "w", encoding="utf-8").write(root)
json.dump({"v": STAMP}, open("version.json", "w"))

FRIENDS = [("adam", "Adam"), ("ryan", "Ryan"), ("joe", "Joe"), ("chris", "Chris"), ("terry", "Terry")]
src = open("index.html", encoding="utf-8").read()

def rep(s, old, new, count=1):
    assert s.count(old) >= 1, "missing: " + old[:60]
    return s.replace(old, new) if count == 0 else s.replace(old, new, count)

def build(key, owner):
    s = src
    title = f"{owner}’s Sports Scores"
    s = rep(s, '      <a class="tab sam" href="#sam">SAM’S PICKS</a>\n', "")  # Sam's picks button is on Dan's page only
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
    if (t && LEAGUES[t.lg] && /^[A-Za-z]{{2,4}}$/.test(String(t.abbr))) TEAMS["team-" + t.lg + "-" + String(t.abbr).toLowerCase()] = {{
      lg: t.lg, id: /^\\d+$/.test(String(t.id || "")) ? String(t.id) : "", abbr: String(t.abbr).toUpperCase(), name: String(t.name || t.abbr) }};
  }});
  const n = document.getElementById("chips");
  const n0 = Object.keys(TEAMS).length;
  n.innerHTML = Object.entries(TEAMS).map(([k, t]) => `<a class="chip" href="#${{k}}"><img src="${{esc(logoFor(t.lg, t.abbr))}}" alt="" width="16" height="16" style="object-fit:contain">${{esc(t.name)}}</a>`).join("")
    + `<a class="chip" href="#myteams">${{n0 ? "Edit teams" : "+ Pick your teams"}}</a>`;
}}
const isMyTeam = (lg, tm) => Object.values(TEAMS).some(t => t.lg === lg && (t.id === String(tm?.id) || (t.abbr && t.abbr === tm?.abbreviation)));
'''
    s = re.sub(r"const TEAMS = \{.*?\n\};\nconst MY_ABBR = [^\n]*\n", lambda m: teams_js, s, count=1, flags=re.S)
    s = rep(s, "[a, h].some(x => x.team?.abbreviation === MY_ABBR[lg])", "[a, h].some(x => isMyTeam(lg, x.team))")
    s = rep(s, 'if (LEAGUES[h] || TEAMS[h] || h === "home") store.set("gc:last", h);',
            'if (LEAGUES[h] || TEAMS[h] || h === "home") store.set("ss:" + PAGE.key + ":last", h);')
    s = rep(s, '  if (h === "home") return homeView(t, q);',
            '  if (h === "myteams") return pickView(t);\n  if (h === "home") return Object.keys(TEAMS).length ? homeView(t, q) : pickView(t);')
    s = rep(s, "<h1>My teams</h1>", f"<h1>{owner}’s teams</h1>", count=0)
    s = rep(s, "/* ---------- League scoreboard ---------- */", r'''/* ---------- Pick your teams ---------- */
// Built-in team list so the picker opens instantly, with no wait on ESPN.
// Format: ESPN abbreviation | full name | short name used on the button.
const TEAM_LIST = {
  nfl: "ARI|Arizona Cardinals|Cardinals,ATL|Atlanta Falcons|Falcons,BAL|Baltimore Ravens|Ravens,BUF|Buffalo Bills|Bills,CAR|Carolina Panthers|Panthers,CHI|Chicago Bears|Bears,CIN|Cincinnati Bengals|Bengals,CLE|Cleveland Browns|Browns,DAL|Dallas Cowboys|Cowboys,DEN|Denver Broncos|Broncos,DET|Detroit Lions|Lions,GB|Green Bay Packers|Packers,HOU|Houston Texans|Texans,IND|Indianapolis Colts|Colts,JAX|Jacksonville Jaguars|Jaguars,KC|Kansas City Chiefs|Chiefs,LV|Las Vegas Raiders|Raiders,LAC|Los Angeles Chargers|Chargers,LAR|Los Angeles Rams|Rams,MIA|Miami Dolphins|Dolphins,MIN|Minnesota Vikings|Vikings,NE|New England Patriots|Patriots,NO|New Orleans Saints|Saints,NYG|New York Giants|Giants,NYJ|New York Jets|Jets,PHI|Philadelphia Eagles|Eagles,PIT|Pittsburgh Steelers|Steelers,SF|San Francisco 49ers|49ers,SEA|Seattle Seahawks|Seahawks,TB|Tampa Bay Buccaneers|Buccaneers,TEN|Tennessee Titans|Titans,WSH|Washington Commanders|Commanders",
  nba: "ATL|Atlanta Hawks|Hawks,BOS|Boston Celtics|Celtics,BKN|Brooklyn Nets|Nets,CHA|Charlotte Hornets|Hornets,CHI|Chicago Bulls|Bulls,CLE|Cleveland Cavaliers|Cavaliers,DAL|Dallas Mavericks|Mavericks,DEN|Denver Nuggets|Nuggets,DET|Detroit Pistons|Pistons,GS|Golden State Warriors|Warriors,HOU|Houston Rockets|Rockets,IND|Indiana Pacers|Pacers,LAC|LA Clippers|Clippers,LAL|Los Angeles Lakers|Lakers,MEM|Memphis Grizzlies|Grizzlies,MIA|Miami Heat|Heat,MIL|Milwaukee Bucks|Bucks,MIN|Minnesota Timberwolves|Timberwolves,NO|New Orleans Pelicans|Pelicans,NY|New York Knicks|Knicks,OKC|Oklahoma City Thunder|Thunder,ORL|Orlando Magic|Magic,PHI|Philadelphia 76ers|76ers,PHX|Phoenix Suns|Suns,POR|Portland Trail Blazers|Trail Blazers,SAC|Sacramento Kings|Kings,SA|San Antonio Spurs|Spurs,TOR|Toronto Raptors|Raptors,UTAH|Utah Jazz|Jazz,WSH|Washington Wizards|Wizards",
  nhl: "ANA|Anaheim Ducks|Ducks,BOS|Boston Bruins|Bruins,BUF|Buffalo Sabres|Sabres,CGY|Calgary Flames|Flames,CAR|Carolina Hurricanes|Hurricanes,CHI|Chicago Blackhawks|Blackhawks,COL|Colorado Avalanche|Avalanche,CBJ|Columbus Blue Jackets|Blue Jackets,DAL|Dallas Stars|Stars,DET|Detroit Red Wings|Red Wings,EDM|Edmonton Oilers|Oilers,FLA|Florida Panthers|Panthers,LA|Los Angeles Kings|Kings,MIN|Minnesota Wild|Wild,MTL|Montreal Canadiens|Canadiens,NSH|Nashville Predators|Predators,NJ|New Jersey Devils|Devils,NYI|New York Islanders|Islanders,NYR|New York Rangers|Rangers,OTT|Ottawa Senators|Senators,PHI|Philadelphia Flyers|Flyers,PIT|Pittsburgh Penguins|Penguins,SJ|San Jose Sharks|Sharks,SEA|Seattle Kraken|Kraken,STL|St. Louis Blues|Blues,TB|Tampa Bay Lightning|Lightning,TOR|Toronto Maple Leafs|Maple Leafs,UTAH|Utah Mammoth|Mammoth,VAN|Vancouver Canucks|Canucks,VGK|Vegas Golden Knights|Golden Knights,WSH|Washington Capitals|Capitals,WPG|Winnipeg Jets|Jets",
  mlb: "ARI|Arizona Diamondbacks|D-backs,ATH|Athletics|Athletics,ATL|Atlanta Braves|Braves,BAL|Baltimore Orioles|Orioles,BOS|Boston Red Sox|Red Sox,CHC|Chicago Cubs|Cubs,CHW|Chicago White Sox|White Sox,CIN|Cincinnati Reds|Reds,CLE|Cleveland Guardians|Guardians,COL|Colorado Rockies|Rockies,DET|Detroit Tigers|Tigers,HOU|Houston Astros|Astros,KC|Kansas City Royals|Royals,LAA|Los Angeles Angels|Angels,LAD|Los Angeles Dodgers|Dodgers,MIA|Miami Marlins|Marlins,MIL|Milwaukee Brewers|Brewers,MIN|Minnesota Twins|Twins,NYM|New York Mets|Mets,NYY|New York Yankees|Yankees,PHI|Philadelphia Phillies|Phillies,PIT|Pittsburgh Pirates|Pirates,SD|San Diego Padres|Padres,SF|San Francisco Giants|Giants,SEA|Seattle Mariners|Mariners,STL|St. Louis Cardinals|Cardinals,TB|Tampa Bay Rays|Rays,TEX|Texas Rangers|Rangers,TOR|Toronto Blue Jays|Blue Jays,WSH|Washington Nationals|Nationals",
};
const logoFor = (lg, abbr) => `https://a.espncdn.com/i/teamlogos/${lg}/500/${abbr.toLowerCase()}.png`;
function pickView(t) {
  refresh = () => {};
  setActive("myteams");
  const head = `<div class="head"><h1>Pick your teams</h1><span class="sub">Tick your favorites in any league. They get their own buttons in the top bar.</span></div>`;
  const chosen = new Set(Object.values(TEAMS).map(x => x.lg + ":" + x.abbr.toUpperCase()));
  const sections = Object.keys(LEAGUES).map(lg => {
    const teams = TEAM_LIST[lg].split(",").map(r => r.split("|"));
    return `<section class="panel"><h2>${LEAGUES[lg].label}</h2><div class="pick">${teams.map(([ab, full, short]) => {
      const id = `pk-${lg}-${ab.toLowerCase()}`;
      return `<label for="${id}"><input type="checkbox" id="${id}" data-lg="${lg}" data-abbr="${esc(ab)}" data-name="${esc(short)}"${chosen.has(lg + ":" + ab) ? " checked" : ""}><img class="logo" src="${esc(logoFor(lg, ab))}" alt="" loading="lazy"><span>${esc(full)}</span></label>`;
    }).join("")}</div></section>`;
  }).join("");
  main.innerHTML = head + `<div class="picks">${sections}</div><div class="savebar"><button type="button" class="btn" data-act="save-teams">Save my teams</button><span class="stamp">Saved on this phone or computer only.</span></div>`;
}
main.addEventListener("click", e => {
  if (!e.target.closest('[data-act="save-teams"]')) return;
  const list = [...main.querySelectorAll(".pick input:checked")].map(i => ({ lg: i.dataset.lg, abbr: i.dataset.abbr, name: i.dataset.name }));
  store.set(TKEY, JSON.stringify(list));
  loadTeams();
  prefetchTeams();
  if (location.hash === "#home") route(); else location.hash = "#home";
});

/* ---------- League scoreboard ---------- */''')
    s = rep(s, "\nroute();\nprefetchTeams();\n", "\nloadTeams();\nroute();\nprefetchTeams();\n")
    s = rep(s, 'const VERSION_URL = "version.json";', 'const VERSION_URL = "../version.json";')
    s = rep(s, "Scores and play-by-play from ESPN's public feed. CBS Sports links open their site.",
            "Scores and play-by-play from ESPN's public feed. CBS Sports links open their site. Your teams are saved on this device.")
    os.makedirs(key, exist_ok=True)
    open(os.path.join(key, "index.html"), "w", encoding="utf-8").write(s)

for k, o in FRIENDS:
    build(k, o)
print("built", [k for k, _ in FRIENDS])
