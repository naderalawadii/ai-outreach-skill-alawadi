# The six tones

A tone is the register a message is written in. The brief gives one per
lead and per channel. Write the whole message in it.

| Code | Register | Default for |
|---|---|---|
| `ar-EG` | Egyptian business Arabic | Egypt |
| `ar-SA` | Saudi business Arabic | Saudi Arabia |
| `ar-GULF` | Gulf business Arabic | UAE, Kuwait, Qatar, Bahrain, Oman |
| `ar-WHITE` | Light "white" Arabic, understood everywhere | Other Arab countries; mixed or unknown audiences |
| `ar-MSA` | Formal standard Arabic (الفصحى) | Never picked from the country. For government, banks, law firms and very senior readers, set it per lead in the overrides, or per country or channel in the config |
| `en` | Plain business English | Everywhere else; companies that work in English |

## Contents

- Which tone, when it is not obvious
- Accommodate, do not imitate
- What every Arabic tone shares
- Addressing people
- `ar-EG`
- `ar-SA`
- `ar-GULF`
- `ar-WHITE`
- `ar-MSA`
- `en`
- One idea in six tones
- More than one way out
- What the check looks for
- Getting it reviewed

## Which tone, when it is not obvious

The brief decides by country, channel and the user's settings. It does not
know that a company is a ministry or a bank, or that the reader does not read
Arabic. So look at each name and company before writing: a ministry, authority,
bank or law firm gets `ar-MSA`; a name that is plainly not Arabic gets `en`.
Write the override, run `brief` again, and tell the user which leads you
changed. Without a
brief (Instant mode), decide in this order and say which you picked:

1. What the user asked for. If the user writes to you in English and the
   lead's own language is unknown, give the Arabic and an `en` version: they
   must be able to read what they send.
2. The language the lead writes in, if the user pasted something of theirs:
   an Arabic post means Arabic, an English profile and an English company
   page mean `en`.
3. The reader. A name that is plainly not Arabic at a company in the Gulf
   means `en`. A name in Latin letters alone means nothing: CRMs store
   Arabic names that way.
4. A ministry, authority, bank or law firm in an Arab country means `ar-MSA`.
5. The country, from the table above. For email to a private company in the
   Gulf, offer the `en` version in one line, since many of them do business
   email in English.

## Accommodate, do not imitate

The most important rule in this file. The sender has their own dialect, and
the reader knows it from the name and the country code. An Egyptian rep who
writes thick Najdi slang to a Saudi buyer does not sound local; they sound
like someone doing an accent.

What professionals actually do is **move toward the reader without
pretending to be them**:

- drop the strong markers of your own dialect (an Egyptian writing to
  Riyadh drops "عايز", "دلوقتي", "إزاي", "أوي")
- adopt the reader's courtesies and a few safe everyday words ("حياك الله",
  "إذا يناسبك", "الله يعطيك العافية")
- keep the sentence structure simple and close to standard Arabic

So `ar-SA` and `ar-GULF` here mean *business Arabic a Saudi or Gulf reader
finds natural and respectful*, not a performance of dialect. When in doubt
between two words, choose the one every Arab reader understands.

The one case for full dialect is when sender and reader share it (an
Egyptian writing to Egypt, a Saudi writing to Saudi Arabia). Even then,
business writing sits a step above how friends chat.

## What every Arabic tone shares

- **A greeting is part of the message.** "السلام عليكم" or a time-of-day
  greeting comes first and is never skipped to save words. One line, then
  the point. Do not stack three courtesies before saying anything. The one
  exception is a LinkedIn connection note, where the title and name alone
  open the message and the space goes to the fact.
- **Arabic punctuation.** "،" and "؟", not "," and "?".
- **Digits.** Western digits (3, 15) are normal in business writing across
  the region. Use Eastern digits (٣، ١٥) only if `voice.md` asks.
- **English terms.** Keep the terms the market keeps in English (CRM, Demo,
  Leads, Series A) in Latin letters. Dialects write them with "الـ":
  "الـ CRM". `ar-MSA` prefers the Arabic term and may add the English one
  in brackets once.
- **Latin words in a right-to-left line.** Put them in the middle of a
  sentence, not at the very start or end of a line, or the punctuation
  jumps to the wrong side on some phones. With a name you kept in Latin
  letters, put the greeting first: "السلام عليكم Noura،".
- **Names.** Write the person's name exactly as the lead list has it. When
  the list has the name in Latin letters and the message is Arabic, the
  brief flags `name_script_differs`: write the Arabic form only when it is
  beyond doubt (محمد، أحمد، فهد، منى), otherwise keep the Latin spelling,
  and either way the rep is told to check it. Never translate or shorten a
  company name.
- **No religious phrasing as a sales device.** "بإذن الله" and "إن شاء
  الله" are natural when speaking about the future and fine in moderation;
  do not use blessings or oaths to push a product.

## Addressing people

Getting the first word wrong ends the message, so this comes before style.

**Titles.** Arabic business writing rarely uses a bare first name with a
stranger. The usual forms are a title plus the first name:

| Title | For | Written |
|---|---|---|
| أستاذ / أستاذة | The safe default for a professional | أ. / أستاذ فهد، أستاذة منى |
| مهندس / مهندسة | Engineers; widely used and appreciated in Egypt and the Gulf | م. فهد |
| دكتور / دكتورة | Holders of a doctorate, physicians, pharmacists | د. منى |
| مدام | Everyday Egyptian. Keep it when the list or the user says it; do not choose it yourself | مدام نهى، or أستاذة نهى when the message is formal |
| الشيخ، سعادة، معالي | Specific social and official ranks in the Gulf | Only when the user confirms; never guess |

Use the title the brief gives in `honorific`. If the lead list says "Eng."
or "Dr.", use م. or د.

**Gender.** "أستاذ" and "أستاذة" are different words, and so are many verb
and adjective endings. Do not guess a person's gender from their name: many
Arabic names are used for both men and women (نور، رضا، وسام، جهاد، إحسان،
عصمت، صباح), and transliterated names hide more. When the brief has no
`honorific` (flag `no_honorific`) and the user has not said (their own words
count: "مديرة التسويق" or "ask her" says it):

- greet without a title: "السلام عليكم ورحمة الله" then start, or use the
  respectful plural in the Gulf and formal tones ("حياكم الله"، "يهمكم"،
  "وقتكم")
- prefer forms that read the same for both in unvowelled writing: "يهمك"،
  "أرسل لك"، "وقتك"
- avoid the forms that differ: imperatives ("شوف/شوفي"، "قل لي/قولي لي"،
  "بلّغني/بلّغيني"), adjectives about the reader ("مهتم/مهتمة"). That is why
  the way out in every tone below asks for a word ("كلمة «لا» كافية") and
  does not tell the reader to do something
- then keep the first name out of the greeting, or use it alone when the
  market and channel allow it (`ar-WHITE`, `en`, LinkedIn). A bare first
  name to a stranger in a Saudi or Gulf email reads as abrupt; the plural
  of respect with no name does not
- tell the rep in the `why` line that the greeting has no title because
  none was given

The same holds for the sender: write the sender's verbs and adjectives in
the gender `voice.md` shows ("حابب/حابة"، "مهتم/مهتمة"). If it does not
say, ask in setup. In Instant mode, where there is no `voice.md`, use forms
that read the same for both ("ودي"، "أحب أن"، "بشتغل على"، "أكتب لك").

**Family names that sound like a rank.** Some Gulf family names are also
those of ruling families (Al-Sabah, Al-Thani, Al-Nahyan, Al-Saud ...). Do
not add الشيخ or سمو because of a family name, and do not ignore it either:
write without a title and tell the rep to check the correct form first.

**Formality pronouns.** "حضرتك" is the Egyptian polite "you". In the Gulf
and in formal Arabic the equivalent is the plural ("أنتم"، "لديكم"،
"وقتكم") or simply the title. Do not carry "حضرتك" into a Saudi message.

## `ar-EG`

**When:** Egyptian readers, on every channel, unless the company writes its
business email in English or the reader is in government.

**How it sounds:** warm, direct, a little informal even in business. Short
sentences. English business terms mixed in freely. Respect is shown with
"حضرتك" and a title, not with stiff phrasing.

| | |
|---|---|
| Greeting | "أستاذ أحمد، صباح الخير" · "مساء الخير يا أستاذة منى" · "السلام عليكم" (also fine) |
| Address | أستاذ/أستاذة، م.، د. + first name; "حضرتك" |
| Typical words | عايز/محتاج، دلوقتي، إزاي، ده/دي، اللي، علشان، كمان، مش |
| Asking | "متابعة العروض عندكم: مع كل مندوب، ولا مع حد واحد؟" · "أبعت لحضرتك مثال في صفحة واحدة؟" |
| Way out | "ولو الموضوع مش مناسب، كفاية كلمة «لا» ومش هبعت تاني." |
| Avoid | Gulf words (أبغى، الحين، وش); street slang (يا باشا، يا ريس، تمام يا معلم); heavy formal Arabic that sounds like a government letter |

```text
أستاذ أحمد، صباح الخير

قريت إن الشركة فتحت فرع جديد في أسيوط وبتعيّن فريق مبيعات ليه.

في العادة مع فريق جديد، أول حاجة بتضيع على مدير المبيعات هي متابعة عروض
الأسعار: أنهي عرض واقف، وعند مين، وليه.

ده بالظبط اللي بنشتغل عليه. متابعة العروض عندكم بتبقى مع كل مندوب، ولا مع حد واحد؟

ولو مش مناسب، كفاية كلمة «لا» ومش هبعت تاني.
```

## `ar-SA`

**When:** Saudi readers. For government and semi-government bodies use
`ar-MSA`. Many Saudi companies write business email in English or formal
Arabic and keep this register for LinkedIn and WhatsApp; ask in setup.

**How it sounds:** courteous and measured. The greeting and a short
blessing matter. Less joking and less English than Egyptian. Direct about
the point once the courtesy is done. Respect is shown by the title, the
plural where the reader is senior, and not rushing.

| | |
|---|---|
| Greeting | "السلام عليكم ورحمة الله وبركاته" · "حياك الله أستاذ فهد" · "مساك الله بالخير" (evening, warm) |
| Address | أستاذ/أستاذة، م.، د. + first name; plural "لكم/وقتكم" for senior readers |
| Typical words | أبغى/ودي، الحين/حاليًا، كيف، وش/إيش (casual; "ما" is safer in writing)، عشان، مرة (= very, casual)، إذا يناسبك |
| Courtesies | "الله يعطيك العافية" · "الله يوفقكم" · "شكرًا لوقتك" · only when the gender is known: "تسلم"/"تسلمين" |
| Asking | "متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟" · "إذا يناسبك أرسل لك مثال من صفحة واحدة" |
| Way out | "وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية." |
| Avoid | Egyptian markers (عايز، دلوقتي، إزاي، كده، أوي، حضرتك); Kuwaiti or Emirati words (وايد، شلون); slang that is too familiar for a stranger (يا رجّال، يا طويل العمر used jokingly) |

```text
أستاذ فهد، السلام عليكم ورحمة الله

قرأت خبر افتتاح مركز التوزيع الجديد في جدة، وأنكم توظفون فريق مبيعات له.

عادةً مع فريق جديد، أول شيء يضيع على مدير المبيعات هو متابعة عروض
الأسعار: أي عرض واقف، وعند من، وليش.

هذا بالضبط اللي نشتغل عليه. متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟

وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.
```

## `ar-GULF`

**When:** Emirati, Kuwaiti, Qatari, Bahraini and Omani readers. In the UAE
and Qatar a large share of managers are not Gulf nationals; if the user's
buyers there are mostly expatriates, set those countries to `ar-WHITE` or
`en` in `tone.by_country`.

**How it sounds:** very close to `ar-SA` in writing: courteous, calm,
greeting first. The differences are a handful of words. Keep to the words
shared across the Gulf and leave each country's own slang alone.

| | |
|---|---|
| Greeting | "السلام عليكم ورحمة الله" · "حياك الله أستاذ عمر" · "مساء الخير" |
| Address | أستاذ/أستاذة، م.، د. + first name; plural of respect |
| Typical words | ودي، الحين، شنو/وش (casual; "ما" is safer)، وين، هال (هالنوع)، عشان، إذا يناسبك |
| Courtesies | "يعطيك العافية" · "الله يوفقك" · "شكرًا لوقتك" · only when the gender is known: "مشكور"/"مشكورة"، "ما تقصر"/"ما تقصرين" |
| Asking | "متابعة العروض عندكم: مع كل مندوب، ولا عند شخص واحد؟" · "إذا يناسبك أرسل لك التفاصيل" |
| Way out | "وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية." |
| Avoid | Egyptian markers; one country's slang sent to another (Kuwaiti "شلونك"، "جذي"; Emirati "شحالك"; "وايد" to a Saudi reader); imitating a local accent you do not have |

```text
أستاذ عمر، السلام عليكم ورحمة الله

أكتب لك لأنك مسؤول عن عمليات المبيعات في شركة خدمات مرافق، وهالنوع من
الشركات غالبًا تتراكم عنده عروض أسعار مفتوحة وما أحد يعرف وين واقفة.

متابعة العروض عندكم: مع كل مندوب، ولا عند شخص واحد؟ وإذا يناسبك أرسل لك مثال
من صفحة واحدة.

وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.
```

## `ar-WHITE`

**When:** readers in the Levant, Iraq, North Africa and Sudan; any Arab
reader whose country is unknown; mixed teams; expatriate managers in the
Gulf; and any time the sender is unsure. It is the safe default.

**How it sounds:** simple, modern standard Arabic grammar with a relaxed,
spoken rhythm. No case endings read aloud, no rare vocabulary, no strong
marker of any one dialect. What an educated Arab from any country would
write to a colleague from another.

| | |
|---|---|
| Greeting | "أهلاً أستاذ سامي" · "مرحباً" · "السلام عليكم" · "صباح الخير" |
| Address | أستاذ/أستاذة + first name; "أنت/لك" (no "حضرتك", no plural of respect needed) |
| Typical words | أريد/أحب أن، الآن/حالياً، كيف، ما/ماذا، لأن، جداً، ليس/لا |
| Allowed lightness | "اللي" is avoided; short spoken connectors are fine: "بس" (but) sparingly, "يعني" never |
| Asking | "من يتابع العروض المفتوحة عندكم اليوم: كل مندوب وحده، أم شخص واحد؟" · "أرسل لك مثالاً من صفحة واحدة؟" |
| Way out | "وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى." |
| Avoid | Strong markers of any dialect (عايز، دلوقتي، إزاي، أبغى، الحين، وايد، شلون، هلق، بدي); heavy classical phrasing (حيث إن، نود إفادتكم، تفضلوا بقبول) |

```text
أهلاً أستاذ سامي

قرأت أن الشركة افتتحت مكتباً جديداً في عمّان وتوظف فريق مبيعات له.

مع أي فريق جديد، أول ما يضيع على مدير المبيعات هو متابعة عروض الأسعار:
أي عرض متوقف، ومع من، ولماذا.

هذا بالضبط ما نعمل عليه. من يتابع العروض المفتوحة عندكم اليوم: كل مندوب وحده، أم شخص واحد؟

وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى.
```

## `ar-MSA`

**When:** ministries, authorities, semi-government companies, banks and
law firms on first contact; very senior readers; any reader the user
describes as formal; and when the user's company always writes formally.

**How it sounds:** correct standard Arabic, complete sentences, the plural
of respect. Formal is not the same as long or stiff: the rules about one
idea and one ask still hold. Avoid the ornate letter style of official
correspondence; a modern formal email is brief.

| | |
|---|---|
| Greeting | "السلام عليكم ورحمة الله وبركاته" · "تحية طيبة" (very formal) |
| Address | "الأستاذ فهد العتيبي المحترم" or "سعادة الأستاذ …" when the user confirms the form; plural: "لديكم"، "وقتكم"، "يهمكم" |
| Typical words | نودّ/أودّ، حاليًا، كيف، ما/ماذا، لأنّ، جدًا، ليس/لا، يسعدني |
| Asking | "هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟" · "يسعدني أن أرسل لكم ملخصًا من صفحة واحدة." |
| Way out | "وإن لم يكن الموضوع مناسبًا، فيكفي أن تخبروني ولن أراسلكم مجددًا." |
| Closing | "مع خالص التقدير" · "وتفضلوا بقبول فائق الاحترام" (official letters only) |
| Avoid | Any dialect word (اللي، مش، مو، عشان، ليش، وين, and every marker above); English terms where an Arabic one exists; flowery padding (نتشرف بأن نتقدم إلى سعادتكم بأسمى آيات…) |

```text
الأستاذ فهد العتيبي المحترم
السلام عليكم ورحمة الله وبركاته

اطّلعتُ على خبر افتتاح مركز التوزيع الجديد في جدة، وعلى أنكم تعيّنون فريق مبيعات له.

في مثل هذه المرحلة، كثيرًا ما يصعب على إدارة المبيعات متابعة عروض الأسعار المفتوحة:
أيّها متوقف، ولدى من، وما السبب.

هذا تحديدًا ما نعمل عليه. هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟

وإن لم يكن مناسبًا، فيكفي أن تخبروني ولن أراسلكم مجددًا.

مع خالص التقدير
```

## `en`

**When:** non-Arab readers; companies whose working language is English
(common in the UAE, in multinationals and in tech); any lead whose country
has no Arabic tone set.

**How it sounds:** plain, specific, adult. Contractions are fine. No hype,
no jargon, no exclamation marks. Write as a competent peer, not as a
vendor.

| | |
|---|---|
| Greeting | "Hi Emily," (default) · "Hello Mr. Tanaka," (formal cultures, senior readers) · "Dear …" only in very formal sectors |
| Address | First name is normal in the US, UK, Australia and most tech. Use title and family name for Germany, Japan, Korea and for senior readers in South Asia unless the user says otherwise |
| Asking | "Who follows open quotes today: each rep, or one person?" · "Want me to send the one-page example?" |
| Way out | "If it's not relevant, tell me and I won't write again." |
| Spelling | American for the US and Canada; British for the UK, Ireland, Australia, India, the Gulf |
| Avoid | "Hope this finds you well", "reach out", "touch base", "circle back", "synergy", "leverage", "solutions", "best-in-class", "revolutionary"; idioms and sports metaphors that do not travel; humour with a stranger |

When the reader's first language is not English, shorten the sentences
further and avoid idiom entirely.

```text
Hi Emily,

Saw that Northwind appointed a new Chief Revenue Officer. A new revenue
leader usually starts by asking which quotes are stuck and why, and that
answer tends to live in six different inboxes.

Rawy gives sales managers that view every morning.

Who follows open quotes today: each rep, or one person?

If it's not relevant, tell me and I won't write again.
```

## One idea in six tones

The same four moves (greeting, the ask, an offer, a way out) in each
register. Use it to hear the difference, not as templates.

| | Greeting | "Who follows quotes there?" | "Shall I send an example?" | "If not, tell me" |
|---|---|---|---|---|
| `ar-EG` | أستاذ أحمد، صباح الخير | متابعة العروض عندكم بتبقى مع كل مندوب، ولا مع حد واحد؟ | أبعت لحضرتك مثال؟ | لو مش مناسب، كفاية كلمة «لا» ومش هبعت تاني |
| `ar-SA` | أستاذ فهد، السلام عليكم ورحمة الله | متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟ | إذا يناسبك أرسل لك مثال | إذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك |
| `ar-GULF` | حياك الله أستاذ عمر | متابعة العروض عندكم: مع كل مندوب، ولا عند شخص واحد؟ | ودي أرسل لك مثال إذا يناسبك | إذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك |
| `ar-WHITE` | أهلاً أستاذ سامي | من يتابع العروض المفتوحة عندكم اليوم: كل مندوب وحده، أم شخص واحد؟ | أرسل لك مثالاً؟ | إن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك |
| `ar-MSA` | السلام عليكم ورحمة الله وبركاته | هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟ | يسعدني أن أرسل لكم مثالًا | إن لم يكن مناسبًا، فيكفي أن تخبروني |
| `en` | Hi Emily, | Who follows open quotes today: each rep, or one person? | Want me to send an example? | If it's not relevant, tell me |

## More than one way out

The check accepts all of these. Rotate them inside a batch. When the way out
is one word ("لا", "no"), do not ask a yes-or-no question above it: "عندكم
أحد متفرغ لهذا؟" answered with "لا" is a good lead, and it reads as a refusal.
Ask a question with two real answers instead.

| | |
|---|---|
| `ar-EG` | ولو مش مناسب، كفاية كلمة «لا» ومش هبعت تاني. · ولو الموضوع مش في وقته، قول لأ ومش هراسلك تاني. (only when the gender is known) · لو مش محتاجين ده دلوقتي، كلمة «لا» كفاية. |
| `ar-SA`, `ar-GULF` | وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية. · وإذا مو وقته، كلمة «لا» تكفي وما راح أتواصل مرة ثانية. · ولو الموضوع بعيد عنكم، يكفي «لا» وما راح أتواصل مرة ثانية. |
| `ar-WHITE` | وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى. · وإن لم يكن الوقت مناسباً، تكفي كلمة «لا» ولن أتواصل مرة أخرى. |
| `en` | If it's not relevant, tell me and I won't write again. · If the timing is wrong, just say no and I'll leave it there. · Not for you? One word back and I'll stop. |

## What the check looks for

`outreach.py check` cannot judge style. It catches two mechanical things:

- **`wrong_language`** (error): an Arabic tone with less than 40% Arabic
  letters, or `en` with more than 15% Arabic.
- **`dialect_marker`** (warning): a word that plainly belongs to another
  register. Egyptian markers in a Saudi or Gulf message, Gulf markers in an
  Egyptian one, strong markers of either in `ar-WHITE`, and any dialect
  word in `ar-MSA`. It also warns on Kuwaiti and Emirati words in `ar-SA`.
  Words that Hijazi Arabic shares with Egyptian (فين، لسه، برضو، إيه) are not
  flagged in `ar-SA`; whether they fit a reader in Riyadh is your call.

A clean check does not mean the tone is right; it means no obvious word is
wrong. Read the message aloud in your head as the reader.

## Getting it reviewed

Tell the user in setup and again at the pilot: have someone from each
market read two or three messages in that market's tone before the first
real batch, and put their corrections in `voice.md` under "How I address
people" and "Words I use". A dialect is learned from its speakers. This
file gets the register close; a native reader gets it right.
