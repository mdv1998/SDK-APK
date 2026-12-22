$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

Write-Host '=== SDK APK Analyzer ===' -ForegroundColor Cyan

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Host 'Python не найден. Установи Python 3.10+ и добавь его в PATH.' -ForegroundColor Red
    exit 1
}

$db = Join-Path $PSScriptRoot 'sdk_database.json'
if (-not (Test-Path $db)) {
    Write-Host 'Не найдена JSON-база SDK.' -ForegroundColor Red
    exit 1
}

New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'apk') | Out-Null
New-Item -ItemType Directory -Force (Join-Path $PSScriptRoot 'results') | Out-Null

$apks = @(Get-ChildItem (Join-Path $PSScriptRoot 'apk') -File -Filter '*.apk')
if ($apks.Count -eq 0) {
    Write-Host 'В папке apk пока нет файлов .apk.' -ForegroundColor Yellow
    Write-Host ('Положи настоящие APK в: ' + (Join-Path $PSScriptRoot 'apk'))
    exit 2
}

Write-Host "Найдено APK: $($apks.Count)" -ForegroundColor Green
Get-FileHash $apks.FullName -Algorithm SHA256 |
    Select-Object @{Name='File';Expression={Split-Path $_.Path -Leaf}}, Hash |
    Export-Csv (Join-Path $PSScriptRoot 'results\sha256.csv') -NoTypeInformation -Encoding UTF8

& python (Join-Path $PSScriptRoot 'analyze_apks.py')
$analysisExitCode = $LASTEXITCODE
if ($analysisExitCode -ne 0) {
    Write-Host 'Анализатор завершился с ошибкой. Смотри сообщение выше.' -ForegroundColor Red
    exit $analysisExitCode
}
Write-Host 'Готово. Отчёты и SHA-256 находятся в папке results.' -ForegroundColor Green
