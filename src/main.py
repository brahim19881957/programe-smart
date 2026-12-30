# -*- coding: utf-8 -*-
"""Smart Video Downloader Pro V1.0 - Arabic RTL desktop GUI (PySide6).

Developer: الأستاذ إبراهيم الخليل
Downloads only content the user is authorized to save; no DRM bypass.
"""
import os
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt, QThread, Signal, QSize
from PySide6.QtGui import QIcon, QPixmap, QAction, QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QFileDialog, QMessageBox, QTabWidget,
    QSpinBox, QCheckBox, QMenu, QStatusBar, QToolBar, QFrame, QAbstractItemView,
)

import core
from core import DownloadTask, JsonStore

QUALITY_LABELS = {0: "أفضل جودة متاحة", 2160: "2160p (4K)", 1440: "1440p (2K)",
                  1080: "1080p (Full HD)", 720: "720p (HD)", 480: "480p",
                  360: "360p", 240: "240p", 144: "144p"}

DARK = """
QWidget{background:#0f172a;color:#e2e8f0;font-family:'Segoe UI',Tahoma;font-size:13px}
QLineEdit,QComboBox,QSpinBox{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:7px}
QPushButton{background:#2563eb;color:white;border:none;border-radius:8px;padding:8px 16px;font-weight:bold}
QPushButton:hover{background:#1d4ed8} QPushButton:disabled{background:#475569}
QPushButton#accent{background:#059669} QPushButton#accent:hover{background:#047857}
QPushButton#ghost{background:#1e293b;border:1px solid #334155;color:#e2e8f0}
QTableWidget{background:#111c33;gridline-color:#26334d;border:1px solid #26334d;border-radius:8px}
QHeaderView::section{background:#1e3a5f;color:#fff;padding:6px;border:none;font-weight:bold}
QTabWidget::pane{border:1px solid #26334d;border-radius:8px}
QTabBar::tab{background:#1e293b;padding:8px 18px;border-radius:6px;margin:2px}
QTabBar::tab:selected{background:#2563eb;color:white}
QProgressBar{border:1px solid #334155;border-radius:6px;text-align:center;background:#1e293b}
QProgressBar::chunk{background:#22c55e;border-radius:5px}
QFrame#card{background:#16233d;border:1px solid #26334d;border-radius:12px}
QLabel#title{font-size:22px;font-weight:bold;color:#60a5fa}
QLabel#muted{color:#94a3b8}
"""
LIGHT = """
QWidget{background:#f1f5f9;color:#0f172a;font-family:'Segoe UI',Tahoma;font-size:13px}
QLineEdit,QComboBox,QSpinBox{background:white;border:1px solid #cbd5e1;border-radius:8px;padding:7px}
QPushButton{background:#2563eb;color:white;border:none;border-radius:8px;padding:8px 16px;font-weight:bold}
QPushButton:hover{background:#1d4ed8} QPushButton:disabled{background:#94a3b8}
QPushButton#accent{background:#059669} QPushButton#accent:hover{background:#047857}
QPushButton#ghost{background:white;border:1px solid #cbd5e1;color:#0f172a}
QTableWidget{background:white;gridline-color:#e2e8f0;border:1px solid #e2e8f0;border-radius:8px}
QHeaderView::section{background:#2563eb;color:white;padding:6px;border:none;font-weight:bold}
QTabWidget::pane{border:1px solid #e2e8f0;border-radius:8px}
QTabBar::tab{background:#e2e8f0;padding:8px 18px;border-radius:6px;margin:2px}
QTabBar::tab:selected{background:#2563eb;color:white}
QProgressBar{border:1px solid #cbd5e1;border-radius:6px;text-align:center;background:white}
QProgressBar::chunk{background:#22c55e;border-radius:5px}
QFrame#card{background:white;border:1px solid #e2e8f0;border-radius:12px}
QLabel#title{font-size:22px;font-weight:bold;color:#1d4ed8}
QLabel#muted{color:#64748b}
"""


class AnalyzeWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            self.done.emit(core.analyze(self.url))
        except Exception as e:
            self.failed.emit(core.friendly_error(e))


class DownloadWorker(QThread):
    updated = Signal(object)
    finished_task = Signal(object)

    def __init__(self, task):
        super().__init__()
        self.task = task
        self.cancelled = False

    def run(self):
        t = self.task
        t.status = "جارٍ التحميل"
        self.updated.emit(t)
        try:
            core.download(t, progress_cb=lambda _: self.updated.emit(t),
                          cancel_flag=lambda: self.cancelled)
            t.status = "مكتمل"
            t.speed = 0
        except core.DownloadCancelled:
            t.status = "متوقف مؤقتًا"
            t.speed = 0
        except Exception as e:
            t.status = "خطأ"
            t.error = core.friendly_error(e)
            t.speed = 0
        self.updated.emit(t)
        self.finished_task.emit(t)


class UpdateWorker(QThread):
    done = Signal(str)
    failed = Signal(str)

    def run(self):
        try:
            latest = core.latest_ytdlp_version()
            self.done.emit(core.update_ytdlp() + f"\nأحدث إصدار: {latest}")
        except Exception as e:
            self.failed.emit(core.friendly_error(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{core.APP_NAME} V{core.APP_VERSION}")
        self.resize(1080, 720)
        self.setMinimumSize(860, 560)
        self.setLayoutDirection(Qt.RightToLeft)
        icon = core.resource_path("assets", "icon.png")
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))

        self.settings = JsonStore("settings.json", {
            "folder": str(Path.home() / "Downloads"), "theme": "dark",
            "parallel": 3, "quality": 1080, "format": "MP4"})
        self.history = JsonStore("history.json", [])
        self.tasks = []          # DownloadTask list (queue tab)
        self.workers = {}        # id(task) -> DownloadWorker
        self.current_info = None
        self.analyze_worker = None

        self._build_ui()
        self._apply_theme(self.settings.data.get("theme", "dark"))
        self._refresh_history()
        self.statusBar().showMessage(
            f"جاهز | محرك yt-dlp {core.ytdlp_version()} | "
            f"{'FFmpeg مدمج' if core.find_ffmpeg() else 'FFmpeg غير موجود!'}")

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(10)

        header = QHBoxLayout()
        logo = QLabel()
        icon = core.resource_path("assets", "icon.png")
        if icon.is_file():
            logo.setPixmap(QPixmap(str(icon)).scaled(
                52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        titles = QVBoxLayout()
        t = QLabel("Smart Video Downloader Pro")
        t.setObjectName("title")
        sub = QLabel(f"محمّل الفيديو والصوت الذكي V{core.APP_VERSION} — {core.DEVELOPER}")
        sub.setObjectName("muted")
        titles.addWidget(t); titles.addWidget(sub)
        header.addWidget(logo); header.addLayout(titles); header.addStretch()
        self.theme_btn = QPushButton("☀ الوضع النهاري")
        self.theme_btn.setObjectName("ghost")
        self.theme_btn.clicked.connect(self._toggle_theme)
        header.addWidget(self.theme_btn)
        root.addLayout(header)

        # URL card
        card = QFrame(); card.setObjectName("card")
        cl = QVBoxLayout(card)
        url_row = QHBoxLayout()
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText(
            "الصق رابط الفيديو هنا (YouTube, Facebook, Instagram, TikTok, X, Vimeo, Dailymotion...)")
        self.url_edit.setLayoutDirection(Qt.LeftToRight)
        self.url_edit.textChanged.connect(self._on_url_changed)
        self.url_edit.returnPressed.connect(self._analyze)
        paste_btn = QPushButton("لصق")
        paste_btn.setObjectName("ghost")
        paste_btn.clicked.connect(self._paste)
        self.analyze_btn = QPushButton("تحليل الرابط")
        self.analyze_btn.clicked.connect(self._analyze)
        url_row.addWidget(self.url_edit, 1)
        url_row.addWidget(paste_btn)
        url_row.addWidget(self.analyze_btn)
        cl.addLayout(url_row)
        self.platform_lbl = QLabel("المنصة: —")
        self.platform_lbl.setObjectName("muted")
        cl.addWidget(self.platform_lbl)

        info_row = QHBoxLayout()
        self.thumb_lbl = QLabel()
        self.thumb_lbl.setFixedSize(168, 96)
        self.thumb_lbl.setAlignment(Qt.AlignCenter)
        self.thumb_lbl.setText("الصورة المصغرة")
        info_col = QVBoxLayout()
        self.title_lbl = QLabel("لم يتم تحليل رابط بعد")
        self.title_lbl.setWordWrap(True)
        self.title_lbl.setStyleSheet("font-weight:bold;font-size:15px")
        self.meta_lbl = QLabel("")
        self.meta_lbl.setObjectName("muted")
        self.meta_lbl.setWordWrap(True)
        info_col.addWidget(self.title_lbl)
        info_col.addWidget(self.meta_lbl)
        info_col.addStretch()
        info_row.addWidget(self.thumb_lbl)
        info_row.addLayout(info_col, 1)
        cl.addLayout(info_row)

        opt_row = QHBoxLayout()
        opt_row.addWidget(QLabel("الجودة:"))
        self.quality_combo = QComboBox()
        self._fill_qualities([])
        opt_row.addWidget(self.quality_combo)
        opt_row.addWidget(QLabel("الصيغة:"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(["MP4", "MKV", "WEBM", "MP3"])
        self.format_combo.setCurrentText(self.settings.data.get("format", "MP4"))
        opt_row.addWidget(self.format_combo)
        self.playlist_check = QCheckBox("تحميل قائمة التشغيل كاملة")
        self.playlist_check.setChecked(True)
        opt_row.addWidget(self.playlist_check)
        opt_row.addStretch()
        self.download_btn = QPushButton("⬇ إضافة إلى قائمة التحميل")
        self.download_btn.setObjectName("accent")
        self.download_btn.clicked.connect(self._enqueue_current)
        opt_row.addWidget(self.download_btn)
        cl.addLayout(opt_row)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("مجلد الحفظ:"))
        self.folder_edit = QLineEdit(self.settings.data["folder"])
        self.folder_edit.setLayoutDirection(Qt.LeftToRight)
        folder_btn = QPushButton("اختيار...")
        folder_btn.setObjectName("ghost")
        folder_btn.clicked.connect(self._choose_folder)
        open_btn = QPushButton("فتح المجلد")
        open_btn.setObjectName("ghost")
        open_btn.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(self.folder_edit.text())))
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(folder_btn)
        folder_row.addWidget(open_btn)
        cl.addLayout(folder_row)
        root.addWidget(card)

        # Tabs: queue + history
        tabs = QTabWidget()
        queue_page = QWidget()
        ql = QVBoxLayout(queue_page)
        self.queue_table = self._make_table(
            ["العنوان", "المنصة", "الجودة/الصيغة", "الحجم", "التقدم",
             "السرعة", "الوقت المتبقي", "الحالة"])
        self.queue_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue_table.customContextMenuRequested.connect(self._queue_menu)
        ql.addWidget(self.queue_table)
        qbtns = QHBoxLayout()
        for text, fn in [("▶ استئناف المحدد", self._resume_selected),
                         ("⏸ إيقاف المحدد", self._pause_selected),
                         ("✖ إزالة المحدد", self._remove_selected),
                         ("فتح مكان الملف", self._open_selected_file)]:
            b = QPushButton(text); b.setObjectName("ghost"); b.clicked.connect(fn)
            qbtns.addWidget(b)
        qbtns.addStretch()
        qbtns.addWidget(QLabel("تحميلات متوازية:"))
        self.parallel_spin = QSpinBox()
        self.parallel_spin.setRange(1, 8)
        self.parallel_spin.setValue(int(self.settings.data.get("parallel", 3)))
        qbtns.addWidget(self.parallel_spin)
        ql.addLayout(qbtns)
        tabs.addTab(queue_page, "قائمة التحميل")

        hist_page = QWidget()
        hl = QVBoxLayout(hist_page)
        self.history_table = self._make_table(
            ["العنوان", "المنصة", "الصيغة", "الحالة", "المسار"])
        hl.addWidget(self.history_table)
        clear_btn = QPushButton("مسح السجل")
        clear_btn.setObjectName("ghost")
        clear_btn.clicked.connect(self._clear_history)
        hl.addWidget(clear_btn, alignment=Qt.AlignLeft)
        tabs.addTab(hist_page, "سجل التحميلات")
        root.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        self.update_btn = QPushButton("تحديث محرك yt-dlp")
        self.update_btn.setObjectName("ghost")
        self.update_btn.clicked.connect(self._update_engine)
        about_btn = QPushButton("حول البرنامج")
        about_btn.setObjectName("ghost")
        about_btn.clicked.connect(self._about)
        bottom.addWidget(self.update_btn)
        bottom.addWidget(about_btn)
        bottom.addStretch()
        note = QLabel("حمّل فقط المحتوى الذي تملك حق تحميله — لا يدعم البرنامج تجاوز DRM")
        note.setObjectName("muted")
        bottom.addWidget(note)
        root.addLayout(bottom)
        self.setStatusBar(QStatusBar())

    def _make_table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, len(headers)):
            table.horizontalHeader().setSectionResizeMode(
                i, QHeaderView.ResizeToContents)
        return table

    # -------------------------------------------------------------- theme
    def _apply_theme(self, theme):
        self.settings.data["theme"] = theme
        self.settings.save()
        QApplication.instance().setStyleSheet(DARK if theme == "dark" else LIGHT)
        self.theme_btn.setText("☀ الوضع النهاري" if theme == "dark" else "🌙 الوضع الليلي")

    def _toggle_theme(self):
        cur = self.settings.data.get("theme", "dark")
        self._apply_theme("light" if cur == "dark" else "dark")

    # ------------------------------------------------------------ analyze
    def _paste(self):
        self.url_edit.setText(QApplication.clipboard().text().strip())

    def _on_url_changed(self, text):
        text = text.strip()
        if core.is_valid_url(text):
            _, name = core.detect_platform(text)
            self.platform_lbl.setText(f"المنصة المكتشفة: {name}")
        else:
            self.platform_lbl.setText("المنصة: —")

    def _analyze(self):
        url = self.url_edit.text().strip()
        if not core.is_valid_url(url):
            QMessageBox.warning(self, "رابط غير صالح",
                                "أدخل رابطًا صالحًا يبدأ بـ http أو https")
            return
        self.analyze_btn.setEnabled(False)
        self.title_lbl.setText("جارٍ تحليل الرابط...")
        self.meta_lbl.setText("")
        self.analyze_worker = AnalyzeWorker(url)
        self.analyze_worker.done.connect(self._on_analyzed)
        self.analyze_worker.failed.connect(self._on_analyze_failed)
        self.analyze_worker.start()

    def _on_analyze_failed(self, msg):
        self.analyze_btn.setEnabled(True)
        self.title_lbl.setText("تعذر تحليل الرابط")
        QMessageBox.critical(self, "خطأ في التحليل", msg)

    def _on_analyzed(self, info):
        self.analyze_btn.setEnabled(True)
        self.current_info = info
        self.title_lbl.setText(info.title)
        if info.is_playlist:
            self.meta_lbl.setText(
                f"قائمة تشغيل | {info.platform} | {len(info.entries)} عنصرًا"
                + (f" | {info.uploader}" if info.uploader else ""))
            self._fill_qualities([])
        else:
            self.meta_lbl.setText(
                f"{info.platform} | المدة: {core.human_duration(info.duration)}"
                + (f" | القناة: {info.uploader}" if info.uploader else "")
                + (" | الجودات: " + "، ".join(f"{h}p" for h in info.heights)
                   if info.heights else ""))
            self._fill_qualities(info.heights)
        if info.thumbnail:
            threading.Thread(target=self._load_thumb,
                             args=(info.thumbnail,), daemon=True).start()

    def _load_thumb(self, url):
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=15).read()
            pix = QPixmap()
            if pix.loadFromData(data):
                scaled = pix.scaled(168, 96, Qt.KeepAspectRatio,
                                    Qt.SmoothTransformation)
                # GUI update must happen on main thread
                from PySide6.QtCore import QMetaObject, Q_ARG
                QMetaObject.invokeMethod(self.thumb_lbl, "setPixmap",
                                         Qt.QueuedConnection, Q_ARG(QPixmap, scaled))
        except Exception:
            pass

    def _fill_qualities(self, heights):
        self.quality_combo.clear()
        wanted = int(self.settings.data.get("quality", 1080))
        options = [0] + (heights or [2160, 1440, 1080, 720, 480, 360])
        for h in options:
            self.quality_combo.addItem(QUALITY_LABELS.get(h, f"{h}p"), h)
        idx = self.quality_combo.findData(wanted)
        if idx < 0:  # nearest lower available
            lower = [h for h in options if 0 < h <= wanted]
            idx = self.quality_combo.findData(max(lower)) if lower else 0
        self.quality_combo.setCurrentIndex(max(idx, 0))

    # ------------------------------------------------------------- queue
    def _choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, "اختر مجلد الحفظ",
                                                self.folder_edit.text())
        if path:
            self.folder_edit.setText(path)
            self.settings.data["folder"] = path
            self.settings.save()

    def _enqueue_current(self):
        url = self.url_edit.text().strip()
        if not core.is_valid_url(url):
            QMessageBox.warning(self, "رابط غير صالح",
                                "الصق رابطًا صالحًا أولًا ثم حلّله")
            return
        if not core.find_ffmpeg():
            QMessageBox.critical(self, "FFmpeg مفقود",
                                 "لم يتم العثور على FFmpeg اللازم للدمج والتحويل.")
            return
        folder = self.folder_edit.text().strip() or str(Path.home() / "Downloads")
        height = self.quality_combo.currentData() or 0
        fmt = self.format_combo.currentText()
        self.settings.data.update({"folder": folder, "quality": height,
                                   "format": fmt,
                                   "parallel": self.parallel_spin.value()})
        self.settings.save()
        info = self.current_info
        _, platform = core.detect_platform(url)
        if info and info.url == url and info.is_playlist and self.playlist_check.isChecked():
            for e in info.entries:
                self._add_task(DownloadTask(
                    url=e["url"], title=e["title"], height=height, fmt=fmt,
                    folder=folder, platform=platform))
            self.statusBar().showMessage(f"أُضيف {len(info.entries)} عنصرًا من القائمة")
        else:
            title = info.title if info and info.url == url else url
            self._add_task(DownloadTask(url=url, title=title, height=height,
                                        fmt=fmt, folder=folder, platform=platform))
        self._pump_queue()

    def _add_task(self, task):
        self.tasks.append(task)
        row = self.queue_table.rowCount()
        self.queue_table.insertRow(row)
        bar = QProgressBar()
        bar.setRange(0, 100)
        self.queue_table.setCellWidget(row, 4, bar)
        self._render_task(row, task)

    def _render_task(self, row, task):
        q = "أفضل" if not task.height else f"{task.height}p"
        values = [task.title or task.url, task.platform, f"{q} / {task.fmt}",
                  core.human_size(task.size), None, core.human_speed(task.speed),
                  core.human_eta(task.eta),
                  task.status + (f": {task.error}" if task.status == "خطأ" else "")]
        for col, val in enumerate(values):
            if val is None:
                bar = self.queue_table.cellWidget(row, col)
                if bar:
                    bar.setValue(int(task.percent))
                continue
            item = self.queue_table.item(row, col)
            if item is None:
                item = QTableWidgetItem()
                self.queue_table.setItem(row, col, item)
            item.setText(str(val))

    def _row_of(self, task):
        for i, t in enumerate(self.tasks):
            if t is task:
                return i
        return -1

    def _pump_queue(self):
        limit = self.parallel_spin.value()
        running = sum(1 for w in self.workers.values() if w.isRunning())
        for task in self.tasks:
            if running >= limit:
                break
            if task.status in ("في الانتظار",) and id(task) not in self.workers:
                worker = DownloadWorker(task)
                worker.updated.connect(self._on_task_updated)
                worker.finished_task.connect(self._on_task_finished)
                self.workers[id(task)] = worker
                worker.start()
                running += 1

    def _on_task_updated(self, task):
        row = self._row_of(task)
        if row >= 0:
            self._render_task(row, task)

    def _on_task_finished(self, task):
        self.workers.pop(id(task), None)
        if task.status in ("مكتمل", "خطأ"):
            self.history.data.insert(0, task.to_history())
            self.history.data = self.history.data[:200]
            self.history.save()
            self._refresh_history()
        self._on_task_updated(task)
        self._pump_queue()

    def _selected_tasks(self):
        rows = sorted({i.row() for i in self.queue_table.selectedIndexes()})
        return [self.tasks[r] for r in rows if r < len(self.tasks)]

    def _pause_selected(self):
        for task in self._selected_tasks():
            worker = self.workers.get(id(task))
            if worker and worker.isRunning():
                worker.cancelled = True
            elif task.status == "في الانتظار":
                task.status = "متوقف مؤقتًا"
                self._on_task_updated(task)

    def _resume_selected(self):
        for task in self._selected_tasks():
            if task.status in ("متوقف مؤقتًا", "خطأ"):
                task.status = "في الانتظار"
                task.error = ""
                self._on_task_updated(task)
        self._pump_queue()

    def _remove_selected(self):
        for task in self._selected_tasks():
            worker = self.workers.get(id(task))
            if worker and worker.isRunning():
                worker.cancelled = True
                worker.wait(3000)
            row = self._row_of(task)
            if row >= 0:
                self.queue_table.removeRow(row)
                self.tasks.pop(row)

    def _open_selected_file(self):
        for task in self._selected_tasks():
            if task.filepath and Path(task.filepath).exists():
                if sys.platform.startswith("win"):
                    subprocess.Popen(["explorer", "/select,", task.filepath])
                else:
                    QDesktopServices.openUrl(
                        QUrl.fromLocalFile(str(Path(task.filepath).parent)))
                return
        QMessageBox.information(self, "لا يوجد ملف",
                                "لم يكتمل تحميل العنصر المحدد بعد")

    def _queue_menu(self, pos):
        menu = QMenu(self)
        for text, fn in [("استئناف", self._resume_selected),
                         ("إيقاف مؤقت", self._pause_selected),
                         ("إزالة", self._remove_selected),
                         ("فتح مكان الملف", self._open_selected_file)]:
            act = QAction(text, self)
            act.triggered.connect(fn)
            menu.addAction(act)
        menu.exec(self.queue_table.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------ history
    def _refresh_history(self):
        self.history_table.setRowCount(0)
        for h in self.history.data:
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            vals = [h.get("title", ""), h.get("platform", ""), h.get("fmt", ""),
                    h.get("status", ""), h.get("filepath", "") or h.get("error", "")]
            for col, val in enumerate(vals):
                self.history_table.setItem(row, col, QTableWidgetItem(str(val)))

    def _clear_history(self):
        self.history.data = []
        self.history.save()
        self._refresh_history()

    # --------------------------------------------------------------- misc
    def _update_engine(self):
        self.update_btn.setEnabled(False)
        self.statusBar().showMessage("جارٍ تحديث محرك yt-dlp...")
        self._upd = UpdateWorker()
        self._upd.done.connect(lambda m: (self.update_btn.setEnabled(True),
                                          QMessageBox.information(self, "تحديث المحرك", m),
                                          self.statusBar().showMessage("جاهز")))
        self._upd.failed.connect(lambda m: (self.update_btn.setEnabled(True),
                                            QMessageBox.critical(self, "فشل التحديث", m)))
        self._upd.start()

    def _about(self):
        QMessageBox.about(
            self, "حول البرنامج",
            f"<b>{core.APP_NAME}</b> V{core.APP_VERSION}<br>"
            f"المطور: {core.DEVELOPER}<br><br>"
            "تحميل الفيديو والصوت من YouTube وFacebook وInstagram وTikTok وX "
            "وVimeo وDailymotion وبقية المواقع المتوافقة مع yt-dlp، بجودات حتى 4K "
            "وصيغ MP4 وMKV وWEBM وMP3.<br>"
            f"محرك yt-dlp: {core.ytdlp_version()}<br>"
            "لا مفاتيح API ولا خوادم وسيطة، ولا تجاوز لحماية DRM. "
            "حمّل فقط المحتوى الذي تملك حق تحميله.")

    def closeEvent(self, event):
        running = [w for w in self.workers.values() if w.isRunning()]
        if running:
            ans = QMessageBox.question(
                self, "تحميلات جارية",
                "توجد تحميلات جارية، هل تريد إغلاق البرنامج وإيقافها؟ "
                "يمكن استئنافها لاحقًا عند إعادة إضافة الرابط.")
            if ans != QMessageBox.Yes:
                event.ignore()
                return
            for w in running:
                w.cancelled = True
        self.settings.data["parallel"] = self.parallel_spin.value()
        self.settings.save()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(core.APP_NAME)
    app.setLayoutDirection(Qt.RightToLeft)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
