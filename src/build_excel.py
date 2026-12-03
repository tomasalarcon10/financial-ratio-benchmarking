"""Ratio benchmarking in Excel, live formulas: excel/Ratios_<ticker>.xlsx (one per company)
- Inputs     the FY2025 statement lines of the company and every peer in its group, plus last year's assets and
             equity (blue, millions of each company's own currency; ratios do not need a common currency)
- Ratios     16 ratios for every row (formulas; blank where missing or not meaningful for a financial company)
- Benchmark  the company against its peers: peer median, 25th and 75th percentile, percentile rank, score,
             family scores and overall score (formulas)
- ROE gap    DuPont: margin, turnover and equity multiplier against the peer medians, and the exact log split
- History    the company's ratios for the last three fiscal years next to the peer-group median (values)
- SEC check  Yahoo input vs the value filed with the SEC, gap and verdict (formulas)
excel/Ratios_Database.xlsx: all 85 companies, scores and SEC agreement. Blue = inputs, black = formulas, yellow = key outputs.
"""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.formula import ArrayFormula

ROOT = Path(__file__).resolve().parents[1]
A = "Arial"
F_IN, F_CALC, F_LINK = Font(name=A, color="0000FF", size=10), Font(name=A, color="000000", size=10), Font(name=A, color="008000", size=10)
F_B, F_T, F_H = Font(name=A, bold=True, size=10), Font(name=A, bold=True, size=14), Font(name=A, bold=True, size=10, color="FFFFFF")
FILL_H, FILL_KEY = PatternFill("solid", fgColor="1E2761"), PatternFill("solid", fgColor="FFF2CC")
NUM, PCT, X2 = '#,##0;(#,##0);"-"', "0.0%", '0.00"x"'
SC = 1e6
IN = ["rev", "gp", "oi", "ebitda", "ni", "int", "ca", "cl", "cash", "inv", "ta", "debt", "eq", "ocf", "capex"]
IN_LAB = ["Revenue", "Gross profit", "Operating income", "EBITDA", "Net income", "Interest expense", "Current assets",
          "Current liabilities", "Cash", "Inventory", "Total assets", "Total debt", "Equity", "Operating cash flow",
          "Capital expenditure", "Total assets, prior year", "Equity, prior year"]
COL = {k: L(5 + i) for i, k in enumerate(IN)}
COL["ta_prev"], COL["eq_prev"] = L(5 + len(IN)), L(6 + len(IN))
PCTS = {"gross_margin", "operating_margin", "ebitda_margin", "net_margin", "fcf_margin", "roe", "roa"}


def put(ws, ref, v, font=F_IN, fmt=None, fill=None):
    c = ws[ref]
    c.value, c.font = v, font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    return c


def hdr(ws, r, c, t):
    x = ws.cell(r, c, t)
    x.font, x.fill = F_H, FILL_H


def ratio_formulas(i, fin_ok):
    """Excel twin of model.ratios for Inputs row i. fin_ok: ratios kept for a financial company."""
    c = {k: f"Inputs!{v}{i}" for k, v in COL.items()}
    n = lambda k: f"ISNUMBER({c[k]})"
    ata, aeq = f"(({c['ta']}+{c['ta_prev']})/2)", f"(({c['eq']}+{c['eq_prev']})/2)"
    rev_ok = f"{n('rev')},{c['rev']}>0"
    cl_ok = f"{n('cl')},{c['cl']}>0,{n('ca')}"
    e_ok = f"{n('ebitda')},{c['ebitda']}>0,{n('debt')}"
    ta_ok = f"{n('ta')},{n('ta_prev')},{c['ta']}<>0,{c['ta_prev']}<>0"
    eq_ok = f"{ta_ok},{n('eq')},{n('eq_prev')},{c['eq']}>0,{c['eq_prev']}>0"
    f = {
        "gross_margin": (f"AND({rev_ok},{n('gp')})", f"{c['gp']}/{c['rev']}"),
        "operating_margin": (f"AND({rev_ok},{n('oi')})", f"{c['oi']}/{c['rev']}"),
        "ebitda_margin": (f"AND({rev_ok},{n('ebitda')})", f"{c['ebitda']}/{c['rev']}"),
        "net_margin": (f"AND({rev_ok},{n('ni')})", f"{c['ni']}/{c['rev']}"),
        "fcf_margin": (f"AND({rev_ok},{n('ocf')},{n('capex')})", f"({c['ocf']}+{c['capex']})/{c['rev']}"),
        "current_ratio": (f"AND({cl_ok})", f"{c['ca']}/{c['cl']}"),
        "quick_ratio": (f"AND({cl_ok})", f"({c['ca']}-{c['inv']})/{c['cl']}"),
        "cash_ratio": (f"AND({cl_ok},{n('cash')})", f"{c['cash']}/{c['cl']}"),
        "debt_to_equity": (f"AND({n('eq')},{c['eq']}>0,{n('debt')})", f"{c['debt']}/{c['eq']}"),
        "debt_to_ebitda": (f"AND({e_ok})", f"{c['debt']}/{c['ebitda']}"),
        "net_debt_to_ebitda": (f"AND({e_ok})", f"({c['debt']}-{c['cash']})/{c['ebitda']}"),
        "interest_cover": (f"AND({n('int')},{c['int']}>0,{n('oi')})", f"{c['oi']}/{c['int']}"),
        "equity_multiplier": (f"AND({eq_ok})", f"{ata}/{aeq}"),
        "roe": (f"AND({eq_ok},{n('ni')})", f"{c['ni']}/{aeq}"),
        "roa": (f"AND({ta_ok},{n('ni')})", f"{c['ni']}/{ata}"),
        "asset_turnover": (f"AND({ta_ok})", f"{c['rev']}/{ata}"),
    }
    out = {}
    for k, (cond, expr) in f.items():
        g = f'IF({cond},{expr},"")'
        out[k] = f'=IF(AND(Inputs!$C${i}="financial",{int(k not in fin_ok)}=1),"",{g})'
    return out


def company(r, M, by):
    keys = list(M["ratios"])
    fin_ok = {k for k, v in M["ratios"].items() if v["financial"]}
    G = [r] + [by[t] for t in r["peers"]]
    n = len(G)
    wb = Workbook()
    s = wb.active
    s.title = "Inputs"
    put(s, "A1", f"{r['name']} ({r['ticker']}) vs {r['peer_group']}: FY{r['latest']['fy']} inputs, millions of each company's currency", F_T)
    for j, t in enumerate(["Ticker", "Name", "Layout", "FY end"] + IN_LAB):
        hdr(s, 3, 1 + j, t)
        s.column_dimensions[L(1 + j)].width = 14 if j != 1 else 26
    for i, g in enumerate(G):
        row = 4 + i
        y = g["latest"]
        put(s, f"A{row}", g["ticker"], F_B)
        put(s, f"B{row}", g["name"], F_CALC)
        put(s, f"C{row}", g["layout"])
        put(s, f"D{row}", y["end"])
        for k in IN:
            v = y["inputs"].get(k)
            if v is not None:
                put(s, f"{COL[k]}{row}", v / SC, F_IN, NUM)
        for k in ("ta", "eq"):
            v = y["prev"].get(k)
            if v is not None:
                put(s, f"{COL[k + '_prev']}{row}", v / SC, F_IN, NUM)
    put(s, f"A{5 + n}", "Blank = not reported by the source. Row 4 is the company being benchmarked.", F_CALC)
    ra = wb.create_sheet("Ratios")
    hdr(ra, 1, 1, "Ticker")
    ra.column_dimensions["A"].width = 14
    for j, k in enumerate(keys):
        hdr(ra, 1, 2 + j, M["ratios"][k]["label"])
        ra.column_dimensions[L(2 + j)].width = 13
    for i in range(n):
        row = 2 + i
        put(ra, f"A{row}", f"=Inputs!A{4 + i}", F_LINK)
        fs = ratio_formulas(4 + i, fin_ok)
        for j, k in enumerate(keys):
            put(ra, f"{L(2 + j)}{row}", fs[k], F_CALC, PCT if k in PCTS else X2)
    b = wb.create_sheet("Benchmark")
    put(b, "A1", "Company", F_B)
    put(b, "B1", "=Inputs!A4", F_LINK, fill=FILL_KEY)
    put(b, "C1", "=Inputs!B4", F_LINK)
    put(b, "A2", "Minimum peers", F_B)
    put(b, "B2", M["min_peers"])
    for j, t in enumerate(["Ratio", "Family", "Higher is better", "Company", "Peers", "Peer median", "Peer 25th pct",
                           "Peer 75th pct", "Percentile rank", "Score (better than peers)"]):
        hdr(b, 4, 1 + j, t)
        b.column_dimensions[L(1 + j)].width = 16 if j else 24
    cells = {}
    last = 1 + n
    tick = f"Ratios!$A$2:$A${last}"
    for i, k in enumerate(keys):
        row = 5 + i
        cl = L(2 + i)
        rng = f"Ratios!${cl}$2:${cl}${last}"
        meta = M["ratios"][k]
        fmt = PCT if k in PCTS else X2
        put(b, f"A{row}", meta["label"], F_B)
        put(b, f"B{row}", meta["family"], F_CALC)
        put(b, f"C{row}", 1 if meta["higher_is_better"] else -1)
        put(b, f"D{row}", f"=Ratios!{cl}2", F_LINK, fmt)
        put(b, f"E{row}", f"=SUMPRODUCT(ISNUMBER({rng})*({tick}<>$B$1))", F_CALC)
        ok = f"AND(ISNUMBER(D{row}),E{row}>=$B$2)"
        sel = f"IF(ISNUMBER({rng}),IF({tick}<>$B$1,{rng}))"
        for col, expr in (("F", f"MEDIAN({sel})"), ("G", f"_xlfn.PERCENTILE.INC({sel},0.25)"),
                          ("H", f"_xlfn.PERCENTILE.INC({sel},0.75)")):
            ref = f"{col}{row}"
            b[ref] = ArrayFormula(ref, f'=IF({ok},{expr},"")')
            b[ref].font, b[ref].number_format = F_CALC, fmt
        put(b, f"I{row}", f'=IF({ok},(SUMPRODUCT(ISNUMBER({rng})*({tick}<>$B$1)*({rng}<D{row}))'
                         f'+0.5*SUMPRODUCT(ISNUMBER({rng})*({tick}<>$B$1)*({rng}=D{row})))/E{row},"")', F_CALC, PCT)
        put(b, f"J{row}", f'=IF(ISNUMBER(I{row}),IF(C{row}=1,I{row},1-I{row}),"")', F_CALC, PCT, FILL_KEY)
        cells[k] = {x: f"Benchmark!{x}{row}" for x in "DFGHIJ"}
    end = 4 + len(keys)
    put(b, f"A{end + 2}", "Family scores", F_B)
    fam = {}
    for i, f in enumerate(["margins", "liquidity", "leverage", "returns"]):
        row = end + 3 + i
        put(b, f"A{row}", f, F_B)
        put(b, f"B{row}", f'=IFERROR(AVERAGEIF($B$5:$B${end},A{row},$J$5:$J${end}),"")', F_CALC, PCT, FILL_KEY)
        fam[f] = f"Benchmark!B{row}"
    row = end + 7
    put(b, f"A{row}", "Overall score", F_B)
    put(b, f"B{row}", f'=IFERROR(AVERAGE(B{end + 3}:B{end + 6}),"")', F_CALC, PCT, FILL_KEY)
    cells["_fam"], cells["_overall"] = fam, f"Benchmark!B{row}"
    put(b, f"A{row + 2}", "Score = percentile rank, flipped where lower is better (debt ratios, equity multiplier). "
                          "50% = in the middle of the peers.", F_CALC)
    g = wb.create_sheet("ROE gap")
    g.column_dimensions["A"].width = 26
    for j, t in enumerate(["Driver", "Company", "Peer median", "Log ratio", "ROE points"]):
        hdr(g, 1, 1 + j, t)
        g.column_dimensions[L(1 + j)].width = 16 if j else 26
    dk = ["net_margin", "asset_turnover", "equity_multiplier"]
    for i, k in enumerate(dk):
        row = 2 + i
        put(g, f"A{row}", M["ratios"][k]["label"], F_B)
        put(g, f"B{row}", f"={cells[k]['D']}", F_LINK, PCT if k in PCTS else X2)
        put(g, f"C{row}", f"={cells[k]['F']}", F_LINK, PCT if k in PCTS else X2)
        put(g, f"D{row}", f'=IF($B$9,LN(B{row}/C{row}),"")', F_CALC, "0.000")
        put(g, f"E{row}", f'=IF($B$9,IF(ABS($D$5)>1E-12,($B$7-$B$6)*D{row}/$D$5,0),"")', F_CALC, PCT, FILL_KEY)
    put(g, "A5", "Sum of logs", F_B)
    put(g, "D5", '=IF($B$9,SUM(D2:D4),"")', F_CALC, "0.000")
    put(g, "E5", '=IF($B$9,SUM(E2:E4),"")', F_CALC, PCT)
    put(g, "A6", "Benchmark ROE (median drivers)", F_B)
    put(g, "B6", '=IF($B$9,C2*C3*C4,"")', F_CALC, PCT)
    put(g, "A7", "Company ROE", F_B)
    put(g, "B7", f'=IF($B$9,{cells["roe"]["D"]},"")', F_LINK, PCT)
    put(g, "A8", "Peer median ROE", F_B)
    put(g, "B8", f"={cells['roe']['F']}", F_LINK, PCT)
    put(g, "A9", "Split possible", F_B)
    put(g, "B9", f'=AND(ISNUMBER({cells["roe"]["J"]}),ISNUMBER(C2),ISNUMBER(C3),ISNUMBER(C4),MIN(B2:C4)>0)', F_CALC)
    put(g, "A11", "ln(ROE / benchmark) = ln(margin ratio) + ln(turnover ratio) + ln(multiplier ratio); each driver "
                  "gets its share of the ROE gap. The ROE points add up to company ROE minus benchmark ROE.", F_CALC)
    cells["_gap"] = {k: f"'ROE gap'!E{2 + i}" for i, k in enumerate(dk)}
    cells["_gap_ok"] = "'ROE gap'!B9"
    h = wb.create_sheet("History")
    h.column_dimensions["A"].width = 26
    hdr(h, 1, 1, "Ratio")
    yrs = [y for y in r["years"] if y["fy"] >= M["summary"]["bench_fy"] - 2]
    for j, y in enumerate(yrs):
        hdr(h, 1, 2 + 2 * j, f"FY{y['fy']} company")
        hdr(h, 1, 3 + 2 * j, f"FY{y['fy']} peer median")
        h.column_dimensions[L(2 + 2 * j)].width = h.column_dimensions[L(3 + 2 * j)].width = 15
    for i, k in enumerate(keys):
        put(h, f"A{2 + i}", M["ratios"][k]["label"], F_B)
        for j, y in enumerate(yrs):
            fmt = PCT if k in PCTS else X2
            v = y["ratios"][k] if (r["layout"] != "financial" or k in fin_ok) else None
            if v is not None:
                put(h, f"{L(2 + 2 * j)}{2 + i}", v, F_IN, fmt)
            m = M["trend"][r["peer_group"]][k].get(str(y["fy"]))
            if m is not None:
                put(h, f"{L(3 + 2 * j)}{2 + i}", m, F_IN, fmt)
    put(h, f"A{4 + len(keys)}", "Values from src/model.py (peer median includes the company, all members of the group).", F_CALC)
    sc = wb.create_sheet("SEC check")
    sec = r["sec"]
    put(sc, "A1", f"Yahoo inputs vs SEC filings ({sec.get('entity') or 'no SEC data'})", F_T)
    if sec["status"] == "checked":
        for j, t in enumerate(["Item", "FY end", "Yahoo", "SEC (as filed)", "SEC tag", "Form", "Gap", "Verdict"]):
            hdr(sc, 3, 1 + j, t)
            sc.column_dimensions[L(1 + j)].width = 16 if j != 4 else 40
        for i, x in enumerate(sec["rows"]):
            row = 4 + i
            put(sc, f"A{row}", x["item"], F_B)
            put(sc, f"B{row}", x["fy_end"])
            put(sc, f"C{row}", x["yahoo"] / SC, F_IN, NUM)
            put(sc, f"D{row}", x["sec"] / SC, F_IN, NUM)
            put(sc, f"E{row}", x["tag"], F_CALC)
            put(sc, f"F{row}", x["form"], F_CALC)
            put(sc, f"G{row}", f"=ABS(D{row}-C{row})/MAX(ABS(C{row}),1/{int(SC)})", F_CALC, "0.00%")
            put(sc, f"H{row}", f'=IF(G{row}<=0.01,"match",IF(G{row}<=0.05,"close","differs"))', F_CALC)
        last = 3 + len(sec["rows"])
        put(sc, f"J3", "Match share", F_B)
        put(sc, f"K3", f'=COUNTIF(H4:H{last},"match")/COUNTA(H4:H{last})', F_CALC, PCT, FILL_KEY)
        cells["_sec_match"] = "'SEC check'!K3"
    else:
        put(sc, "A3", sec["reason"], F_CALC)
    for ws in wb.worksheets:
        ws.freeze_panes = "B2" if ws.title not in ("Inputs", "Benchmark") else ("C4" if ws.title == "Inputs" else "A5")
    name = r["ticker"].replace(".", "_").replace("-", "_")
    wb.save(ROOT / f"excel/Ratios_{name}.xlsx")
    return cells


def database(M):
    wb = Workbook()
    s = wb.active
    s.title = "Companies"
    keys = list(M["ratios"])
    cols = ["Ticker", "Name", "Peer group", "Layout", "Status", "Overall score", "Rank in group"] + \
           [f"{f.title()} score" for f in ("margins", "liquidity", "leverage", "returns")] + [M["ratios"][k]["label"] for k in keys] + \
           ["SEC status", "SEC lines", "SEC match share", "Note"]
    for j, t in enumerate(cols):
        hdr(s, 1, 1 + j, t)
        s.column_dimensions[L(1 + j)].width = 14 if j != 1 else 26
    for i, r in enumerate(M["companies"]):
        row = 2 + i
        vals = [r["ticker"], r["name"], r["peer_group"], r["layout"], r["status"]]
        if r["status"] == "benchmarked":
            vals += [r["score"], f'{r.get("rank", "")}/{r.get("rank_of", "")}'] + [r["family_scores"][f] for f in ("margins", "liquidity", "leverage", "returns")]
            vals += [r["bench"][k]["value"] for k in keys]
        else:
            vals += [None] * (6 + len(keys))
        sec = r["sec"]
        vals += [sec["status"], sec.get("n"), sec.get("match"), r.get("reason") or sec.get("reason")]
        for j, v in enumerate(vals):
            if v is None:
                continue
            k = j - 11
            fmt = PCT if 5 <= j <= 10 or (0 <= k < len(keys) and keys[k] in PCTS) or j == len(cols) - 2 else (X2 if 0 <= k < len(keys) else None)
            put(s, f"{L(1 + j)}{row}", v, F_IN if j else F_B, fmt)
    n = len(M["companies"])
    sl, sm = L(len(cols) - 2), L(len(cols) - 1)
    put(s, f"A{n + 3}", "SEC lines checked", F_B)
    put(s, f"B{n + 3}", f"=SUM({sl}2:{sl}{n + 1})", F_CALC, NUM, FILL_KEY)
    put(s, f"A{n + 4}", "SEC lines matching (within 1%)", F_B)
    put(s, f"B{n + 4}", f"=SUMPRODUCT({sl}2:{sl}{n + 1},{sm}2:{sm}{n + 1})/B{n + 3}", F_CALC, PCT, FILL_KEY)
    put(s, f"A{n + 5}", "Companies benchmarked", F_B)
    put(s, f"B{n + 5}", f'=COUNTIF(E2:E{n + 1},"benchmarked")', F_CALC, None, FILL_KEY)
    s.freeze_panes = "C2"
    rs = wb.create_sheet("Ratio definitions")
    for j, t in enumerate(["Key", "Ratio", "Family", "Formula", "Higher is better", "Used for banks and insurers"]):
        hdr(rs, 1, 1 + j, t)
        rs.column_dimensions[L(1 + j)].width = 22
    for i, (k, v) in enumerate(M["ratios"].items()):
        for j, x in enumerate([k, v["label"], v["family"], v["formula"], v["higher_is_better"], v["financial"]]):
            put(rs, f"{L(1 + j)}{2 + i}", x, F_CALC)
    wb.save(ROOT / "excel/Ratios_Database.xlsx")
    return {"sec_lines": f"Companies!B{n + 3}", "sec_match": f"Companies!B{n + 4}", "benchmarked": f"Companies!B{n + 5}"}


def run():
    M = json.load(open(ROOT / "outputs/metrics.json"))
    (ROOT / "excel").mkdir(exist_ok=True)
    by = {r["ticker"]: r for r in M["companies"] if r["status"] == "benchmarked"}
    cells = {t: company(r, M, by) for t, r in by.items()}
    cells["_db"] = database(M)
    json.dump(cells, open(ROOT / "outputs/excel_cells.json", "w"), indent=1)
    print(f"{len(by)} company workbooks + database")


if __name__ == "__main__":
    run()
