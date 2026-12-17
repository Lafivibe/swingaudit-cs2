param(
  [string]$ServerHost = $env:ROUND_ECS_HOST,
  [string]$User = 'root'
)
$ErrorActionPreference = 'Stop'
if (-not $ServerHost) {
  Write-Error 'Please pass -ServerHost <YOUR_ECS_IP> or set $env:ROUND_ECS_HOST.'
  exit 1
}
Write-Host 'Open http://127.0.0.1:18080 in your browser after this connection starts.'
Write-Host 'Keep this window open; Ctrl+C closes the private preview connection.'
ssh -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -N -L 127.0.0.1:18080:127.0.0.1:8080 "$User@$ServerHost"
