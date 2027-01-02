# Setup interview

Setup happens once per sender. Ask in the user's language and write the
answers into the workspace as you go, so nothing is lost if the conversation
stops. You fill in the files; the user never opens one.

## Quick setup

The default. The user answers one message, in any form, a voice-note
transcript included:

> عشان أكتب باسمك محتاج أعرف (رد براحتك، في رسالة واحدة):
> 1. اسمك، ومنصبك، واسم شركتك
> 2. بتبيع إيه ولمين؟ أو ابعت لينك موقعك وأنا أطلّعها
> 3. نتيجة أو عميل حقيقي ينفع نذكره، لو فيه
> 4. عملاؤك في أنهي بلاد؟
> 5. رسالة بعتها قبل كده وجالك عليها رد، لو عندك
> 6. مين مايتبعتلوش خالص؟ عملاء حاليين، صفقات شغالة، أو حد قال لأ
> 7. وابعت ملف العملاء مع الرد، Excel زي ما هو

Leave out every line they have already answered, in this conversation or in
their file. If all that is left is one question, ask one question. When they
skip line 3, come back to it once, more easily: "مين أكتر عميل مبسوط منك،
وبيقول إيه؟"

Then:

1. Run `init` and fill `sender` (with the name and company in both scripts;
   say how you spelled them), `offer.one_liner`, `offer.problems_solved`,
   `proof_points` and `voice.md`. Set `rep_language` to the language they are
   writing to you in (`ar` or `en`): it is the language of the page they will
   work from. Take the `_template: true` line out of `voice.md`. Everything not
   mentioned keeps its default.
   Read their site if they gave one, and take only what it says.
2. A result they told you is a proof point. Set `may_name_client` to `false`
   unless they said the client may be named. No result: leave the list empty;
   the messages work without one.
3. If their countries include Saudi Arabia or Egypt, say the consent point once,
   in two sentences (`compliance.md`), with the default you chose: messages
   are written and marked, and they decide who to send to.
4. Put line 6 in `exclusions.csv`, together with anybody their own list calls a
   client, an open deal or a no. "مفيش" is a fine answer. If they did not answer
   it, ask before the first batch: this is the one gap that embarrasses them.
5. Read back five lines in plain words: who writes, what they sell, what may be
   mentioned, which tone for which country, which channel first. Fix what they
   correct.
6. Go to the pilot (step 6) with three leads, set `"_template": false` when
   they like what they see, and run `validate`. Its warnings are yours to
   handle: raise one with the user only when it needs an answer from them.

What was skipped can be asked later, at the moment it matters: the LinkedIn
account type when the first note is written, a second market when its first
lead appears.

## Full setup

About fifteen minutes when the user has their material at hand. One step at a
time.

Before asking anything, read what already exists:

- `company-profile.md`, `icp.md` and `config.json` if the ai-sdr skill has
  been set up in this workspace. They usually answer most of steps 1, 2 and
  4. Show the user what you took from them and ask only for the gaps.
- The user's website, if they give it.

Run `outreach.py init -w <workspace>` first. It creates
`outreach-config.json`, `voice.md`, `outreach-log.csv`,
`outreach-overrides.csv`, and `leads.csv` when there is no ai-sdr lead sheet.

## Step 1: Sender and offer

Ask:

1. Who sends these messages? Full name, role, company. If several reps send,
   set up one workspace per sender or agree that messages go out in one
   name; a message signed by "the team" reads as a broadcast.
2. How is the sender's name and company written in Arabic and in English?
   (Fill `sender.names` and `sender.company_names` with every accepted
   spelling; the check uses them to confirm a WhatsApp says who is writing.)
3. In one sentence, what do you do and for whom? Push until it names a kind
   of buyer and an outcome. "We help distribution sales managers see which
   quotes are stuck" is usable. "We provide innovative sales solutions" is
   not; ask what a customer would say they bought.
4. What two or three problems do buyers have on the day they call you?
   (`offer.problems_solved`)
5. What do you ask for in a first message? Set `offer.cta.default`:
   - `interest`: one question about their business, a choice between two real
     answers (the default)
   - `offer`: offer something small and useful (a one-page example, a short
     audit, a benchmark)
   - `meeting`: ask for a short call; give `meeting_minutes` and, if they
     use one, a `booking_link`
6. The email signature, exactly as it should appear.

Write into `sender` and `offer`.

## Step 2: Proof

Ask for up to five things the sender can truthfully point to: a result, a
named client, a number of customers, a credential. For each one record:

- `text`: the claim in one sentence, with its numbers, written the way it
  could be said to a buyer
- `client`: the client's name, if there is one
- `may_name_client`: whether the client has agreed to be named. If the user
  is not sure, it is `false`; the check then blocks any message that names
  them
- `industries`, `countries`: where this proof is relevant. Leave empty for
  everywhere

Tell the user these are the only results the messages may mention. A number
that is not in a proof point or in a lead's facts will be rejected by the
check. If they have no proof yet, say that messages will rest on relevance
alone, which is fine for a new company and better than an invented number.

**Record how clients pay as its own proof point, and read it against the
one-liner.** Ask "what does a client pay for, all of it?" If one place says
"per meeting" and another "per lead and per meeting", every message written
from the first is a false promise. Agree one sentence and use it in both.

## Step 3: Voice

Open `voice.md` and fill it with the user. The most valuable part is the
section of real messages: ask for two to five first messages that got
replies, with names removed, and note the channel and market for each. If
they have none, ask how they would say the one-sentence offer to a buyer
they respect, out loud, and write down their words.

Also ask what they never want to sound like. Then delete the
`_template: true` line.

## Step 4: Markets and tones

List the countries the leads are in (from the lead sheet, or ask). For each
one, agree the register per channel and write it to `tone.by_country`.

The defaults, when the user has no view:

| Country | Default tone |
|---|---|
| Egypt | `ar-EG` |
| Saudi Arabia | `ar-SA` |
| UAE, Kuwait, Qatar, Bahrain, Oman | `ar-GULF` |
| Other Arab countries | `ar-WHITE` |
| Everywhere else | `tone.default` (set to `en`) |

Two questions settle most cases:

- "When a buyer in this market writes a business email to a supplier they do
  not know, what language is it in?" Many Gulf and Egyptian companies write
  business email in English or in formal Arabic and keep dialect for
  WhatsApp. If so, set the email tone separately, for example
  `"SA": {"email": "en", "linkedin": "ar-SA", "whatsapp": "ar-SA"}`.
- "Are your buyers government or semi-government?" If yes, use `ar-MSA` for
  them on every channel.

Explain the six tones with `references/tones.md` if the user is unsure. Tell
them that a native speaker of each dialect should read the pilot messages:
the skill writes each register carefully, but only someone from the market
can confirm it sounds right.

## Step 5: Channels and rules

1. **Order.** Which channel first? `channels.order` lists them in the order
   to try; the first one the lead can be reached on is written. Set
   `channels.per_lead` to 2 only if the rep wants a second channel drafted
   as well.
2. **LinkedIn.** Free or paid account? LinkedIn's help pages give free
   accounts a 200-character note on a small number of invitations a month.
   Keep `mode: connection_note`, `note_max_chars: 200` and set
   `notes_per_month` to what their account allows (0 for no cap). When the
   month's notes are used, the skill writes a message to send after the
   request is accepted instead.
3. **WhatsApp.** Read the WhatsApp section of `references/compliance.md` to
   the user in two sentences, then set `channels.whatsapp.policy`:
   - `warm_only` (default): only leads with a recorded relationship
   - `hold`: written ahead for people who have not agreed yet, marked not to
     be sent until their agreement and number are recorded
   - `never`: no WhatsApp drafts
   - `always`: the user accepts the risk of writing to strangers; say what
     the risk is first
4. **Opt-out line.** Agree one plain sentence that makes it easy to say no,
   and write it to `sender.email_optout_line`: one for `en`, and one per
   Arabic tone the user writes in (`ar-EG`, `ar-SA` ...), since one Arabic
   line does not fit every market. A tone left out gets the line in
   `tones.md`. Keep it human:
   "If it's not relevant, tell me and I won't write again."
5. **Consent markets.** Read `references/compliance.md` ("Markets that ask
   for consent first") and tell the user what it says about Saudi Arabia and
   Egypt. Ask how they want those leads handled and set
   `compliance.consent_markets_action` to `flag` (write, and warn in the
   pack) or `skip` (do not write unless a relationship is recorded). This is
   their decision and their legal responsibility; do not make it for them.
6. **Do not contact.** `init` creates `exclusions.csv` when there is none. Ask
   for their current clients, open deals, competitors and anyone who asked to
   be left alone, and add them. `validate` warns while it is empty.

## Step 6: Pilot

Run a brief for three to five leads (`brief --limit 5`), write the messages,
check them, and show them to the user before committing. Ask three things:

1. Would you send this as it is?
2. What sounds unlike you?
3. Is there a fact here you would not stand behind?

Change the config or `voice.md` for every answer, write again, and only then
set `"_template": false` and run `validate`.

Record anything left open in `setup.open_items`.
