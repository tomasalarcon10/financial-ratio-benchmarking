param([string]$correo = "")
if ($correo -eq "") { $correo = Read-Host "Tu correo (la SEC lo pide en el User-Agent)" }
$d = Join-Path $PSScriptRoot "datos\sec"
New-Item -ItemType Directory -Force -Path $d | Out-Null
$ua = "Tomas Alarcon $correo"
function Baja($url, $out, $min) {
  for ($i = 1; $i -le 8; $i++) {
    curl.exe -s --compressed -A $ua -H "Accept-Encoding: gzip, deflate" -o $out $url
    $bloq = (Test-Path $out) -and (Select-String -Path $out -Pattern "Rate Threshold" -Quiet)
    if ((Test-Path $out) -and (Get-Item $out).Length -gt $min -and -not $bloq) { return $true }
    if (-not $bloq) { break }
    Write-Host "  SEC bloqueo temporal, espero 90 s (intento $i/8)"
    Start-Sleep -Seconds 90
  }
  Remove-Item $out -ErrorAction SilentlyContinue
  return $false
}
$f = Join-Path $d "company_tickers.json"
if (-not (Baja "https://www.sec.gov/files/company_tickers.json" $f 100000)) { Write-Host "falla SEC tickers"; exit }
Write-Host "ok SEC tickers"
$map = Get-Content $f -Raw | ConvertFrom-Json
$cik = @{}
foreach ($p in $map.PSObject.Properties) { $cik[$p.Value.ticker] = "{0:D10}" -f [int]$p.Value.cik_str }
$cik["XOM"] = "0000034088"
$tickers = @("NVDA","INTC","TSM","005930.KS","000660.KS","ASML","MSFT","ORCL","IBM","PLTR","SAP","TCS.NS","V","MA","GOOGL","META","AMZN","NFLX","SPOT","0700.HK","BABA","PDD","MELI","AAPL","SONY","TSLA","TM","RACE","ITX.MC","MC.PA","DIS","PFE","AZN","NVS","NVO","KO","OR.PA","XOM","CVX","PBR","EC","SHEL","TTE","BP","2222.SR","0857.HK","RELIANCE.NS","BHP","VALE","2010.SR","GE","SIE.DE","AIR.PA","AMX","7010.SR","EAND.AE","2082.SR","EMAAR.AE","IHC.AE","AXP","NU","GS","MS","BRK-A","ALV.DE","9984.T","JPM","C","WFC","BAC","CIB","AVAL","HSBC","SAN","BBVA","1180.SR","EMIRATESNBD.AE","FAB.AE","QNBK.QA","1120.SR","MUFG","1398.HK","D05.SI","CBA.AX","HDB")
foreach ($t in $tickers) {
  $k = $t.Replace("-", ".")
  if ($cik.ContainsKey($t)) { $c = $cik[$t] } elseif ($cik.ContainsKey($k)) { $c = $cik[$k] } else { continue }
  $o = Join-Path $d "$t.json"
  if (Test-Path $o) { continue }
  if (Baja "https://data.sec.gov/api/xbrl/companyfacts/CIK$c.json" $o 10000) { Write-Host "ok SEC $t" } else { Write-Host "falla SEC $t" }
  Start-Sleep -Milliseconds 400
}
Write-Host "SEC:" ((Get-ChildItem $d).Count - 1)
