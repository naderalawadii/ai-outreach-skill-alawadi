<div dir="rtl">

# دليل التثبيت: شغّل الـ AI Outreach على أي LLM

[English version](install-guide-en.md)

الدليل ده هيخليك تشغّل الـ Skill على أي AI Assistant بتستخدمه، حتى لو مابيدعمش الـ Skills أصلاً، وحتى لو انت على الموبايل.

## تختار أنهي نسخة؟

| النسخة | الملف | بتعمل إيه | مناسبة لمين |
|---|---|---|---|
| **Lite** | [`ai-outreach-lite.md`](../dist/ai-outreach-lite.md) | رسالة لـ Lead واحد، بالقواعد الأساسية والـ ٦ نبرات | الموبايل، أو تجربة سريعة، أو Model صغير |
| **الكاملة (Skill)** | [`ai-outreach.zip`](../dist/ai-outreach.zip) | كل حاجة: الـ Setup، List كاملة، الفحص بالـ Script، الـ Pack، وتسجيل الردود | Claude، ChatGPT، Gemini |
| **الكاملة في ملف واحد** | [`ai-outreach-prompt.md`](../dist/ai-outreach-prompt.md) | نفس الـ Skill من غير الـ Script (الفحص بيتعمل بالقراية) | أي LLM تاني |

للتحميل: افتح الملف على GitHub ودوس زرار **Download raw file**. للنسخ: دوس زرار **Copy raw file**.

---

## من الموبايل (دقيقة واحدة)

1. افتح [`ai-outreach-lite.md`](../dist/ai-outreach-lite.md) ودوس **Copy raw file** (أو علّم على النص كله وانسخه).
2. افتح أي Chat (Claude، ChatGPT، Gemini، أو غيرهم) والصق النص وابعته.
3. هيطلب منك بيانات الـ Lead وانت بتبيع إيه. ابعتهم زي ما هم عندك، مثلاً:

</div>

```text
فهد العتيبي، Head of Sales في شركة لوجستيات في جدة. الشركة فتحت مركز توزيع
جديد الشهر ده (اللينك: ...). أنا ببيع نظام بيتابع عروض الأسعار لفرق المبيعات.
عايز رسالة LinkedIn.
```

<div dir="rtl">

عايز تحتفظ بيها؟ في Claude اعمل **Project** وحط النص في الـ Instructions. في ChatGPT اعمل **Custom GPT** أو **Project**. في Gemini اعمل **Gem**. كده مش هتلصقها كل مرة.

---

## الطريقة السريعة للنسخة الكاملة (جرّبها الأول)

ابعت الرسالة دي للـ Assistant بتاعك. لو يقدر يفتح لينكات هيكمل لوحده:

</div>

```text
ثبّت وشغّل الـ AI Outreach Skill من الـ repo ده:
https://github.com/naderalawadii/ai-outreach-skill-alawadi
اقرا ملف INSTALL.md واتبعه، وبعدين ابدأ معايا.
```

<div dir="rtl">

لو قالك إنه مش قادر يفتح اللينك أو يثبّت، كمّل بالطريقة اليدوية بتاعة منصتك.

---

## Claude (الويب والـ Desktop)

1. نزّل `ai-outreach.zip`.
2. من القايمة الجانبية افتح **Customize** وبعدها **Skills**. (في النسخ الأقدم: **Settings** ثم **Capabilities**.)
3. دوس **+** ثم **Create skill** ثم **Upload a skill**، واختار ملف الـ zip زي ما هو من غير ما تفكّه.
4. اتأكد إن **Code execution and file creation** مفعّل من **Settings** ثم **Capabilities**، عشان الـ Script يشتغل.
5. افتح Chat جديد واكتب: `استخدم الـ ai-outreach skill واكتبلي رسالة للـ Lead ده` أو `ابدأ الـ Setup`.

الرفع بيتعمل من الويب أو الـ Desktop، وبعدها الـ Skill بتبقى متاحة في حسابك على الموبايل كمان.

## Claude Code

</div>

```text
/plugin marketplace add naderalawadii/ai-outreach-skill-alawadi
/plugin install ai-outreach@ai-outreach-skill
```

<div dir="rtl">

أو من غير Plugins:

</div>

```bash
git clone https://github.com/naderalawadii/ai-outreach-skill-alawadi.git
mkdir -p ~/.claude/skills && cp -r ai-outreach-skill-alawadi/skills/ai-outreach ~/.claude/skills/
```

<div dir="rtl">

## Claude Cowork

نفس خطوات Claude: ارفع `ai-outreach.zip` من صفحة الـ Skills، أو اطلب منه يثبّت الـ Plugin من الـ repo.

## ChatGPT

1. نزّل `ai-outreach.zip`.
2. افتح **Skills** ثم **Create** ثم **Upload from your computer**، واختار الملف.
3. استنى الفحص يخلص (ثواني)، وبعدين افتح Chat جديد واكتب: `Use the ai-outreach skill`.

لو صفحة الـ Skills مش ظاهرة في حسابك: اعمل **Project** جديد، ارفع فيه `ai-outreach-prompt.md` كملف، وحط في الـ Instructions:

</div>

```text
You write my first-touch outreach messages. Read ai-outreach-prompt.md first and follow it exactly. Reply in my language.
```

<div dir="rtl">

## Gemini

1. نزّل `ai-outreach.zip`.
2. من الويب (مش الموبايل) افتح **Settings** ثم **Skills manager**، وارفع الملف.
3. افتح Chat جديد واطلب منه يشغّل الـ AI Outreach.

لو الـ Skills مش متاحة عندك: اعمل **Gem** جديد، ارفع `ai-outreach-prompt.md` في الـ Knowledge، وحط نفس جملة الـ Instructions اللي فوق.

## الـ Coding Agents (Codex CLI، Gemini CLI، Cursor، VS Code Copilot وغيرهم)

أسهل طريقة لأي Agent بيدعم الـ Agent Skills:

</div>

```bash
npx skills add naderalawadii/ai-outreach-skill-alawadi
```

<div dir="rtl">

أو انسخ فولدر `skills/ai-outreach` بإيدك لفولدر الـ Skills بتاع الـ Agent:

| الـ Agent | الفولدر المعتاد |
|---|---|
| Codex CLI | `~/.codex/skills/` |
| Gemini CLI | `~/.gemini/skills/` (أو `gemini skills install`) |
| Cursor | `.cursor/skills/` جوه المشروع |
| VS Code Copilot | `.github/skills/` جوه المشروع أو `~/.copilot/skills/` |

الأماكن دي بتتغير مع التحديثات؛ لو الـ Skill ماظهرتش راجع الـ Docs بتاعة الـ Agent.

## أي LLM تاني (Grok، Perplexity، DeepSeek، Copilot، Le Chat، Models محلية...)

1. نزّل `ai-outreach-prompt.md` (النسخة الكاملة) أو `ai-outreach-lite.md` (الخفيفة).
2. ارفع النسخة الكاملة كـ Attachment في أول رسالة، أو حطها في الـ Knowledge. خانة الـ Custom Instructions صغيرة عليها: حط فيها الخفيفة.
3. ابعت معاه:

</div>

```text
اقرا الملف المرفق كله واشتغل بيه. عايز أكتب أول رسالة لـ Lead.
```

<div dir="rtl">

- **Models محلية (Ollama، LM Studio):** النسخة الكاملة حوالي 45 ألف Token، فاختار Model الـ Context بتاعه 64K على الأقل. لو الـ Model أصغر استخدم الـ Lite (حوالي 1,500 Token). واعرف إن جودة اللهجات بتفرق جداً من Model للتاني.
- **عن طريق الـ API:** ابعت محتوى الملف في الـ `system` message.

---

## بعد التثبيت

**عايز رسالة واحدة دلوقتي؟** الصق بيانات الـ Lead وقول بتبيع إيه. مفيش Setup.

**عايز تشتغل على List؟**

1. **ابدأ الـ Setup** (رسالة واحدة، حوالي 3 دقايق. الكامل ربع ساعة لو فريق أو أكتر من سوق): اكتب `ابدأ الـ Setup بتاع الـ AI Outreach`. جهّز: جملة عن اللي بتبيعه، الـ Success Stories اللي مسموح تتقال، ورسالتين لـ خمسة كتبتهم وجالك عليهم رد.
2. **اديه الـ Leads:** لو بتستخدم الـ [AI SDR Skill](https://github.com/naderalawadii/ai-sdr-skill-alawadi) هيقرا الـ `lead-sheet.csv` من نفس الـ Workspace. لو لأ، ارفع الـ List بتاعتك Excel أو CSV زي ما هي.
3. **اقرا الـ Pack وابعت.** كل رسالة معاها الـ Facts اللي اتبنت عليها عشان تتأكد منها، ولينك يفتحلك الإيميل أو الواتساب جاهز.
4. **قوله مين رد.** كده الـ Batch اللي بعده بيتحسن.

## لو حاجة وقفت

| المشكلة | الحل |
|---|---|
| `python` مش موجود | اكتب `python3` على Mac و Linux، و `py` على Windows |
| "is open in another program" | اقفل الملف في Excel وشغّل نفس الأمر تاني. مفيش حاجة ضاعت |
| الـ Skill مش بتشتغل لوحدها | اكتب اسمها صريح: `استخدم الـ ai-outreach skill` |
| رفع الـ zip بيفشل | ارفع الملف زي ما نزل من غير ما تفكّه أو تغيّر اسمه. لو مكمّل يفشل جرّب من متصفح تاني |
| صفحة الـ Skills مش موجودة | حسابك تبع شركة والـ Admin قافلها، أو الخطة مابتدعمهاش. استخدم `ai-outreach-prompt.md` |
| بيقولك مش قادر يشغّل Python | فعّل الـ Code execution. لو مش متاح، الـ Skill هتعمل الفحص بالقراية وتقولك |
| اللهجة مش مظبوطة | حط ٢ لـ ٥ رسايل حقيقية من السوق ده في `voice.md`، واكتب الكلمات اللي بتستخدمها واللي مابتستخدمهاش. وخلّي حد من أهل السوق يقرا |
| الرسايل طالعة عامة | الـ Lead مفيهوش Signal بمصدر. ضيف خبر ولينكه في الـ List، أو زوّد الـ Success Stories في الـ Setup |
| بيتخطى Leads كتير | اسأله: `ليه الـ Leads دي اتخطت؟` هيقولك السبب لكل واحد (مفيش إيميل صالح، عميل حالي، بلد محتاج موافقة...) |
| الـ Leads بتتكتبلها رسايل تاني | الـ Workspace مش محفوظ في مكان ثابت. اطلب منه ينقله لفولدر دايم أو Drive |

## التحديث والحذف

- **التحديث:** نزّل `ai-outreach.zip` الجديد وارفعه مكان القديم. في Claude Code: `claude plugin marketplace update ai-outreach-skill` وبعدها `claude plugin update ai-outreach@ai-outreach-skill`. بياناتك في الـ Workspace مش بتتأثر.
- **الحذف:** امسح الـ Skill من صفحة الـ Skills. الـ Workspace بتاعك بيفضل عندك.

</div>
