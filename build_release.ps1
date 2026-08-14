$ErrorActionPreference = "Stop"

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$runtimeArchive = Join-Path $projectDir "vendor\flet-windows.zip"
$runtimeSha256 = "DED43763D47DEBD4474C6580ECBAFDD745E7EB916D71D96E617FE655EDFB37AC"
if (-not (Test-Path -LiteralPath $runtimeArchive)) {
    throw "Bundled Flet Windows runtime was not found: $runtimeArchive"
}
if ((Get-FileHash -LiteralPath $runtimeArchive -Algorithm SHA256).Hash -ne $runtimeSha256) {
    throw "Bundled Flet Windows runtime failed its SHA-256 integrity check."
}
$runtimeExtractDir = Join-Path ([System.IO.Path]::GetTempPath()) (
    "zenflow-flet-" + [Guid]::NewGuid().ToString("N")
)

$fletCommand = Get-Command flet -ErrorAction SilentlyContinue
if ($fletCommand) {
    $flet = $fletCommand.Source
} else {
    $scriptsDir = & python -c "import sysconfig; print(sysconfig.get_path('scripts'))"
    if ($LASTEXITCODE -ne 0) {
        throw "Python was not found. Install the dependencies from requirements.txt first."
    }
    $flet = Join-Path $scriptsDir.Trim() "flet.exe"
    if (-not (Test-Path $flet)) {
        throw "Flet CLI was not found. Run: python -m pip install -r requirements.txt"
    }
}

$releaseDir = Join-Path $projectDir "release\v1.3.3"
$releaseName = "ZenFlow-v1.3.3-windows-x64"
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null

$previousFletViewPath = $env:FLET_VIEW_PATH
$packExitCode = $null
try {
    Expand-Archive -LiteralPath $runtimeArchive -DestinationPath $runtimeExtractDir
    $env:FLET_VIEW_PATH = $runtimeExtractDir
    & $flet pack (Join-Path $projectDir "dashboard.py") `
        --name $releaseName `
        --product-name "ZenFlow" `
        --file-description "ZenFlow local task dashboard" `
        --product-version "1.3.3" `
        --file-version "1.3.3.0" `
        --company-name "ZenFlow" `
        --add-data "$(Join-Path $projectDir 'todo_data.json'):." `
        --distpath $releaseDir `
        --yes
    $packExitCode = $LASTEXITCODE
} finally {
    $env:FLET_VIEW_PATH = $previousFletViewPath
    Remove-Item -LiteralPath $runtimeExtractDir -Recurse -Force -ErrorAction SilentlyContinue
}

if ($packExitCode -ne 0) {
    throw "Flet packaging failed with exit code $packExitCode."
}

$executable = Join-Path $releaseDir "$releaseName.exe"
if (-not (Test-Path $executable)) {
    throw "Packaging finished without creating $executable."
}

$hash = (Get-FileHash $executable -Algorithm SHA256).Hash
Set-Content `
    -LiteralPath (Join-Path $releaseDir "SHA256SUMS.txt") `
    -Value "$hash  $releaseName.exe" `
    -Encoding ascii

Write-Host "Release created: $executable"
