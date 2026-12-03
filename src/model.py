"""Financial ratio benchmarking: how does each company compare with its peers? (writes outputs/metrics.json)

Data
- Yahoo Finance annual statements for my 85 companies (data/raw/yahoo, downloaded with data/raw/bajar_ratios.ps1): the same fields for
  every company, so the ratios are built the same way everywhere.
- SEC XBRL company facts (data/raw/sec, downloaded with data/raw/bajar_sec.ps1): the numbers as filed in each 10-K or 20-F. They are used
  (trimmed to data/sec_facts.json by src/extract_sec.py) to check the Yahoo inputs line by line (revenue, net income, equity, total assets, current assets and liabilities,
  operating cash flow) for every company that files with the SEC.

Method
- Fiscal years follow the Compustat convention: a year ending January to May belongs to the previous label.
  The benchmark year is FY2025 for everyone; a company without FY2025 uses its latest year (flagged).
- Return ratios use average balances (this year and last), so ROE = net margin x asset turnover x equity multiplier
  holds exactly (DuPont).
- Peers are the company's peer group inside the universe (9 groups). For each ratio: peer median, 25th and 75th
  percentile (excluding the company) and the company's percentile rank = (peers below + half the ties) / peers.
  At least three peers are needed.
- Banks, insurers and holding companies (financial layout) are only compared on ratios that mean something for a
  balance-sheet business: net margin, ROE, ROA, asset turnover and equity multiplier.
- Scores: each ratio's percentile is turned into a "better than peers" score (flipped for ratios where lower is
  better), averaged into four family scores (margins, liquidity, leverage, returns) and an overall score.
- ROE gap: the company's ROE against a peer benchmark built from the median margin, turnover and equity multiplier.
  ln(ROE / benchmark) splits exactly into the three log ratios; each gets its share of the gap in ROE points.
"""
from __future__ import annotations

import json
import math
import statistics
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
BENCH_FY = 2025
FEATURED = "EC"
MIN_PEERS = 3
YF = {"TotalRevenue": "rev", "GrossProfit": "gp", "OperatingIncome": "oi", "EBITDA": "ebitda", "NetIncome": "ni",
      "InterestExpense": "int", "CurrentAssets": "ca", "CurrentLiabilities": "cl", "CashAndCashEquivalents": "cash",
      "Inventory": "inv", "TotalAssets": "ta", "TotalDebt": "debt", "StockholdersEquity": "eq",
      "OperatingCashFlow": "ocf", "CapitalExpenditure": "capex"}
RATIOS = {
    "gross_margin": ("Gross margin", "margins", 1, "gp / rev"),
    "operating_margin": ("Operating margin", "margins", 1, "oi / rev"),
    "ebitda_margin": ("EBITDA margin", "margins", 1, "ebitda / rev"),
    "net_margin": ("Net margin", "margins", 1, "ni / rev"),
    "fcf_margin": ("Free cash flow margin", "margins", 1, "(ocf + capex) / rev"),
    "current_ratio": ("Current ratio", "liquidity", 1, "ca / cl"),
    "quick_ratio": ("Quick ratio", "liquidity", 1, "(ca - inv) / cl"),
    "cash_ratio": ("Cash ratio", "liquidity", 1, "cash / cl"),
    "debt_to_equity": ("Debt / equity", "leverage", -1, "debt / eq"),
    "debt_to_ebitda": ("Debt / EBITDA", "leverage", -1, "debt / ebitda"),
    "net_debt_to_ebitda": ("Net debt / EBITDA", "leverage", -1, "(debt - cash) / ebitda"),
    "interest_cover": ("Interest cover", "leverage", 1, "oi / interest"),
    "equity_multiplier": ("Equity multiplier", "leverage", -1, "avg assets / avg equity"),
    "roe": ("Return on equity", "returns", 1, "ni / avg equity"),
    "roa": ("Return on assets", "returns", 1, "ni / avg assets"),
    "asset_turnover": ("Asset turnover", "returns", 1, "rev / avg assets"),
}
FAMILIES = ["margins", "liquidity", "leverage", "returns"]
FINANCIAL_OK = {"net_margin", "roe", "roa", "asset_turnover", "equity_multiplier"}
SEC_TAGS = {
    "rev": (["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
             "RevenuesNetOfInterestExpense"], ["Revenue", "RevenueFromContractsWithCustomers"], True),
    "ni": (["NetIncomeLoss", "ProfitLoss"], ["ProfitLossAttributableToOwnersOfParent", "ProfitLoss"], True),
    "eq": (["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
           ["EquityAttributableToOwnersOfParent", "Equity"], False),
    "ta": (["Assets"], ["Assets"], False),
    "ca": (["AssetsCurrent"], ["CurrentAssets"], False),
    "cl": (["LiabilitiesCurrent"], ["CurrentLiabilities"], False),
    "ocf": (["NetCashProvidedByUsedInOperatingActivities"], ["CashFlowsFromUsedInOperatingActivities"], True),
}
SEC_NOTES = {"BAC": "The SEC ticker map points BAC to BofA Finance LLC, a funding subsidiary, not the holding company.",
             "CIB": "The SEC ticker map points CIB to Grupo Cibest, the new holding company, which has no XBRL "
                    "financial facts yet."}
ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}


def fy_label(d):
    y, m = int(d[:4]), int(d[5:7])
    return y if m >= 6 else y - 1


def read_yahoo(t):
    res = json.load(open(RAW / "yahoo" / f"{t}.json"))["timeseries"]["result"]
    out, cur = {}, None
    for x in res:
        typ = x["meta"]["type"][0]
        k = YF.get(typ.replace("annual", ""))
        for v in (x.get(typ) or []) if k else []:
            if v:
                out.setdefault(v["asOfDate"], {})[k] = v["reportedValue"]["raw"]
                cur = v.get("currencyCode", cur)
    return out, cur


def ratios(y, p):
    """Ratios for year y with prior-year balances p (dicts of raw inputs). Missing or meaningless -> None."""
    g = lambda k: y.get(k)
    rev, ni = g("rev"), g("ni")
    r = {k: None for k in RATIOS}
    div = lambda a, b: a / b if a is not None and b not in (None, 0) else None
    if rev and rev > 0:
        r["gross_margin"], r["operating_margin"] = div(g("gp"), rev), div(g("oi"), rev)
        r["ebitda_margin"], r["net_margin"] = div(g("ebitda"), rev), div(ni, rev)
        if g("ocf") is not None and g("capex") is not None:
            r["fcf_margin"] = (g("ocf") + g("capex")) / rev
    if g("cl") and g("cl") > 0 and g("ca") is not None:
        r["current_ratio"] = g("ca") / g("cl")
        r["quick_ratio"] = (g("ca") - (g("inv") or 0.0)) / g("cl")
        r["cash_ratio"] = div(g("cash"), g("cl"))
    eq = g("eq")
    if eq and eq > 0:
        r["debt_to_equity"] = div(g("debt"), eq)
    e = g("ebitda")
    if e and e > 0 and g("debt") is not None:
        r["debt_to_ebitda"] = g("debt") / e
        r["net_debt_to_ebitda"] = (g("debt") - (g("cash") or 0.0)) / e
    if g("int") and g("int") > 0 and g("oi") is not None:
        r["interest_cover"] = g("oi") / g("int")
    if p and p.get("ta") and g("ta"):
        ata = (g("ta") + p["ta"]) / 2
        r["roa"], r["asset_turnover"] = div(ni, ata), div(rev, ata)
        if eq and p.get("eq") and (eq + p["eq"]) > 0 and eq > 0 and p["eq"] > 0:
            aeq = (eq + p["eq"]) / 2
            r["roe"], r["equity_multiplier"] = div(ni, aeq), ata / aeq
    return r


def pct_rank(x, peers):
    return (sum(v < x for v in peers) + 0.5 * sum(v == x for v in peers)) / len(peers)


def sec_values(facts, key):
    """All annual values filed for one concept, keyed by period end date (several filings can report one year)."""
    us, ifrs, dur = SEC_TAGS[key]
    out = {}
    for tax, tags in (("us-gaap", us), ("ifrs-full", ifrs)):
        for tag in tags:
            for unit, rows in facts.get(tax, {}).get(tag, {}).get("units", {}).items():
                if len(unit) != 3 or not unit.isupper():
                    continue
                for e in rows:
                    if e.get("form") not in ANNUAL_FORMS:
                        continue
                    if dur:
                        if "start" not in e:
                            continue
                        n = (date.fromisoformat(e["end"]) - date.fromisoformat(e["start"])).days
                        if not 350 <= n <= 380:
                            continue
                    out.setdefault(e["end"], []).append({"val": e["val"], "unit": unit, "tag": tag, "form": e["form"],
                                                         "filed": e["filed"]})
    return out


def sec_check(t, yahoo, years):
    if t not in SEC:
        return {"status": "not filed", "reason": "No SEC registration (files only in its home market)."}
    if t in SEC_NOTES:
        return {"status": "excluded", "reason": SEC_NOTES[t]}
    d = SEC[t]
    facts = d.get("facts", {})
    rows = []
    for key in SEC_TAGS:
        vals = sec_values(facts, key)
        for yd in years:
            yv = yahoo.get(yd, {}).get(key)
            if yv is None:
                continue
            cand = [c for end, cs in vals.items() if abs((date.fromisoformat(end) - date.fromisoformat(yd)).days) <= 10
                    for c in cs]
            if not cand:
                continue
            best = min(cand, key=lambda c: abs(c["val"] - yv))
            gap = abs(best["val"] - yv) / max(abs(yv), 1.0)
            rows.append({"item": key, "fy_end": yd, "yahoo": yv, "sec": best["val"], "tag": best["tag"],
                         "form": best["form"], "gap": gap,
                         "verdict": "match" if gap <= 0.01 else "close" if gap <= 0.05 else "differs"})
    if not rows:
        return {"status": "no overlap", "reason": "No SEC fact lines up with a Yahoo fiscal year end.",
                "entity": d.get("entityName")}
    n = len(rows)
    return {"status": "checked", "entity": d.get("entityName"), "rows": rows, "n": n,
            "match": sum(r["verdict"] == "match" for r in rows) / n,
            "close_or_better": sum(r["verdict"] != "differs" for r in rows) / n}


def bench(r, peers):
    """Peer statistics for every ratio of one company. peers: list of peer records (excluding r)."""
    out = {}
    for k, (lab, fam, sign, _) in RATIOS.items():
        x = r["latest"]["ratios"][k]
        ok = r["layout"] != "financial" or k in FINANCIAL_OK
        P = [p["latest"]["ratios"][k] for p in peers
             if p["latest"]["ratios"][k] is not None and (p["layout"] != "financial" or k in FINANCIAL_OK)]
        if x is None or not ok or len(P) < MIN_PEERS:
            out[k] = {"value": x if ok else None, "n_peers": len(P), "applies": ok and x is not None,
                      "reason": None if ok and x is not None else ("Not meaningful for a financial company" if not ok
                                                                    else "Missing in the source data")}
            if ok and x is not None and len(P) < MIN_PEERS:
                out[k]["applies"], out[k]["reason"] = False, f"Fewer than {MIN_PEERS} peers with this ratio"
            continue
        pr = pct_rank(x, P)
        out[k] = {"value": x, "n_peers": len(P), "applies": True, "median": statistics.median(P),
                  "p25": float(np.percentile(P, 25)), "p75": float(np.percentile(P, 75)), "pct": pr,
                  "score": pr if sign > 0 else 1 - pr}
    fs = {}
    for fam in FAMILIES:
        s = [v["score"] for k, v in out.items() if v["applies"] and RATIOS[k][1] == fam]
        fs[fam] = sum(s) / len(s) if s else None
    have = [v for v in fs.values() if v is not None]
    return out, fs, (sum(have) / len(have) if have else None)


def roe_gap(r, b):
    keys = ("net_margin", "asset_turnover", "equity_multiplier")
    if not all(b[k]["applies"] for k in keys) or not b["roe"]["applies"]:
        return {"status": "n/a", "reason": "ROE or one of its three drivers is missing or has too few peers."}
    c = {k: b[k]["value"] for k in keys}
    m = {k: b[k]["median"] for k in keys}
    if min(list(c.values()) + list(m.values())) <= 0:
        return {"status": "n/a", "reason": "A negative margin (company or peer median) has no log split."}
    roe_c = c["net_margin"] * c["asset_turnover"] * c["equity_multiplier"]
    roe_b = m["net_margin"] * m["asset_turnover"] * m["equity_multiplier"]
    logs = {k: math.log(c[k] / m[k]) for k in keys}
    L = sum(logs.values())
    pts = {k: ((roe_c - roe_b) * logs[k] / L if abs(L) > 1e-12 else 0.0) for k in keys}
    return {"status": "ok", "roe": roe_c, "benchmark_roe": roe_b, "peer_median_roe": b["roe"]["median"],
            "gap": roe_c - roe_b, "log": logs, "points": pts, "driver": max(keys, key=lambda k: abs(pts[k]))}


def run():
    global SEC
    SEC = json.load(open(ROOT / "data/sec_facts.json"))
    dc = json.load(open(ROOT / "data/universe.json"))
    out = []
    for c in dc:
        t = c["ticker"]
        base = {k: c[k] for k in ("ticker", "name", "country", "peer_group", "layout", "industry")}
        data, cur = read_yahoo(t)
        dates = sorted(data)
        if len(dates) < 2:
            out.append({**base, "status": "excluded", "reason": "Yahoo returned no annual statements for this ticker.",
                        "sec": sec_check(t, data, dates)})
            continue
        yrs = []
        for i, d in enumerate(dates):
            if i == 0:
                continue
            if "rev" not in data[d] or "ta" not in data[d]:
                continue
            yrs.append({"fy": fy_label(d), "end": d, "inputs": data[d], "prev": {k: data[dates[i - 1]].get(k) for k in ("ta", "eq")},
                        "ratios": ratios(data[d], data[dates[i - 1]])})
        if not yrs:
            out.append({**base, "status": "excluded", "reason": "No year with revenue and total assets plus a prior year.",
                        "sec": sec_check(t, data, dates)})
            continue
        lat = next((y for y in yrs if y["fy"] == BENCH_FY), yrs[-1])
        out.append({**base, "status": "benchmarked", "currency": cur, "years": yrs, "latest": lat,
                    "off_year": lat["fy"] != BENCH_FY, "inventory_reported": "inv" in lat["inputs"],
                    "sec": sec_check(t, data, dates)})
    mod = [r for r in out if r["status"] == "benchmarked"]
    for r in mod:
        peers = [p for p in mod if p["peer_group"] == r["peer_group"] and p["ticker"] != r["ticker"]]
        r["bench"], r["family_scores"], r["score"] = bench(r, peers)
        r["roe_gap"] = roe_gap(r, r["bench"])
        r["peers"] = [p["ticker"] for p in peers]
    for g in {r["peer_group"] for r in mod}:
        G = sorted([r for r in mod if r["peer_group"] == g and r["score"] is not None], key=lambda r: -r["score"])
        for i, r in enumerate(G):
            r["rank"], r["rank_of"] = i + 1, len(G)
    # peer-group medians by fiscal year (trend lines)
    trend = {}
    for g in sorted({r["peer_group"] for r in mod}):
        trend[g] = {}
        for k in RATIOS:
            row = {}
            for fy in range(BENCH_FY - 2, BENCH_FY + 1):
                V = [y["ratios"][k] for r in mod if r["peer_group"] == g for y in r["years"]
                     if y["fy"] == fy and y["ratios"][k] is not None and (r["layout"] != "financial" or k in FINANCIAL_OK)]
                if len(V) >= MIN_PEERS:
                    row[str(fy)] = statistics.median(V)
            trend[g][k] = row
    chk = [r["sec"] for r in out if r["sec"]["status"] == "checked"]
    rows = [x for s in chk for x in s["rows"]]
    gaps = [r for r in mod if r["roe_gap"]["status"] == "ok"]
    summary = {
        "companies": len(out), "benchmarked": len(mod), "excluded": len(out) - len(mod), "bench_fy": BENCH_FY,
        "off_year": [r["ticker"] for r in mod if r["off_year"]], "featured": FEATURED,
        "sec_files": sum(r["sec"]["status"] not in ("not filed",) for r in out), "sec_checked": len(chk),
        "sec_lines": len(rows), "sec_match": sum(x["verdict"] == "match" for x in rows) / len(rows),
        "sec_close_or_better": sum(x["verdict"] != "differs" for x in rows) / len(rows),
        "sec_by_item": {k: {"n": sum(x["item"] == k for x in rows),
                            "match": sum(x["item"] == k and x["verdict"] == "match" for x in rows)} for k in SEC_TAGS},
        "roe_gap_n": len(gaps),
        "roe_driver_counts": {k: sum(r["roe_gap"]["driver"] == k for r in gaps) for k in ("net_margin", "asset_turnover", "equity_multiplier")},
        "roe_above_benchmark": sum(r["roe_gap"]["gap"] > 0 for r in gaps),
        "roe_above_mainly_leverage": [r["ticker"] for r in gaps if r["roe_gap"]["gap"] > 0 and r["roe_gap"]["driver"] == "equity_multiplier"],
        "leaders": {g: max((r for r in mod if r["peer_group"] == g and r["score"] is not None), key=lambda r: r["score"])["ticker"]
                    for g in sorted({r["peer_group"] for r in mod})},
        "median_roe_by_group": {g: statistics.median([r["latest"]["ratios"]["roe"] for r in mod if r["peer_group"] == g
                                                      and r["latest"]["ratios"]["roe"] is not None]) for g in sorted({r["peer_group"] for r in mod})},
    }
    M = {"ratios": {k: {"label": v[0], "family": v[1], "higher_is_better": v[2] > 0, "formula": v[3],
                        "financial": k in FINANCIAL_OK} for k, v in RATIOS.items()},
         "min_peers": MIN_PEERS, "summary": summary, "trend": trend, "companies": out}
    (ROOT / "outputs").mkdir(exist_ok=True)
    json.dump(M, open(ROOT / "outputs/metrics.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    run()
