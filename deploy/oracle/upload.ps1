<#
  Send the site to your server from this Windows PC.

    .\deploy\oracle\upload.ps1 -Server 140.238.xx.xx -Key C:\Users\you\.ssh\oracle.key
    .\deploy\oracle\upload.ps1 -Server 140.238.xx.xx -Key ... -SkipCatalogue     # code only (keep the server's shop data)

  What it does:
    1. Exports the catalogue (designs, products, pages, prices, images) with `manage.py export_store`.
       Customers, orders, carts and test photos are never included.
    2. Packs the code, leaving out secrets (.env files), node_modules, build output, local databases and logs.
    3. Copies both to the server (folder ~/everfold) with scp, and unpacks them there.
  Then, on the server:  cd ~/everfold/deploy/oracle && ./deploy.sh
#>
param(
  [Parameter(Mandatory = $true)][string]$Server,
  [Parameter(Mandatory = $true)][string]$Key,
  [string]$User = 'ubuntu',
  [switch]$SkipCatalogue,
  [switch]$DryRun   # pack and check only; nothing is sent
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Api = Join-Path $Root 'apps\api'
$Work = Join-Path $env:TEMP 'everfold-upload'
$Target = "$User@$Server"
if (-not $DryRun -and -not (Test-Path $Key)) { throw "SSH key not found: $Key" }
New-Item -ItemType Directory -Force $Work | Out-Null

if (-not $SkipCatalogue) {
  Write-Host '== 1/3 Exporting the catalogue'
  & (Join-Path $Api '.venv\Scripts\python.exe') -W ignore (Join-Path $Api 'manage.py') export_store --out (Join-Path $Work 'import')
  if ($LASTEXITCODE -ne 0) { throw 'Catalogue export failed' }
}

Write-Host '== 2/3 Packing the code (no secrets)'
$Archive = Join-Path $Work 'everfold-code.tar.gz'
Remove-Item $Archive -ErrorAction SilentlyContinue
$Exclude = @(
  'node_modules', '.venv', '.next', '.next-*', 'var', '.git', '__pycache__', '*.pyc', '*.log', '*.sqlite3',
  '.env', '.env.*', 'test-results', 'playwright-report', 'ui reference', 'deploy/oracle/.env.production',
  'deploy/oracle/import/*.json', 'deploy/oracle/import/*.tar.gz', '.claude',
  # design source material: the designs themselves travel in the catalogue export
  'docs/collections', 'docs/brand', 'assets/sample-photos'
)
$TarArgs = @('-czf', $Archive)
foreach ($e in $Exclude) { $TarArgs += "--exclude=$e" }
$TarArgs += @('-C', $Root, '.')
& tar.exe @TarArgs
if ($LASTEXITCODE -ne 0) { throw 'Packing failed' }
$Leaks = & tar.exe -tzf $Archive | Where-Object { $_ -match '(^|/)\.env($|\.)' -or $_ -match '\.sqlite3$' }
if ($Leaks) { throw "Refusing to upload: the archive contains secrets or a database: $($Leaks -join ', ')" }
$SizeMb = [math]::Round((Get-Item $Archive).Length / 1MB, 1)
Write-Host "   code archive: $SizeMb MB"
if ($DryRun) { Write-Host "Dry run: archive checked, nothing sent ($Archive)"; return }

Write-Host "== 3/3 Copying to $Target"
$Ssh = @('-i', $Key, '-o', 'StrictHostKeyChecking=accept-new')
& ssh @Ssh $Target 'mkdir -p ~/everfold ~/everfold-upload'
& scp @Ssh $Archive "${Target}:~/everfold-upload/"
if (-not $SkipCatalogue) {
  & scp @Ssh (Join-Path $Work 'import\store-data.json') (Join-Path $Work 'import\store-media.tar.gz') "${Target}:~/everfold-upload/"
}
# Unpack over the old code; .env.production and the server's data volumes are untouched.
$Remote = @'
set -e
tar -xzf ~/everfold-upload/everfold-code.tar.gz -C ~/everfold
mkdir -p ~/everfold/deploy/oracle/import
if [ -f ~/everfold-upload/store-data.json ]; then mv -f ~/everfold-upload/store-data.json ~/everfold-upload/store-media.tar.gz ~/everfold/deploy/oracle/import/; fi
chmod +x ~/everfold/deploy/oracle/*.sh
rm -f ~/everfold-upload/everfold-code.tar.gz
echo "Uploaded. Next: cd ~/everfold/deploy/oracle && ./deploy.sh"
'@
& ssh @Ssh $Target ($Remote -replace "`r", '')
if ($LASTEXITCODE -ne 0) { throw 'Unpacking on the server failed' }
Write-Host 'Done.'
