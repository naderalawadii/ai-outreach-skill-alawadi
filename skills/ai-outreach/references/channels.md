# Channels

How a first message differs on email, LinkedIn and WhatsApp, and how the
skill decides which one to write. The limits here are the config defaults;
`outreach.py brief` gives the real ones for each lead under `limits`.

## Contents

- Choosing the channel
- Email
- LinkedIn
- WhatsApp
- One lead, more than one channel
- When to send

## Choosing the channel

`brief` decides, in the order of `channels.order` (default: email, LinkedIn,
WhatsApp). A channel is closed for a lead when:

| Reason in `blocked_channels` | Meaning |
|---|---|
| `channel_off` | Turned off in the config, or not in `channels.order` |
| `no_email`, `email_not_valid` | No address, or one marked invalid, not found or guessed |
| `email_accept_all_not_allowed` | The server accepts every address and the config refuses those |
| `no_linkedin` | No profile link |
| `no_phone`, `phone_not_usable` | No number, or one that cannot be read as an international number (digits lost to a spreadsheet, no country) |
| `already_sent`, `bounced` | A message already went out on this channel, or came back; `--redo` does not reopen it |
| `wrong_person` | The number or address belongs to somebody else. Correct it in the list and the channel opens again |
| `number_opted_out` | A colleague who shares this mobile asked not to be written to: no WhatsApp to that number, the other channels stay open |
| `whatsapp_off` | Policy is `never` |
| `whatsapp_needs_relationship` | Policy is `warm_only` and no relationship is recorded |

The rep can force a channel for one lead in `outreach-overrides.csv`. A
forced channel that is closed stays closed (`override_channel_not_available`).

How to think about the choice when setting the order with the user:

- **Email** is the default for a stranger in a company. It is expected,
  easy to ignore politely, and leaves the reader in control.
- **LinkedIn** suits people who are active there and roles that live on it
  (sales, marketing, founders, recruiters). It is weak for people who log
  in twice a year.
- **WhatsApp** is a personal space in every market this skill serves. From
  a stranger it is an intrusion, however polite. Keep it for people who
  know the sender.

## Email

**Limits (defaults):** body 40 to 120 words; subject up to 50 characters; no
links; an easy way out is required.

**Structure**

```text
Subject: two to six words about them

Greeting line

The fact, in one sentence.

What it usually means for their role, one or two sentences.

What we do about that, one sentence. One proof.

One question?

One line that makes no easy.
```

- **The preview matters as much as the subject.** Inboxes show the subject
  and the first line together. Make the first sentence the fact, not a
  greeting formula in English mail. In Arabic mail the greeting line comes
  first and that is correct.
- **Plain text.** No images, no HTML design, no tracking pixel talk, no
  attachments in a first message.
- **Signature.** `commit` appends `sender.signature`. Do not write it into
  the body. Keep it to name, company and one way to reach the sender.
- **The way out.** One human sentence in the wording of the message's own
  tone: the brief gives it as `optout_line`, and without a brief it is the
  "Way out" row in `tones.md`. An Egyptian line at the end of a Saudi message
  undoes the rest. Not a legal footer, not "click to unsubscribe" unless the user sends through
  a tool that adds a real one.
- **A shared mailbox** (`generic_mailbox`: info@, sales@): address the
  team or the role ("To whoever looks after sales operations"), ask to be
  pointed to the right person, and keep it to three or four short sentences.
- **`email_accept_all` and `email_unverified`** flags mean the address may
  bounce. Tell the rep; a few bounces hurt the sending domain.

**Deliverability, for the user to know** (the skill does not send, but a
perfect message that lands in spam is wasted):

- Mailbox providers ask every sender to authenticate their domain (SPF or
  DKIM, and DMARC for larger volumes) and to keep spam complaints below
  0.3%. Gmail's extra rules for bulk senders start at 5,000 messages a day,
  far above one rep writing by hand.
- Send from the rep's real mailbox, a few at a time, as individual
  messages. Twenty careful emails a day from a real account is a different
  thing, to filters and to people, from a blast.
- Do not use link shorteners or tracking links in a first message.

## LinkedIn

Three different things are called "a LinkedIn message". The brief says
which one under `limits.mode`.

| Mode | What it is | Default limit |
|---|---|---|
| `connection_note` | The note sent with a connection request | 200 characters |
| `message` | A message to someone already connected, or to send once the request is accepted | 600 characters |
| `inmail` | A paid message to someone not connected, with a subject | 1,000 characters, subject 60 |

**What LinkedIn's own help pages say** (checked December 2026): free
accounts may add a note of up to 200 characters, on a small number of
invitations each month (the pages give three); paid accounts are not capped
on notes. InMail allows a 200-character subject and about 1,900 characters
of body. LinkedIn publishes no weekly invitation number; it says every
member has limits. These change: if a limit in the app differs, the app
wins, and the user should update the config.

**Connection note (200 characters)**

Space for two things: why them, and a soft reason to connect. No pitch, no
link, no ask for a meeting.

```text
أستاذة منى، مبروك جولة الـ Series A والتوسع في الصعيد. بشتغل على أداة بتوضح
لمديرين المبيعات في شركات التوزيع أنهي عرض سعر واقف وليه. حابة نتواصل هنا لو
الموضوع يهم حضرتك.
```

- Count characters, not words. Arabic and English count the same; an emoji
  can count as two.
- A greeting formula costs a tenth of the space. Use the name and go.
- With `notes_per_month` set, the script gives the month's notes to the
  highest-ranked leads. When they run out the lead's mode becomes `message`
  with the flag `linkedin_note_budget_used`: the rep sends the request with
  no note, and the drafted message once it is accepted. Write that message
  as a first message, opening with a thank-you for connecting in half a
  line ("شكرًا على قبول الإضافة", "thanks for connecting").

**Message after connecting (600 characters)**

Same shape as an email, compressed to four or five short lines, no subject
and no signature (the profile is the signature). Start with the fact. One
question at the end.

**InMail**

Treat it as an email with a subject. It is paid and limited, so it goes to
the leads that deserve it. Keep it well under the platform's ceiling.

**Never** automate LinkedIn: no tools that send requests or messages from
the user's account, no scraping. This skill writes; a person clicks.

## WhatsApp

**Limits (defaults):** 450 characters, one emoji at most, no link.

WhatsApp's own rules say its apps are not for bulk or automated messaging
and that businesses should message people who gave their number and agreed
to be contacted. An account that strangers report gets banned. So the
default policy is `warm_only`: a WhatsApp draft is written only for a lead
with a recorded relationship. Read `compliance.md` before changing it.

**Structure**

```text
Greeting + who is writing + how they know each other, in one line.
The one thing, in one or two lines.
One question?
```

- **Identify yourself first.** Name and company in the first line. The
  check rejects a WhatsApp draft that names neither.
- **One message, not five.** A burst of short messages from an unknown
  number reads as spam and rings the phone five times.
- **Text only.** No voice note, image, PDF or link in the first message.
  Offer to send the thing; send it when they say yes.
- **Register.** A notch warmer than email in the same market, never
  slangy. See `tones.md`.
- **No broadcast lists and no groups.** One person, one chat.
- **Ask with your question, not for a meeting.** One line they can answer
  while walking. If the ask is only permission, that is a good first message
  too: "أرسل لك التفاصيل هنا، أو الإيميل أنسب لك؟"
- **After a call they did not answer**, one WhatsApp saying who called and why
  is normal and welcome; the call is the reason to write. Record it in
  `relationship` only if they spoke.
- **A number the company publishes for enquiries** reaches a team, not the
  decision maker. Ask who the right person is; do not pitch it.
- **Check that the number is theirs.** Common names are shared by many people,
  and data tools match on the name. Before the first WhatsApp, something other
  than the name should tie the number to this person: the company beside it at
  the source, the WhatsApp profile, a signature, or their own word. If nothing
  does, tell the rep the number is unconfirmed and use email or LinkedIn first.
- **The rep's profile is part of the message.** A real photo, name and company
  on a WhatsApp Business profile answer "who is this?" before the text does.
- If the policy is `always` and there is no relationship, the draft carries
  `whatsapp_cold`. Add a line that makes it easy to say no ("وإذا ما كان
  الوقت مناسب، كلمة «لا» كافية وما راح أزعجك") and tell the rep what the flag means.

### Written ahead, sent after they agree (`hold`)

Many reps want the WhatsApp messages ready while they collect agreement by
email, LinkedIn or a call. Set `channels.whatsapp.policy` to `hold` for that.
`brief` then opens WhatsApp for leads with no recorded relationship or no
number, with the flag `whatsapp_on_hold`; `commit` files the draft marked
"on hold" with what is missing, and gives no link to send it.

- Write it as a first WhatsApp to someone who has not written back: who is
  writing, why them, one question, the way out. Greeting first, then the
  name ("السلام عليكم م. فهد، معك سارة من راوي"): a name and a comma on top is how an
  email starts. **Do not write as if they had
  agreed.** Nothing says so yet.
- When they agree, put it in `outreach-overrides.csv` in the words that prove
  it ("agreed by email on 5 January to hear from us on WhatsApp"), add their
  number to the lead list, and run `brief --lead <id> --channel whatsapp
  --redo`. The hold is gone and the agreement is now fact `r1`: change the
  opening to say it ("شكرًا على ردك بالإيميل، معك سارة من راوي"), drop the way
  out, then `check` and `commit --redo`.
- Agreement means they said yes to WhatsApp. An accepted LinkedIn request, a
  number on a website or a number from a data tool is not agreement.

## One lead, more than one channel

`channels.per_lead` is 1 by default: one message on the best open channel.
Set it to 2 when the rep wants a backup drafted. Then:

- The two messages are not copies. The second is shorter and does not
  repeat the first's sentences.
- They are not sent the same day. The second channel is for the rep to use
  after several days without a reply. What happens after that is follow-up,
  which is outside this skill.
- Never send the same person an email, a LinkedIn request and a WhatsApp in
  one day. It reads as pursuit.

## When to send

The skill does not send, but put this in the hand-over when relevant:

- Working days and hours in the lead's country, not the sender's. In Saudi
  Arabia and most of the Gulf the week runs Sunday to Thursday; in Egypt
  too. The UAE's public sector and many companies work Monday to Friday.
- Not late evening or early morning. Saudi and UAE rules restrict the hours
  for promotional messages and calls (see `compliance.md`); outside any
  rule, a 23:00 WhatsApp from a supplier is remembered for the wrong reason.
- Not during Friday prayers, the last days before Eid, or a national
  holiday. During Ramadan, late morning usually works better than
  afternoon.
- A message that leans on a dated signal should go within days of the
  brief. If the pack sits for two weeks, run `brief` again.
