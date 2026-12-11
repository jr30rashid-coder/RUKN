# SYSTEM_DEPENDENCIES.md — RUKN – رُكن

**مصفوفة اعتمادات الأنظمة وتوحيد العدّادات**
الإصدار: 1.0 | التاريخ: 2026-12-11 | المصدر: أمر تنفيذي رقم 1 | الحالة: مكتمل (توثيقي)

> هذه الوثيقة مرجع التوافق بين GDD وTECHNICAL_DESIGN وIMPLEMENTATION_ROADMAP وTEST_PLAN حول عدد الأنظمة وأعداد الشريحة الرأسية. **لا تغيّر أي قرار تصميمي**؛ تسجّل وتُوحِّد. أي دمج أو حذف نظام يتطلب موافقة المالك (GDD 23.1).

---

## 1. العدد الصحيح للأنظمة: **15 نظاماً**

| المصدر | العدد | التفاصيل |
|---|---|---|
| **GDD.md §14.3** (مصفوفة المسؤوليات — المرجع الأصلي) | **15** | Game Core, Player Controller, Camera System, World Manager, Procedural Generator, Combat System, Squad System, AI System, Territory System, Population System, Economy System, Building System, Mission System, Save System, UI System |
| **TECHNICAL_DESIGN.md §4.1** | **15** | مطابق لـ GDD بالضبط (نفس الأسماء والترتيب) |
| **GDD.md §14.2** (بنية مجلدات Scripts) | **16 مجلداً** | الـ15 أعلاه + مجلد **`Factions/`** |
| IMPLEMENTATION_ROADMAP.md | لا يُكرِّر عدداً | يغطي المراحل/البوابات فقط — **لا تعارض** |
| TEST_PLAN.md | لا يُكرِّر عدداً | يغطي سيناريوهات الاختبار — **لا تعارض** |

**الحكم:** العدد الصحيح هو **15 نظاماً** (GDD 14.3 = TECHNICAL_DESIGN 4.1).

### لماذا 16 مجلداً مقابل 15 نظاماً؟

مجلد **`Factions/`** موجود في بنية GDD 14.2 لكنه **لا يقابله صف مستقل** في مصفوفة GDD 14.3 — والسبب موثق في نص المصفوفة نفسه: مسؤولية **AI System = "ذكاء الوحدات والفصائل"**. أي أن:

```text
16 مجلد Scripts (وحدة تنفيذية)
        └── Factions/  = وحدة تنفيذية تخدم نظامين/مسؤوليتين موجودتين أصلاً:
                         (أ) ذكاء الفصائل الاستراتيجي → AI System (GDD 14.3)
                         (ب) بيانات وعلاقات الفصائل → تُستضاف فصلياً في Factions/
15 نظاماً (مصفوفة المسؤوليات — العدد المعتمد)
```

- **لا دمج ولا حذف** لأي نظام أو مجلد (بانتظار موافقة المالك على أي تغيير).
- **بند مفتوح للمرحلة 1 (OI-8):** التوزيع الدقيق لملفات `Factions/` بين وحدات التجميع (TECHNICAL_DESIGN §4.2 يضع `Factions` ضمن `Rukn.Strategy` بينما AI System — وهو مسؤول عن ذكاء الفصائل — ضمن `Rukn.Gameplay`) — يُحسم عند بناء الـ asmdefs فعلياً، دون تغيير المصفوفة.

---

## 2. مصفوفة الاعتماديات (15 نظاماً — من TECHNICAL_DESIGN §4.1–4.2)

| # | النظام | مجلده | يعتمد على | لا يعرف عنه شيئاً | الوحدة التجميعية |
|---|---|---|---|---|---|
| 1 | Game Core | `Core/` | SaveSystem (للاستدعاء) | تفاصيل أي نظام لعب | Rukn.Core |
| 2 | Player Controller | `Player/` | Input System, Combat | Territory, Economy | Rukn.Gameplay |
| 3 | Camera System | `Camera/` | Input System | AI, Factions | Rukn.Gameplay |
| 4 | World Manager | `World/` | Procedural, Territory | تفاصيل القتال | Rukn.World |
| 5 | Procedural Generator | `Procedural/` | World (بيانات الكتل) | حالة اللاعب | Rukn.World |
| 6 | Combat System | `Combat/` | — | الاقتصاد | Rukn.Gameplay |
| 7 | Squad System | `Squad/` | AI (تنفيذ السلوك), Combat | الفصائل | Rukn.Gameplay |
| 8 | AI System | `AI/` | Combat, World | واجهات UI | Rukn.Gameplay |
| 9 | Territory System | `Territory/` | World, Population, Economy | الملاحة التفصيلية | Rukn.Strategy |
| 10 | Population System | `Population/` | Territory | القتال المباشر | Rukn.Strategy |
| 11 | Economy System | `Economy/` | Territory, Buildings | ذكاء الوحدات | Rukn.Strategy |
| 12 | Building System | `Buildings/` | Economy (التكاليف), Territory (الملكية) | الفصائل | Rukn.Strategy |
| 13 | Mission System | `Missions/` | Core, Territory | الرسوميات | Rukn.Strategy |
| 14 | Save System | `SaveSystem/` | لا أحد (أسفل كل شيء) | أي منطق لعب | Rukn.Core |
| 15 | UI System | `UI/` | عبر خدمات/أحداث معلنة | منطق الأنظمة الداخلي | Rukn.UI |

**قواعد مشتقة (بدون تغيير):** `Rukn.Data` أوراق لا تعتمد على أحد · `Rukn.Core` لا يعرف Gameplay/Strategy · التفاعل عبر Game Events + Service Interfaces فقط (ADR-0013) · `Factions/` وحدة تخدم AI System (انظر OI-8).

---

## 3. تدقيق أعداد الشريحة الرأسية (Vertical Slice — GDD 19.1)

| العدد | GDD 19.1 (المرجع) | IMPLEMENTATION_ROADMAP | TEST_PLAN | النتيجة |
|---|---|---|---|---|
| كتل عمرانية | **6 كتل** | 6 كتل (مهمة 7.1) ✅ | لا يُكرِّر | متوافق |
| موارد أساسية | **4 موارد** | 4: خردة، مؤن، مكونات، طبية (مهمة 7.3) ✅ | لا يُكرِّر | متوافق |
| أدوار البداية | **3 أدوار** | 3: حارس/قاتل/كشاف (مهمة 3.1) ✅ + GDD 8.3 "ثلاثة أدوار فقط" | لا يُكرِّر | متوافق |
| مبانٍ أولية | **4 أنواع** | 4: قيادة، مستودع، حراسة، عيادة (مهمة 7.4) ✅ | لا يُكرِّر | متوافق |
| قاعدة/فصيل/حي | 1 / 1 / 1 | قاعدة واحدة + فصيل واحد (خارطة المرحلة 4–5) ✅ | سيناريوهات S-01… | متوافق |
| مستويات الرسوميات | 3 (GDD 18.3: Low/Medium/High) | — | تُختبر في GATE 9 | لا تعارض (غير مقيّدة بالشريحة) |

**لا يوجد أي تعارض في أعداد الشريحة الرأسية بين الوثائق.**

---

## 4. بيان الاتساق (Consistency Statement — 2026-12-11)

1. **الأنظمة = 15** في GDD 14.3 وTECHNICAL_DESIGN 4.1 وSYSTEM_DEPENDENCIES — أرقام متطابقة، والـ16 مجلداً موثَّقاً كوحدة `Factions/` غير المضافة كنظام مستقل.
2. **المراحل = 11 (صفر…عاشرة)** والبوابات **GATE 0–10** — متطابقة في GDD 20 وIMPLEMENTATION_ROADMAP وTEST_PLAN.
3. **ADR-0001** موحَّد على Unity 6.7 LTS (6000.7.x) مرشح 6000.7.0f1 (التاريخ السابق محفوظ) · **ADR-0010** موحَّد لصياغة واحدة · **ADR-0016** للبناء السحابي المجاني.
4. **أعداد الشريحة الرأسية** متوافقة (§3 أعلاه).
5. **GDD لم يُعدَّل** في هذه الجولة إطلاقاً.

*مراجع: GDD.md §8.3, §14.2, §14.3, §19.1 | TECHNICAL_DESIGN.md §4.1, §4.2 | IMPLEMENTATION_ROADMAP.md §5–§7 | TEST_PLAN.md §4*
