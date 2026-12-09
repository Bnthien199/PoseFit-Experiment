# PoseFit H30 - Windows installer (creates desktop\.venv and the vendored Qt folder).
# Requires Python 3.11.9 (64-bit) available as "py -3.11", and Internet access for pip.
# Nothing in the H30 source/model is modified; the script fails instead of bypassing checks.
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$venv = Join-Path $here '.venv'
$py = Join-Path $venv 'Scripts\python.exe'
$release = Join-Path $here 'runs\posefit_09g7_release_v1'
$deps = Join-Path $release 'deps'
$overlay = Join-Path $here 'vendor\pip_generated\deps'

function Invoke-Checked([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $exe $($arguments -join ' ')" }
}

Write-Host '[1/5] Checking Python 3.11.9 ...'
$version = (& py -3.11 -c "import platform,struct;print(platform.python_version(),struct.calcsize('P')*8)")
if ($LASTEXITCODE -ne 0) { throw 'Python launcher "py -3.11" not found. Install Python 3.11.9 (64-bit) first.' }
if ($version.Trim() -ne '3.11.9 64') { throw "H30 requires Python 3.11.9 64-bit; found: $version" }

Write-Host '[2/5] Creating desktop\.venv ...'
if (-not (Test-Path -LiteralPath $py)) { Invoke-Checked 'py' @('-3.11', '-m', 'venv', $venv) }

Write-Host '[3/5] Installing scientific dependencies (exact pins) ...'
Invoke-Checked $py @('-m', 'pip', 'install', '--disable-pip-version-check',
    '-r', (Join-Path $here '..\requirements.txt'),
    '-c', (Join-Path $here 'requirements-lock-windows.txt'))

Write-Host '[4/5] Installing vendored Qt (PySide6-Essentials/shiboken6 6.8.3, hash-pinned) ...'
if (-not (Test-Path -LiteralPath $deps)) {
    Invoke-Checked $py @('-m', 'pip', 'install', '--disable-pip-version-check', '--no-deps', '--no-compile',
        '--require-hashes', '--only-binary=:all:', '--target', $deps,
        '-r', (Join-Path $here 'requirements-qt-vendor.txt'))
    # pip generates console launchers and install metadata that embed local paths.
    # The original H30 vendor manifest pins those exact bytes, so restore the originals.
    Copy-Item -Path (Join-Path $overlay '*') -Destination $deps -Recurse -Force
} else {
    Write-Host '      deps already exists - verifying only.'
}

Write-Host '[5/5] Verifying release files and running the H30 preflight ...'
Invoke-Checked $py @('-B', (Join-Path $here 'tools\verify_release.py'), '--deps')
$env:PYTHONDONTWRITEBYTECODE = '1'; $env:PYTHONUTF8 = '1'
Invoke-Checked $py @('-B', (Join-Path $here 'runs\posefit_experiment_09h30_final_application_acceptance_v1\launch.py'), '--preflight-only')
Write-Host 'PoseFit H30 installed. Start the application with desktop\PoseFit.cmd'
