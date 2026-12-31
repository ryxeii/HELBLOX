param([switch]$Versioned)
$dist='out/2.5/Final'
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:PYINSTALLER_CONFIG_DIR=Join-Path (Get-Location) '.cache/pyinstaller'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:TMP=Join-Path (Get-Location) '.cache'
$env:TEMP=$env:TMP
$python='RobloxAccountManager\.venv\Scripts\python.exe'
& $python Engine/prepare.py
if ($LASTEXITCODE) {throw 'prepare'}
& $python -m PyInstaller --log-level WARN --workpath .cache/hb-build-25 --distpath $dist Engine/HELBLOX.spec
if ($LASTEXITCODE) {throw 'publish'}
if(Test-Path Engine/admin.py){
& $python -m PyInstaller --log-level WARN --specpath .cache --workpath .cache/admin-build-25 --distpath $dist --version-file (Resolve-Path Engine/version.txt) --onefile --noconsole --name "HELBLOX Admin" --icon (Resolve-Path .cache/hb-source-25/HELBLOX.ico).Path --add-data "$((Resolve-Path .cache/hb-source-25/HELBLOX.ico).Path);." --add-data "$((Resolve-Path Oxanium.ttf).Path);." Engine/admin.py
if ($LASTEXITCODE) {throw 'admin'}
}
Copy-Item Engine/LICENSE,OFL.txt $dist
Get-FileHash $dist/*.exe | Format-List Path,Hash
Copy-Item Engine/PORTABLE.md $dist
$site=(Resolve-Path RobloxAccountManager/.venv/Lib/site-packages).Path
foreach($file in Get-ChildItem $site -Recurse -File -Include 'LICENSE*','COPYING*','NOTICE*'){
    if($file.FullName -match '[\\/]pynput-[^\\/]+\.dist-info'){continue}
    if($file.FullName -notmatch '\.dist-info\\' -or $file.Extension -in '.py','.pyc'){continue}
    $name=$file.FullName.Substring($site.Length+1)
    $dest=Join-Path "$dist/notices" $name
    New-Item -ItemType Directory -Force -Path (Split-Path $dest -Parent) | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $dest
}
$pyhome=(& $python -c "import sys; print(sys.base_prefix)")
if(Test-Path (Join-Path $pyhome 'LICENSE.txt')){Copy-Item (Join-Path $pyhome 'LICENSE.txt') "$dist/notices/Python-LICENSE.txt"}
