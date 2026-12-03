// The page's JavaScript benchmark must reproduce Python's for every company, ratio and ROE split.
const {chromium} = require("playwright"); const fs = require("fs"), path = require("path");
const root = path.resolve(__dirname, ".."); const M = JSON.parse(fs.readFileSync(path.join(root, "outputs/metrics.json")));
(async () => {
  let html = fs.readFileSync(path.join(root, "dashboard.html"), "utf8");
  if (fs.existsSync("/tmp/plotly.min.js")) html = html.replace(/<script src="https:\/\/cdn\.plot\.ly[^"]+"><\/script>/, () => "<script>" + fs.readFileSync("/tmp/plotly.min.js", "utf8") + "</script>");
  const tmp = path.join(require("os").tmpdir(), "ratio_dash.html"); fs.writeFileSync(tmp, html);
  const b = await chromium.launch({executablePath: process.env.BP}); const p = await b.newPage({viewport: {width: 1400, height: 1200}});
  const errs = []; p.on("pageerror", e => errs.push(String(e))); await p.goto("file://" + tmp);
  const R = await p.evaluate(() => { const o = {}; for (const r of window.__api.rows) { const B = window.__api.bench(r, window.__api.peersOf(r, "group")); o[r.t] = {...B, gap: window.__api.roeGap(B.b)}; } return o; });
  let n = 0, bad = 0, worst = 0;
  const eq = (js, py, w) => { n++; if (py == null || js == null) { if ((py == null) !== (js == null)) { bad++; console.log("MISMATCH", w, js, py); } return; }
    const g = Math.abs(js - py) / Math.max(1, Math.abs(py)); worst = Math.max(worst, g); if (g > 1e-9) { bad++; console.log("MISMATCH", w, js, py); } };
  for (const r of M.companies.filter(x => x.status === "benchmarked")) {
    const J = R[r.ticker];
    for (const [k, v] of Object.entries(r.bench)) { if (J.b[k].applies !== v.applies) { bad++; console.log("APPLIES", r.ticker, k); }
      for (const f of ["value", "median", "p25", "p75", "pct", "score"]) eq(J.b[k][f], v[f], `${r.ticker} ${k} ${f}`); }
    for (const f of Object.keys(r.family_scores)) eq(J.fs[f], r.family_scores[f], `${r.ticker} ${f}`);
    eq(J.score, r.score, `${r.ticker} score`);
    if ((J.gap.status === "ok") !== (r.roe_gap.status === "ok")) { bad++; console.log("GAP", r.ticker); }
    else if (J.gap.status === "ok") for (const k of Object.keys(r.roe_gap.points)) eq(J.gap.points[k], r.roe_gap.points[k], `${r.ticker} gap ${k}`);
  }
  await p.waitForTimeout(400); await p.screenshot({path: path.join(root, "outputs/dashboard_screenshot.png"), fullPage: true});
  await p.click("#m-all"); await p.waitForTimeout(200);
  if (errs.length) { bad += errs.length; console.log(errs); }
  console.log(`dashboard: checked ${n} values, mismatches ${bad}, worst gap ${worst.toExponential(1)}`); await b.close(); process.exit(bad ? 1 : 0);
})();
