# Local Windows build (PowerShell): portable EXE + Setup.exe
$ErrorActionPreference = "Stop"
python -m pip install -U -r requirements-build.txt
if (-not (Test-Path "bin\ffmpeg.exe")) {
  Write-Host "Downloading FFmpeg essentials build..."
  Invoke-WebRequest "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" -OutFile ffmpeg.zip
  Expand-Archive ffmpeg.zip -DestinationPath ffmpeg_tmp -Force
  New-Item -ItemType Directory -Force bin | Out-Null
  Copy-Item (Get-ChildItem ffmpeg_tmp -Recurse -Filter ffmpeg.exe).FullName bin\
  Copy-Item (Get-ChildItem ffmpeg_tmp -Recurse -Filter ffprobe.exe).FullName bin\
}
python -m PyInstaller --noconfirm --clean SmartVideoDownloader.spec
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) { & $iscc installer.iss } else { Write-Warning "Inno Setup not found - portable EXE only" }
Write-Host "Done: dist\SmartVideoDownloader.exe (+ SmartVideoDownloader_Setup.exe)"
