"""Charts (PNG + HTML) and dashboard.html."""
import json
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parents[1]
CH = ROOT / "outputs/charts"
NAVY, GREEN, RED, GOLD, GREY = "#1E2761", "#1E7F5C", "#B3412E", "#C9A227", "#9AA3B2"


def lay(fig, t, h=600, w=1150):
    fig.update_layout(title=dict(text=t, x=0.02, font=dict(size=19, color="#1F2430")), height=h, width=w, paper_bgcolor="white",
                      plot_bgcolor="white", font=dict(family="Calibri, Arial", color="#5B6475", size=13),
                      margin=dict(l=80, r=40, t=100, b=60), legend=dict(orientation="h", y=1.07))
    fig.update_xaxes(gridcolor="#E3E7EE", zerolinecolor="#C9CED8")
    fig.update_yaxes(gridcolor="#E3E7EE", zerolinecolor="#C9CED8")
    return fig


def save(fig, n):
    CH.mkdir(parents=True, exist_ok=True)
    fig.write_html(CH / f"{n}.html", include_plotlyjs="cdn")
    fig.write_image(CH / f"{n}.png", scale=2)


def fmt(k, v, M):
    if v is None:
        return ""
    return f"{v:.1%}" if M["ratios"][k]["family"] in ("margins",) or k in ("roe", "roa") else f"{v:.2f}x"


def run():
    M = json.load(open(ROOT / "outputs/metrics.json"))
    S = M["summary"]
    mod = [r for r in M["companies"] if r["status"] == "benchmarked"]
    f = next(r for r in mod if r["ticker"] == S["featured"])
    keys = [k for k in M["ratios"] if f["bench"][k]["applies"]]
    # 1. scorecard
    sc = [f["bench"][k]["score"] for k in keys]
    lab = [f"{M['ratios'][k]['label']}  ({fmt(k, f['bench'][k]['value'], M)} vs {fmt(k, f['bench'][k]['median'], M)})" for k in keys]
    fig = go.Figure(go.Bar(y=lab[::-1], x=[s * 100 for s in sc[::-1]], orientation="h",
                           marker_color=[GREEN if s >= 0.5 else RED for s in sc[::-1]], text=[f"{s:.0%}" for s in sc[::-1]],
                           textposition="outside", cliponaxis=False))
    fig.add_vline(x=50, line=dict(color=NAVY, dash="dash"))
    lay(fig, f"{f['name']} vs {len(f['peers'])} {f['peer_group'].lower()} peers, FY{f['latest']['fy']}: score per ratio "
             f"(100 = best of the group; value vs peer median)", h=720)
    fig.update_xaxes(range=[0, 108], title="score (percentile rank, flipped where lower is better)")
    fig.update_layout(margin=dict(l=380))
    save(fig, "featured_scorecard")
    # 2. ROE gap waterfall
    gp = f["roe_gap"]
    fig = go.Figure(go.Waterfall(x=["Peer benchmark ROE", "Net margin", "Asset turnover", "Equity multiplier", f"{f['ticker']} ROE"],
                                 measure=["absolute", "relative", "relative", "relative", "total"],
                                 y=[gp["benchmark_roe"] * 100] + [gp["points"][k] * 100 for k in ("net_margin", "asset_turnover", "equity_multiplier")] + [0],
                                 text=[f"{gp['benchmark_roe']:.1%}"] + [f"{gp['points'][k] * 100:+.1f} pts" for k in ("net_margin", "asset_turnover", "equity_multiplier")] + [f"{gp['roe']:.1%}"],
                                 textposition="outside", increasing=dict(marker_color=GREEN), decreasing=dict(marker_color=RED),
                                 totals=dict(marker_color=NAVY), connector=dict(line=dict(color=GREY))))
    lay(fig, f"{f['name']}: where its ROE gap to peers comes from (DuPont, ROE points)", h=540)
    fig.update_yaxes(title="ROE, %")
    save(fig, "featured_roe_gap")
    # 3. history vs peer median
    tk = ["roe", "net_margin", "asset_turnover", "debt_to_ebitda"]
    fig = make_subplots(rows=1, cols=4, subplot_titles=[M["ratios"][k]["label"] for k in tk])
    yrs = [y for y in f["years"] if y["fy"] >= S["bench_fy"] - 2]
    for i, k in enumerate(tk):
        x = [f"FY{y['fy']}" for y in yrs]
        fig.add_trace(go.Scatter(x=x, y=[y["ratios"][k] for y in yrs], name=f["ticker"], mode="lines+markers",
                                 line=dict(color=NAVY, width=3), showlegend=i == 0), 1, i + 1)
        tr = M["trend"][f["peer_group"]][k]
        fig.add_trace(go.Scatter(x=x, y=[tr.get(str(y["fy"])) for y in yrs], name="Peer-group median", mode="lines+markers",
                                 line=dict(color=GOLD, width=3, dash="dash"), showlegend=i == 0), 1, i + 1)
        if k in ("roe", "net_margin"):
            fig.update_yaxes(tickformat=".0%", row=1, col=i + 1)
    lay(fig, f"{f['name']} against the {f['peer_group'].lower()} median, last three fiscal years", h=460)
    fig.update_layout(legend=dict(y=1.22, x=0.75), margin=dict(t=130))
    save(fig, "featured_history")
    # 4. family score heatmap
    srt = sorted(mod, key=lambda r: (r["peer_group"], -(r["score"] or 0)))
    fams = ["margins", "liquidity", "leverage", "returns"]
    z = [[r["family_scores"][k] for k in fams] + [r["score"]] for r in srt]
    fig = go.Figure(go.Heatmap(z=[[v * 100 if v is not None else None for v in row] for row in z], x=[k.title() for k in fams] + ["Overall"],
                               y=[f"{r['ticker']}  ·  {r['peer_group'][:22]}" for r in srt], zmin=0, zmax=100, zmid=50,
                               colorscale=[[0, RED], [0.5, "#F4F4F4"], [1, GREEN]], colorbar=dict(title="score"),
                               text=[[f"{v:.0%}" if v is not None else "n/a" for v in row] for row in z], texttemplate="%{text}",
                               textfont=dict(size=9), xgap=2, ygap=1))
    lay(fig, f"Scores against peers, FY{S['bench_fy']} ({len(mod)} companies, grouped by peer group; 50% = middle of the group)", h=1900, w=900)
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=10))
    fig.update_xaxes(side="top")
    fig.update_layout(margin=dict(l=260, t=140))
    save(fig, "score_heatmap")
    # 5. DuPont 3D
    pts = [r for r in mod if all(r["latest"]["ratios"][k] is not None for k in ("net_margin", "asset_turnover", "equity_multiplier", "roe"))]
    cl = lambda v, a, b: max(min(v, b), a)
    fig = go.Figure(go.Scatter3d(x=[cl(r["latest"]["ratios"]["net_margin"] * 100, -30, 60) for r in pts],
                                 y=[cl(r["latest"]["ratios"]["asset_turnover"], 0, 2.5) for r in pts],
                                 z=[cl(r["latest"]["ratios"]["equity_multiplier"], 1, 20) for r in pts], mode="markers+text",
                                 text=[r["ticker"] for r in pts], textfont=dict(size=9),
                                 marker=dict(size=[9 if r["ticker"] == f["ticker"] else 5 for r in pts],
                                             symbol=["diamond" if r["layout"] == "financial" else "circle" for r in pts],
                                             color=[cl(r["latest"]["ratios"]["roe"] * 100, -10, 50) for r in pts],
                                             colorscale=[[0, "#E9B949"], [0.35, "#9BC0DD"], [1, NAVY]], colorbar=dict(title="ROE %"),
                                             line=dict(color="white", width=1))))
    lay(fig, f"DuPont space, FY{S['bench_fy']}: net margin x asset turnover x equity multiplier = ROE (diamonds = banks and insurers)", h=820)
    fig.update_layout(scene=dict(xaxis_title="Net margin %", yaxis_title="Asset turnover", zaxis_title="Equity multiplier",
                                 camera=dict(eye=dict(x=1.7, y=-1.5, z=0.8))))
    save(fig, "dupont_3d")
    # 6. SEC agreement
    names = {"rev": "Revenue", "ni": "Net income", "eq": "Equity", "ta": "Total assets", "ca": "Current assets",
             "cl": "Current liabilities", "ocf": "Operating cash flow"}
    rows = [x for r in M["companies"] if r["sec"]["status"] == "checked" for x in r["sec"]["rows"]]
    fig = go.Figure()
    for v, c, t in (("match", GREEN, "within 1%"), ("close", GOLD, "1% to 5%"), ("differs", RED, "more than 5%")):
        fig.add_trace(go.Bar(x=[names[k] for k in names], y=[sum(x["item"] == k and x["verdict"] == v for x in rows) for k in names],
                             name=t, marker_color=c))
    fig.update_layout(barmode="stack")
    lay(fig, f"Yahoo inputs checked against SEC filings: {S['sec_lines']} values from {S['sec_checked']} companies, "
             f"{S['sec_match']:.1%} within 1%", h=520)
    fig.update_yaxes(title="company-years")
    save(fig, "sec_check")
    data = {"ratios": M["ratios"], "min_peers": M["min_peers"], "featured": S["featured"], "fy": S["bench_fy"],
            "rows": [{"t": r["ticker"], "n": r["name"], "g": r["peer_group"], "l": r["layout"], "fy": r["latest"]["fy"],
                      "r": r["latest"]["ratios"], "sec": r["sec"].get("match")} for r in mod],
            "trend": M["trend"]}
    html = (ROOT / "src/dashboard_template.html").read_text(encoding="utf-8")
    (ROOT / "dashboard.html").write_text(html.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    print("charts + dashboard")


if __name__ == "__main__":
    run()
