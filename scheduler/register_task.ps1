# Đăng ký Windows Task Scheduler chạy PlayScout lúc 6:00 sáng mỗi ngày, cho tài khoản đang đăng nhập.
# Chạy:   powershell -ExecutionPolicy Bypass -File scheduler\register_task.ps1
# Gỡ:     Unregister-ScheduledTask -TaskName PlayScoutDaily -Confirm:$false
# - Chỉ chạy khi tài khoản này đã đăng nhập Windows (không lưu mật khẩu, không cần quyền quản trị).
# - Không đánh thức máy; nếu 6:00 máy tắt/ngủ thì chạy bù khi máy bật lại (StartWhenAvailable).
# - Chạy ngầm bằng pythonw.exe, không mở cửa sổ; log ở logs\scheduler.txt.
$root = Split-Path $PSScriptRoot -Parent
$pyw = Join-Path $root ".venv\Scripts\pythonw.exe"
$script = Join-Path $PSScriptRoot "run_hidden.py"
$action = New-ScheduledTaskAction -Execute $pyw -Argument "`"$script`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Daily -At 6:00am
$user = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 4) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "PlayScoutDaily" -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings -Description "PlayScout: quét Google Play mỗi sáng 6:00" -Force | Out-Null
Get-ScheduledTask -TaskName "PlayScoutDaily" | Select-Object TaskName, State,
    @{n = "User"; e = { $_.Principal.UserId } }, @{n = "Next"; e = { (Get-ScheduledTaskInfo $_).NextRunTime } }
