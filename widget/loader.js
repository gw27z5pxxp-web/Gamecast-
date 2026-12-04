// Boston scores. Gets the newest version each time.
const U = "https://raw.githubusercontent.com/gw27z5pxxp-web/Gamecast-/";
const F = "/widget/boston-lockscreen.js";
const fm = FileManager.local();
const p = fm.joinPath(fm.documentsDirectory(), "boston.js");
let code = fm.fileExists(p) ? fm.readString(p) : "";
for (const b of ["main", "claude/project-thread-9kvbou"]) {
  try {
    const s = await new Request(U + b + F).loadString();
    if (s.includes("BOSTON_WIDGET")) { code = s; fm.writeString(p, s); break; }
  } catch (e) {}
}
await new Function("return (async()=>{" + code + "\n})()")();
