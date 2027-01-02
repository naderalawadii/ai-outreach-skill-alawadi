# وداعاً للرسالة المنسوخة · Goodbye, copy-paste outreach

**AI Outreach Skill:** an open-source skill that turns Claude, ChatGPT, Gemini or any LLM into the person who writes your first message to every qualified lead: one lead, one message, built from real evidence, in the reader's own register. Email, LinkedIn and WhatsApp. Egyptian, Saudi, Gulf, light Arabic, formal Arabic and English.

**مش تقني؟ [ابدأ من هنا](docs/start-here-ar.md)** · **Not technical? [Start here](docs/start-here-en.md)**

[العربية](#العربية) · [English](#english) · [دليل التثبيت](docs/install-guide-ar.md) · [Install guide](docs/install-guide-en.md) · [جرّبها من الموبايل](#mobile)

---

<a name="العربية"></a>

<div dir="rtl">

## العربية

### وداعاً لـ "أتمنى أن تكون بخير، نحن شركة رائدة في..."

الـ Qualified Lead وصلك. Hot، صانع قرار، وعنده سبب يشتري دلوقتي.

وبعدين الـ Rep بيبعتله نفس الرسالة اللي بعتها لـ 200 واحد قبله: "أتمنى أن تكون بخير، نحن شركة رائدة في تقديم الحلول المتكاملة، هل يمكننا تحديد موعد؟"

والـ Lead اللي اتصرف عليه Credits ووقت بيتحرق في أول رسالة.

دلوقتي، وبشكل مجاني، Skill واحدة بتكتب لكل Lead رسالته هو.

**هتاخد منك:**

- انت مين وبتبيع إيه، في جملة واحدة
- الـ Success Stories والأرقام اللي مسموح تتقال
- رسالتين لـ خمسة كتبتهم بإيدك وجالك عليهم رد، عشان تكتب بصوتك انت

**وهتعمل لكل Lead:**

> تختار القناة ← تختار النبرة ← تبني الرسالة من الدليل ← تفحصها ← تسلّمها جاهزة للإرسال

**كل اللي عليك تقرا وتدوس Send.**

---

### مش تقني؟

**[ابدأ من هنا](docs/start-here-ar.md)**: خطوات بسيطة من غير أي برمجة، وجُمل جاهزة تقولها للـ Assistant.

<p align="center"><img src="docs/img/messages-page-ar.png" width="300" alt="صفحة الرسايل على الموبايل: كل رسالة بزرار نسخ وزرار إرسال"></p>

دي اللي بتستلمها: صفحة بتفتح على موبايلك، كل رسالة فيها زرار ينسخها وزرار يفتحها في الإيميل أو الواتساب أو LinkedIn، وتعلّم على مين رد.

---

<a name="mobile"></a>

### جرّبها من موبايلك في دقيقة

من غير تثبيت ومن غير Tools:

1. افتح ملف [`dist/ai-outreach-lite.md`](dist/ai-outreach-lite.md) وانسخه كله.
2. الصقه في Claude أو ChatGPT أو Gemini أو أي LLM.
3. ابعتله بيانات الـ Lead (الاسم، المنصب، الشركة، البلد، وأي خبر عن شركته) وانت بتبيع إيه.

هتاخد الرسالة، وليه اتكتبت كده، وإيه اللي لازم تتأكد منه قبل ما تبعت.

دي النسخة الخفيفة لـ Lead واحد. النسخة الكاملة بتشتغل على الـ List كلها وبتفحص كل رسالة بـ Script. [التثبيت تحت](#install-ar).

---

### ٦ نبرات: كل عميل بلغته

| النبرة | لمين | نفس السؤال بكل نبرة |
|---|---|---|
| **مصري** | مصر | متابعة العروض عندكم بتبقى مع كل مندوب، ولا مع حد واحد؟ |
| **سعودي** | السعودية | متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟ |
| **خليجي** | الإمارات، الكويت، قطر، البحرين، عُمان | متابعة العروض عندكم: مع كل مندوب، ولا عند شخص واحد؟ |
| **عربي لايت** | الشام، العراق، المغرب العربي، أو أي حد مش متأكد منه | من يتابع العروض المفتوحة عندكم اليوم: كل مندوب وحده، أم شخص واحد؟ |
| **فصحى** | الجهات الحكومية، البنوك، والمناصب العليا | هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟ |
| **English** | أي حد تاني | Who follows open quotes today: each rep, or one person? |

الـ Skill بتختار النبرة من بلد الـ Lead، وانت تقدر تغيّرها لكل بلد ولكل قناة ولكل Lead. الفصحى مابتتختارش من البلد لوحده: قول للـ Assistant لو الجهة حكومية أو بنك.

والأهم: **بتقرّب من لهجة العميل من غير ما تقلّدها.** مصري بيكتب لسعودي؟ بتشيل "عايز" و"دلوقتي" و"إزاي"، وتستخدم تحيته وأدبه، من غير ما تمثّل لهجة مش بتاعتك.

### قبل وبعد

**قبل:**

</div>

```text
Subject: Re: عرض خاص

عزيزي {{first_name}}،
أتمنى أن تكون بخير. نحن شركة رائدة في حلول المبيعات.
زي ما اتفقنا، نظامنا ضاعف مبيعات عملائنا بنسبة 300%. النتيجة مضمونة!!
ممكن نعمل مكالمة بكرة الساعة 10؟ ولا الأسبوع الجاي أحسن؟
```

<div dir="rtl">

**بعد (Lead سعودي، خبر توسع بمصدره):**

</div>

```text
Subject: مركز جدة الجديد وفريق المبيعات

م. فهد، السلام عليكم ورحمة الله

قرأت خبر افتتاح مركز التوزيع الجديد في جدة، وأنكم توظفون 6 مندوبي مبيعات له.

عادةً مع فريق جديد بهذا الحجم، أول شيء يضيع على مدير المبيعات هو متابعة
عروض الأسعار: أي عرض واقف، وعند من، وليش.

هذا بالضبط اللي نشتغل عليه في راوي. موزّع أغذية في الرياض اختصر مدة إصدار
عروض الأسعار من 3 أيام إلى 4 ساعات خلال ربع واحد.

متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟ وإذا يناسبك
أرسل لك صفحة واحدة توضح كيف سووها.

وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.
```

<div dir="rtl">

(الشركات والأسماء في الأمثلة كلها تجريبية.)

### الغلطات اللي خلصت

| الغلطة | الـ Skill بتعمل إيه |
|---|---|
| "بعت نفس الرسالة للكل" | كل رسالة بتتبني من الـ Facts بتاعة الـ Lead ده بس. ولو رسالتين طلعوا شبه بعض، الفحص بينبّهك. |
| "نسي `{{first_name}}` في الرسالة" | أي Placeholder أو `[Company]` بيوقف الرسالة ومابتتسلّمش. |
| "ألّف رقم من دماغه" | أي رقم مش موجود في الـ Facts أو في الـ Success Stories بتاعتك بيترفض. مفيش 300% من الهوا. |
| "قال للعميل 'زي ما اتفقنا' وهما عمرهم ما اتكلموا" | مفيش "Re:" ولا "متابعةً لحديثنا" في أول رسالة، إلا لو فيه علاقة مسجلة فعلاً. |
| "كتب عن خبر من غير مصدر" | الـ Signal اللي من غير لينك مابيتقالش. ولو قديم مابيتقالش عليه "مؤخراً". |
| "كتب اسم عميل تاني في الرسالة" | الفحص بيمسك اسم أي Lead تاني أو شركته اتنسخ بالغلط. |
| "ذكر اسم عميل مش مسموح يتذكر" | كل Success Story متعلّم عليها: الاسم يتقال ولا لأ. |
| "كلّم سعودي بالمصري" | النبرة من بلد العميل، والفحص بيلقط كلمات اللهجة الغلط. |
| "بعت واتساب لواحد مايعرفوش" | الواتساب مقفول إلا لو فيه علاقة مسجلة. عايز الرسايل تبقى جاهزة لحد ما يوافقوا؟ وضع `hold` بيكتبها ويقفل عليها الإرسال لحد ما تسجّل الموافقة والرقم. |
| "LinkedIn قطع الرسالة" | الـ Connection Note بـ 200 حرف، والـ Skill بتعدّ وبتحسب رصيد الشهر. |
| "بعت لعميل عندنا، أو لحد قال ماتكلمونيش" | قائمة الاستبعاد بتتقري قبل أي حاجة. واللي يقول "شيلوني" بيتضاف ليها فوراً. |
| "خمّن إن العميل راجل والعميلة طلعت ست" | مفيش "أستاذ" ولا "أستاذة" بالتخمين من الاسم. من غير لقب في الداتا، التحية بتتكتب من غيره، والفحص بينبّهك لو لقب اتحط. |

### بتشتغل إزاي؟

**مرة واحدة (Setup):** رسالة واحدة منك في حوالي ٣ دقايق وتبدأ. أو الكامل في حوالي ربع ساعة: انت مين وبتبيع إيه ← الـ Success Stories ← صوتك في الكتابة ← الأسواق والنبرات ← القنوات وقواعدها ← Pilot على ٣ لـ ٥ Leads قدامك.

**كل Batch:**

</div>

```text
تقرا الـ Leads (Hot و Warm)  →  تستبعد العملاء واللي اتكلموا قبل كده
→  تختار القناة: Email / LinkedIn / WhatsApp  →  تختار النبرة
→  تجمع الـ Facts اللي ليها مصدر  →  تكتب: خبر عنه ← يعني إيه ليه ← بنعمل إيه ← سؤال واحد
→  فحص: 21 غلطة بتوقف الرسالة + 25 تنبيه  →  صفحة رسايل للموبايل + Pack + Sheet
→  انت تبعت  →  تسجّل مين رد  →  الـ Batch اللي بعده يتحسن
```

<div dir="rtl">

**٥ أوضاع:** Setup · Write (لـ List كاملة) · Instant (Lead واحد من غير أي إعداد) · Critique (قيّم رسالة انت كاتبها، بدرجة من 100 وسبب كل نقطة) · Review (مين رد وإيه اللي شغال).

### مكمّلة للـ AI SDR Skill

الـ [AI SDR Skill](https://github.com/naderalawadii/ai-sdr-skill-alawadi) بتجيبلك الـ Qualified Leads كل يوم، ومعاهم "ليه دلوقتي" والمصدر. الـ Skill دي بتقرا نفس الـ Lead Sheet من نفس الـ Workspace وتكتب لكل Lead رسالته الأولى.

مش بتستخدم الـ AI SDR؟ عادي. اديها أي List عندك (Excel أو CSV، زي ما هي)، أو الصق بيانات Lead واحد.

<a name="install-ar"></a>

### التثبيت

انسخ الرسالة دي وابعتها لـ Claude أو ChatGPT أو Gemini، وهو هيكمل:

</div>

```text
ثبّت وشغّل الـ AI Outreach Skill من الـ repo ده:
https://github.com/naderalawadii/ai-outreach-skill-alawadi
اقرا ملف INSTALL.md واتبعه، وبعدين ابدأ معايا.
```

<div dir="rtl">

مانفعش؟ أو بتستخدم LLM تاني؟ **[دليل التثبيت خطوة بخطوة لأي LLM](docs/install-guide-ar.md).**

| عندك إيه | تستخدم إيه |
|---|---|
| موبايل وعايز تجرب دلوقتي | انسخ [`dist/ai-outreach-lite.md`](dist/ai-outreach-lite.md) والصقه في أي Chat |
| Claude / ChatGPT / Gemini | ارفع [`dist/ai-outreach.zip`](dist/ai-outreach.zip) من صفحة الـ Skills |
| Claude Code | `/plugin marketplace add naderalawadii/ai-outreach-skill-alawadi` ثم `/plugin install ai-outreach@ai-outreach-skill` |
| Codex / Gemini CLI / Cursor / Copilot | `npx skills add naderalawadii/ai-outreach-skill-alawadi` |
| أي LLM تاني (Grok, Perplexity, DeepSeek, Model محلي...) | الـ Skill كلها في ملف واحد: [`dist/ai-outreach-prompt.md`](dist/ai-outreach-prompt.md) |

### الكلام الصريح

- **الـ Skill مابتبعتش.** بتكتب Drafts وانت اللي تدوس Send. مفيش Automation على حسابك في LinkedIn أو WhatsApp، عشان ده اللي بيقفل الحسابات.
- **مفيش وعد بنسبة رد.** الرسالة الصح بتزوّد فرصتك، بس الـ Lead الغلط مفيش رسالة هتنقذه. والـ Skill هتقولك لما الأرقام أقل من إنها تتقرا.
- **لو مفيش معلومة، مش هتألّف.** Lead من غير Signal بياخد رسالة قصيرة صريحة مبنية على منصبه، ومعاها سطر بيقولك إيه اللي ناقص عشان تبقى أقوى.
- **القانون في السعودية ومصر.** قانون حماية البيانات في البلدين بيطلب موافقة مسبقة قبل الرسايل التسويقية للأفراد، ومفيهوش استثناء واضح للـ B2B. الـ Skill بتعلّم على الـ Leads دي وبتشرحلك اختياراتك في الـ Setup، والقرار قرارك انت ومستشارك القانوني. التفاصيل والمصادر في [`compliance.md`](skills/ai-outreach/references/compliance.md). ده مش استشارة قانونية.
- **اللهجات محتاجة عين من أهلها.** النبرة السعودية والخليجية مكتوبين بعناية، بس قبل أول Batch حقيقي خلّي حد من السوق نفسه يقرا رسالتين، وحط ملاحظاته في `voice.md`.
- **الفحص مش شهادة صدق.** بيمسك الرقم المتألّف والاسم الغلط والوعد الكداب، بس مايعرفش لو انت فعلًا سمعت الـ Podcast بتاعه. اقرا كل رسالة قبل ما تبعتها.
- **الـ Follow-up مش هنا.** الـ Skill دي للرسالة الأولى بس. المتابعة بعد كده Skill لوحدها.
- **بياناتك عندك.** الـ Workspace والـ Leads بيتحفظوا عندك، مش في الـ repo ده. والـ Script مابيتصلش بالإنترنت.

### جرّب الـ Script في دقيقة

</div>

```bash
git clone https://github.com/naderalawadii/ai-outreach-skill-alawadi.git && cd ai-outreach-skill-alawadi
cp -r examples/demo ./outreach-demo
python skills/ai-outreach/scripts/outreach.py init   -w ./outreach-demo
python skills/ai-outreach/scripts/outreach.py brief  -w ./outreach-demo --date 2026-03-10
python skills/ai-outreach/scripts/outreach.py check  -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-bad.json
python skills/ai-outreach/scripts/outreach.py commit -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-good.json
```

<div dir="rtl">

هتشوف ٨ Leads تجريبية: ٦ ليهم طريق و٢ اتشالوا (واحد عميل حالي، وواحد مفيش غير رقم تليفونه ومفيش علاقة). الـ `check` هيمسك ٣ رسايل وحشة بـ 15 غلطة، والـ `commit` هيطلّع Pack فيه ٥ رسايل بـ ٥ نبرات. التفاصيل في [`examples/`](examples/README.md).

### تابعني

قنواتي:

[YouTube](https://www.youtube.com/@naderalawadiofficial) · [Facebook](https://www.facebook.com/share/1HJVmhhFjQ/) · [Instagram](https://www.instagram.com/nader.alawadi.sales) · [LinkedIn](https://www.linkedin.com/in/al-awadii) · [TikTok](https://www.tiktok.com/@naderalawadi.saleswithai)

</div>

---

<a name="english"></a>

## English

### Goodbye, "I hope this email finds you well"

The qualified lead arrived. Hot, a decision maker, with a reason to buy now.

Then the rep sends it the message the last 200 people got: "I hope this finds you well. We are a leading provider of integrated solutions. Can we book a call?"

A lead that cost credits and time is burned by its first message.

Now, for free, one skill writes each lead its own.

**It takes from you:**

- Who you are and what you sell, in one sentence
- The results and client stories you are allowed to mention
- Two to five messages you wrote yourself that got replies, so it writes in your voice

**For each lead it:**

> picks the channel → picks the tone → builds the message from evidence → checks it → hands it over ready to send

**You read it and press send.**

### Not technical?

**[Start here](docs/start-here-en.md)**: plain steps, no coding, and the exact sentences to say.

What you receive is one page that opens on your phone: each message has a button to copy it and one to open it in email, WhatsApp or LinkedIn, and you tap who replied.

### Try it from your phone in a minute

No install, no tools:

1. Open [`dist/ai-outreach-lite.md`](dist/ai-outreach-lite.md) and copy all of it.
2. Paste it into Claude, ChatGPT, Gemini or any LLM.
3. Send the lead (name, role, company, country, anything that happened at their company) and what you sell.

You get the message, why it is written that way, and what to verify before sending. That is the light edition for one lead. The full skill works through a whole list and checks every message with a script.

### Six tones

| Tone | For | The same question in each |
|---|---|---|
| **Egyptian** (`ar-EG`) | Egypt | متابعة العروض عندكم بتبقى مع كل مندوب، ولا مع حد واحد؟ |
| **Saudi** (`ar-SA`) | Saudi Arabia | متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟ |
| **Gulf** (`ar-GULF`) | UAE, Kuwait, Qatar, Bahrain, Oman | متابعة العروض عندكم: مع كل مندوب، ولا عند شخص واحد؟ |
| **Light Arabic** (`ar-WHITE`) | Levant, Iraq, North Africa, or anyone you are unsure of | من يتابع العروض المفتوحة عندكم اليوم: كل مندوب وحده، أم شخص واحد؟ |
| **Formal Arabic** (`ar-MSA`) | Government, banks, very senior readers | هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟ |
| **English** (`en`) | Everyone else | Who follows open quotes today: each rep, or one person? |

The tone comes from the lead's country and can be set per country, per channel and per lead. Formal Arabic is never picked by country alone: you or the AI set it for a ministry, a bank or a very senior reader. The rule that matters most: **move toward the reader's dialect without imitating it.** An Egyptian writing to Riyadh drops the Egyptian markers and adopts Saudi courtesies; they do not perform an accent.

### The mistakes that are over

| The mistake | What the skill does |
|---|---|
| "Same message to everyone" | Each message is built from that lead's facts only. Two messages that come out nearly identical are flagged. |
| "Left `{{first_name}}` in" | Any placeholder stops the message from being filed. |
| "Made up a number" | A number that is in none of the lead's facts or your own proof points is rejected. |
| "Wrote 'as discussed' to a stranger" | No "Re:", no "following up" in a first message unless a relationship is on record. |
| "Quoted news with no source" | A signal without a link cannot be stated; an old one cannot be called recent. |
| "Another lead's name in the message" | The check catches any other lead's name or company pasted in. |
| "Named a client we may not name" | Every proof point records whether the client may be named. |
| "Egyptian dialect to a Saudi buyer" | Tone follows the reader's country and the check catches words from the wrong register. |
| "WhatsApped a stranger" | WhatsApp is closed unless a relationship is recorded. Want the messages ready while you ask for agreement? `hold` writes them and gives no way to send until the agreement and the number are recorded. |
| "LinkedIn cut the note off" | Connection notes are held to 200 characters and counted against the month's allowance. |
| "Wrote to a client, or to someone who said stop" | Exclusions are read first, and an opt-out is added to them the same day. |
| "Guessed Mr. for a Ms." | No gendered title is guessed from a name. Without a title in the data, the greeting is written without one, and the check warns if one slips in. |

### How it works

**Once (setup):** one message from you, about 3 minutes, and it starts. Or the full version, about 15: sender and offer → proof → your voice → markets and tones → channels and rules → a pilot on three to five leads while you watch.

**Every batch:**

```text
read the leads (Hot and Warm)  →  drop clients and anyone already contacted
→  choose the channel: email / LinkedIn / WhatsApp  →  choose the tone
→  collect the facts that have a source  →  write: their fact → what it means for them → what we do → one question
→  check: 21 errors that stop a message + 25 warnings  →  a page for your phone + a pack + a sheet
→  you send  →  record who replied  →  the next batch is better
```

**Five modes:** Setup · Write (a whole list) · Instant (one lead, no setup) · Critique (a message you wrote, scored out of 100 with the reason for each part) · Review (who replied and what is working).

### Built to follow the AI SDR skill

The [AI SDR skill](https://github.com/naderalawadii/ai-sdr-skill-alawadi) delivers qualified leads every day with a "why now" and its source. This skill reads the same lead sheet in the same workspace and writes each lead's first message. Not using it? Give this skill any list, Excel or CSV, or paste one lead.

### Install

Send this to Claude, ChatGPT or Gemini:

```text
Install and run the AI Outreach skill from this repo:
https://github.com/naderalawadii/ai-outreach-skill-alawadi
Read INSTALL.md and follow it, then start with me.
```

Didn't work, or using another LLM? **[Step-by-step install guide for any LLM](docs/install-guide-en.md).**

| You have | Use |
|---|---|
| A phone and one minute | Copy [`dist/ai-outreach-lite.md`](dist/ai-outreach-lite.md) into any chat |
| Claude / ChatGPT / Gemini | Upload [`dist/ai-outreach.zip`](dist/ai-outreach.zip) on the Skills page |
| Claude Code | `/plugin marketplace add naderalawadii/ai-outreach-skill-alawadi` then `/plugin install ai-outreach@ai-outreach-skill` |
| Codex / Gemini CLI / Cursor / Copilot | `npx skills add naderalawadii/ai-outreach-skill-alawadi` |
| Any other LLM (Grok, Perplexity, DeepSeek, a local model...) | The whole skill in one file: [`dist/ai-outreach-prompt.md`](dist/ai-outreach-prompt.md) |

### Straight talk

- **It does not send.** It writes drafts; you press send. It never automates your LinkedIn or WhatsApp account, because that is what gets accounts restricted.
- **No promised reply rate.** A good message improves your odds; no message rescues the wrong lead. The skill tells you when the numbers are too small to read.
- **The check is not proof of truth.** It catches an invented number, a wrong name and a false promise. It cannot know whether you really heard their podcast. Read every message before you send it.
- **With nothing to say, it will not invent.** A lead with no signal gets a short, honest message built on their role, and a line telling you what fact would make it stronger.
- **The law in Saudi Arabia and Egypt.** Both countries' data protection laws ask for prior consent before marketing messages to individuals, with no clear B2B exception. The skill flags those leads and sets out your options during setup; the decision belongs to you and your counsel. Details and sources are in [`compliance.md`](skills/ai-outreach/references/compliance.md). This is not legal advice.
- **Dialects need a native eye.** The Saudi and Gulf registers are written with care, but before the first real batch have someone from that market read two messages and put their corrections in `voice.md`.
- **Follow-up is not here.** This skill writes the first message. What comes after is a separate skill.
- **Your data stays with you.** The workspace and the leads live on your side, never in this repository, and the script makes no network calls.

### Try the script in a minute

```bash
git clone https://github.com/naderalawadii/ai-outreach-skill-alawadi.git && cd ai-outreach-skill-alawadi
cp -r examples/demo ./outreach-demo
python skills/ai-outreach/scripts/outreach.py init   -w ./outreach-demo
python skills/ai-outreach/scripts/outreach.py brief  -w ./outreach-demo --date 2026-03-10
python skills/ai-outreach/scripts/outreach.py check  -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-bad.json
python skills/ai-outreach/scripts/outreach.py commit -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-good.json
```

Eight made-up leads: six get a route and two are dropped (an existing client, and one with only a phone number and no relationship). `check` catches three bad drafts with 15 errors between them, and `commit` produces a pack of five messages in five tones. See [`examples/`](examples/README.md).

### Follow me

My channels:

[YouTube](https://www.youtube.com/@naderalawadiofficial) · [Facebook](https://www.facebook.com/share/1HJVmhhFjQ/) · [Instagram](https://www.instagram.com/nader.alawadi.sales) · [LinkedIn](https://www.linkedin.com/in/al-awadii) · [TikTok](https://www.tiktok.com/@naderalawadi.saleswithai)

---

## What's in the repo

```text
skills/ai-outreach/
  SKILL.md                    the skill: ground rules and the five modes
  references/                 nine guides the skill opens when it needs them
    setup-interview.md        what to ask, and how
    personalization.md        turning a fact into a reason to write
    writing-rules.md          structure, subject lines, asks, the checklist
    channels.md               email, LinkedIn, WhatsApp: limits and habits
    tones.md                  the six registers
    examples.md               worked examples, good and bad
    workflow.md               every command, file, flag, code and config key
    compliance.md             consent, opt-out and platform rules, with sources
    review-and-learning.md    replies, stats, what to change
  scripts/outreach.py         briefs, channel and tone rules, the checks, the pack, the log, stats
  assets/templates/           workspace templates
  assets/lite-prompt.md       the one-message edition
dist/ai-outreach.zip          the skill, ready to upload
dist/ai-outreach-prompt.md    the skill as one file, for any LLM
dist/ai-outreach-lite.md      the light edition: paste it into any chat
docs/                         install guides (Arabic and English)
examples/demo/                a made-up workspace to try the script
tests/                        tests for the script, the docs and the packages
INSTALL.md                    instructions an AI assistant follows to install the skill
```

## Development

```bash
python -m unittest discover -s tests   # run the tests
python tools/package.py                # rebuild dist/ after any change under skills/ai-outreach/
```

`outreach.py` uses only the Python standard library (3.9+) and makes no network calls.

## License

[MIT](LICENSE). Use it, change it, ship it.
