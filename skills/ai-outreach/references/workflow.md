# Workflow and script reference

Everything `scripts/outreach.py` does, every file it reads and writes, and
the meaning of every code it prints.

## Contents

- Commands
- The batch, step by step
- The brief
- The drafts file
- Reading the check
- What commit writes
- Recording what happened
- Config keys
- Lead columns
- The exclusions list
- Overrides
- Doing it by hand

## Commands

Write `python3` instead of `python` on a Mac or Linux where `python` is not
found, and `py` on Windows.

Every command takes `-w <workspace>` and prints JSON. Exit code 0 means ok,
1 means the command ran and found problems (validate errors, drafts with
errors, drafts held back, a mark that was not applied), 2 means it could
not run (a missing file, bad JSON, a bad config).

| Command | What it does |
|---|---|
| `init [--standalone]` | Creates the skill's files in the workspace. Never overwrites one that exists. Adds `leads.csv` when there is no ai-sdr `lead-sheet.csv`, or always with `--standalone`. |
| `validate` | Checks `outreach-config.json` and `voice.md`. Errors must be fixed; warnings are for the user to read. |
| `brief [--date D] [--limit N] [--lead ID] [--channel C] [--in FILE] [--redo]` | Decides who gets a message, on which channel, in which tone, with which facts. Writes `outreach/briefs-<date>.json`. |
| `check --in drafts.json [--date D]` | Checks drafts against that date's briefs. Changes nothing. |
| `commit --in drafts.json [--date D] [--redo]` | Checks again, files the clean drafts in `outreach-log.csv`, writes the pack and the sheet, holds back drafts with errors. |
| `mark --lead ID --status S [--channel C] [--date D] [--note T]` | Records what happened to a message. Also `mark --in FILE`: the page's copied results as they are, or a CSV. Fails (exit 2) when the file holds no results it can read, so that a request to stop is never lost quietly. |
| `stats` | Counts and rates from `outreach-log.csv`. |

`--date` is the run date (`2026-03-10`); it defaults to today. Use the same
date for `brief`, `check` and `commit` of one batch. `--lead` may be given
more than once. `--in` for `brief` reads leads from another CSV or JSON file
instead of the workspace's lead sheet. `--lead` adds that lead's brief to the
day's briefs file and leaves the other briefs in it. `--channel whatsapp` (or
`email`, `linkedin`) makes a run about that channel only: a lead whose other
channels already have a draft is included, and those drafts are not touched.
The channel still has to be enabled. `--redo` lets a lead
that already has a draft be written again; on `commit` it marks the earlier
draft `replaced` and takes it out of the pack and the sheet. `--redo` never
reopens a channel a message already went out on, or a lead who answered or
opted out.

## The batch, step by step

```bash
python scripts/outreach.py brief  -w ./sdr-workspace
# write drafts.json from the briefs
python scripts/outreach.py check  -w ./sdr-workspace --in drafts.json
# fix, check again until no errors
python scripts/outreach.py commit -w ./sdr-workspace --in drafts.json
```

## The brief

`brief` reads the leads (`lead-sheet.csv`, else `leads.csv`, or `--in`),
adds the signal date, signal type and domain from ai-sdr's `ledger.csv` and later
outcomes from `outcomes.csv`, and sorts Hot before Warm, higher score
first.

**Summary**

| Count | Meaning |
|---|---|
| `leads_read` | Rows in the lead file |
| `briefs` | Leads that will get at least one message |
| `skipped` | Leads that will not, each listed under `skipped` with a reason |
| `waiting_for_next_run` | Eligible leads beyond `audience.max_per_run` (or `--limit`); their ids are listed |
| `messages_to_write` | Channels with `action: write` across all briefs |
| `by_grade` | Briefs per evidence grade A, B, C |
| `lead_not_found` | With `--lead`: ids that are not in the lead file |
| `columns_not_read` | Beside the summary: columns of the user's own list that the script does not know, each with its first few different values. Rename them or move what matters, or it is lost. A plain "do not contact" or "client" in one of them already stops the message (`note_says_stop`) |
| `also_found` | Beside the summary: a `leads.xlsx` that was not read because a CSV list comes first. Ask which list is the current one |
| `sheets_not_read` | Beside the summary: the other sheets of an Excel file, with their rows. Only the first sheet with a lead list is read. Ask what the others are: one may be a second market (run `brief --in` on it as its own file), or the people who must not be written to (put them in `exclusions.csv` first) |

**Skip reasons**

| Reason | Meaning |
|---|---|
| `no_company_or_name` | The row has neither a company nor a contact name |
| `text_damaged` | The name or the company is `????`: the Arabic was lost when the list was saved. Export it again as "CSV UTF-8" |
| `note_says_stop` | The list's own notes call this person a client or an open deal, or say not to write ("عميل حالي", "do not contact", "قال لأ"). The entry carries the `note`. Ask the user: add the person to `exclusions.csv`, or, if they say to write anyway, put `yes` in `note_ok` in `outreach-overrides.csv`. That answers the note only: it is not a relationship and lifts no consent flag. Not applied to ai-sdr's `lead-sheet.csv`, whose notes are written for the rep |
| `tier_not_in_audience` | The lead's tier is not in `audience.tiers` (nurture, for example) |
| `excluded:<type>` | The person, their domain or their company is in `exclusions.csv` (`dnc`, `client`, `competitor` ...). `excluded:unsubscribed`: the list's `email_status` says they refused mail |
| `country_blocked` | The country is in `compliance.never_contact_countries` |
| `already_contacted` | The lead's `outcome` (in any row about this person) shows a human has already been in touch, or the log shows they answered |
| `opted_out` | They asked not to be contacted |
| `already_drafted` | A message for this lead is already in the log (use `--redo` to write again) |
| `same_person_as:<lead_id>` | The same address, LinkedIn profile, number, or full name at the same company is already covered by another row or by an earlier message, under any id. Colleagues who share a switchboard number are not the same person |
| `consent_market` | The country is in `compliance.consent_markets`, the action is `skip`, and no relationship is recorded |
| `no_route:<reasons>` | No channel is open; the reasons are the blocked-channel codes |

**Blocked-channel codes** (also in each brief's `blocked_channels`):
`channel_off`, `no_email`, `email_not_valid`,
`email_accept_all_not_allowed`, `no_linkedin`, `no_phone`,
`phone_not_usable`, `whatsapp_off`, `whatsapp_needs_relationship`,
`not_asked_for` (the run is about another channel: `--channel`),
`already_sent`, `bounced`, `wrong_person`, `number_opted_out`. They are explained in `channels.md`.

**Each brief**

| Field | Meaning |
|---|---|
| `grade` | A: a sourced reason to write now, with a date that is not stale. B: no such signal, but the role or the industry is known; a sourced fact with no date may still be stated. C: neither. |
| `suggested_angle` | `funding`, `hiring`, `expansion`, `product_launch`, `leadership_change`, `tech_change`, `event`, `public_statement`, `inbound`, `other_signal`; or `relationship`, `role_problem`, `permission` when there is no usable signal |
| `first_name`, `honorific` | Split from `contact_name`; `honorific` is a title found at the start of the name (Dr., Eng., م., د.) |
| `channels` | Open channels in order. `action` is `write` for the first `channels.per_lead` of them and `available` for the rest. Each has `to`, `tone`, `tone_from` (override, by_country, by_channel, default), `limits` and `flags`. |
| `facts` | The only statements the message may make. `usable: false` facts carry `why_not`. A signal has `date`, `age_days`, `recent` and sometimes a `note` on how to speak about time. |
| `hints` | The `opener` and `handoff_note` from ai-sdr: ideas, not facts |
| `relationship` | What the rep recorded about knowing this person |
| `identity` | Every way of reaching this person, kept so that a later opt-out covers all of them. Not material for the message. |
| `flags` | Lead-level notes for the writer (below) |

**Lead flags**

| Flag | Meaning |
|---|---|
| `consent_market` | The country's law asks for consent before marketing messages; see `compliance.md`. Carried into the pack as a warning. |
| `signal_without_source` | There is a `why_now` but no source link: it may not be stated |
| `signal_stale` | The signal is older than `audience.signal_fresh_days`: usable, but not as news |
| `signal_undated` | No date on the signal, or one the script cannot read: say what happened, not when |
| `signal_date_in_future` | The signal's date is after the run date: not usable; fix the lead row |
| `tier_unknown` | The list has no tier; the lead is treated as eligible |
| `country_unknown` | The country is empty or not recognised; `tone.default` applies |
| `similar_to_excluded` | The company's name is close to one in `exclusions.csv`: ask the user whether it is the same company before writing |
| `relationship_unclear` | The relationship column has words, and none of them says how the two know each other ("Prospect", "from LinkedIn", "not contacted yet", "لسه ماكلمتوش"). It is treated as no relationship. Ask the user how they know the person and write that: "met at LEAP", "referred by Sara", "طلب عرض سعر". A lead skipped for `no_route` or `consent_market` carries the same words under this name, because the answer may open the way |
| `note_to_check` | The list has a note about this person (`hints.handoff_note`). Read every one before you write: no list of words catches all the ways people note a client or a no ("upset about price last year", "استنى بعد رمضان", "اتخانقنا معاهم"). Tell the user which notes changed what you did. `note_ok` set to `yes` clears it |
| `lead_id_reused` | The list gives this `lead_id` to somebody else already in the log or higher in the list (rows numbered from 1 again, one id per company). This lead gets an id of its own; the list's id is in `listed_id` |
| `no_contact_name` | No person's name (or a team's name): address the role or the team |
| `no_honorific` | No title with the name: do not guess a gendered title (see `tones.md`) |
| `override_channel_not_available` | The rep forced a channel that is closed for this lead |
| `written_on_another_channel` | A message already went to this person on another channel. Do not repeat its sentences, and leave several days between the two |

**Channel flags** (also shown as warnings in the check and the pack)

| Flag | Meaning |
|---|---|
| `email_accept_all` | The mail server accepts every address, so this one may bounce |
| `email_unverified` | The address has no verification status |
| `generic_mailbox` | A shared mailbox (info@, sales@): write to the team or the role |
| `number_not_mobile` | The number looks like a landline or a call centre. A mobile in the same cell is preferred when there is one |
| `whatsapp_cold` | WhatsApp with no recorded relationship (policy `always`) |
| `whatsapp_on_hold` | Written ahead under the policy `hold`. The channel's `hold` lists what is missing: `consent_needed`, `phone_needed`. The pack says not to send it and the sheet has no link |
| `linkedin_note_budget_used` | The month's connection notes are used: the draft is a message to send after the request is accepted |
| `name_script_differs` | The name in the list is in another script than the message: the rep must check the spelling |

## The drafts file

```json
{
  "drafts": [
    {
      "lead_id": "demo-001",
      "channel": "email",
      "tone": "ar-SA",
      "angle": "expansion",
      "subject": "…",
      "body": "…",
      "facts_used": ["s1", "p1"],
      "cta": "interest",
      "why": "One line for the rep on why the message says what it says."
    }
  ]
}
```

`lead_id`, `channel`, `tone` and `body` are required; `subject` is required
for email and InMail. `facts_used` lists the ids of every fact the message
leans on. Do not put the email signature in `body`. `cta` (`interest`, `offer`,
`meeting`) is kept in the log so that `stats` can compare asks. `variant` is
optional: a short label (`A`, `B`) when the user is testing two versions.

## Reading the check

Each draft gets `errors`, `warnings` and a `details` text per code. An
error means the draft will not be filed. A warning is filed and shown to
the rep under "Read before sending".

**Errors**

| Code | Meaning | Fix |
|---|---|---|
| `unknown_lead` | No brief for this `lead_id` on this date | Run `brief` with the same `--date` |
| `channel_not_allowed` | The channel is closed for this lead | Write for an open channel |
| `no_longer_allowed` | Since the brief, the person was excluded, answered, opted out, or was already written to on this channel | Drop the draft |
| `duplicate_draft` | Two drafts for the same lead and channel | Keep one |
| `invalid_tone` | Not one of the six tone codes | Use the brief's tone |
| `empty_body` | Nothing to send | |
| `placeholder_left` | Anything in brackets or merge marks: `{{name}}`, `[Company]`, `<name>`, `%NAME%`, `XXX`, `___` | Write the real value or rewrite the sentence |
| `subject_missing` | Email or InMail without a subject | |
| `too_long` | Over the word or character limit in `limits` | Cut; do not ask for a higher limit |
| `fake_thread_subject` | The subject is dressed as a reply or a forward: Re:, Fwd:, رد:, متابعة: | A first message is not a reply |
| `wrong_language` | The script does not match the tone | Write in the brief's tone |
| `unknown_fact` | `facts_used` names an id that is not in the brief | Cite real ids |
| `unusable_fact` | A cited fact has `usable: false` | Remove the claim |
| `stale_signal_called_recent` | "recently", "last week", "مؤخرًا" and the like when the signal's date does not bear it out. Questions are not read ("is this on your list this week?") | Say what happened, not when |
| `ungrounded_number` | A number that is in none of the cited facts, the offer or `allowed_numbers`. A percentage or a multiple needs a fact with the same percentage or multiple, and "3 days" in a fact does not allow "3 clients". 10k and 10,000 are the same figure, and a fact's "six" allows "6". Numbers inside names (B2B, 3PL, Q2, Vision 2030) are not counted | Remove it, or cite the fact it comes from |
| `client_named_without_permission` | A proof point's `client` is named and `may_name_client` is false | Describe the client without the name |
| `claims_prior_contact` | "as discussed", "following up", "زي ما اتفقنا" with no recorded relationship | Remove; this is a first message |
| `banned_phrase` | Hype or spam wording | Rewrite plainly; a phrase the user truly needs goes in `language_rules.allowed_phrases` |
| `other_lead_mentioned` | Another lead's company or name is in this message | A copy-paste slip; rewrite |
| `sender_not_identified` | A WhatsApp that names neither the sender nor the company | Say who is writing in the first line |
| `optout_missing` | No easy way to decline in a first email where one is required, or in a WhatsApp to someone with no recorded relationship | Add the brief's `optout_line` |

**Warnings**

| Code | Meaning |
|---|---|
| `tone_differs_from_brief` | The draft's tone is valid but not the one the brief chose |
| `subject_too_long` | Over `subject_max_chars` |
| `subject_generic` | "Quick question", "فرصة تعاون" and similar |
| `too_short` | An email under `min_words`: usually missing the bridge or the ask |
| `dialect_marker` | A word from another register (see `tones.md`) |
| `number_in_words` | "half", "three times", "hundreds of", "النصف", "أضعاف", "مئات الشركات": a figure written as a word. The script cannot match it to a fact; you must |
| `payment_terms_unproven` | "you pay only for...", "الدفع فقط على..." when no proof point says so in those words. Fix the message, or the proof point if the message is right |
| `self_praise` | "leading company", "world-class", "شركة رائدة", "الأفضل في السوق" |
| `unusable_fact_stated` | The message repeats a fact that may not be stated, without citing it |
| `no_facts_used` | `facts_used` is empty, so nothing can be traced |
| `signal_not_used` | A grade A lead whose message ignores its signal |
| `cliche_opener` | "Hope this finds you well", "أتمنى أن تكون بخير" and similar |
| `self_first_opener` | The first sentence of an email is about the sender |
| `multiple_asks` | More than one question (two in an email) |
| `links_over_limit` | More links than the channel allows |
| `shortener_link` | A shortened link |
| `too_many_exclamations` | More than one exclamation mark |
| `other_lead_maybe` | A one-word company name from elsewhere on the list is in the message ("Target", "البداية"). If it is only a word, leave it; if it is the company, take it out |
| `shouting_caps` | A word in capitals that is not a known acronym; add real acronyms to `language_rules.acronyms` |
| `emoji_over_limit` | More emoji than the channel allows |
| `name_missing` | The person's name is not in the message. Not said of an Arabic message to someone with no title, where leaving the name out is the polite form |
| `title_guessed` | The greeting has a title that says man or woman (أستاذ، أستاذة، Mr., Ms.) and the lead list has none |
| `company_missing` | The company is not named (grade A and B) |
| `optout_recommended` | An email with no easy way to decline, where one is recommended |
| `template_feel` | Two messages on the same channel are at least 85% the same text once names are removed |

**Summary:** `drafts`, `clean` (no errors and nothing to look at; the consent
note alone does not count, the pack says it once at the top), `with_errors`,
`with_warnings_only`, and `not_written_yet` (channels the brief asked for
that have no draft).

## What commit writes

If one of these files is open in Excel, `commit` stops before writing anything
and names the file: close it and run the same command again.

- `outreach-log.csv`: one row per filed draft, status `drafted`, with the
  channel, tone, angle, grade, subject, length, `facts_used`, warnings, the
  address it is for (`to`) and, for LinkedIn, the `mode`. Columns you add to
  the log yourself are kept.
- `outreach/<date>.html` (`page` in the output): what the user works from. One file
  that opens in any browser, on a phone and with no internet. Each message has
  a button to copy it and one to open it in the mail program, WhatsApp or
  LinkedIn; why it says what it says; and what to check. A message on hold has
  neither button. The user taps what happened to each one; the taps stay on
  that device, and "Copy my results" gives text that `mark --in` reads as it is,
  its title line included.
- `outreach/<date>.md`: the pack. For each message: who it is for, the
  channel and tone, the address, the subject, the message in a copy block
  (with the email signature added), a link that opens it in the mail program
  or in WhatsApp, why it says what it says, the facts
  used with their sources, and what to read before sending. Held-back
  drafts and skipped leads are listed at the end. Labels are in Arabic when
  `rep_language` (or ai-sdr's `locale`) is Arabic.
- `outreach/<date>.csv`: the same messages as a sheet, with a `send_link`
  per row: a `mailto:` link that opens the email ready to send (a long one opens
  with the subject only, and the rep pastes the text: some mail programs cut
  long links), a `wa.me`
  link that opens the WhatsApp chat with the text typed in, or the LinkedIn
  profile. The rep still presses send.

Summary: `filed`, `on_hold` (of those, how many may not be sent yet), `held_back` (drafts with errors, listed with their
codes), `already_filed` (a draft for that lead and channel exists; nothing
was changed), `not_written_yet`. `sent` is always 0.

Running `commit` twice with the same file files nothing the second time. A
second batch on the same date is added to the same pack and sheet, and columns
the rep added to that sheet stay. `--redo` on a later date takes the replaced
draft out of the earlier day's pack and sheet, so one version is live.

`check` and `commit` read the exclusions, the log, `outcomes.csv` and the lead
list again: a person who opted out after the brief is held back with
`no_longer_allowed`.

## Recording what happened

The rep can also type in the `status` column of the day's sheet: give it back
with `mark --in outreach/<date>.csv`. Rows still marked `drafted` or `on_hold`
are left alone (`rows_without_a_new_status`), and so is a "sent" that is already
in the log with a later answer (`as_recorded`): pasting the same results twice is
harmless. Everyday words are understood
("interested", "مهتم", "bounce", "wa", "واتساب").

```bash
python scripts/outreach.py mark -w <ws> --lead demo-001 --channel email --status sent
python scripts/outreach.py mark -w <ws> --lead demo-001 --status positive --note "asked for the example"
python scripts/outreach.py mark -w <ws> --in updates.csv     # lead_id,channel,status,date,note
```

What the page copies also has `to`, `contact_name` and `company`. When the log has
no such message (a new chat, a lost folder), `mark --in` writes it into the log from
those columns, so that an opt-out is kept and nobody is written to twice.

| Status | Meaning |
|---|---|
| `approved` | The rep read it and will send it |
| `sent` | Sent |
| `replied` | Any reply that is neither clearly positive nor negative |
| `positive` | Interested, asked a question, agreed to a call |
| `negative` | Declined. Adds the person to `exclusions.csv` like `opted_out`, because the message promised not to write again |
| `bounced` | The address did not exist |
| `opted_out` | Asked not to be contacted: the person is added to `exclusions.csv` as `dnc`, and their other waiting drafts become `skipped` |
| `wrong_person` | It reached somebody else: a wrong number, or a namesake. The lead stays open and that address is not used for them again (`no_route:wrong_person`); correct it in the lead list and run `brief` |
| `skipped` | The rep decided not to send it; the lead may be briefed again. Not possible once it was sent |

A status never moves backwards (`replied` does not become `sent`), and the
first `sent_date` and `reply_date` are kept.
`--channel` may be left out when the lead has drafts on one channel only,
and always for `opted_out`, which is accepted at any stage, even for a lead
that was never drafted.

**`record_how_they_agreed`** lists leads whose WhatsApp was marked sent while
it was on hold and with no `--note`: ask the rep how the person agreed, and
write it down (`relationship` in the overrides).

**`added_to_do_not_contact`** counts the rows added to `exclusions.csv`. Each
holds the email, LinkedIn profile and phone (`phone:+…` in `note`) found in
the lead list, in any earlier brief or in the log, so the person stays
excluded when the lead list is replaced. The person is the one the message was
sent to, even when a new list gives the same `lead_id` to somebody else. **`add_to_exclusions_by_hand`**
lists leads for whom none of these is known: exit code 1, and a person must
add the row.

**Results per update:** `ok`; `unknown_status`; `no_draft_found` (no filed
draft for that lead and channel); `say_which_channel` (the lead has drafts
on more than one channel); `already_<status>` (the row is already at that
stage or beyond, or is closed); `date_not_readable`.

**`not_read`** lists the lines beside the results that are not results ("Omar
asked me to stop"), with exit code 1. Everything else was recorded. Read each one
and record it yourself: it may be a no.

A message marked `skipped` and sent after all may still get `sent` and the answer.
Two `mark` or `commit` runs at the same moment wait for each other.

`stats` gives `drafted`, `sent`, `delivered` (sent and not bounced), `replies`, `positive`, `bounced`,
`opted_out`, `reply_rate` and `positive_rate` in total and by channel,
tone, grade, angle, ask (`by_ask`) and `by_variant`, with `small_sample: true`
wherever fewer than 30 messages were delivered. Rates are of delivered
messages. It also gives `drafts_not_sent_yet`, and `on_hold`: how many of
those wait for the person's agreement or number. An opt-out after a message
went out counts as a reply; one recorded on a draft that was never sent does
not. Read `review-and-learning.md` before drawing conclusions.

## Config keys

`outreach-config.json`. Keys not listed in the user's file take the
template's value.

| Key | Meaning |
|---|---|
| `_template` | `true` until setup is finished; `validate` fails while it is true |
| `rep_language` | `ar` or `en`: the language of the page and the pack. Empty: taken from ai-sdr's config, else from the language `offer.one_liner` is written in |
| `sender.name`, `sender.first_name`, `sender.title`, `sender.company`, `sender.website` | Who writes |
| `sender.names`, `sender.company_names` | Every accepted spelling of the sender and the company, in Arabic and English. A WhatsApp draft must contain one of them. |
| `sender.signature` | Added to the end of every email by `commit` |
| `sender.email_optout_line` | The sentence that makes it easy to say no, per language (`ar`, `en`) or per tone (`ar-EG`, `ar-SA` ...). The brief gives each email the line for its tone as `optout_line`: yours for that tone, else yours for the language unless it is plainly in another register, else the one in `tones.md` |
| `offer.one_liner` | What the sender does and for whom, in one sentence |
| `offer.problems_solved` | Two or three buyer problems, in the buyer's words |
| `offer.cta.default` | `interest`, `offer` or `meeting` |
| `offer.cta.meeting_minutes`, `offer.cta.booking_link` | For `meeting` asks. Numbers anywhere in `offer` may appear in messages. |
| `proof_points[]` | `id`, `text`, `client`, `may_name_client`, `industries`, `countries`. `client` may hold several spellings separated by `;` (Zad Foods; زاد فودز): the check looks for each. The only results a message may cite. A point with `industries` or `countries` is offered only to matching leads. |
| `audience.tiers` | Tiers that get messages (default hot and warm) |
| `audience.max_per_run` | Most briefs per run (default 15) |
| `audience.max_lead_age_days` | On a lead older than this many days, an undated signal carries the note "do not call it recent" (default 30) |
| `audience.signal_fresh_days` | A dated signal older than this is `signal_stale` (default 90) |
| `channels.order` | Channels to try, in order. One left out is off. |
| `channels.per_lead` | How many channels to write per lead: 1 to 3 |
| `channels.email.enabled`, `channels.linkedin.enabled`, `channels.whatsapp.enabled` | Turn a channel off |
| `channels.email.allow_accept_all` | Whether to write to addresses on accept-all servers |
| `channels.email.min_words`, `max_words`, `subject_max_chars`, `max_links` | Email limits |
| `channels.email.optout` | `required` (default), `recommended` or `off` |
| `channels.linkedin.mode` | `connection_note`, `message` or `inmail` |
| `channels.linkedin.notes_per_month` | Connection notes the account allows each month; 0 for no cap |
| `channels.linkedin.note_max_chars`, `message_max_chars`, `inmail_max_chars`, `inmail_subject_max_chars` | LinkedIn limits |
| `channels.whatsapp.policy` | `warm_only` (default), `hold` (write ahead for people who have not agreed yet, marked not to be sent), `always` or `never` |
| `channels.whatsapp.max_chars`, `max_emojis` | WhatsApp limits |
| `tone.default` | The tone when the country has none |
| `tone.by_country` | Country code to a tone, or to `{channel: tone, "default": tone}` |
| `tone.by_channel` | A tone for a channel in every country without its own per-channel entry |
| `language_rules.extra_banned_phrases` | The user's own never-say list |
| `language_rules.allowed_phrases` | Phrases that contain a banned word but are true for this sender |
| `language_rules.allowed_numbers` | Numbers that may appear without a fact (a founding year, a phone extension) |
| `language_rules.acronyms` | Capitalised words that are not shouting |
| `compliance.consent_markets` | Country codes whose leads are flagged (default SA, EG) |
| `compliance.consent_markets_action` | `flag` or `skip` |
| `compliance.optout_required_countries` | Countries where the opt-out is required even if `channels.email.optout` is weaker |
| `compliance.never_contact_countries` | Countries to skip entirely |
| `compliance.shared_exclusions` | A do-not-contact CSV that several senders share (a path, absolute or from the workspace; a synced Drive or OneDrive folder works). It is read together with this workspace's `exclusions.csv`, and an opt-out recorded here is written to both, so nobody writes to a person who said stop to a colleague. The shared list is written first, one writer at a time (a `.lock` file beside it for a moment), and anybody this workspace had on its own list and the shared one lacks is added to it then. Colleagues need write access to the folder. A lock cannot reach across two computers on a drive that syncs later, so on such a drive check now and then that the last opt-outs are there. If the file cannot be found, nothing is briefed |
| `setup.steps`, `setup.open_items` | Setup progress and open questions; not read by the script |

Countries may be written as a code, a name or a calling code (`SA`, `KSA`,
"Saudi Arabia", `966`). `validate` fails on one it does not know, because a
mistyped country in `never_contact_countries` would otherwise be written to.

**Tone precedence**, strongest first: the lead's override; the country's
per-channel entry; `tone.by_channel`; the country's single tone or its
`default`; the built-in tone for that country (the table in `tones.md`);
`tone.default`.

## Lead columns

The script reads the ai-sdr `lead-sheet.csv` as it is. For any other list,
use `leads.csv` with these columns (common variants such as "Company Name",
"Job Title", "الشركة" are recognised):

`date, tier, score, owner, company, contact_name, title, dmu_role, email,
email_status, phone, linkedin_url, country, industry, why_now, signal_date,
source_url, relationship, lead_id, outcome`

`city` fills in for a missing country ("جدة", "Riyadh"). Everyday headers work
too: اسم, موبايل, تليفون, المدينة, أخبار, اللينك, ملاحظات. Two columns of notes are joined.

`first_name` and `last_name`, `domain`, and `signal_type` (one of the angle
names, or ai-sdr's `top_signal`) are read too when the list has them. When
two columns mean the same thing (Phone and Mobile), the exact name wins and
the other fills its gaps.

Only `company` or `contact_name` and one way to reach the person are
required. A row with no `lead_id` gets a stable one made from its email,
profile link, or company and name. `why_now` is the signal; without a
`source_url` it will not be usable as a fact. `email_status` values read as
valid: `valid`, `verified`, `deliverable`, `ok`; as accept-all:
`accept_all`, `catch_all`, `risky`; as closed: `invalid`, `not_found`,
`guessed`, `bounced`, `undeliverable`, `disposable`, `do_not_mail`,
`spamtrap`, `abuse`; as a refusal that skips the lead: `unsubscribed`,
`opted_out`, `complaint`.

How values are read:

- **`tier`**: a number (a 4.5 rating) is not a tier, and the lead is kept with
  `tier_unknown`. "Hot 🔥", "warm lead", "ساخن", "دافئ" all work. A list that
  grades with its own letters or numbers needs them in `audience.tiers`.
- **`country`**: a name, a code, or a city with or without its country
  ("Jeddah, KSA", "القاهرة"). عمّان and "عمان، الأردن" are Jordan; عمان alone
  is Oman.
- **`phone`**: a local number is completed from the lead's country. A number
  a spreadsheet turned into 9.66E+11 has lost its digits and cannot be used.
- **Dates**: ISO, "2 March 2026", "٢ مارس 2026", 02/03/2026 (day first) and
  spreadsheet day numbers. "Last week" is not a date.
- **`source_url`**: a link, with or without `https://`, or `tool:<name>`.
  "LinkedIn post" is not a source.

Files may be UTF-8, UTF-16 or Windows Arabic, comma, semicolon, tab or pipe
separated: what a spreadsheet saves. An Excel file (`.xlsx`) is read as it is,
as `leads.xlsx` in the workspace or with `--in`: the first sheet that has a column
the script knows, with a title above the table passed over, dates read as dates
and formulas as the value Excel last showed. An old `.xls` or a file with a
password has to be saved again. A quote mark that opens and never closes stops the
run and names the row, because the people after it would be lost.

## The exclusions list

`exclusions.csv` (`type, company, domain, email, contact_name, linkedin_url,
note`) is shared with ai-sdr and read the same way:

- `client`, `open_deal`, `competitor`, `partner` and any other type close
  the whole company: every person with that company name or domain.
- `dnc` closes the person named in the row. With no person in it, it closes
  the company.

People are matched by email (ignoring case and `+tags`; a cell may hold
several), LinkedIn profile (a company page says nothing about a person),
phone in any format, or full name plus company. The file needs its header
line: without one `brief` stops rather than exclude nobody. Companies are matched without legal forms
and country names (kept where the country is what tells two names apart, as in
Air France), so "Zad Foods LLC" and "ZadFoods KSA" are "Zad Foods"; a
nearly identical name is not excluded but flagged `similar_to_excluded`. The
same company written in Arabic and in English is not matched by name: put
its domain in the row. `validate` warns about rows that match nobody.

## Overrides

`outreach-overrides.csv` lets the rep decide for one lead without editing
the lead sheet:

`lead_id, channel, tone, relationship, note, note_ok`

Two rows for one lead add up. `validate` stops on a tone or a channel it does
not know and names lead ids that are not in the list.

- `channel`: write this channel first, if it is open
- `tone`: use this tone on every channel
- `note_ok`: `yes` when the user has read their own note about this person and
  says to write anyway (`note_says_stop`, `note_to_check`). Nothing else changes. A file made before
  version 1.5.1 has no such column: add it to the header first
- `relationship`: how the sender knows this person, in words that say so. It opens WhatsApp under
  `warm_only`, lifts the consent flag, and becomes fact `r1`.

## Doing it by hand

When Python is not available, do the same work by reading:

1. **Who.** Leave out anyone in the exclusions list, anyone already
   contacted or already written to, and tiers outside the audience.
2. **Channel.** First open channel in the configured order: email needs a
   valid address; LinkedIn needs a profile link; WhatsApp needs a recorded
   relationship unless the user chose otherwise.
3. **Tone.** From the country, with the table in `tones.md`.
4. **Facts.** List them before writing. A signal with no source link is not
   a fact. Note whether it has a date.
5. **Write**, then run the checklist at the end of `writing-rules.md` and
   the error table above, one message at a time. Count the words or
   characters; do not estimate.
6. **Hand over** each message with the facts it used and their sources.
   Say in your reply that the checks were done by reading, not by the
   script, and keep a simple log of who was written to so nobody is written
   to twice.
