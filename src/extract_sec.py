"""Keep only what the check needs from the SEC company-facts files (data/raw/sec, about 170 MB, not in the repo):
entity name and the annual 10-K / 20-F facts for the tags listed in model.SEC_TAGS. Writes data/sec_facts.json."""
import json
from pathlib import Path

from model import ANNUAL_FORMS, SEC_TAGS

ROOT = Path(__file__).resolve().parents[1]


def run():
    tags = {"us-gaap": {t for v in SEC_TAGS.values() for t in v[0]}, "ifrs-full": {t for v in SEC_TAGS.values() for t in v[1]}}
    out = {}
    for f in sorted((ROOT / "data/raw/sec").glob("*.json")):
        if f.name == "company_tickers.json":
            continue
        d = json.load(open(f))
        facts = {}
        for tax, keep in tags.items():
            for tag, v in d.get("facts", {}).get(tax, {}).items():
                if tag not in keep:
                    continue
                units = {u: [{k: e[k] for k in ("start", "end", "val", "form", "filed") if k in e} for e in rows
                             if e.get("form") in ANNUAL_FORMS] for u, rows in v["units"].items()}
                facts.setdefault(tax, {})[tag] = {"units": {u: r for u, r in units.items() if r}}
        out[f.stem] = {"entityName": d.get("entityName"), "facts": facts}
    json.dump(out, open(ROOT / "data/sec_facts.json", "w"), separators=(",", ":"))
    print(len(out), "companies")


if __name__ == "__main__":
    run()
