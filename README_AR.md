# Smart Video Downloader Pro V1.0

محمّل فيديو وصوت احترافي بواجهة عربية RTL، مستوحى من Internet Download Manager.
**المطور: الأستاذ إبراهيم الخليل**

## الميزات
- تعرّف تلقائي على المنصة عند لصق الرابط: YouTube، Facebook، Instagram، TikTok، X، Vimeo، Dailymotion وبقية المواقع المتوافقة مع yt-dlp.
- تحليل الرابط: العنوان، الصورة المصغرة، المدة، القناة، والجودات المتاحة فعليًا (360p حتى 4K حسب المصدر).
- صيغ MP4 وMKV وWEBM، واستخراج الصوت MP3.
- تحميلات متوازية (1–8)، قوائم تشغيل كاملة، إيقاف مؤقت واستئناف (يستكمل من الملف الجزئي متى سمح المصدر).
- عرض النسبة والسرعة والوقت المتبقي والحجم لكل تحميل، مع قائمة سياقية (استئناف/إيقاف/إزالة/فتح مكان الملف).
- اختيار مجلد الحفظ، سجل تحميلات محفوظ، وضع ليلي/نهاري، تحديث محرك yt-dlp من داخل البرنامج.
- رسائل أخطاء عربية واضحة، عمليات خلفية لا تجمّد الواجهة.
- بلا مفاتيح API ولا خوادم وسيطة، ولا تجاوز لحماية DRM أو قيود الوصول. حمّل فقط المحتوى الذي تملك حق تحميله.

## الحصول على نسخة Windows (EXE)
بيئة التطوير هنا لينكس، وPyInstaller لا يبني ملفات Windows من لينكس، لذا يُبنى الـEXE تلقائيًا على GitHub Actions:

1. أنشئ مستودعًا جديدًا على GitHub (خاصًا أو عامًا) وارفع إليه محتويات هذه الحزمة كما هي (بما فيها مجلد `.github`).
2. افتح تبويب **Actions** في المستودع، اختر **Build Windows EXE**، ثم **Run workflow**.
3. بعد انتهاء البناء (دقائق)، نزّل من أسفل صفحة التشغيل ملف **SmartVideoDownloader-Windows** الذي يحتوي:
   - `SmartVideoDownloader.exe` — نسخة محمولة تعمل مباشرة، بلا نافذة CMD، وبلا حاجة لتثبيت Python أو FFmpeg (مضمّنان داخلها).
   - `SmartVideoDownloader_Setup.exe` — مثبّت Inno Setup مع اختصار على سطح المكتب.
4. اختياري: ادفع وسمًا `v1.0` (`git tag v1.0 && git push --tags`) فيُنشأ GitHub Release بالملفين جاهزين للمشاركة.

متوافق مع Windows 10 و11 بنواة 64-bit. قد يحذّر Windows SmartScreen أول مرة لأن الملف غير موقّع رقميًا: «مزيد من المعلومات» ثم «تشغيل على أي حال».

## البناء محليًا على Windows
```powershell
.\build_windows.ps1
```
ينزّل FFmpeg، يبني الـEXE المحمول بـPyInstaller، ثم الـSetup إن وُجد Inno Setup 6.

## التشغيل من المصدر (للمطورين)
```bash
pip install -r requirements.txt   # يحتاج ffmpeg وffprobe في PATH
python src/main.py
python tests/smoke_test.py        # اختبار المحرك
```

## بنية المشروع
- `src/main.py` — الواجهة الرسومية PySide6 (عربية RTL، ليلي/نهاري).
- `src/core.py` — محرك التحميل yt-dlp + FFmpeg، كشف المنصة، الأخطاء العربية، التحديث، السجل.
- `assets/` — شعار وأيقونة البرنامج.
- `SmartVideoDownloader.spec` — تجميع PyInstaller (ملف واحد، بلا كونسول، FFmpeg مضمّن).
- `installer.iss` — مثبّت Inno Setup.
- `.github/workflows/build-windows.yml` — بناء ويندوز تلقائي + إصدار عند الوسم.
- `tests/smoke_test.py` — اختبار فعلي: تحليل، تحميل، MP3، أخطاء.

الإعدادات والسجل يُحفظان في `%APPDATA%\SmartVideoDownloader` على ويندوز.
