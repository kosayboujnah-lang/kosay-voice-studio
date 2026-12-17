# Kosay Voice Studio 1.1

تطبيق محلي من Kosay Studio يحوّل النص إلى WAV وMP3 على المعالج. واجهته الحالية HTML وCSS وJavaScript، ويخدمها محرك Python محلي مع أوزان ONNX. تتضمن الحزمة أوزان الأصوات ومحركات الاستدلال المثبّتة لـWindows x64، وتبقى ملفات الاستخدام والتاريخ خارج الحزمة لتسهيل نقل المشروع.

## تشغيل النسخة المرفقة

على Windows ثبّت Python 3.13 x64 وأتح FFmpeg في PATH. يحتاج فلفول إلى مرشح `rubberband`، ويستخدم تصدير MP3 مرمّز `libmp3lame`. يمكن تحديد مسار FFmpeg في متغير البيئة `KOSAY_FFMPEG`. تحقق بالأمرين `ffmpeg -filters` و`ffmpeg -encoders`.

شغّل `Kosay-API.cmd` ثم افتح [الواجهة المحلية](http://127.0.0.1:18765/). لتشغيل نافذة Windows المستقلة استخدم `py -3.13 launch.py` مع Edge المثبّت. يعمل المحرك على الجهاز دون مفاتيح API أو اتصالات خارجية بعد توفر ملفات الحزمة والمتطلبات.

لتطوير الخدمة على نظام آخر، ثبّت حزم المعمارية المقابلة في مجلد مستقل عن `runtime/` المرفق. تُستخدم الأوزان نفسها.

```bash
python3.13 -m pip install --target .runtime-host -r requirements.txt
KOSAY_RUNTIME_DIR="$PWD/.runtime-host" python3.13 launch.py --serve --port 18765
```

في PowerShell اضبط `$env:KOSAY_RUNTIME_DIR = (Join-Path $PWD '.runtime-host')` قبل التشغيل عند استخدام مجلد بديل. التثبيت المسبق من PyPI يحتاج اتصالًا مرة واحدة، أو حزم (wheels) محلية للنظام المستهدف. التشغيل المباشر اختُبر على Windows 11 ومعالج Ryzen 5 3400G.

## البنية

| المسار | الوظيفة |
| --- | --- |
| `launch.py` و`Kosay-API.cmd` | تشغيل Windows أو الخدمة وحدها وإيقافها |
| `server.py` | API محلية، خدمة الواجهة، التاريخ، والتصدير |
| `engine.py` | الاستدلال على CPU والتحقق من المدخلات وترميز WAV وMP3 |
| `voices.py` | معرّفات الأصوات، اللغات، والنبرات |
| `felfoul.py` | نطق فلفول، مواضع الوقفات، والرنين مع ضبط طبقة الصوت بصورة مستقلة |
| `models/` | أوزان ONNX وإعدادات النماذج وبطاقات التراخيص |
| `catt_tashkeel/` | تشكيل عربي محلي وأوزانه |
| `runtime/` و`requirements.txt` | تبعيات Windows x64 وتثبيت بديل للمنصات الأخرى |
| `static/` | واجهة عربية RTL ومعاينة الصوت وموجته، وصفحة التوثيق |
| `data/` | يُنشأ عند التشغيل لحفظ السجل والمعاينات والتصدير، ويمكن نقله عبر `KOSAY_DATA_DIR` |

## API المحلية وتحويل المشروع إلى موقع

تعمل الواجهة المحلية من المصدر نفسه الذي يخدم API. يعرض `GET /v1/health` الجاهزية، ويعرض `GET /v1/voices` المعرّفات والنبرات، ويعيد `POST /v1/tts` بيانات الملف الصوتي. الحقول الأساسية هي `text` و`voice` و`style` و`format`. الخيارات `speed` بين 0.65 و1.60 و`pitch` بين ‎-6 و‎+6. حد النص 2400 حرف. معرّف فلفول ثابت `felfoul` ونبراته الجديدة `happy` و`surprise` و`excited` إلى جانب النبرات السابقة.

```javascript
const result = await fetch("/v1/tts", {
  method: "POST",
  headers: {"Content-Type": "application/json"},
  body: JSON.stringify({
    text: "عسلامة! أنا فلفول من تفدليكة.",
    voice: "felfoul", style: "happy", speed: 1, pitch: 0, format: "wav"
  })
});
if (!result.ok) throw new Error((await result.json()).error);
const audioUrl = URL.createObjectURL(await result.blob());
// Assign audioUrl to the audio player or a download link.
```

المسار أعلاه صالح للواجهة التي يخدمها Python محليًا. في التحويل إلى ويب عام، اجعل خادم الموقع يقدّم الواجهة ومسار توليد من المصدر نفسه. يرسل الخادم الطلب إلى عامل Python على عنوان loopback داخلي ويعيد الصوت مع نوع المحتوى. ترسل الوصلة الداخلية طلبًا جديدًا بعنوان Host محلي. لا تمرّر ترويسات `Origin` أو `Sec-Fetch-Site` الآتية من المتصفح إلى العامل الخاص.

استبدل اختيار مجلد Windows وتنزيلات الخادم بحفظ الملفات من المتصفح. واجهة سطح المكتب الحالية تستخدم `/api/generate` لإنشاء معاينة وسجلًا محليًا. في الموقع يمكن البدء بـ`/v1/tts` ومعاينة Blob وحساب الموجة بـWeb Audio، ثم إضافة سجل لكل مستخدم عند الحاجة.

الاستضافة تتطلب خادم Python طويل العمر وCPU ‏64-bit وFFmpeg مبنيًا مع `rubberband` و`libmp3lame`، وأوزانًا على نظام ملفات متاح وقت الاستدلال. ابدأ بنواتين و2–4 GiB من الذاكرة لكل عملية ثم قِس الحمل الحقيقي. ينفّذ العامل طلب توليد واحدًا في المرة ويعيد 409 عند الانشغال. عند التوسع اضبط طابور الطلبات وسياسة حفظ النصوص، واترك إدارة الوصول وHTTPS ومعدّل الطلبات لطبقة الموقع. الاستضافة الساكنة وحدها تعرض الواجهة، بينما يحدث التوليد داخل عامل Python.

## الأصوات والتراخيص

- العربية الفصحى تستخدم [Tiny‑Voca Arabic v2.1](https://huggingface.co/oddadmix/tiny-voca-arabic-v2.1)، وفلفول يستخدم [Tiny‑Voca Neural Levantine](https://huggingface.co/oddadmix/tiny-voca-neural-levantine-code-switching) بإصدار `93f7e81a68d6e23e170ef2da92b5568778fd2e09`. كلاهما Apache 2.0. فلفول شخصية صوتية أصلية من صوت اصطناعي، بقاموس تونسي ورنين وتعبير مصممين له. اللهجة تقريبية لأن التدريب الأساسي شامي. احتفظ ببطاقات النماذج والتراخيص المرفقة عند توزيعها.
- `ar_JO-clartts-medium` يستخدم [ClArTTS](https://huggingface.co/datasets/MBZUAI/ClArTTS) بترخيص CC BY 4.0. صوت Siwis ينسب إلى [SIWIS](https://doi.org/10.7488/ds/1705) و[Hi-Fi TTS](https://www.openslr.org/109/) بترخيص CC BY 4.0. بيانات [LJ Speech](https://keithito.com/LJ-Speech-Dataset/) في الملك العام وفق ناشرها. [دليل Piper التجاري](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md)
- التشكيل [CATT](https://github.com/abjadai/catt) بترخيص Apache 2.0. [ONNX Runtime](https://github.com/microsoft/onnxruntime) بترخيص MIT. [Piper](https://github.com/OHF-Voice/piper1-gpl) و[eSpeak NG](https://github.com/espeak-ng/espeak-ng) بترخيص GPL-3.0 كما هو موضح في حزمة التشغيل. ملفات FFmpeg التنفيذية تأتي من بيئة التشغيل وتخضع لترخيص بناء FFmpeg المختار. تراخيص التبعيات موجودة مع ملفاتها وبياناتها التعريفية.
- النَّسب في فيديو يستخدم حكيم أو Siwis يذكر مجموعات البيانات المذكورة وCC BY 4.0. عند نشر حزمة برامج تحتوي محركات GPL، أرفق النصوص والمصادر المطابقة للإصدار الموزع وفق شروطها. تشغيل موقع لا يقتضي توزيع ملفات التشغيل على المتصفح.

قورنت ثلاث توليفات لفلفول، تشمل صوتين أساسيين وعدة درجات من الرنين. جرى فحص الإيقاع والطبقة والوضوح بتفريغ آلي محلي. اختيرت توليفة برنين معتدل وطبقة أخفض قليلًا من طبقة الصوت الأساسي. يساعد التشكيل وعلامات الترقيم على ضبط الكلمات والنبرات الخاصة.
