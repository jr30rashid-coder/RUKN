# TECHNICAL_DESIGN.md — RUKN – رُكن

**الوثيقة التقنية للتصميم (Technical Design Document)**
الإصدار: 1.0 | التاريخ: 2026-12-11 | الحالة: معتمدة (مع مرحلة صفر)

> مصدر الحقيقة للتصميم: [GDD.md](GDD.md). هذه الوثيقة تُترجم متطلبات GDD إلى قرارات هندسية قابلة للتنفيذ. أي تعارض بين الوثيقتين يُحل بإنشاء سجل قرار في [ARCHITECTURE_DECISIONS.md](ARCHITECTURE_DECISIONS.md) قبل التنفيذ.

---

## 1. نطاق الوثيقة

تغطي هذه الوثيقة:

- اختيار المحرك والحزم والمنصة (الإصدار المستهدف من Unity).
- بنية المشروع والمجلدات وتعريفات التجميع Assembly Definitions.
- بنية الأنظمة وحدود المسؤوليات وآليات التفاعل بينها.
- تصميم البيانات (البيانات الثابتة مقابل حالة التشغيل).
- نظام الحفظ المحلي Offline Save.
- نظام التوليد الإجرائي وتحميل المناطق.
- إدارة المشاهد والتحميل الإضافي Additive Loading.
- متطلبات Offline والأداء على Android.
- معايير هندسة الكود والاختبارات.
- المخاطر التقنية.

---

## 2. قرارات البيئة والمنصة

### 2.1 إصدار Unity المعتمد

| البند | القرار |
|---|---|
| العائلة | Unity 6 (Unity 6000.x) |
| الخط المعتمد | **Unity 6.7 LTS، خط الإصدار 6000.7** — قرار المالك 2026-12-11 (ADR-0001 المحدَّث) |
| الإصدار المرشح للاختبار | **6000.7.0f1** — مرشح فقط؛ يُتحقق من توفره وتوافقه قبل الاستخدام، وليست نسخة نهائية مقفولة |
| التوصية السابقة (أُلغيت — التاريخ محفوظ في ADR-0001) | Unity 6 LTS (6000.0.x) + خط بديل 6.1/6.2 — لم تعد موصى بها |
| التثبيت | عبر Unity Hub مع: Android Build Support + OpenJDK + Android SDK & NDK |
| قفل الإصدار | **لا يُقفل الإصدار النهائي قبل نجاح اختبار البناء السحابي** (ADR-0016)؛ بعد النجاح يُسجَّل الرقم الدقيق في `ProjectSettings/ProjectVersion.txt` ويُثبت طوال الإنتاج؛ أي ترقية تتطلب قراراً موثقاً في ADR واختبار تكامل كامل |
| سبب الاختيار | خط LTS يمنح تحديثات أمان وثبات عبر دورة إنتاج طويلة (متطلب GDD: "اختيار إصدار LTS وعدم تغييره عشوائياً") + توافقه المفترض مع مسار البناء السحابي المجاني |

**ملاحظة تحقق:** التحقق الفعلي من توفر 6000.7.0f1 وتوافق حزمه (بما فيها **URP 17.x** والحزم) يُنفَّذ وقت تجهيز بيئة البناء (المرحلة 1) — كل نقاط Unity (download/packages/build/cloud) محجوبة من بيئة التنفيذ الحالية (أُثبت بفحص اتصال 2026-12-11) — ونتائجه تُوثَّق في PROJECT_STATUS.md قبل أي قفل.

**مسار البناء (ADR-0016):** البناء السحابي عبر AI Studio وGitHub والخدمات المجانية أولاً؛ يُمنع أي اشتراك مدفوع دون موافقة المالك.

### 2.2 الحزم المعتمدة Packages

| الحزمة | الحزمة (package id) | سبب الاختيار | الحالة |
|---|---|---|---|
| Universal Render Pipeline | `com.unity.render-pipelines.universal` | متطلب GDD؛ أداء أفضل على Android وباقات إضاءة مخبوزة | إلزامي |
| Input System | `com.unity.inputsystem` | متطلب GDD؛ تحكم لمس + دعم يد يسرى + إمكانية إعادة ربط الأزرار | إلزامي |
| AI Navigation | `com.unity.ai.navigation` | ملاحة الوحدات والدوريات (NavMesh + NavMeshSurface) | إلزامي (المرحلة 3+) |
| Text Framework / uGUI | `com.unity.ugui` (يتضمن TextMeshPro في Unity 6) | أساس الواجهات | إلزامي |
| Test Framework | `com.unity.test-framework` | Unit/EditMode/PlayMode tests — متطلب خطة الاختبارات | إلزامي |
| Addressables | `com.unity.addressables` | تنظيم وتحميل الأصول محلياً فقط (بدون remote groups) — GDD القسم 17.3 | **مسموح معماري، غير إلزامي، الاستخدام الفعلي مؤجل، Offline-only، يخضع لاختبار محلي قبل الاعتماد (ADR-0010)** |
| Cinemachine | `com.unity.cinemachine` | كاميرا مائلة قابلة للتقريب والتدوير مع Follow/Collision damping | موصى بها |
| Localization (اختياري) | `com.unity.localization` | عربي/إنجليزي في المرحلة 8؛ يمكن تأجيله | مؤجل للمرحلة 8 |

**قواعد التثبيت:**

1. جميع الإصدارات تُثبَّت عبر `Packages/manifest.json` وتُقفل بـ `packages-lock.json` في Git.
2. ممنوع إضافة حزم خارجية غير موثقة الترخيص (GDD 23.3).
3. ممنوع حزم تتطلب اتصالاً أثناء التشغيل أو خدمات سحابية.
4. أي حزمة جديدة تتطلب تسجيلاً في ARCHITECTURE_DECISIONS.md.

### 2.3 إعدادات Android

| الإعداد | القيمة | ملاحظة |
|---|---|---|
| Architecture | IL2CPP + ARM64 (إلزامي) | أداء ومتطلبات Google Play الحديثة |
| API Levels | **minSdk 26** + **targetSdk 35 أو 36** حسب متطلبات بيئة البناء الفعلية (متطلب الأمر الموحد §4.1؛ أدق من الحد الأدنى العام ≥24، وGDD لا يحدد أرقاماً) | يُتحقق فعلياً عند تجهيز بيئة البناء ويُثبَّت |
| NDK | **r27c** (متطلب الأمر الموحد §4.1) | يُتحقق فعلياً في بيئة البناء |
| OpenJDK | **17** (متطلب الأمر الموحد §4.1) | يُتحقق فعلياً في بيئة البناء |
| Bundle Identifier | يُختار مرة واحدة ويُجمَّد للأبد | **قرار مفتوح (Open Item OI-1):** يقترح `com.rukn.game` — يجب اعتماد المالك قبل أول APK، لأنه لا يمكن تغييره لاحقاً دون فقدان ملفات حفظ المستخدمين |
| Graphics APIs | Vulkan مع تراجع تلقائي إلى OpenGLES3 | يُختبر على جهاز المرجع |
| Scripting Backend | IL2CPP | |
| Internet Permission | **غير مطلوب** — لا تُفعَّل أي صلاحيات شبكة | متطلب Offline صريح (GDD 17) |
| Orientation | Landscape (الافتراضي للكاميرا المائلة) — يُراجع مع اختبارات UX | |
| Build Format | Development APK للاختبار + AAB للنشر | |
| App Versioning | `versionCode` تصاعدي إلزامي، `versionName` من CHANGELOG | |

---

## 3. بنية المشروع والمجلدات

تعتمد البنية المعتمدة في GDD 14.2 مع تفصيل إضافي:

```text
RUKN/
├── Assets/
│   └── _Game/
│       ├── Art/                    # Characters, Environment, Buildings, Materials, VFX
│       ├── Audio/                  # SFX, Music, Ambience
│       ├── Data/                   # ScriptableObjects: Buildings, Items, Factions, Units, Missions
│       ├── Prefabs/                # مبنية على أنظمة: Gameplay, UI, AI, Buildings
│       ├── Scenes/                 # Bootstrap, MainMenu, Gameplay (+ إضافية للمناطق)
│       ├── Scripts/                # راجع §4
│       │   └── (كل مجلد نظام يحتوي على Assembly Definition خاص)
│       └── Tests/
│           ├── EditMode/
│           └── PlayMode/
├── Documentation/                  # توثيق داخلي إضافي (تقارير، صور، أخطاء معروفة)
├── Packages/                       # manifest.json + packages-lock.json (في Git)
├── ProjectSettings/                # في Git — باستثناء ملفات سرية إن وجدت
├── .gitignore                      # Git مُهيّأ لمشاريع Unity
├── README.md
├── GDD.md
├── TECHNICAL_DESIGN.md             # هذه الوثيقة
├── IMPLEMENTATION_ROADMAP.md
├── ARCHITECTURE_DECISIONS.md
├── TEST_PLAN.md
├── CHANGELOG.md                    # (يُنشأ مع المرحلة الأولى)
└── PROJECT_STATUS.md
```

**قواعد Git:**

- Git LFS يُقيَّم لاحقاً عند وجود ملفات ثنائية كبيرة (يُسجَّل قراره وقت الحاجة).
- ملفات Unity الضرورية تُرفع: `Assets/`, `Packages/`, `ProjectSettings/`.
- ملفات مُولَّدة تُستبعد: `Library/`, `Temp/`, `Obj/`, `Build*`, `Logs/`, `UserSettings/` (يُراجع حسب الحاجة).
- لا يُرفع: مفاتيح، ملفات توقيع Android (`*.keystore`, `*.jks`) — تُدار خارج المستودع مع تعليمات في Documentation.

---

## 4. بنية الأنظمة وحدود المسؤوليات

### 4.1 خريطة الأنظمة (15 نظاماً)

| النظام | مجلد Scripts | المسؤولية الوحيدة | يعتمد على | لا يعرف عنه شيئاً |
|---|---|---|---|---|
| Game Core | `Core/` | دورة حالة اللعبة (Boot/Menu/Play/Pause), الأحداث المركزية | SaveSystem (للاستدعاء) | تفاصيل أي نظام لعب |
| Player Controller | `Player/` | حركة/ركض/تفاعل الشخصية الرئيسية | Input System, Combat (للقاء) | Territory, Economy |
| Camera System | `Camera/` | زاوية مائلة، تقريب، تدوير، تتبع | Input System | AI, Factions |
| World Manager | `World/` | المناطق/الكتل، تحميلها وتفريغها | Procedural, Territory | تفاصيل القتال |
| Procedural Generator | `Procedural/` | توليد خريطة متبقية من Seed | World (بيانات الكتل) | حالة اللاعب |
| Combat System | `Combat/` | إطلاق نار، ضرر، إصابات، تغطية | — | الاقتصاد |
| Squad System | `Squad/` | أوامر اللاعب، تنظيم الفرق | AI (تنفيذ السلوك), Combat | الفصائل |
| AI System | `AI/` | سلوك الوحدات (تكتيكي) + قرارات الفصائل (استراتيجي) | Combat, World | واجهات UI |
| Territory System | `Territory/` | مستويات السيطرة، النفوذ، الاستقرار | World, Population, Economy | الملاحة التفصيلية |
| Population System | `Population/` | السكان، الولاء، المؤشرات الستة | Territory | القتال المباشر |
| Economy System | `Economy/` | الموارد، الإنتاج، الاستهلاك، الإمداد | Territory (المناطق), Buildings | ذكاء الوحدات |
| Building System | `Buildings/` | البناء، المستويات، التحصينات، التحقق الذكي | Economy (التكاليف), Territory (الملكية) | الفصائل |
| Mission System | `Missions/` | الفصول، المهام، شروط الفوز/الخسارة | Core, Territory | الرسوميات |
| Save System | `SaveSystem/` | الحفظ/الاسترجاع/الترحيل/السلامة | لا أحد (أسفل كل شيء) | أي منطق لعب |
| UI System | `UI/` | كل الواجهات + Smart Context + عجلة الأوامر | عبر خدمات/أحداث معلنة | منطق الأنظمة الداخلي |

**ملاحظة العدد (2026-12-11 — تدقيق أمر تنفيذي رقم 1):** العدد الصحيح هو **15 نظاماً** كما في GDD 14.3 وفي هذه المصفوفة. بنية مجلدات GDD 14.2 تضم **16 مجلد Scripts** — المجلد الزائد هو `Factions/` وهو وحدة تنفيذية لا نظام مستقل: مصفوفة GDD 14.3 تُسند ذكاء الفصائل إلى **AI System**. لا دمج ولا حذف لأي نظام؛ التوزيع الدقيق لملفات `Factions/` بين الوحدات التجميعية يُحسم في المرحلة 1 — التفاصيل في [SYSTEM_DEPENDENCIES.md](SYSTEM_DEPENDENCIES.md).

### 4.2 آليات التفاعل بين الأنظمة

القاعدة: **لا استدعاء مباشر عشوائي بين الأنظمة.** يُستخدم نمطان فقط:

1. **قناة أحداث Game Events** (نفّذها `Core/`): أنظمة تعلن "حدث وقع" (مثل `TerritoryCaptured`, `ResourceChanged`, `UnitDowned`) وأنظمة أخرى تُشترك للاستجابة. الفعاليات تُعرَّف في مكان واحد (`Core/GameEvents.cs`) لتجنّب النص المبعثرة.
2. **واجهات خدمات Service Interfaces**: للقراءة المباشرة غير القابلة للجدولة (مثل `IResourceWallet`, `ITerritoryQuery`) — تُحقن Dependency Injection يدوياً بسيط عبر `GameServices` registry في Core (بدون حزم DI خارجية في المرحلة الأولى).

**ممنوع:** ساكن ثابت `public static GameManager.Instance` يصل بجميع الأنظمة؛ ومنع الاعتماديات الدائرية عبر Assembly Definitions (كل مجلد نظام = asmdef، والاعتماديات تُصرَّح صراحة).

### 4.3 Assembly Definitions (الترتيب من الأعلى للأسفل)

```text
Rukn.Core            ← يحتوي Game Events, Services, Save contracts
Rukn.Data            ← ScriptableObject definitions (لا يعتمد على Core)
Rukn.Gameplay        ← Player, Camera, Combat, Squad, AI
Rukn.Strategy        ← Territory, Population, Economy, Buildings, Factions, Missions
Rukn.World           ← World, Procedural
Rukn.UI              ← UI
Rukn.Tests.EditMode
Rukn.Tests.PlayMode
```

القواعد: `Rukn.Data` لا يعتمد على أي شيء (أوراق). `Rukn.Core` لا يعرف Gameplay/Strategy. هذا يجعل اختبار الأنظمة الحسابية ممكناً في EditMode بلا تشغيل المشهد.

---

## 5. تصميم البيانات: ثابت مقابل تشغيلي

| النوع | التخزين | أمثلة |
|---|---|---|
| **بيانات ثابتة (Definition)** | ScriptableObjects في `Assets/_Game/Data/` | تعريف المباني، الوحدات، العناصر، الفصائل، المهام، جدول الاستهلاك |
| **حالة تشغيل (Runtime State)** | كائنات C# أثناء اللعب → JSON عند الحفظ | موارد اللاعب، حالة الكتل، الولاء، الوحدات الجرحى، علاقات الفصائل |
| **معرفات ثابتة Stable IDs** | نصوص مثل `bld_guard_post_01`، `unit_fighter_01`، `blk_residential_a3` | تُخزَّن في السكربتات وتُستخدم في ملف الحفظ — لا أسماء أشياء Unity (لا GameObject references في الحفظ) |

**القاعدة الذهبية (GDD 14.4):** لا تُخزَّن حالة متغيرة داخل أصول ثابتة. الأصول تُعدَّل من Editor فقط أثناء التطوير؛ الحالة تعيش في SaveData.

### 5.1 نماذج البيانات الرئيسية (تصور أولي)

```text
SaveData (SchemaVersion, Seed, GeneratorVersion, Timestamp)
├── CampaignState      (Chapter, MissionProgress, CommanderXp{Leadership,Combat,Engineering,Administration})
├── WorldState[]       (BlockId, ControlLevel, Influence, Stability, FactionId?, Buildings[], DamageState)
├── EconomyState       (Stockpiles{Scrap, Rations, Components, Medical}, Routes[], ProductionQueue[])
├── PopulationState[]  (BlockId, Confidence, Security, Food, Housing, Services, Tension)
├── SquadState[]       (UnitId, Role, Position, Health/Injuries[], Orders, Faction)
├── FactionState[]     (FactionId, RelationToPlayer, Threat, Resources, Holdings[])
├── MissionState[]     (MissionId, Status, Objectives[])
├── WorldEvents[]      (ActiveEvents[], RandomEventSeed)
└── SettingsState      (QualityLevel, LeftHanded, TextScale, Volume...)
```

---

## 6. نظام الحفظ المحلي (Offline Save)

### 6.1 القرارات

- **التقنية:** JSON منظّم (`JsonUtility` أو مكتبة JSON خفيفة موثوقة الترخيص) — GDD 16.2. SQLite مؤجل ما لم يظهر حاجة استعلامية.
- **الموقع:** `Application.persistentDataPath` عبر Unity.
- **الصيغة:** كائن واحد رئيسي `save_XX.json` + `save_XX.backup.json` + `settings.json` منفصل.
- **السلامة (GDD 16.4):**
  1. **كتابة ذرية:** الكتابة في `*.tmp` ثم `File.Replace`/Rename للاستبدال.
  2. **نسخة احتياطية:** قبل الاستبدال، نسخ الملف الحالي إلى `.backup`.
  3. **تحقق:** checksum بسيط (طول المحتوى + hash) داخل الملف؛ فشل التحقق → محاولة الاسترجاع من `.backup`.
  4. **SchemaVersion + Migration:** كل نسخة حفظ تحمل رقم إصدار مخطط؛ دالة `Migrate(oldVersion → newVersion)` تُنفَّذ تدريجياً؛ ملف أقدم من إصدار غير مدعوم → رسالة واضحة لا حذف صامت.
  5. **حفظ تلقائي:** بعد أحداث محفوظة (تأسيس قاعدة، سيطرة، نهاية مهمة) + حفظ دوري (كل 5 دقائق قابلة للضبط) + حفظ عند توقف التطبيق (`OnApplicationPause`).

### 6.2 محظورات

- لا تخزين GameObject/MonoBehaviour/Scene references في الحفظ.
- لا حفظ داخل `Resources` أو مجلدات التطبيق غير الدائمة.
- لا حذف ملف حفظ قديم صامتاً أبداً.

---

## 7. التوليد الإجرائي وتحميل المناطق

### 7.1 خط أنابيب التوليد (GDD 15.2)

```text
Inputs:  WorldSeed (int) + GeneratorVersion (string) + DistrictDefinitions + BuildingSets + RulesConfig
   ↓
Stage 1: Road graph (يدوي التصميم، يُستهلك كما هو)
Stage 2: Block layout (وحدات مبانٍ جاهزة تُركَّب ببذرة)
Stage 3: POI placement (مواقع استراتيجية يدوية + ثانوية بالبذرة)
Stage 4: Loot & resource distribution (بالبذرة)
Stage 5: Faction & event seeding (بالبذرة)
   ↓
Output: WorldGraph (Blocks[], Edges[], POIs[]) → WorldManager
```

**الثبات (Determinism) — متطلب GATE 6:**

- كل عشوائية تمر عبر `System.Random` واحد متسلسل مبني على Seed (لا `UnityEngine.Random` في منطق التوليد).
- `GeneratorVersion` تُخزَّن مع الحفظ؛ تغيير المولد = إصدار جديد، ولا يُعاد توليد كتل اللاعب المحفوظة أبداً (تُستعاد حالتها من `WorldState`).
- اختبار مُكرَّر: Seed نفسه + إصدار المولد نفسه + نفس المدخلات ⇒ `WorldGraph` متطابق (يُفحص بمقارنة hash).

### 7.2 التحميل الإضافي للمناطق (GDD 15.3)

- **مشهد واحد ثابت** `Gameplay` يحمل المديرين (Core, World, Territory, Economy, AI...).
- محتوى الكتل يُبنى/يُحمَّل **إضافياً** (Additive) عند الاقتراب من اللاعب، ويُفرَّغ عند الابتعاد.
- **محاكاة متعددة المستويات (GDD 9.5):**
  - Near (نطاق رؤية اللاعب): محاكاة كاملة + NavMesh.
  - Mid (أحياء مجاورة): تحديث مبسّط كل N ثانية.
  - Far (بقية المدينة): نموذج عددي مجرّد (سكان/قوة/موارد فقط، بلا GameObjects).
- الحالة تُحفظ في `WorldState` مستقل لكل كتلة، لذا إعادة التحميل لا تمحو التقدم (GDD 15.4).

---

## 8. إدارة المشاهد

| المشهد | المحتوى | ملاحظات |
|---|---|---|
| `00_Bootstrap` | منصة تشغيل أولية: فحص الحفظ، تسجيل الخدمات، تحديد الوجهة | يُحمَّل دائماً أولاً، لا يتضمن محتوى لعب |
| `01_MainMenu` | القائمة الرئيسية: متابعة/جديد/إعدادات/خروج | |
| `02_Gameplay` | المشهد الرئيسي + المديرين + تحميل المناطق الإضافي | |

- إدارة المشاهد عبر مشهد واحد `SceneManager` مغلّف في `Core/SceneFlow` (بدون حزم خارجية في المرحلة الأولى؛ يُراجع Addressables للمشاهد لاحقاً).
- **ممنوع:** منطق لعب داخل `OnLevelWasLoaded` مبعثرة — كل ما عند التحميل يمر عبر حدث `SceneReady` مركزي.

---

## 9. متطلبات Offline (التحقق الهندسي)

| المتطلب | كيف يُحقق هندسياً | كيف يُختبر |
|---|---|---|
| لا إنترنت للتشغيل | إلغاء أي تبعية شبكة: لا Unity Services، لا Analytics، لا Ads، لا Remote Content، لا إصدار `Internet Access` | فحص `PlayerSettings` + اختبار وضع الطيران (TEST_PLAN §5) |
| حفظ/تحميل محلي | `persistentDataPath` فقط | اختبار تثبيت جديد → لعب → إغلاق → استرجاع |
| توليد محلي | كل المنطق محلي بالكامل | عزل الشبكة لا يغيّر السلوك |
| أصول محلية | Addressables = local groups فقط؛ لا CDN | قطع الشبكة أثناء اللعب |
| لا تسجيل دخول | لا حسابات إطلاقاً | مراجعة التصميم + مراجعة الكود |

**فحص بناء إلزامي (Checklist لكل APK):** لا صلاحيات `INTERNET`/`ACCESS_NETWORK_STATE` في الـ Manifest إلا إذا طُلبت صراحة ومبرَّراً موثقاً (الافتراضي: ممنوعة).

---

## 10. أداء Android

### 10.1 الأهداف الأولية (GDD 18.4) — قابلة للتعديل بعد قياس جهاز المرجع

| المؤشر | الهدف (Provisional) |
|---|---|
| FPS على جهاز المرجع المتوسط | 30 مستقر (٪99 من الوقت ≥ 28) |
| أجهزة عالية | 45–60 عند الإمكان |
| ذروة الذاكرة RSS | < 1.2 GB على جهاز المرجع (4GB RAM) |
| زمن تحميل منطقة | < 2 ثانية دون قطع ملحوظ |
| حجم APK | ميزانية تُحدَّد بعد أول بناء فعلي (لا أرقام قبل القياس — GDD 18.5) |

**جهاز المرجع (Open Item OI-2):** يُختار من فئة واقعية (مثلاً: معالج منخفض-متوسط من الفئة Snapdragon 6/7 مع 4GB RAM) ويُسجَّل موديله في PROJECT_STATUS.md قبل تثبيت الأرقام النهائية.

### 10.2 التقنيات المعتمدة

URP + LOD + Occlusion Culling + GPU Instancing + Batching + Texture Compression (ASTC) + Object Pooling (طلقات، آثار، إشعارات) + تحديد مسافة الرؤية + إضاءة مخبوزة جزئياً + تقليل الشفافيات + محاكاة مبسطة للوحدات البعيدة + Quality Levels (Low/Medium/High).

### 10.3 قواعد هندسية للذاكرة

- لا تحميل ميزان مخزن (prefab pools) لكل منطقة مرتين؛ مجمع مشترك عبر المناطق.
- تفريغ الأصول غير المستخدمة عند تغيير الفصل/الحملة (UnloadUnusedAssets مضبوط).
- تجنّب `Find`/`SendMessage` في Update — أحداث واختزال مسبق.

---

## 11. معايير هندسة الكود

1. **C# 9+** ضمن حدود Unity 6؛ ممنوع `unsafe` دون قرار موثق.
2. **لا Update ثقيل:** كل ما يمكن تحديثه عند الحاجة (10–20Hz للـ AI البعيد) بدلاً من كل إطار.
3. **Object Pooling** لكل عنصر متكرر (طلقات، VFX، نصوص إشعارات).
4. **التعليقات والتوثيق:** معرّفات الإنجليزية في الكود، والتوثيق بالعربية/الإنجليزية في Markdown.
5. **كل ملف MonoBehaviour أساسي له اختبار** إن كان يحتوي منطقاً حسابياً (منطق خالص يُفصل في كلاسات POCO قابلة للاختبار بلا Unity).
6. **مراجع مفقودة = فشل بناء:** يُفعَّل فحص المشاهد/الأصول في CI (متوفر عبر Unity Test Runner + تحليل إضافي لاحقاً).
7. **لا تنبيهات (Warnings) غير مبرَّرة** تُترك في الكود عند إغلاق مرحلة.

---

## 12. المخاطر التقنية (Risk Register)

| # | الخطر | الأثر | الاحتمال | التخفيف |
|---|---|---|---|---|
| R-01 | **RTL/العربية في UI:** مشاكل تشكيل وترتيب النصوص في TextMeshPro | عالي (واجهة غير مقروءة) | مرتفع | دراسة مبكرة في المرحلة 8؛ تقييم حلول تشكيل عربية موثوقة الترخيص (مثل مكتبات shaping) — لا أصول غير موثقة؛ دعم عربي+إنجليزي معلن في GATE 8 |
| R-02 | **عدم ثبات التوليد** بين إصدارات Unity/منصات (float determinism) | عالي (GATE 6) | متوسط | توليد كلي في System.Random + أعداد صحيحة/نقاط fixed حيث أمكن + اختبار مقارنة hash على جهازين |
| R-03 | **تقطيع/حرارة** على الأجهزة المتوسطة | عالي | مرتفع | مستويات جودة، محاكاة بعيدة مجردة، بناء قياسي مبكر (GATE 1) لقياس مبكر |
| R-04 | **فقدان حفظ** | حرج | منخفض (مع التخفيف) | ذرية + backup + checksum + اختبارات انقطاع مفاجئ |
| R-05 | **انفجار تعقيد GameManager** | متوسط | متوسط | ممنوع GDD 23.3؛ حدود أنظمة + asmdefs + مراجعة بنية في كل بوابة |
| R-06 | **تعارض حزم/إصدار Unity** | متوسط | منخفض | قفل manifest + lock + حزم رسمية فقط |
| R-07 | **حجم التطبيق** | متوسط | متوسط | ميزانية أصول + مراقبة حجم دورية + خامات stylized منخفضة التكلفة |
| R-08 | **تعقيد AI الاستراتيجي** يتجاوز الجدول | متوسط | متوسط | تدرّج: FSM بسيط → Utility؛ الفصائل تُسلم تدريجياً خلف بوابات |
| R-09 | **أخطاء الترخيص للأصول** | حرج قانونياً | منخفض | قائمة أصول + تراخيص إلزامية في التسليم (GDD القسم 24) |
| R-10 | **انعدام Unity في بيئة التنفيذ الحالية** | يمنع البناء والاختبار الفعلي | مؤكد الآن | المرحلة صفر توثيقية بالكامل؛ المرحلة 1 تتطلب بيئة Unity (Hub/مستودع على جهاز يدعمه أو CI Unity) — مسجَّل كقيد بيئي |

---

## 13. خطة التحقق من التوافق (Definition of Done للمرحلة الهندسية)

كل مرحلة من مراحل GDD 20 لا تُغلق ما لم يتحقق:

1. لا أخطاء Compilation.
2. لا مراجع مفقودة في المشاهد/الأصول.
3. الاختبارات المقررة في TEST_PLAN لنطاق المرحلة ناجحة.
4. بناء Android ناجح عندما تتطلب المرحلة ذلك.
5. تحديث PROJECT_STATUS.md وCHANGELOG.md.
6. تحديث هذه الوثيقة عند أي تغيير بنيوي.

---

## 14. بنية الأنظمة الملخصة (مخطط)

```text
                    ┌──────────────┐
                    │  UI System   │  (تعرض الحالة وتُصدر أوامر اللاعب)
                    └──────┬───────┘
                           │ أحداث + خدمات للقراءة
┌───────────┐   ┌──────────▼───────────┐   ┌──────────────┐
│  Mission  │──►│      Game Core       │◄──│ Save System  │
└───────────┘   │ (دورة الحياة + الأحداث)│   │ (JSON محلي)  │
                └──┬───────┬───────┬───┘   └──────────────┘
                   │       │       │
        ┌──────────▼─┐ ┌───▼─────┐ ┌▼─────────────┐
        │  Strategy  │ │ Gameplay│ │    World     │
        │ Territory  │ │ Player  │ │ WorldManager │
        │ Population │ │ Camera  │ │ Procedural   │
        │ Economy    │ │ Combat  │ │ (تحميل/تفريغ)│
        │ Buildings  │ │ Squad   │ └──────────────┘
        │ Factions   │ │ AI      │
        └────────────┘ └─────────┘
```

---

## 15. قرارات مفتوحة (Open Items)

| # | القرار المفتوح | يُحسم في |
|---|---|---|
| OI-1 | Bundle Identifier النهائي | قبل أول APK (المرحلة 1) |
| OI-2 | جهاز/أجهزة الاختبار المرجعية | بداية المرحلة 1، ويُوثَّق |
| OI-3 | قفل الإصدار النهائي لـ Unity (بعد التحقق من توفر 6000.7.0f1 ونجاح البناء السحابي) | المرحلة 1 — ADR-0001 + ADR-0016 |
| OI-4 | استخدام Git LFS | عند أول أصل ثنائي كبير |
| OI-5 | حزمة تشكيل النصوص العربية | بحث + قرار ADR قبل المرحلة 8 |
| OI-6 | هل تُستخدم Addressables للمشاهد أم SceneManager فقط | المرحلة 1 |
| OI-7 | نجاح البناء السحابي المجاني وقفل إصدار Unity النهائي (6000.7.0f1) | المرحلة 1 — ADR-0001 + ADR-0016 |
| OI-8 | توزيع ملفات `Factions/` بين وحدات التجميع (`Rukn.Strategy` مقابل `Rukn.Gameplay` حيث AI System مسؤول عن ذكاء الفصائل) — **أثره:** تعريف الـ asmdefs في المرحلة 1؛ لا يغيّر مصفوفة الـ15 نظاماً | المرحلة 1 — مُسجَّل أصلاً في SYSTEM_DEPENDENCIES §2؛ وُحِّد تسجيله هنا بأمر موحد (2026-12-11) |
| OI-9 | أصل ادعاء "تقرير المرحلة صفر ذكر 16 نظاماً وFaction System كنظام مستقل" — **غير قابل للتتبع** في شجرة العمل أو أي من الالتزامات الثلاثة أو Google Drive أو ملفات السجل؛ لا يوجد قرار موثق أنشأ أو ألغى نظاماً سابعاً عشر | يُحسم عند العثور على المصدر أو استبعاده نهائياً — مسجَّل كمسألة **مفتوحة** (الأمر الموحد §2.1) — العدد المرجعي 15 بقرار GDD |

---

*المرجع: GDD.md (مصدر الحقيقة) | IMPLEMENTATION_ROADMAP.md (الجدول الزمني) | ARCHITECTURE_DECISIONS.md (القرارات المبرَّرة) | TEST_PLAN.md (التحقق)*
