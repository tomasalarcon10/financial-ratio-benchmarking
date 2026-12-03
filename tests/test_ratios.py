"""Unit and integrity tests for the ratio benchmark."""
import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import model  # noqa: E402

M = json.load(open(ROOT / "outputs/metrics.json"))
MOD = [r for r in M["companies"] if r["status"] == "benchmarked"]
BY = {r["ticker"]: r for r in MOD}


def test_fy_label_compustat():
    assert model.fy_label("2026-01-25") == 2025
    assert model.fy_label("2025-12-31") == 2025
    assert model.fy_label("2025-06-30") == 2025
    assert model.fy_label("2025-05-31") == 2024


def test_pct_rank_ties_and_ends():
    assert model.pct_rank(5, [1, 2, 3]) == 1.0
    assert model.pct_rank(0, [1, 2, 3]) == 0.0
    assert model.pct_rank(2, [1, 2, 3]) == pytest.approx(0.5)


def test_ratios_basic_and_missing():
    y = {"rev": 100.0, "gp": 40.0, "oi": 20.0, "ebitda": 30.0, "ni": 10.0, "int": 4.0, "ca": 50.0, "cl": 25.0,
         "cash": 10.0, "ta": 200.0, "debt": 60.0, "eq": 100.0, "ocf": 25.0, "capex": -5.0}
    r = model.ratios(y, {"ta": 200.0, "eq": 100.0})
    assert r["gross_margin"] == 0.4 and r["fcf_margin"] == 0.2 and r["quick_ratio"] == 2.0
    assert r["net_debt_to_ebitda"] == pytest.approx(50 / 30) and r["interest_cover"] == 5.0
    assert r["roe"] == pytest.approx(r["net_margin"] * r["asset_turnover"] * r["equity_multiplier"])
    r2 = model.ratios({**y, "eq": -5.0}, {"ta": 200.0, "eq": 100.0})
    assert r2["roe"] is None and r2["debt_to_equity"] is None
    assert model.ratios({**y, "ebitda": -1.0}, None)["debt_to_ebitda"] is None


def test_dupont_identity_everywhere():
    for r in MOD:
        for y in r["years"]:
            x = y["ratios"]
            if x["roe"] is not None:
                assert x["roe"] == pytest.approx(x["net_margin"] * x["asset_turnover"] * x["equity_multiplier"], rel=1e-12)


def test_roe_gap_points_add_up():
    for r in MOD:
        g = r["roe_gap"]
        if g["status"] == "ok":
            assert sum(g["points"].values()) == pytest.approx(g["roe"] - g["benchmark_roe"], abs=1e-12)
            assert sum(g["log"].values()) == pytest.approx(math.log(g["roe"] / g["benchmark_roe"]), abs=1e-12)


def test_peers_are_the_group_minus_self():
    for r in MOD:
        assert r["ticker"] not in r["peers"]
        assert all(BY[p]["peer_group"] == r["peer_group"] for p in r["peers"])


def test_banks_only_on_financial_ratios():
    for r in MOD:
        if r["layout"] == "financial":
            for k, b in r["bench"].items():
                if not M["ratios"][k]["financial"]:
                    assert not b["applies"]


def test_scores_bounded_and_flipped():
    for r in MOD:
        for k, b in r["bench"].items():
            if b["applies"]:
                assert 0 <= b["score"] <= 1 and b["p25"] <= b["median"] <= b["p75"] and b["n_peers"] >= M["min_peers"]
                exp = b["pct"] if M["ratios"][k]["higher_is_better"] else 1 - b["pct"]
                assert b["score"] == pytest.approx(exp)


def test_ranks_are_permutations():
    for g in {r["peer_group"] for r in MOD}:
        R = sorted(r["rank"] for r in MOD if r["peer_group"] == g and r["score"] is not None)
        assert R == list(range(1, len(R) + 1))


def test_sec_check_quality():
    s = M["summary"]
    assert s["sec_checked"] >= 50 and s["sec_match"] > 0.9
    assert BY["BAC"]["sec"]["status"] == "excluded" and BY["CIB"]["sec"]["status"] == "excluded"
    for r in M["companies"]:
        for x in r["sec"].get("rows", []):
            assert x["verdict"] == ("match" if x["gap"] <= 0.01 else "close" if x["gap"] <= 0.05 else "differs")


def test_featured_story():
    e = BY[M["summary"]["featured"]]
    g = e["roe_gap"]
    assert g["status"] == "ok" and g["points"]["equity_multiplier"] > 0 > g["points"]["asset_turnover"]
    assert e["family_scores"]["leverage"] < 0.5 < e["family_scores"]["margins"]


def test_exclusions_have_reasons():
    for r in M["companies"]:
        if r["status"] != "benchmarked":
            assert r["reason"]
    assert M["summary"]["benchmarked"] + M["summary"]["excluded"] == 85
