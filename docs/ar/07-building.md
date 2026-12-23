# بناء الإضافة والمحرك والنشر

## بناء ملف الإضافة

```
bash addon_src/build_release.sh 3.1 Fasih-3.1.nvda-addon
```

يبني هذا الأمر الإضافة من المستودع وحده، دون أي شيء مثبَّت سوى bash وpython3 وzip: الأصوات المرفقة في `voices/`، واللغات في `lang/Arabic` و`lang/ArabicEnglish` و`lang_fr/French` و`lang_en_gb/EnglishGB`، ومكتبات المحرك في `third_party/rhvoice-win-x64`، وراوي وبرق، وبرنامج التشغيل، والمدرِّب، والترجمات، وصفحات المساعدة (تُولَّد من `README.md` بالإنجليزية ومن `addon_src/doc/ar/readme.md` و`addon_src/doc/fr/readme.md`). اضبط `FASIH_SHARP=1` للإبقاء على رقع الشحذ حين تكون للأصوات.

رقم الإصدار هو الوسيط الأول، ويُكتب في `manifest.ini`.

## بناء المحرك

### للينكس (للتدريب والاختبار)

```
bash unit/build_engine.sh
```

يجلب RHVoice عند `engine/RHVOICE_BASE_COMMIT` مع أجزائه الفرعية اللازمة (Boost وSonic وأدوات CMake)، وOpus 1.5.2، إلى `build/`، ويطبّق تعديلات فصيح، ويبني:

- `build/rhvoice/b/src/lib/libRHVoice.so` ومكتبة النواة: المحرك الذي تحمّله أدوات التدريب والقياس.
- `build/rhvoice/b/src/utils/RHVoice-make-hts-labels`: أداة التسميات.
- `unit/bin/`: أدوات الأصوات الممتازة: `fasih-us-cli` (عميل اختبار) و`fasih-us-encode` و`fasih-us-decode` (ضغط Opus وفكّه) و`fasih-us-usage` (لتصغير الصوت) و`fasih-us-learn` (لتعلّم شبكة الوصل).

يمكن استعمال نسخة RHVoice أخرى بتمرير مسارها: `bash unit/build_engine.sh /path/to/rhvoice linux`.

### لويندوز (لمكتبات الإضافة)

```
pip install ziglang==0.13.0
bash unit/build_engine.sh "" windows
cp build/rhvoice/bw/src/lib/libRHVoice.dll third_party/rhvoice-win-x64/RHVoice.dll
cp build/rhvoice/bw/src/core/libRHVoice_core.dll third_party/rhvoice-win-x64/
```

تُبنى مكتبات ويندوز بالترجمة المتقاطعة من لينكس بمترجم zig (clang لـx86_64-windows-gnu). لأن رابط zig يتجاهل تصدير كل الرموز، يكتب السكربت ملف `core.def` بكل رموز النواة: الدوال كدوال، والبيانات (جداول الدوال الافتراضية والمتغيّرات الثابتة) بعلامة DATA. هذا التمييز ضروري: حين صُدّرت البيانات كدوال، تعطّل كل نطق على ويندوز في نسخة 2.0 الأولى قبل نشرها، فلا تغيّره.

### اختبار مكتبات ويندوز دون ويندوز

يمكن تشغيل المكتبات تحت Wine 11 (من مستودع WineHQ، فـWine 9 في أوبونتو 24.04 لا يعمل في بعض البيئات): ابنِ برنامجًا صغيرًا بلغة C يستدعي `RHVoice_new_tts_engine` ثم `RHVoice_new_message` ثم `RHVoice_speak` بمترجم zig (`python3 -m ziglang cc -target x86_64-windows-gnu`)، وشغّله بـ`wine`. مرّر النص العربي في ملف لا في سطر الأوامر، لأن وسائط سطر الأوامر في ويندوز ليست UTF-8. هكذا تحقّقتُ من أن صوت ويندوز يطابق صوت لينكس عيّنةً عيّنة.

### البرامج المساعدة

لكل برنامج أصلي تشحنه الإضافة وصفته في المستودع، وكلها بـzig 0.13: `tools/build_trainer_tools.sh` (أدوات المدرِّب، ويحتاج بناء محرك ويندوز وOpus)، و`addon_src/sapi/src/build.sh` (مكتبتا SAPI5)، و`addon_src/rawi_host/build.sh` و`addon_src/neural_host/build.sh` و`addon_src/phonon_host/build.sh`، و`addon_src/audio/src/build.sh` (MP3 وOpus)، و`third_party/tashkeel_engine/scripts/build_windows_zig.sh` (برق). ويكتب `tools/release_manifest.py` مجاميع كل الملفات الأصلية في `manifest-native.json` داخل الإضافة. التفاصيل في `BUILD-NOTES.md` (بالإنجليزية).

## اللغات

- العربية: `lang/build_lang.sh` يعيد توليد اللغة من مولّداتها. يحتاج foma، وأداتي RHVoice `att2bin` و`dtree2bin`، ونسخة RHVoice (الافتراضي `build/rhvoice` التي يجلبها `build_engine.sh`).
- الفرنسية: `lang_fr/build_lang.sh` بالطريقة نفسها، ويجلب مصادر معجمها حين تغيب.
- الأصوات ثنائية اللغة: `lang/build_bilingual.sh`.
- الألمانية والنرويجية والتركية: `lang_more/build_lang.sh de|nb|tr OUT`، ثم `tools/make_lang_packs.py OUT` لحزمها.
- المعجم الإنجليزي والمعجم الفرنسي ونموذج الكلمات ذات القراءتين: `tools/lexicons`.

## الاختبارات

```
python3 tests/test_arabic.py
```

هذا ملف واحد من الاختبارات؛ `tests/README.md` يسرد الملفات كلها، وكلٌّ منها يُشغَّل بـ `python3 tests/الاسم.py`. أكثرها لا يحتاج شيئًا مبنيًّا، والتي تحتاج المحرك تحتاج `FASIH_TEST_RHVOICE_LIB` و`FASIH_TEST_ADDON`، واختبارات راوي الكاملة تحتاج `RAWI_ORT_LIB` و`FASIH_ADDON_DIR`.

## ترجمة الإضافة

الواجهة متاحة بالإنجليزية والعربية والفرنسية. لإضافة لغة: انسخ `addon_src/locale/fr/LC_MESSAGES/nvda.po` إلى مجلد لغتك وترجمه، واصنع منه `nvda.mo` (بـmsgfmt أو Babel)، وترجم `manifest.ini` بجانبه، وصفحة المساعدة في `addon_src/doc/<اللغة>/readme.md` وأضف سطرها إلى `build_release.sh`. ويتحقّق `tests/test_translations.py` من أن كل نص مترجَم، وأن المتغيّرات بين الأقواس باقية، وأن اختصارات لوحة المفاتيح محفوظة. وأوصاف الأصوات بكل لغة في `tools/voice_descriptions_<اللغة>.json`.

## نشر إصدار

1. حدّث `CHANGELOG.md`: التغييرات التي يلاحظها المستخدم فقط، منذ آخر إصدار عام.
2. ابنِ الإضافة بـ`build_release.sh` بالرقم الجديد.
3. أنشئ إصدارًا على GitHub بوسم `vالرقم` (مثل `v3.1`) وارفع ملف `.nvda-addon`. «البحث عن تحديثات» في فصيح يقرأ أحدث إصدار من هناك، ويتحقّق من الحجم والمجموع الاختباري.
4. للأصوات: ارفع الحزم والعيّنات إلى الإصدار «voices»، ثم `voices.json` في الآخر، حتى لا يُعرض صوت لم يُرفع بعد. يبدأ `make_packs.py` من الفهرس المنشور (`tools/voices_catalogue.json`) ويُبقي كل صوت لم يبنه، ويتوقف إن كان صوت سيختفي من الفهرس أو كان مدخل بلا SHA-256. لا يتغيّر رقم إصدار صوت إلا إذا تغيّرت ملفاته، فلا يُعرض تحديث لصوت لم يتغيّر. ثبّت `tools/voices_catalogue.json` و`tools/voice_versions.json` في المستودع مع كل رفع.

## ملفات مساعدة أخرى في `tools/`

| الأداة | ما تفعله |
|---|---|
| `new_voice.sh`، `pipeline.sh` | مراحل تدريب الصوت المدمج الكاملة (يستدعيها `train_compact_voice.sh`) |
| `calib.sh` | معايرة تفاصيل الطيف على تسجيلات محجوزة |
| `ms_estimate.py` | قياس مرشّح التعديل لصوت |
| `eq_match.py` | مرشّح نبرة يقرّب صوتًا من أصوات مرجعية |
| `adjust_voice.py` | تغيير ارتفاع صوت مدمج وسرعته بعد التدريب |
| `eval_voice.py`، `latency.py` | توليد مقطع موحّد لكل صوت، وقياس زمن بدء النطق |
| `make_packs.py` | صنع حزم الأصوات و`voices.json` |
| `freeze_stats.py` | الإبقاء فقط على الإحصاءات اللازمة لإعادة كتابة صوت |
| `hts_edit.py`، `prebuilt.py` | مطابقة صوت جاهز (سرعة، ارتفاع، نبرة) دون بيانات تدريبه |
| `rawi_ft/` | ضبط راوي على نصوص فصيح (`RAWI_FT_DIR` يحدّد مجلد العمل) |
| `lexicons/` | بناء المعجمين الإنجليزي والفرنسي ونموذج الكلمات ذات القراءتين |
| `build_trainer_tools.sh` | أدوات المدرِّب لويندوز |
| `make_lang_packs.py` | حزم اللغات (الألمانية والنرويجية والتركية) |
| `bi_corpus.py`، `bilingual_script/` | نصّ التسجيل ثنائي اللغة وأدواته |
| `release_manifest.py` | مجاميع الملفات الأصلية في الإضافة |
