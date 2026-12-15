# Sets up Screen Translate in this folder: Python packages, the translation engine and model, a desktop shortcut.
# Run it from this folder with:  powershell -ExecutionPolicy Bypass -File install.ps1
# Safe to run again: files already downloaded and checked are kept.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

# Pinned downloads, each checked against its published SHA-256 before use.
$Engine = @{
    Url = 'https://github.com/ggml-org/llama.cpp/releases/download/b13269/llama-b13269-bin-win-vulkan-x64.zip'
    Sha = '54d8616d3d0578d1244d015a2a8c3402da8acff10c6e5be25f439ba4f4ff48d9'
}
$Model = @{
    Url = 'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/Hy-MT3-1.8B-Q4_K_M.gguf'
    Sha = 'bae6e591103654ff43ef0de7d1492f6e6df1f955505f6bb2cc52e86fc399a942'
}
$ModelLicense = 'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/LICENSE.txt'

function Get-Checked($Url, $Path, $Sha) {
    if ((Test-Path $Path) -and (Get-FileHash $Path -Algorithm SHA256).Hash -eq $Sha) { return }
    Write-Host "Downloading $(Split-Path $Url -Leaf) ..."
    & curl.exe -L --fail --progress-bar -o "$Path.part" $Url
    if ($LASTEXITCODE -ne 0) { throw "Download failed: $Url" }
    if ((Get-FileHash "$Path.part" -Algorithm SHA256).Hash -ne $Sha) {
        Remove-Item "$Path.part"
        throw "The download of $Url did not match its expected checksum, so it was deleted. Try again later."
    }
    Move-Item -Force "$Path.part" $Path
}

# 1. Python 3.12, 64-bit: the text reader (rapidocr-onnxruntime) supports nothing newer, NumPy nothing older.
$need = 'Screen Translate needs 64-bit Python 3.12. Install it from https://www.python.org/downloads/ (other versions can stay installed) and run this again.'
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw $need }
$version = try { & py -3.12 -c "import struct; print(struct.calcsize('P') == 8)" 2>$null } catch { '' }
if ($version -ne 'True') { throw $need }

# 2. Python packages, in a private environment in this folder
if (-not (Test-Path .venv\Scripts\python.exe)) { & py -3.12 -m venv .venv }
& .venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Installing the Python packages failed.' }

# 3. Translation engine (llama.cpp) and model (Tencent Hy-MT3 1.8B)
New-Item -ItemType Directory -Force hymt | Out-Null
Get-Checked $Engine.Url 'hymt\engine.zip' $Engine.Sha
# The engine folder records which zip it was unzipped from, so a newly pinned engine or an unfinished unzip is
# redone. It is unzipped beside the old one and swapped in whole, so the running app's engine is never half-deleted.
$from = 'hymt\engine\unzipped-from.txt'
if (-not (Test-Path $from) -or (Get-Content $from) -ne $Engine.Sha) {
    Remove-Item -Recurse -Force hymt\engine.new, hymt\engine.old -ErrorAction SilentlyContinue
    Expand-Archive hymt\engine.zip hymt\engine.new
    Set-Content hymt\engine.new\unzipped-from.txt $Engine.Sha
    if (Test-Path hymt\engine) {
        try { Rename-Item hymt\engine engine.old }  # fails as a whole while the app has engine files open
        catch { throw 'Could not replace the old engine. Close Screen Translate, then run this again.' }
    }
    Rename-Item hymt\engine.new engine
    Remove-Item -Recurse -Force hymt\engine.old -ErrorAction SilentlyContinue
}
Get-Checked $Model.Url 'hymt\model.gguf' $Model.Sha
if (-not (Test-Path hymt\LICENSE.txt)) { & curl.exe -sL --fail -o hymt\LICENSE.txt $ModelLicense }

# 4. Desktop shortcut
$shortcut = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Screen Translate.lnk'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
$link.TargetPath = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$link.Arguments = 'screen_translate.py'
$link.WorkingDirectory = $PSScriptRoot
$link.IconLocation = Join-Path $PSScriptRoot 'logo.ico'
$link.Save()

Write-Host ''
Write-Host 'Done. Start Screen Translate from the shortcut on your desktop.'
