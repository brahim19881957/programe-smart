# -*- coding: utf-8 -*-
"""Smoke test: platform detection, analyze, real download, MP3, errors.
Uses a small CC0 sample video. Run: python tests/smoke_test.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import core  # noqa: E402

SAMPLE = "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"


def main():
    # platform detection
    assert core.detect_platform("https://www.youtube.com/watch?v=x")[0] == "youtube"
    assert core.detect_platform("https://www.tiktok.com/@a/video/1")[0] == "tiktok"
    assert core.detect_platform("https://x.com/a/status/1")[0] == "x"
    assert core.detect_platform("https://fb.watch/abc")[0] == "facebook"
    print("platform detection: OK")

    assert core.find_ffmpeg(), "ffmpeg not found"
    print("ffmpeg:", core.find_ffmpeg())

    info = core.analyze(SAMPLE)
    print("analyze:", info.title, "| duration:", info.duration,
          "| heights:", info.heights)
    assert info.title

    with tempfile.TemporaryDirectory() as tmp:
        task = core.DownloadTask(url=SAMPLE, title=info.title, height=0,
                                 fmt="MP4", folder=tmp, platform=info.platform)
        seen = []
        path = core.download(task, progress_cb=lambda t: seen.append(t.percent))
        size = Path(path).stat().st_size
        print(f"download MP4: {path} ({size} bytes, progress events={len(seen)})")
        assert size > 10000 and task.percent == 100

        task2 = core.DownloadTask(url=SAMPLE, title=info.title, height=0,
                                  fmt="MP3", folder=tmp, platform=info.platform)
        path2 = core.download(task2)
        size2 = Path(path2).stat().st_size
        print(f"extract MP3: {path2} ({size2} bytes)")
        assert path2.lower().endswith(".mp3") and size2 > 1000

    # error handling
    try:
        core.analyze("not a url")
        raise AssertionError("should have raised")
    except ValueError as e:
        print("invalid URL error (Arabic):", e)
    try:
        core.analyze("https://example.com/no-video-here-404")
        print("unsupported page: no exception (extractor returned something)")
    except Exception as e:
        print("unsupported page error (Arabic):", core.friendly_error(e))
    print("ALL SMOKE TESTS PASSED")


if __name__ == "__main__":
    main()
