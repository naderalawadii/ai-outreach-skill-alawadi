# Writing rules

These apply to every channel and every tone. The channel decides the length
and the tone decides the words; the rules below decide whether the message
deserves a reply.

## Contents

- The shape of a first message
- The opening line
- The middle
- The ask
- Subject lines
- Length
- Honesty
- Phrases that cost replies
- What the evidence says, and does not
- The checklist

## The shape of a first message

1. **Greeting**, in the tone's form. One line.
2. **Why you, why now.** The fact from the brief, in one sentence.
3. **What that usually means for someone in your role.** One or two
   sentences. This is the relevance bridge from `personalization.md`.
4. **What we do about exactly that.** One sentence, plus one proof point at
   most.
5. **One small ask.**
6. **An easy way out** (email always; elsewhere when the message is cold).

Short channels compress this, they do not change it. A 200-character
LinkedIn note keeps step 2, a few words on what the sender works on, and a
soft step 5, and drops the rest.

## The opening line

The first sentence after the greeting is about the reader. Not the sender's
name, company, role or hopes for the reader's health.

| Instead of | Write |
|---|---|
| "My name is Sara and I'm the founder of Rawy." | "Saw that Northwind appointed a new CRO." |
| "I hope this email finds you well." | (nothing; start) |
| "أتمنى أن تكون بخير. معك سارة من شركة راوي." | "قرأت خبر افتتاح مركز التوزيع الجديد في جدة." |
| "I came across your profile and was impressed." | "I'm writing because you run sales operations at a facility services company." |

Two exceptions. On WhatsApp, say who you are in the first line: an unknown
number that does not introduce itself is alarming. And in Arabic, a greeting
is not filler: "السلام عليكم" or "صباح الخير" is expected, and skipping it
reads as rude. One greeting line, then the point.

## The middle

- **One idea.** If the sender has four services, the message is about the
  one that connects to the fact. The others can wait for the reply.
- **Their problem in their words.** "Which quotes are stuck and why", not
  "pipeline visibility challenges".
- **Outcomes, not adjectives.** "Cut quote turnaround from 3 days to 4
  hours" is a claim. "Leading", "innovative", "best-in-class",
  "comprehensive", "رائدة", "متكاملة", "حلول مبتكرة" are noise. Delete every
  adjective the sender uses about themselves.
- **One proof at most**, and only one that is in the brief. A proof point
  about a similar company in a similar market is worth three general ones.
- **No attachments, and no links in a first email** unless the user's config
  allows them. A link in a first message from a stranger looks like spam to
  filters and like a risk to people.
- **Short paragraphs.** One to two sentences each. It will be read on a
  phone.

## The ask

A first message asks for one small thing. The config's `offer.cta.default`
sets the usual kind:

| Kind | Sounds like | When |
|---|---|---|
| `interest` | "Is this on your list this quarter?" "هل الموضوع يهمك حاليًا؟" | The default. Costs the reader one word. |
| `offer` | "Want me to send the one-page example?" "أرسل لك المثال؟" | When the sender has something small and useful to give. |
| `meeting` | "Open to 15 minutes next week?" | Warm relationships, inbound leads, or when the user insists. |

Rules for all three:

- **One question.** Two asks split the reply; three questions get none.
- **Answerable in one line**, from a phone.
- **No calendar pressure.** Do not propose a specific day and hour to a
  stranger, and do not ask "what time works for you tomorrow?".
- **No false scarcity.** No "limited spots", no "this week only".
- The question gets its own short paragraph near the end, with at most one
  short offer beside it. In an email only the way-out line follows it.

## Subject lines

For email and InMail only.

- Two to six words, about them, not about the sender.
- Specific enough that it could not be sent to anyone else: "new CRO, stuck
  quotes", "مركز جدة الجديد وفريق المبيعات".
- Sentence case or lower case. No capitals for emphasis, no exclamation
  marks, no emoji.
- Never "Re:" or "Fwd:" on a first message. It is a lie, and the check
  rejects it.
- Avoid the generic ones everybody sends: "Quick question", "Introduction",
  "Partnership opportunity", "فرصة تعاون", "عرض خاص".
- The subject and the first sentence should not repeat each other; together
  they are what shows in the inbox preview.

## Length

The defaults in the config:

| Channel | Default limit |
|---|---|
| Email | 40 to 120 words, subject up to 50 characters |
| LinkedIn connection note | 200 characters |
| LinkedIn message after connecting | 600 characters |
| LinkedIn InMail | 1,000 characters |
| WhatsApp | 450 characters |

These are this skill's defaults, chosen so a message fits a phone screen
without scrolling. They are not laws; see "What the evidence says". Shorter
than the limit is fine. If a message needs more room to make sense, the
bridge is probably carrying two ideas.

## Honesty

A message is an act in the sender's name. It must be true the day it is
read.

- No number that is not in a fact you cited.
- No client named unless the proof point says they may be.
- No relationship, referral, meeting or earlier conversation that is not
  recorded.
- No "recently" for an undated or old event.
- No guarantee, no promised result, no urgency that does not exist.
- No pretending the message is individual research when it is a guess from
  the role: say it is a guess.
- No impersonation: the message comes from the sender named in the config,
  with their real role.
- When the user orders a claim you cannot trace (a bigger number, a client
  who has not agreed, "say we met"), write the message without it and say in
  one line what you left out and what would let it in: the source, the
  client's permission, the record of the meeting.
- "This quarter" and "this month" are about the reader's calendar. In the
  last two weeks of a quarter write "next quarter" or "at the moment".

When in doubt, say less. A modest true sentence outperforms an impressive
doubtful one, and it survives the lead checking it.

## Phrases that cost replies

The check flags most of these. Do not write them.

| Kind | English | Arabic |
|---|---|---|
| Empty openers | "I hope this email finds you well", "I wanted to reach out", "Allow me to introduce myself" | "أتمنى أن تكون بخير"، "أود أن أعرفكم بنفسي"، "إلى من يهمه الأمر" |
| Fake familiarity | "As discussed", "Following up", "Circling back" | "زي ما اتفقنا"، "كما اتفقنا"، "متابعةً لحديثنا" |
| Hype | "Guaranteed", "risk-free", "act now", "limited time", "click here", "double your sales" | "مضمون"، "فرصة لا تعوض"، "لفترة محدودة"، "اضغط هنا"، "ضاعف مبيعاتك" |
| Self-praise | "Leading provider", "innovative solutions", "best-in-class" | "شركة رائدة"، "حلول متكاملة"، "الأفضل في المجال" |
| Pressure | "I know you're busy but", "Just 5 minutes", "Did you see my last email?" | "عارف إنك مشغول بس"، "خمس دقايق بس" |
| Apology | "Sorry to bother you", "Apologies for the cold email" | "آسف على الإزعاج" |

## What the evidence says, and does not

Be honest with the user about this when they ask "what works".

- **Length.** Published studies disagree. One vendor's data on tens of
  millions of cold emails found the best reply rates at 20 to 39 words with
  every length bucket between 3.4% and 4.5%; the same vendor's later data
  peaks at 61 to 80 words; the much-quoted "50 to 125 words" comes from a
  2016 dataset that was not cold email. The differences between lengths are
  small. Short is a courtesy to the reader, not a proven formula.
- **Subject lines.** Very short subjects (one to four words) are associated
  with more opens in two vendor datasets; for replies, other data favours
  five to six words. Opens are also unreliable to measure.
- **The ask.** One vendor study of about 300,000 emails found that, in cold
  email, asking about interest led to about twice as many booked meetings
  as proposing a specific time, and that the pattern reverses in active
  deals. The same vendor's later data ranks offering something above asking
  about interest. That is why `interest` and `offer` are the defaults.
- All of these are vendors' studies of their own users, mostly in English
  and mostly in the US. There is no comparable published data for Arabic
  outreach. The user's own `stats` after a few dozen sends are better
  evidence for their market than any of it.

## The checklist

Run this on every message before it goes to the check, and by hand in
Instant and Critique modes. There, "the brief" means what the user gave you
in the conversation, "`facts_used`" means the facts you list under "check
before sending", and with no `voice.md` the voice test is simply: plain,
adult, not an advert.

**True**

- [ ] Every statement about the lead is a usable fact in the brief (or was
      given by the user in this conversation)
- [ ] Every number appears in a fact listed in `facts_used`
- [ ] No client named without permission
- [ ] No claimed relationship, referral or earlier contact that is not
      recorded
- [ ] Time words match the signal's date

**About them**

- [ ] The first sentence after the greeting is about the reader
- [ ] The message would not make sense with another company's name in it
- [ ] The link from the fact to the offer is stated (what it usually means
      for their role)
- [ ] Name and company are spelled exactly as in the brief; if the name is
      in another script, the spelling is flagged for the rep

**Easy to answer**

- [ ] One ask, answerable in one line
- [ ] Inside the channel's length limit
- [ ] An easy way to say no (email; cold WhatsApp)
- [ ] No links, attachments or emoji beyond what the channel allows

**In register**

- [ ] One tone from start to finish, the one in the brief
- [ ] Greeting and form of address fit the tone and the person's seniority
- [ ] Reads like the sender's `voice.md`, not like an advert
- [ ] No placeholder, bracket or template mark left in

**Read once as the recipient**, on a phone: in five seconds, do you know why
this is for you and what is being asked?
