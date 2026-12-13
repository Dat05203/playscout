# Đăng ký Windows Task Scheduler chạy PlayScout lúc 6:00 sáng mỗi ngày.
# Chạy:   powershell -ExecutionPolicy Bypass -File scheduler\register_task.ps1
# Gỡ:     Unregister-ScheduledTask -TaskName PlayScoutDaily -Confirm:$false
$cmd = Join-Path $PSScriptRoot "run_daily.cmd"
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$cmd`""
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00am
# StartWhenAvailable: nếu 6h máy đang tắt thì chạy bù khi bật máy
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 4) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "PlayScoutDaily" -Action $action -Trigger $trigger `
    -Settings $settings -Description "PlayScout: quét Google Play mỗi sáng" -Force
Get-ScheduledTask -TaskName "PlayScoutDaily" | Select-Object TaskName, State
