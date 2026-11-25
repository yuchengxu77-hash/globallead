param(
    [int]$LocalPort = 15300,
    [string]$Server = 'root@47.114.117.145',
    [string]$KnownHostsFile = (Join-Path $PSScriptRoot '../.local/qa-47-known-host')
)

$ErrorActionPreference = 'Stop'
$pin = (Resolve-Path -LiteralPath $KnownHostsFile).Path
$options = @(
    '-o', "UserKnownHostsFile=$pin",
    '-o', 'StrictHostKeyChecking=yes',
    '-o', 'KexAlgorithms=curve25519-sha256',
    '-o', 'ConnectTimeout=8'
)
$webAddress = ssh @options $Server "docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' globallead-mvp-web-1"
if ($LASTEXITCODE -ne 0 -or "$webAddress" -notmatch '^(?:\d{1,3}\.){3}\d{1,3}$') {
    throw 'Unable to determine the MVP container address.'
}
Write-Host "Open http://127.0.0.1:$LocalPort once this tunnel connects. Press Ctrl+C to close the tunnel."
ssh @options -N -o ExitOnForwardFailure=yes -L "127.0.0.1:${LocalPort}:${webAddress}:3000" $Server
exit $LASTEXITCODE
