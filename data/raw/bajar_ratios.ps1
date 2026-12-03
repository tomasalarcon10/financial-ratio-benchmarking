$ErrorActionPreference = "Continue"
$d = Join-Path $PSScriptRoot "datos"
New-Item -ItemType Directory -Force -Path (Join-Path $d "yahoo"), (Join-Path $d "sec") | Out-Null
$ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36"
$sua = "Tomas Alarcon Universidad de los Andes portfolio research tomasalarcon10@users.noreply.github.com"
$p2 = [int][double]::Parse((Get-Date -UFormat %s))
$tickers = @("NVDA","INTC","TSM","005930.KS","000660.KS","ASML","MSFT","ORCL","IBM","PLTR","SAP","TCS.NS","V","MA","GOOGL","META","AMZN","NFLX","SPOT","0700.HK","BABA","PDD","MELI","AAPL","SONY","TSLA","TM","RACE","ITX.MC","MC.PA","DIS","PFE","AZN","NVS","NVO","KO","OR.PA","XOM","CVX","PBR","EC","SHEL","TTE","BP","2222.SR","0857.HK","RELIANCE.NS","BHP","VALE","2010.SR","GE","SIE.DE","AIR.PA","AMX","7010.SR","EAND.AE","2082.SR","EMAAR.AE","IHC.AE","AXP","NU","GS","MS","BRK-A","ALV.DE","9984.T","JPM","C","WFC","BAC","CIB","AVAL","HSBC","SAN","BBVA","1180.SR","EMIRATESNBD.AE","FAB.AE","QNBK.QA","1120.SR","MUFG","1398.HK","D05.SI","CBA.AX","HDB")
foreach ($t in $tickers) {
  $u = "https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/" + [uri]::EscapeDataString($t) + "?type=annualTotalRevenue,annualGrossProfit,annualOperatingIncome,annualEBITDA,annualNetIncome,annualInterestExpense,annualCurrentAssets,annualCurrentLiabilities,annualCashAndCashEquivalents,annualInventory,annualTotalAssets,annualTotalDebt,annualStockholdersEquity,annualOperatingCashFlow,annualCapitalExpenditure&period1=1420070400&period2=$p2"
  try { Invoke-WebRequest -Uri $u -UserAgent $ua -OutFile (Join-Path $d "yahoo\$t.json") -UseBasicParsing; Write-Host "ok yahoo $t" } catch { Write-Host "falla yahoo $t" }
  Start-Sleep -Milliseconds 300
}
try { Invoke-WebRequest -Uri "https://www.sec.gov/files/company_tickers.json" -UserAgent $sua -OutFile (Join-Path $d "sec\company_tickers.json") -UseBasicParsing; "ok SEC tickers" } catch { "falla SEC tickers: $($_.Exception.Message)" }
$map = Get-Content (Join-Path $d "sec\company_tickers.json") -Raw | ConvertFrom-Json
$cik = @{}
foreach ($p in $map.PSObject.Properties) { $cik[$p.Value.ticker] = "{0:D10}" -f [int]$p.Value.cik_str }
foreach ($t in $tickers) {
  $k = $t.Replace("-", ".")
  if ($cik.ContainsKey($t)) { $c = $cik[$t] } elseif ($cik.ContainsKey($k)) { $c = $cik[$k] } else { continue }
  try { Invoke-WebRequest -Uri "https://data.sec.gov/api/xbrl/companyfacts/CIK$c.json" -UserAgent $sua -OutFile (Join-Path $d "sec\$t.json") -UseBasicParsing; Write-Host "ok SEC $t" } catch { Write-Host "falla SEC $t" }
  Start-Sleep -Milliseconds 200
}
Write-Host "Yahoo:" (Get-ChildItem (Join-Path $d "yahoo")).Count "  SEC:" ((Get-ChildItem (Join-Path $d "sec")).Count - 1)
