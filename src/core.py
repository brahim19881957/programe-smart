# -*- coding: utf-8 -*-
"""Smart Video Downloader Pro - core engine (no GUI dependencies).

Uses yt-dlp as download engine and FFmpeg for merging/conversion.
No API keys, no DRM circumvention, no telemetry.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field, asdict
from pathlib import Path
from urllib.parse import urlparse

APP_NAME = "Smart Video Downloader Pro"
APP_VERSION = "1.0"
DEVELOPER = "الأستاذ إبراهيم الخليل"

PLATFORMS = [
    ("youtube", "YouTube", ("youtube.com", "youtu.be", "youtube-nocookie.com")),
    ("facebook", "Facebook", ("facebook.com", "fb.watch", "fb.com")),
    ("instagram", "Instagram", ("instagram.com",)),
    ("tiktok", "TikTok", ("tiktok.com",)),
    ("x", "X (Twitter)", ("x.com", "twitter.com")),
    ("vimeo", "Vimeo", ("vimeo.com",)),
    ("dailymotion", "Dailymotion", ("dailymotion.com", "dai.ly")),
    ("twitch", "Twitch", ("twitch.tv",)),
    ("soundcloud", "SoundCloud", ("soundcloud.com",)),
    ("reddit", "Reddit", ("reddit.com",)),
    ("telegram", "Telegram", ("t.me", "telegram.org")),
]


def detect_platform(url):
    """Return (key, display name) for known platforms, else generic."""
    try:
        host = (urlparse(url.strip()).hostname or "").lower()
    except Exception:
        host = ""
    for key, name, domains in PLATFORMS:
        if any(host == d or host.endswith("." + d) for d in domains):
            return key, name
    return "generic", "موقع متوافق مع yt-dlp"


def is_valid_url(url):
    try:
        p = urlparse(url.strip())
        return p.scheme in ("http", "https") and bool(p.netloc)
    except Exception:
        return False


def app_data_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home())
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    d = Path(base) / "SmartVideoDownloader"
    d.mkdir(parents=True, exist_ok=True)
    return d


def resource_path(*parts):
    """Path inside PyInstaller bundle or next to the sources."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base).joinpath(*parts)
    return Path(__file__).resolve().parent.parent.joinpath(*parts)


def find_ffmpeg():
    """Locate bundled ffmpeg/ffprobe first, then system PATH."""
    exe = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
    probe = "ffprobe.exe" if sys.platform.startswith("win") else "ffprobe"
    for cand in (resource_path("bin", exe), resource_path(exe),
                 app_data_dir() / "bin" / exe):
        if cand.is_file():
            return str(cand.parent)
    found = shutil.which("ffmpeg")
    if found and shutil.which("ffprobe"):
        return str(Path(found).parent)
    return None


def external_ytdlp():
    """Standalone yt-dlp binary downloaded by the in-app updater, if any."""
    exe = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
    p = app_data_dir() / "bin" / exe
    return str(p) if p.is_file() else None


def human_size(n):
    if not n:
        return "—"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} TB"


def human_speed(n):
    return human_size(n) + "/ث" if n else "—"


def human_eta(sec):
    if sec is None:
        return "—"
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def human_duration(sec):
    if not sec:
        return "—"
    return human_eta(sec)


ERROR_MAP = [
    (r"private video|this video is private", "هذا الفيديو خاص ولا يمكن تحميله."),
    (r"sign in to confirm your age|age.restricted", "المحتوى مقيد بالعمر ويتطلب تسجيل الدخول في الموقع الأصلي."),
    (r"login required|log in|authentication", "هذا المحتوى يتطلب تسجيل الدخول في الموقع الأصلي."),
    (r"drm|protected", "المحتوى محمي بنظام DRM ولا يدعم البرنامج تجاوز الحماية."),
    (r"video unavailable|not available|removed", "الفيديو غير متاح أو تم حذفه من المصدر."),
    (r"unsupported url", "هذا الرابط غير مدعوم من محرك yt-dlp."),
    (r"unable to extract|no video formats", "تعذر استخراج الفيديو من هذه الصفحة، جرّب تحديث yt-dlp."),
    (r"timed out|timeout|connection|network|getaddrinfo|temporary failure",
     "مشكلة في الاتصال بالإنترنت، تحقق من الشبكة وحاول مجددًا."),
    (r"403|forbidden", "رفض الموقع الطلب (403)، قد يكون المحتوى محميًا أو مقيدًا جغرافيًا."),
    (r"404|not found", "الرابط غير موجود (404)."),
    (r"429|too many requests|rate.limit", "الموقع حدّ من الطلبات مؤقتًا، انتظر قليلًا ثم حاول."),
    (r"ffmpeg", "حدثت مشكلة في FFmpeg أثناء الدمج أو التحويل."),
    (r"no space|disk full", "لا توجد مساحة كافية على القرص."),
    (r"permission", "لا توجد صلاحية للكتابة في مجلد الحفظ، اختر مجلدًا آخر."),
]


def friendly_error(exc):
    msg = str(exc)
    low = msg.lower()
    for pattern, arabic in ERROR_MAP:
        if re.search(pattern, low):
            return arabic
    # strip yt-dlp boilerplate
    msg = re.sub(r"^ERROR:\s*", "", msg).strip()
    return "تعذر إتمام العملية: " + (msg[:300] if msg else "خطأ غير معروف")


@dataclass
class MediaInfo:
    url: str
    title: str = ""
    duration: float = 0
    thumbnail: str = ""
    uploader: str = ""
    platform: str = ""
    heights: list = field(default_factory=list)   # available video heights
    is_playlist: bool = False
    entries: list = field(default_factory=list)   # [{url,title,duration}]
    webpage_url: str = ""


def _base_opts():
    opts = {
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 5,
        "windowsfilenames": True,
        "restrictfilenames": False,
    }
    ff = find_ffmpeg()
    if ff:
        opts["ffmpeg_location"] = ff
    return opts


def analyze(url, playlist=True):
    """Extract metadata without downloading. Returns MediaInfo."""
    import yt_dlp
    if not is_valid_url(url):
        raise ValueError("أدخل رابطًا صالحًا يبدأ بـ http أو https")
    _, platform = detect_platform(url)
    opts = _base_opts()
    opts.update({"skip_download": True, "extract_flat": "in_playlist" if playlist else False,
                 "noplaylist": not playlist})
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if info is None:
        raise ValueError("تعذر تحليل الرابط")
    entries = info.get("entries")
    if entries is not None:
        items = []
        for e in entries:
            if not e:
                continue
            eurl = e.get("url") or e.get("webpage_url") or ""
            if e.get("ie_key") and e.get("id") and not eurl.startswith("http"):
                eurl = e.get("webpage_url") or eurl
            if eurl:
                items.append({"url": eurl, "title": e.get("title") or "بدون عنوان",
                              "duration": e.get("duration") or 0})
        return MediaInfo(url=url, title=info.get("title") or "قائمة تشغيل",
                         platform=platform, is_playlist=True, entries=items,
                         thumbnail=info.get("thumbnail") or "",
                         uploader=info.get("uploader") or "")
    heights = sorted({f.get("height") for f in info.get("formats") or []
                      if f.get("height") and f.get("vcodec") not in (None, "none")},
                     reverse=True)
    return MediaInfo(
        url=url, title=info.get("title") or "بدون عنوان",
        duration=info.get("duration") or 0,
        thumbnail=info.get("thumbnail") or "",
        uploader=info.get("uploader") or info.get("channel") or "",
        platform=platform, heights=heights,
        webpage_url=info.get("webpage_url") or url)


def format_selector(height, fmt):
    """yt-dlp format string for requested height (0 = best) and container."""
    limit = f"[height<={height}]" if height else ""
    if fmt == "MP3":
        return "bestaudio/best"
    if fmt == "MP4":
        return (f"bv*{limit}[ext=mp4]+ba[ext=m4a]/bv*{limit}+ba/"
                f"b{limit}[ext=mp4]/b{limit}/best")
    if fmt == "WEBM":
        return f"bv*{limit}[ext=webm]+ba[ext=webm]/bv*{limit}+ba/b{limit}/best"
    return f"bv*{limit}+ba/b{limit}/best"  # MKV keeps best streams


class DownloadCancelled(Exception):
    pass


@dataclass
class DownloadTask:
    url: str
    title: str = ""
    height: int = 0            # 0 = best available
    fmt: str = "MP4"           # MP4 / MKV / WEBM / MP3
    folder: str = ""
    status: str = "في الانتظار"  # waiting/downloading/paused/done/error (Arabic UI text)
    percent: float = 0.0
    speed: float = 0.0
    eta: float = None
    size: float = 0.0
    filepath: str = ""
    error: str = ""
    platform: str = ""
    created: float = field(default_factory=time.time)

    def to_history(self):
        d = asdict(self)
        d.pop("speed", None); d.pop("eta", None)
        return d


def download(task, progress_cb=None, cancel_flag=None):
    """Download one task. progress_cb(task) called on updates.

    cancel_flag: callable returning True to pause/abort; partial files are
    kept (continuedl) so resuming the same task continues where possible.
    Returns final file path.
    """
    ext_bin = external_ytdlp()
    if ext_bin:
        return _download_subprocess(task, ext_bin, progress_cb, cancel_flag)
    return _download_module(task, progress_cb, cancel_flag)


def _download_module(task, progress_cb, cancel_flag):
    import yt_dlp
    Path(task.folder).mkdir(parents=True, exist_ok=True)
    state = {"file": ""}

    def hook(d):
        if cancel_flag and cancel_flag():
            raise DownloadCancelled()
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            task.percent = (100.0 * done / total) if total else 0.0
            task.speed = d.get("speed") or 0
            task.eta = d.get("eta")
            task.size = total
            if progress_cb:
                progress_cb(task)
        elif d["status"] == "finished":
            state["file"] = d.get("filename") or state["file"]
            task.percent = 100.0
            if progress_cb:
                progress_cb(task)

    opts = _base_opts()
    opts.update({
        "format": format_selector(task.height, task.fmt),
        "outtmpl": os.path.join(task.folder, "%(title).150s [%(id)s].%(ext)s"),
        "noplaylist": True,
        "continuedl": True,
        "progress_hooks": [hook],
        "postprocessor_hooks": [lambda d: None],
    })
    if task.fmt == "MP3":
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio", "preferredcodec": "mp3",
            "preferredquality": "192"}]
    else:
        opts["merge_output_format"] = task.fmt.lower()
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(task.url, download=True)
        if info:
            task.title = task.title or info.get("title") or task.title
            req = info.get("requested_downloads") or []
            if req and req[0].get("filepath"):
                state["file"] = req[0]["filepath"]
    fp = state["file"]
    if task.fmt == "MP3" and fp and not fp.lower().endswith(".mp3"):
        cand = str(Path(fp).with_suffix(".mp3"))
        if Path(cand).is_file():
            fp = cand
    task.filepath = fp
    task.percent = 100.0
    return fp


_PROGRESS_RE = re.compile(
    r"\[download\]\s+([\d.]+)% of ~?\s*([\d.]+)(KiB|MiB|GiB|B)"
    r"(?: at\s+([\d.]+)(KiB|MiB|GiB|B)/s)?(?: ETA\s+([\d:]+))?")
_UNIT = {"B": 1, "KiB": 1024, "MiB": 1024 ** 2, "GiB": 1024 ** 3}


def _download_subprocess(task, binary, progress_cb, cancel_flag):
    """Download via standalone yt-dlp binary (installed by in-app updater)."""
    Path(task.folder).mkdir(parents=True, exist_ok=True)
    cmd = [binary, "--newline", "--no-playlist", "--continue",
           "-f", format_selector(task.height, task.fmt),
           "-o", os.path.join(task.folder, "%(title).150s [%(id)s].%(ext)s"),
           "--print", "after_move:filepath"]
    ff = find_ffmpeg()
    if ff:
        cmd += ["--ffmpeg-location", ff]
    if task.fmt == "MP3":
        cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "192K"]
    else:
        cmd += ["--merge-output-format", task.fmt.lower()]
    cmd.append(task.url)
    flags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace",
                            creationflags=flags)
    filepath, last = "", ""
    for line in proc.stdout:
        last = line.strip()
        if cancel_flag and cancel_flag():
            proc.terminate()
            raise DownloadCancelled()
        m = _PROGRESS_RE.search(line)
        if m:
            task.percent = float(m.group(1))
            task.size = float(m.group(2)) * _UNIT[m.group(3)]
            task.speed = float(m.group(4)) * _UNIT[m.group(5)] if m.group(4) else 0
            if m.group(6):
                parts = [int(x) for x in m.group(6).split(":")]
                task.eta = sum(p * 60 ** i for i, p in enumerate(reversed(parts)))
            if progress_cb:
                progress_cb(task)
        elif os.path.isabs(last) and Path(last).suffix:
            filepath = last
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(last or "فشل التحميل")
    task.filepath = filepath
    task.percent = 100.0
    return filepath


# ---------------------------------------------------------------- history ---
class JsonStore:
    def __init__(self, filename, default):
        self.path = app_data_dir() / filename
        self.default = default
        self.data = self._load()

    def _load(self):
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return json.loads(json.dumps(self.default))

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
        except Exception:
            pass


# ------------------------------------------------------------- yt-dlp update
def ytdlp_version():
    try:
        import yt_dlp
        return yt_dlp.version.__version__
    except Exception:
        return "غير معروف"


def latest_ytdlp_version():
    req = urllib.request.Request(
        "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest",
        headers={"User-Agent": "SmartVideoDownloader"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["tag_name"]


def update_ytdlp(progress_cb=None):
    """Update the engine.

    Source installs: pip upgrade. Frozen EXE: download the official
    standalone yt-dlp binary into the app-data folder; downloads then use it.
    Returns a human-readable Arabic result.
    """
    if not getattr(sys, "frozen", False):
        flags = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                              creationflags=flags)
        return "تم تحديث yt-dlp عبر pip، أعد تشغيل البرنامج لتفعيل النسخة الجديدة."
    name = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
    url = f"https://github.com/yt-dlp/yt-dlp/releases/latest/download/{name}"
    dest_dir = app_data_dir() / "bin"
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest_dir / (name + ".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": "SmartVideoDownloader"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress_cb and total:
                progress_cb(100.0 * done / total)
    tmp.replace(dest_dir / name)
    if not sys.platform.startswith("win"):
        os.chmod(dest_dir / name, 0o755)
    return "تم تنزيل أحدث محرك yt-dlp وسيُستخدم في التحميلات القادمة مباشرة."
