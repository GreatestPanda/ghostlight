# Adds a rule to Windows' own firewall, so Ollama can't reach the internet. It still answers this computer.
# Models can't be fetched while the rule is on. Run it again with -Off to take the rule away.
param([string]$Folder = "$env:LOCALAPPDATA\Programs\Ollama", [switch]$Off)
$me = $MyInvocation.MyCommand.Path
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  $more = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$me`"", '-Folder', "`"$Folder`"")
  if ($Off) { $more += '-Off' }
  Start-Process powershell -Verb RunAs -ArgumentList $more
  exit
}
$rule = 'Home AI stays home, made by Ghostlight'
Get-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
if ($Off) { Write-Host 'Ollama can go online again. Fetch the model, then block it again.'; Read-Host 'Press Enter to close'; exit }
$exes = @(Get-ChildItem -Path $Folder -Filter *.exe -Recurse -ErrorAction SilentlyContinue)
foreach ($exe in $exes) { New-NetFirewallRule -DisplayName $rule -Direction Outbound -Program $exe.FullName -Action Block -Profile Any | Out-Null }
if ($exes.Count) { Write-Host 'Done. Ollama can''t reach the internet now, and it still answers this computer.' } else { Write-Host "Ollama wasn't found in $Folder." }
Read-Host 'Press Enter to close'
