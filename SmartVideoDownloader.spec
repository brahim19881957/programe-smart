# PyInstaller spec - builds a single portable EXE, no console window.
import os
block_cipher = None
binaries = []
for name in ("ffmpeg.exe", "ffprobe.exe"):
    p = os.path.join("bin", name)
    if os.path.isfile(p):
        binaries.append((p, "bin"))
a = Analysis(
    ["src/main.py"],
    pathex=["src"],
    binaries=binaries,
    datas=[("assets/icon.png", "assets")],
    hiddenimports=["yt_dlp"],
    collect_all=["yt_dlp"],
    hookspath=[], runtime_hooks=[], excludes=["tkinter"],
    cipher=block_cipher, noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz, a.scripts, a.binaries, a.zipfiles, a.datas, [],
    name="SmartVideoDownloader",
    debug=False, strip=False, upx=False,
    console=False,            # no CMD window
    icon="assets/icon.ico",
)
