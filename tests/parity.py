"""Excel vs Python on every recalculated company workbook and the database."""
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
M = json.load(open(ROOT / "outputs/metrics.json"))
cells = json.load(open(ROOT / "outputs/excel_cells.json"))
n = bad = 0
worst = 0.0


def chk(xl, py, w):
    global n, bad, worst
    n += 1
    if py is None:
        ok = xl in (None, "")
    elif isinstance(py, bool):
        ok = xl is py
    else:
        ok = isinstance(xl, (int, float)) and not isinstance(xl, bool)
        if ok:
            g = abs(xl - py) / max(1.0, abs(py))
            worst = max(worst, g)
            ok = g < 1e-9
    if not ok:
        bad += 1
        print("MISMATCH", w, xl, py)


for r in M["companies"]:
    if r["status"] != "benchmarked":
        continue
    wb = load_workbook(ROOT / f"excel/Ratios_{r['ticker'].replace('.', '_').replace('-', '_')}.xlsx", data_only=True)
    c = cells[r["ticker"]]
    g = lambda ref: wb[ref.split("!")[0].strip("'")][ref.split("!")[1]].value
    for k, b in r["bench"].items():
        stats = "median" in b
        chk(g(c[k]["D"]), b["value"], f"{r['ticker']} {k} value")
        for x, f in (("F", "median"), ("G", "p25"), ("H", "p75"), ("I", "pct"), ("J", "score")):
            chk(g(c[k][x]), b[f] if stats else None, f"{r['ticker']} {k} {f}")
    for f, ref in c["_fam"].items():
        chk(g(ref), r["family_scores"][f], f"{r['ticker']} {f} score")
    chk(g(c["_overall"]), r["score"], f"{r['ticker']} overall")
    gap = r["roe_gap"]
    chk(g(c["_gap_ok"]), gap["status"] == "ok", f"{r['ticker']} gap ok")
    for k, ref in c["_gap"].items():
        chk(g(ref), gap["points"][k] if gap["status"] == "ok" else None, f"{r['ticker']} gap {k}")
    if "_sec_match" in c:
        chk(g(c["_sec_match"]), r["sec"]["match"], f"{r['ticker']} sec match")
db = load_workbook(ROOT / "excel/Ratios_Database.xlsx", data_only=True)["Companies"]
d = cells["_db"]
chk(db[d["sec_lines"].split("!")[1]].value, M["summary"]["sec_lines"], "sec lines")
chk(db[d["sec_match"].split("!")[1]].value, M["summary"]["sec_match"], "sec match")
chk(db[d["benchmarked"].split("!")[1]].value, M["summary"]["benchmarked"], "benchmarked")
print(f"checked {n} values, mismatches {bad}, worst gap {worst:.1e}")
sys.exit(1 if bad else 0)
