# Registers a Windows task that starts the PlayScout dashboard (hidden) when the current user logs on.
# Run:     powershell -ExecutionPolicy Bypass -File scheduler\register_dashboard.ps1
# Remove:  Unregister-ScheduledTask -TaskName PlayScoutDashboard -Confirm:$false
# No stored password, no admin run level. Log: logs\dashboard.txt
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$pyw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $PSScriptRoot "dashboard_hidden.py"
$user = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "PlayScoutDashboard" -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings -Description "PlayScout dashboard at logon (http://localhost:8501)" -Force | Out-Null
"Registered PlayScoutDashboard for $user"
