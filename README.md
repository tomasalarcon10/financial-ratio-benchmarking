# Financial Ratio Benchmarking: Every Company Against Its Peers

How does a company compare with its industry?

For my 85-company universe, this project builds 16 ratios across margins, liquidity, leverage and returns from real annual statements (fiscal year 2025). It ranks every company against its peer group, scores each family of ratios, and splits each company's ROE gap to its peers into margin, asset turnover and leverage (DuPont). Before any ratio is trusted, the statement inputs are checked line by line against the numbers filed with the SEC.

All numbers come from `outputs/metrics.json`.

![Ecopetrol scorecard](outputs/charts/featured_scorecard.png)

## Key results

**Ecopetrol (featured company, 12 energy and materials peers).**
- **Strong margins and liquidity.** Its EBITDA margin is 37.7% against a peer median of 21.3%, and its operating margin is 23.0% against 10.7%. The current ratio is 1.55x against 1.15x. The margins family scores 70% (50% = the middle of the group).
- **Leverage is the weak spot.** Ecopetrol is the most indebted company in the group:
  - debt / EBITDA 2.42x vs a peer median of 1.43x;
  - net debt / EBITDA 2.23x vs 0.82x;
  - interest cover 2.71x vs 7.28x.

  The leverage family scores 5%, and the overall score of 43% ranks it 8th of 13.
- **Its ROE is borrowed.** ROE is 13.0% against a peer benchmark of 9.9%:
  - **Leverage adds +5.3 points.** The equity multiplier is 3.60x vs 2.25x.
  - **Margin adds +2.7 points.**
  - **Asset turnover takes away -4.9 points.** 0.41x vs 0.63x: a heavy asset base for the revenue it produces.
- **The trend is worse than the snapshot.** Over FY2023 to FY2025, its ROE fell from 26% to 13% and debt / EBITDA rose from 1.8x to 2.4x. The peer median moved the same way, but less.

![ROE gap](outputs/charts/featured_roe_gap.png)

![History](outputs/charts/featured_history.png)

**Across the universe (82 companies).**
- **Leaders by peer group** (overall score):

  | Peer group | Leader | Score |
  |---|---|---|
  | Energy & materials | Saudi Aramco | 94% |
  | Banks | Al Rajhi Bank | 92% |
  | Capital markets, insurance & holding cos. | SoftBank Group | 89% |
  | Semiconductors | NVIDIA | 85% |
  | Industrials, telecom & infrastructure | Emaar Properties | 78% |
  | Software, IT services & payment networks | Palantir | 78% |
  | Internet platforms | Alphabet | 74% |
  | Consumer brands, autos & devices | Ferrari | 74% |
  | Pharma & consumer staples | L'Oréal | 64% |

- **Median ROE by group** ranges from 10.1% in energy and materials to 42.0% in software and payment networks. That spread is why a company is only compared with its own group.
- **Where ROE gaps come from.** Of the 79 companies with a DuPont split, the ROE gap is driven mainly by:
  - net margin for 41;
  - asset turnover for 21;
  - the equity multiplier for 17.
- **ROE above peers, mainly from leverage.** 40 companies beat their peer benchmark. For 10 of them, leverage is the main reason: ASML, Oracle, IBM, Mastercard, MercadoLibre, Apple, Exxon, Ecopetrol, GE and Santander.

![Scores](outputs/charts/score_heatmap.png)

![DuPont 3D](outputs/charts/dupont_3d.png)

**Checking the data against the SEC.**
- **The check.** 57 of the 85 companies file with the SEC (10-K or 20-F). 55 of them could be checked: 1,336 statement values (revenue, net income, equity, total assets, current assets and liabilities, and operating cash flow, over four years) were compared with Yahoo Finance.
- **94.9% agree within 1%** and 96.9% within 5%. Current assets and current liabilities match in every case.
- **The gaps are definitions, not errors.**
  - **Revenue** is reported gross of excise taxes by Exxon, TotalEnergies and BP.
  - **Bank revenue** (Morgan Stanley, Nu, HDFC, MUFG) and Berkshire's revenue follow a different gross or net convention.
  - **Equity** includes or excludes minority interests (Santander, BBVA, BHP).
- **Two companies could not be checked.** The SEC ticker map points BAC to a funding subsidiary (BofA Finance LLC) and CIB to Grupo Cibest, the new holding company, which has no financial facts yet. Their ratios still come from Yahoo.

![SEC check](outputs/charts/sec_check.png)

## Method

- **Ratios** (FY2025, Compustat convention: a fiscal year ending January to May belongs to the previous year):

  | Family | Ratios |
  |---|---|
  | Margins | gross, operating, EBITDA, net, free cash flow (operating cash flow minus capex) |
  | Liquidity | current, quick ((current assets - inventory) / current liabilities), cash |
  | Leverage | debt / equity, debt / EBITDA, net debt / EBITDA, interest cover (operating income / interest), equity multiplier |
  | Returns | ROE, ROA, asset turnover |

  Return ratios use average balances (this year and last), so ROE = net margin x asset turnover x equity multiplier holds exactly.
- **Peers.** A company's peers are the other members of its peer group (9 groups). For every ratio the model computes:
  - the peer median and the 25th and 75th percentiles, excluding the company;
  - the percentile rank = (peers below + half of the ties) / peers.

  At least three peers are needed.
- **Banks, insurers and holding companies** are only compared on net margin, ROE, ROA, asset turnover and equity multiplier. Gross margin or a current ratio means nothing for a lender.
- **Scores.**
  - Each ratio's percentile becomes a "better than peers" score, flipped where lower is better (the debt ratios and the equity multiplier).
  - The scores average into four family scores, and the family scores average into an overall score.
- **ROE gap (DuPont).**
  - The benchmark ROE multiplies the peer-median net margin, asset turnover and equity multiplier.
  - ln(ROE / benchmark) is exactly the sum of the three log ratios.
  - Each driver gets its share of the gap in ROE points, and the points add up to the gap.
- **SEC check.**
  - For each company and year, every Yahoo input is compared with the annual 10-K or 20-F facts for the same period end (within 10 days), using US GAAP or IFRS tags.
  - When the SEC has several filings for one year (originals and restatements), the closest one is used.
  - Verdict: match (1% or less), close (5% or less) or differs.

## Coverage

82 of 85 companies are benchmarked. e&, IHC and First Abu Dhabi Bank are excluded because Yahoo returned no annual statements for them. Every company has FY2025 data. Companies that report no inventory get zero inventory in the quick ratio.

## Files

| Path | What it is |
|---|---|
| `data/universe.json` | The 85 companies, peer groups and layouts (operating or financial) |
| `data/raw/yahoo/` | Yahoo Finance annual statements, downloaded with `data/raw/bajar_ratios.ps1` |
| `data/sec_facts.json` | SEC XBRL company facts, trimmed to the tags used, by `src/extract_sec.py` (raw files downloaded with `data/raw/bajar_sec.ps1`) |
| `src/model.py` | Ratios, peer statistics, scores, the ROE split and the SEC check |
| `src/build_excel.py` | One workbook per company plus `excel/Ratios_Database.xlsx` |
| `src/charts.py` | Charts and `dashboard.html` |
| `dashboard.html` | Interactive: pick a company and a peer set (its group or all 82). Percentiles, scores and the ROE split are recomputed in the page. |
| `tests/` | Model tests, Excel parity and dashboard parity |

Each company workbook (`excel/Ratios_<ticker>.xlsx`, live formulas) has six sheets:

| Sheet | Contents |
|---|---|
| Inputs | FY2025 statement lines for the company and every peer (blue) |
| Ratios | The 16 ratios for every row (formulas) |
| Benchmark | Peer median, quartiles, percentile rank, scores, family scores and overall score (formulas) |
| ROE gap | The DuPont split against the peer medians (formulas) |
| History | Three years of the company against the peer median |
| SEC check | Yahoo vs SEC for every line, with gap and verdict (formulas) |

## Reproduce

```
pip install -r requirements.txt
python src/model.py && python src/build_excel.py && python src/charts.py
pytest -q tests/test_ratios.py
python tests/parity.py        # after recalculating the workbooks (LibreOffice)
node tests/dashboard_test.js  # Playwright
```

## Verification

- **12 tests pass.** They cover:
  - the fiscal-year convention, percentile ties and the ratio edge cases (negative equity, negative EBITDA);
  - the DuPont identity for every company-year;
  - ROE-gap points that add up to the gap;
  - peers that never include the company;
  - banks only scored on financial ratios;
  - score bounds and flips, ranks, and SEC verdicts.
- **Excel vs Python:** 8,668 values match (every percentile, quartile, score and ROE-split point in 82 workbooks plus the database), worst gap 4.4e-15.
- **Dashboard vs Python:** 8,519 values match, worst gap 1.6e-15.

![Dashboard](outputs/dashboard_screenshot.png)

## Limitations

- **One year is a snapshot.** FY2025 margins of oil and mining companies depend on commodity prices, so the History sheet shows three years for context.
- **Peer groups are small.** They have 6 to 19 members, so one peer moves a percentile rank by 6 to 20 points.
- **Accounting differs.** US GAAP and IFRS differ, and so do definitions like revenue gross or net of excise taxes, as the SEC check shows. Ratios within a group are comparable but not identical.
- **Liquidity "higher is better" is a simplification.** A very high current ratio can mean idle cash.
- **Supersociedades was not needed.** The brief mentioned Supersociedades as a source, but the Colombian companies in the universe (Ecopetrol, Grupo Aval, Bancolombia/Cibest) file with the SEC, which gives a single source for every company that has one.

## Sources

- Yahoo Finance annual fundamentals (fundamentals-timeseries), downloaded 3 December 2026 with `data/raw/bajar_ratios.ps1`.
- U.S. Securities and Exchange Commission, XBRL company facts API (data.sec.gov) and company ticker map, downloaded 3 December 2026 with `data/raw/bajar_sec.ps1`.

## Development process and use of AI

I chose the question, the peer groups, the featured company and the scoring approach. I built this with Claude (Anthropic) as a coding assistant. Claude wrote the model, the SEC reconciliation, the Excel workbooks, the dashboard and the tests. Yahoo Finance and the SEC were blocked in Claude's environment, so I downloaded the data with scripts it prepared.

The first SEC script was rejected: the SEC requires a real contact email in the User-Agent. Its retry logic also mistook companies with no XBRL data for rate-limit blocks. Both were fixed before the final download.

The check also caught two wrong SEC mappings (Bank of America and Bancolombia/Cibest) and one wrong entity for Exxon (the new holding company), which was re-downloaded.
