# Worked examples

Every company and person here is invented. The sender in all of them is
Sara Mansour, founder of Rawy (a tool that shows distribution sales
managers which quotes are stuck, with whom and why). Her one proof point:
"A food distributor in Riyadh cut quote turnaround from 3 days to 4 hours
in one quarter" (`p1`), client not to be named. She also has a one-page
summary of that case that she may send (`p2`); without it, no message here
could offer one.

Read these for how a brief becomes a message, not for sentences to reuse.
The same leads, briefs and drafts are in `examples/demo/` in the
repository, and can be run through the script.

## Contents

1. Grade A, email, `ar-SA`: an expansion signal
2. Grade A, LinkedIn connection note, `ar-EG`: funding
3. Grade A, email, `en`: a new executive
4. Grade B, email, `ar-GULF`: no signal
5. A relationship, WhatsApp, `ar-WHITE`
6. Grade A, email, `ar-MSA`: a formal reader
7. A shared mailbox, email, `en`
8. The same lead, written badly
9. A signal that may not be used
10. Written ahead, WhatsApp, `ar-SA`: on hold until they agree
11. From grade B to grade A: a reason found in five minutes
12. Four other trades, four other questions

---

## 1. Grade A, email, `ar-SA`: an expansion signal

**Brief.** Eng. Fahad Al-Otaibi, Head of Sales, Nakheel Logistics, Saudi
Arabia. `s1`: "Opened a new distribution hub in Jeddah and is hiring 6
sales reps for it" (source link, dated eight days before the run). Tone
`ar-SA`. Flags: `consent_market`, `name_script_differs`.

**The bridge.** New hub and six new reps (fact) → a sales head loses sight
of which quotes are followed up while the team is new (what it means for
him) → Rawy shows that every morning (offer) → who will follow quotes in Jeddah (ask).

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

`facts_used: s1, p1, p2`

Why it works: the title "م." comes from the list ("Eng."); the first
sentence is his news in one clause; the second paragraph is the inference,
worded as what usually happens; the proof is one sentence with both numbers
from `p1`; the question is about his branch and takes a few words to answer; the last line makes no easy, in a form
that reads the same for a man or a woman. The "6"
is in `s1`, so the check accepts it.

What the rep is told: the name was in Latin letters in the list, so confirm
"فهد"; and Saudi Arabia is a consent market (see `compliance.md`).

## 2. Grade A, LinkedIn connection note, `ar-EG`: funding

**Brief.** Ms. Mona Abdelrahman, Commercial Director, Delta Pharma
Distribution, Egypt. `s1`: "Raised a Series A round to expand into Upper
Egypt" (sourced, 18 days old). The rep forced LinkedIn in the overrides.
Mode `connection_note`, 200 characters.

```text
أستاذة منى، مبروك جولة الـ Series A والتوسع في الصعيد. بشتغل على أداة بتوضح
لمديرين المبيعات في شركات التوزيع أنهي عرض سعر واقف وليه. حابة نتواصل هنا لو
الموضوع يهم حضرتك.
```

`facts_used: s1` · 170 characters

Why it works: a note has room for the fact, what the sender works on, and
a soft reason to connect. No pitch, no link, no meeting, and no claim to
have done this for others: no fact says so. "حابة" matches the sender's
gender from `voice.md`. Nothing is said about the size of the round,
because the fact does not give it.

## 3. Grade A, email, `en`: a new executive

**Brief.** Emily Carter, VP Sales, Northwind Freight, United States. `s1`:
"Appointed a new Chief Revenue Officer" (sourced, dated 54 days before the
run: fresh enough to use, too old to call "last week").

```text
Subject: new CRO, stuck quotes

Hi Emily,

Saw that Northwind appointed a new Chief Revenue Officer. In freight sales,
a new revenue leader usually starts by asking which quotes are stuck and
why, and that answer tends to live in six different inboxes.

Rawy gives sales managers that view every morning. A food distributor in
Riyadh used it to cut quote turnaround from 3 days to 4 hours in one
quarter.

Who follows open quotes today: each rep, or one person? If it helps,
I can send a one-page example.

If it's not relevant, tell me and I won't write again.
```

`facts_used: s1, p1, p2`

Why it works: it is written to the VP about what her new boss will ask
her, which is her problem, not the CRO's. It does not say when the
appointment happened. "six" is a word, not a statistic, and reads as a
figure of speech; a digit there would need a fact.

## 4. Grade B, email, `ar-GULF`: no signal

**Brief.** Mr. Omar Haddad, Sales Operations Manager, Gulf Facility
Services, UAE. No signal. Facts: company, industry, country, title, role.
Suggested angle `role_problem`.

```text
Subject: متابعة عروض الأسعار عند فريقك

أستاذ عمر، السلام عليكم ورحمة الله

أكتب لك لأنك مسؤول عن عمليات المبيعات في شركة خدمات مرافق، وهالنوع من
الشركات غالبًا تتراكم عنده عروض أسعار مفتوحة وما أحد يعرف وين واقفة.

في راوي نعطي مدير المبيعات صورة كل صباح: أي عرض متأخر، وعند من، وما السبب.

ما أعرف إذا هذا تحدي عندكم أصلًا، فحبيت أسأل قبل ما أرسل أي تفاصيل:
العروض المفتوحة، يتابعها كل مندوب بنفسه، ولا عندكم شخص واحد يجمعها؟

وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.
```

`facts_used: c2, c4` (industry, job title)

Why it works: with nothing to react to, it says why him (his role in that
kind of company), describes a pattern rather than claiming to know his
company, and admits the guess. It does not pretend to have noticed
anything. No proof point is used: a Riyadh food distributor is not close
enough to a UAE facility services company to help, and the message is
stronger without a stretched comparison.

## 5. A relationship, WhatsApp, `ar-WHITE`

**Brief.** Lina Khoury, Head of Partnerships, Petra Software, Jordan.
`r1`: "Met at the LEAP conference; she said quote follow-up takes her team
a lot of time". No email in the list. WhatsApp is open only because `r1`
exists.

```text
أهلاً لينا، معك سارة منصور من راوي، تقابلنا في مؤتمر LEAP. ذكرتِ وقتها أن
متابعة عروض الأسعار تأخذ من فريقك وقتاً كبيراً. عندي ملخص من صفحة واحدة
عن موزّع في الرياض اختصر مدة إصدار عروضه. أرسله لك هنا؟
```

`facts_used: r1, p1, p2` · 201 characters

Why it works: who is writing and how they know each other come first; it
recalls what she said, exactly as recorded; it offers one thing and asks
permission to send it instead of sending it. First name without a title is
right here because they have met. One message, no link, no file.

## 6. Grade A, email, `ar-MSA`: a formal reader

**Brief.** The same lead as example 1, but the user has said Nakheel is
semi-government and set the tone to `ar-MSA` in the overrides.

```text
Subject: مركز التوزيع الجديد في جدة

المهندس فهد العتيبي المحترم
السلام عليكم ورحمة الله وبركاته

اطّلعتُ على خبر افتتاح مركز التوزيع الجديد في جدة، وعلى أنكم تعيّنون 6 مندوبي مبيعات له.

في مثل هذه المرحلة، كثيرًا ما يصعب على إدارة المبيعات متابعة عروض الأسعار المفتوحة:
أيّها متوقف، ولدى من، وما السبب.

هذا تحديدًا ما نعمل عليه في «راوي»، وقد تمكّن أحد موزّعي الأغذية في الرياض من
تقليص مدة إصدار عروض الأسعار من 3 أيام إلى 4 ساعات خلال ربع واحد.

هل يتابع كل مندوب عروضه بنفسه، أم تتولى ذلك جهة واحدة لديكم؟ ويسعدني أن أرسل
لكم ملخصًا من صفحة واحدة.

وإن لم يكن مناسبًا، فيكفي أن تخبروني ولن أراسلكم مجددًا.

مع خالص التقدير
```

`facts_used: s1, p1, p2`

Why it works: same bridge, same length, formal register. Plural of respect
throughout, no dialect word, no English term. Formal did not make it
longer.

## 7. A shared mailbox, email, `en`

**Brief.** A lead whose only address is `info@`. Flag `generic_mailbox`. No
person to greet.

```text
Subject: who looks after sales operations?

Hello,

I'm trying to reach whoever looks after sales operations at Harbor Supply,
to ask how open quotes are tracked there today. I'm with Rawy, which shows
sales managers each morning which quotes are stuck and why.

Could you point me to the right person?

If this isn't the right place, tell me and I won't write again.
```

Why it works: a shared mailbox is read by someone whose job is to route
mail. Two sentences, a request for a name and a way out; nothing that needs the
reader to understand the product.

## 8. The same lead, written badly

The lead from example 1, as a typical cold email. Every marked problem is
one the check reports.

```text
Subject: Re: عرض خاص

عزيزي {{first_name}}،

أتمنى أن تكون بخير. أنا سارة من شركة راوي ونحن شركة رائدة في حلول المبيعات.

زي ما اتفقنا، عايزة أعرض عليك نظامنا اللي ضاعف مبيعات Northwind Freight بنسبة
300%. النتيجة مضمونة!!

ممكن نعمل مكالمة بكرة الساعة 10؟ ولا الأسبوع الجاي أحسن؟ وإيه رأيك أبعتلك العرض؟
```

| What is wrong | Code |
|---|---|
| "Re:" on a first message | `fake_thread_subject` |
| A template mark left in | `placeholder_left` |
| "أتمنى أن تكون بخير" | `cliche_opener` |
| "زي ما اتفقنا": they never spoke | `claims_prior_contact` |
| "300%" is in no fact | `ungrounded_number` |
| "مضمونة" | `banned_phrase` |
| "شركة رائدة" | `self_praise` |
| Another lead's company is named as a client | `other_lead_mentioned` |
| Egyptian words in a Saudi-tone message | `dialect_marker` |
| The Jeddah hub, the whole reason to write, is missing | `signal_not_used` |
| Three questions | `multiple_asks` |
| No way to say no | `optout_missing` |

And what no script can flag: it is entirely about the sender, and nothing
in it could only have been written to Fahad.

## 9. A signal that may not be used

**Brief.** Mr. Khaled Al-Mutairi, General Manager, Al Safwa Trading,
Kuwait. `why_now`: "Planning to expand to Qatar", with no source link. The
fact is `usable: false` and the lead is grade B, flag
`signal_without_source`.

Wrong: "سمعت أنكم تتوسعون في قطر مؤخرًا…". The check returns
`unusable_fact` and `stale_signal_called_recent`; leaving `s1` out of
`facts_used` does not make it allowed. The check may then miss it (it compares
words, and this note is in English and the message in Arabic), so catching it
is your job. If the rumour is false,
the first sentence of the first message is a mistake about their own
company.

Right: write it as grade B, from his role and the trading sector, exactly
as in example 4. And tell the user: "Khaled's expansion note has no source.
If you have the link, add it to the lead and I will rewrite the message
around it."

## 10. Written ahead, WhatsApp, `ar-SA`: on hold until they agree

**Brief.** Eng. Fahad Al-Otaibi again, policy `hold`: no number and no
agreement yet, so the channel carries `whatsapp_on_hold`. `s1` is the new
Jeddah hub and the six sales hires.

```text
السلام عليكم م. فهد، معك سارة من راوي.

قرأت خبر مركز التوزيع الجديد في جدة، وأنكم توظفون 6 مندوبي مبيعات له.

مع فريق جديد، أول شيء يضيع عادةً هو عروض الأسعار: أي عرض واقف وعند من. راوي
يعطي مدير المبيعات هذي الصورة كل صباح.

متابعة العروض في جدة: بتكون عند مدير الفرع، ولا عندك؟

وإذا مو وقته، كلمة «لا» تكفي وما راح أتواصل مرة ثانية.
```

`facts_used: s1, c4`

Why it works: the salam, then who is writing, because the number is unknown to
him. It never says or hints that he agreed. The question is about his branch,
not about the sender, and both answers are useful. It is filed as "on hold";
once he agrees, the agreement becomes `r1` and the opening changes to say so.

## 11. From grade B to grade A: a reason found in five minutes

**Brief.** Mr. Sami Nasser, Managing Director, Dar Al Fikra, an advertising
agency in Riyadh. No signal: grade B. The sender here is Lina, whose company
books meetings for sales teams. Her first draft:

> أكتب لك لأنك تدير وكالة إعلانات، وفي الوكالات غالبًا جلب العملاء الجدد يبقى
> على المدير العام. هل الموضوع يهمك حاليًا؟

True, polite, and it fits every agency in the city. The question can be
answered with "no" without a thought.

**Five minutes later.** The agency's own careers page lists a "Pitch and
Proposal Specialist", open today. That goes into `why_now` with the page's link
and the date it was seen, `brief` runs again, and the lead is grade A with the
angle `hiring`:

> أستاذ سامي، السلام عليكم ورحمة الله
>
> شفت في صفحة الوظائف عندكم أنكم تبحثون عن أخصائي عروض.
>
> اللي يكتب العروض يحتاج شركات تطلبها أول، وهذا في أغلب الوكالات يبقى على
> المدير العام. شغلنا نوصل لمدير التسويق في الشركات اللي تختارها، ونرتّب لك
> الاجتماع.
>
> وش يحدّ من الشغل الجديد أكثر: قلة الفرص، ولا وقت تجهيز العروض؟

The writing did not get better. The reason did.

## 12. Four other trades, four other questions

Nothing above ties this skill to sales software. The senders here sell cleaning,
packaging, bookkeeping and hiring. Look at the last question in each: it is not
"who handles this at your company", which helps only the seller. It is something
the reader can use whether they buy or not.

**Commercial cleaning to a hotel, email, `ar-GULF`.** Signal: the hotel opens a
second building in March (its own news page, dated last week).

> أستاذ راشد، السلام عليكم ورحمة الله
>
> قرأت أن المبنى الثاني عندكم يفتتح في مارس.
>
> أغلب الفنادق توظف فريق النظافة قبل الافتتاح بأسبوعين، ويضيع الأسبوع الأول في
> بقايا التشطيب بدل تجهيز الغرف. إحنا نستلم المبنى من المقاول ونسلمه جاهزًا للضيوف.
>
> عندي قائمة استلام من صفحة واحدة، تنفعكم حتى لو فريقكم هو اللي ينظف. أرسلها لك؟
>
> وإذا الموضوع ما يناسبك، بلّغني وما راح أراسلك مرة ثانية.

**Packaging to a food producer, email, `ar-EG`.** Signal: they started exporting
to Germany (trade press, two weeks old).

> أستاذة هالة، أهلًا بحضرتك
>
> قريت إنكم بدأتوا تصدروا لألمانيا.
>
> أول شحنة لأوروبا غالبًا بتقف على العبوة نفسها قبل المنتج: بيانات ناقصة على
> الملصق، أو خامة محتاجة شهادة. إحنا بنصنّع عبوات لمصانع أغذية وبنجهز ورقها معاها.
>
> مراجعة الملصق قبل الشحن: بتتم عندكم في المصنع، ولا عند المستورد الألماني؟ ولو
> صورة العبوة موجودة، أراجعها وأقول لحضرتك لو فيه حاجة ناقصة.
>
> ولو مش مناسب، كلمة «لا» كفاية ومش هبعت تاني.

**Bookkeeping to a restaurant owner they know, WhatsApp, `ar-EG`.** Relationship:
a supplier introduced them at his branch in Maadi.

> أستاذ تامر، معاك ندى من دفتر، اتقابلنا مع أستاذ وليد في فرع المعادي. قلتلي إن
> جرد آخر الشهر بياخد منكم يومين. عندي Sheet جاهز لجرد المطاعم بيقصّر الموضوع،
> أبعتهولك تجربه على فرع واحد؟

**Hiring to a software company, LinkedIn message, `en`.** Signal: the same
backend role reposted, still open today.

> Hi Priya, your senior backend role has been up again since Monday. When a role
> like that is reposted, it is usually the salary band or the second interview
> that loses people, not the number of applicants. I recruit backend engineers.
> Which of the two is it for you? I can tell you what I see others doing.

Each has the shape of example 1: their news, what it tends to mean, what the
sender does, one question. Every offer (the checklist, the photo review, the
sheet) has to be real: it goes in `proof_points` before a message may promise it.
