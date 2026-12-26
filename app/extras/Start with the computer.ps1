# Starts Ghostlight with the computer, before anyone signs in, and again at sign-in so it can open windows.
# Windows asks for an administrator, because of the first of the two. Run it again with -Off to take both away.
param([string]$Who = "$env:USERDOMAIN\$env:USERNAME", [switch]$Off)
$me = $MyInvocation.MyCommand.Path
if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  $more = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$me`"", '-Who', "`"$Who`"")
  if ($Off) { $more += '-Off' }
  Start-Process powershell -Verb RunAs -ArgumentList $more
  exit
}
$root = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $me))
$early, $late = 'Ghostlight, with the computer', 'Ghostlight, at sign-in'
foreach ($t in $early, $late) { Unregister-ScheduledTask -TaskName $t -Confirm:$false -ErrorAction SilentlyContinue }
if ($Off) { Write-Host 'Ghostlight no longer starts by itself.'; Read-Host 'Press Enter to close'; exit }
$do = New-ScheduledTaskAction -Execute "$root\runtime\venv\Scripts\pythonw.exe" -Argument '-m ghostlight start --no-browser' -WorkingDirectory "$root\app"
$how = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5) -StartWhenAvailable
Register-ScheduledTask -TaskName $early -Action $do -Settings $how -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal (New-ScheduledTaskPrincipal -UserId $Who -LogonType S4U -RunLevel Limited) -Force | Out-Null
Register-ScheduledTask -TaskName $late -Action $do -Settings $how -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $Who) -Principal (New-ScheduledTaskPrincipal -UserId $Who -LogonType Interactive -RunLevel Limited) -Force | Out-Null
Write-Host 'Done. Ghostlight starts with the computer now.'
Write-Host 'One more thing, in the computer''s own setup screen (BIOS): set After Power Failure to Power On.'
Read-Host 'Press Enter to close'
