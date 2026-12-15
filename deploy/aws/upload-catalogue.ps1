<#
  Copy the shop's catalogue (designs, products, pages, prices and their images) from this PC to the EC2 server.
  Customers, orders, carts and uploaded photos are never included.

    .\deploy\aws\upload-catalogue.ps1 -Server ec2-xx-xx-xx-xx.ap-south-1.compute.amazonaws.com -Key C:\path\to\key.pem

  Then on the server:  cd ~/everfold-backend/deploy/aws && ./deploy.sh
  (deploy.sh imports it once, and only into a shop that has no products yet.)
#>
param(
  [Parameter(Mandatory = $true)][string]$Server,
  [Parameter(Mandatory = $true)][string]$Key,
  [string]$User = 'ubuntu',
  [string]$RemoteDir = '~/everfold-backend/deploy/aws/import'
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Api = Join-Path $Root 'apps\api'
$Out = Join-Path $env:TEMP 'everfold-catalogue'
if (-not (Test-Path $Key)) { throw "SSH key not found: $Key" }
New-Item -ItemType Directory -Force $Out | Out-Null

Write-Host '== 1/2 Exporting the catalogue'
& (Join-Path $Api '.venv\Scripts\python.exe') -W ignore (Join-Path $Api 'manage.py') export_store --out $Out
if ($LASTEXITCODE -ne 0) { throw 'Catalogue export failed' }

Write-Host "== 2/2 Copying to $User@$Server"
$Ssh = @('-i', $Key, '-o', 'StrictHostKeyChecking=accept-new')
& ssh @Ssh "$User@$Server" "mkdir -p $RemoteDir"
& scp @Ssh (Join-Path $Out 'store-data.json') (Join-Path $Out 'store-media.tar.gz') "${User}@${Server}:$RemoteDir/"
if ($LASTEXITCODE -ne 0) { throw 'Copy failed' }
Write-Host 'Done. On the server: cd ~/everfold-backend/deploy/aws && ./deploy.sh'
