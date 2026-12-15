# Cài PlayScout trên máy mới.
# Chạy:  powershell -ExecutionPolicy Bypass -File setup.ps1
# Chạy lại nhiều lần được: không ghi đè dữ liệu hay .env đã có.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = ".venv\Scripts\python.exe"

if (-not (Test-Path $py)) {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw "Chưa có Python. Cài Python 3.10 trở lên tại https://www.python.org (tích 'Add python.exe to PATH') rồi chạy lại."
    }
    Write-Host "1/3 Tạo môi trường Python..."
    python -m venv .venv
    if ($LASTEXITCODE) { throw "Không tạo được .venv" }
}
Write-Host "2/3 Cài thư viện (vài phút)..."
& $py -m pip install -q --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE) { throw "Cài thư viện lỗi" }

Write-Host "3/3 Dữ liệu..."
if (Test-Path "data\playscout.db") {
    Write-Host "    Đã có dữ liệu, giữ nguyên."
} else {
    $zip = @("playscout-data.zip", (Join-Path $env:USERPROFILE "Downloads\playscout-data.zip")) |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($zip) {
        Expand-Archive -Path $zip -DestinationPath . -Force
        Write-Host "    Đã giải nén dữ liệu từ $zip"
    } else {
        Write-Warning "Chưa thấy playscout-data.zip. Tải ở https://github.com/Dat05203/playscout/releases về thư mục này rồi chạy lại setup.ps1."
    }
}
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Write-Host "Xong. Nháy đúp run_dashboard.cmd để mở http://localhost:8501"
