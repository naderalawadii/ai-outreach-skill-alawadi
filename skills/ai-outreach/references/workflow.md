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
- Overrides
- Doing it by hand

## Commands

Every command takes `-w <workspace>` and prints JSON. Exit code 0 means ok,
1 means the command ran and found problems (validate errors, drafts with
errors, drafts held back, a mark that was not applied), 2 means it could
not run (a missing file, bad JSON, a bad config).

| Command | What it does |
|---|---|
| `init [--standalone]` | Creates the skill's files in the workspace. Never overwrites one that exists. Adds `leads.csv` when there is no ai-sdr `lead-sheet.csv`, or always with `--standalone`. |
| `validate` | Checks `outreach-config.json` and `voice.md`. Errors must be fixed; warnings are for the user to read. |
| `brief [--date D] [--limit N] [--lead ID] [--in FILE] [--redo]` | Decides who gets a message, on which channel, in which tone, with which facts. Writes `outreach/briefs-<date>.json`. |
| `check --in drafts.json [--date D]` | Checks drafts against that date's briefs. Changes nothing. |
| `commit --in drafts.json [--date D] [--redo]` | Checks again, files the clean drafts in `outreach-log.csv`, writes the pack and the sheet, holds back drafts with errors. |
| `mark --lead ID --status S [--channel C] [--date D] [--note T]` | Records what happened to a message. Also `mark --in updates.csv`. |
| `stats` | Counts and rates from `outreach-log.csv`. |

`--date` is the run date (`2026-03-10`); it defaults to today. Use the same
date for `brief`, `check` and `commit` of one batch. `--lead` may be given
more than once. `--in` for `brief` reads leads from another CSV or JSON file
instead of the workspace's lead sheet. `--redo` lets a lead that already
has a draft be written again; on `commit` it marks the earlier draft
`replaced`.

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
adds the signal date and domain from ai-sdr's `ledger.csv` and later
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

**Skip reasons**

| Reason | Meaning |
|---|---|
| `no_company_or_name` | The row has neither a company nor a contact name |
| `tier_not_in_audience` | The lead's tier is not in `audience.tiers` (nurture, for example) |
| `excluded:<type>` | The person, their domain or their company is in `exclusions.csv` (`dnc`, `client`, `competitor` ...) |
| `country_blocked` | The country is in `compliance.never_contact_countries` |
| `already_contacted` | The lead's `outcome` shows a human has already been in touch |
| `already_drafted` | A message for this lead is already in the log (use `--redo` to write again) |
| `consent_market` | The country is in `compliance.consent_markets`, the action is `skip`, and no relationship is recorded |
| `no_route:<reasons>` | No channel is open; the reasons are the blocked-channel codes |

**Blocked-channel codes** (also in each brief's `blocked_channels`):
`channel_off`, `no_email`, `email_not_valid`,
`email_accept_all_not_allowed`, `no_linkedin`, `no_phone`, `whatsapp_off`,
`whatsapp_needs_relationship`. They are explained in `channels.md`.

**Each brief**

| Field | Meaning |
|---|---|
| `grade` | A: a sourced, fresh reason to write now. B: role and industry, no usable signal. C: very little known. |
| `suggested_angle` | `funding`, `hiring`, `expansion`, `leadership_change`, `tech_change`, `event`, `public_statement`, `inbound`, `other_signal`; or `relationship`, `role_problem`, `permission` when there is no usable signal |
| `first_name`, `honorific` | Split from `contact_name`; `honorific` is a title found at the start of the name (Dr., Eng., م., د.) |
| `channels` | Open channels in order. `action` is `write` for the first `channels.per_lead` of them and `available` for the rest. Each has `to`, `tone`, `tone_from` (override, by_country, by_channel, default), `limits` and `flags`. |
| `facts` | The only statements the message may make. `usable: false` facts carry `why_not`. A signal has `date`, `age_days`, `recent` and sometimes a `note` on how to speak about time. |
| `hints` | The `opener` and `handoff_note` from ai-sdr: ideas, not facts |
| `relationship` | What the rep recorded about knowing this person |
| `flags` | Lead-level notes for the writer (below) |

**Lead flags**

| Flag | Meaning |
|---|---|
| `consent_market` | The country's law asks for consent before marketing messages; see `compliance.md`. Carried into the pack as a warning. |
| `signal_without_source` | There is a `why_now` but no source link: it may not be stated |
| `signal_stale` | The signal is older than `audience.signal_fresh_days`: usable, but not as news |
| `signal_undated` | No date on the signal: say what happened, not when |
| `signal_date_in_future` | The signal's date is after the run date: not usable; fix the lead row |
| `tier_unknown` | The list has no tier; the lead is treated as eligible |
| `country_unknown` | The country is empty or not recognised; `tone.default` applies |
| `no_contact_name` | No person's name: address the role or the team |
| `no_honorific` | No title with the name: do not guess a gendered title (see `tones.md`) |
| `override_channel_not_available` | The rep forced a channel that is closed for this lead |

**Channel flags** (also shown as warnings in the check and the pack)

| Flag | Meaning |
|---|---|
| `email_accept_all` | The mail server accepts every address, so this one may bounce |
| `email_unverified` | The address has no verification status |
| `generic_mailbox` | A shared mailbox (info@, sales@): write to the team or the role |
| `whatsapp_cold` | WhatsApp with no recorded relationship (policy `always`) |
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
leans on. Do not put the email signature in `body`.

## Reading the check

Each draft gets `errors`, `warnings` and a `details` text per code. An
error means the draft will not be filed. A warning is filed and shown to
the rep under "Read before sending".

**Errors**

| Code | Meaning | Fix |
|---|---|---|
| `unknown_lead` | No brief for this `lead_id` on this date | Run `brief` with the same `--date` |
| `channel_not_allowed` | The channel is closed for this lead | Write for an open channel |
| `duplicate_draft` | Two drafts for the same lead and channel | Keep one |
| `invalid_tone` | Not one of the six tone codes | Use the brief's tone |
| `empty_body` | Nothing to send | |
| `placeholder_left` | `{{name}}`, `[Company]`, `XXX` or similar | Write the real value or rewrite the sentence |
| `subject_missing` | Email or InMail without a subject | |
| `too_long` | Over the word or character limit in `limits` | Cut; do not ask for a higher limit |
| `fake_thread_subject` | The subject starts with Re: or Fwd: | A first message is not a reply |
| `wrong_language` | The script does not match the tone | Write in the brief's tone |
| `unknown_fact` | `facts_used` names an id that is not in the brief | Cite real ids |
| `unusable_fact` | A cited fact has `usable: false` | Remove the claim |
| `stale_signal_called_recent` | "recently", "last week" and the like for a signal that is old or undated | Say what happened, not when |
| `ungrounded_number` | A number that is in none of the cited facts, the offer or `allowed_numbers` | Remove it, or cite the fact it comes from |
| `client_named_without_permission` | A proof point's `client` is named and `may_name_client` is false | Describe the client without the name |
| `claims_prior_contact` | "as discussed", "following up", "زي ما اتفقنا" with no recorded relationship | Remove; this is a first message |
| `banned_phrase` | Hype or spam wording | Rewrite plainly; a phrase the user truly needs goes in `language_rules.allowed_phrases` |
| `other_lead_mentioned` | Another lead's company or name is in this message | A copy-paste slip; rewrite |
| `sender_not_identified` | A WhatsApp that names neither the sender nor the company | Say who is writing in the first line |
| `optout_missing` | A first email with no easy way to decline, where one is required | Add `sender.email_optout_line` |

**Warnings**

| Code | Meaning |
|---|---|
| `tone_differs_from_brief` | The draft's tone is valid but not the one the brief chose |
| `subject_too_long` | Over `subject_max_chars` |
| `subject_generic` | "Quick question", "فرصة تعاون" and similar |
| `too_short` | An email under `min_words`: usually missing the bridge or the ask |
| `dialect_marker` | A word from another register (see `tones.md`) |
| `no_facts_used` | `facts_used` is empty, so nothing can be traced |
| `signal_not_used` | A grade A lead whose message ignores its signal |
| `cliche_opener` | "Hope this finds you well", "أتمنى أن تكون بخير" and similar |
| `self_first_opener` | The first sentence of an email is about the sender |
| `multiple_asks` | More than one question (two in an email) |
| `links_over_limit` | More links than the channel allows |
| `shortener_link` | A shortened link |
| `too_many_exclamations` | More than one exclamation mark |
| `shouting_caps` | A word in capitals that is not a known acronym; add real acronyms to `language_rules.acronyms` |
| `emoji_over_limit` | More emoji than the channel allows |
| `name_missing` | The person's name is not in the message |
| `company_missing` | The company is not named (grade A and B) |
| `optout_recommended` | An email with no easy way to decline, where one is recommended |
| `template_feel` | Two messages on the same channel are at least 85% the same text once names are removed |

**Summary:** `drafts`, `clean` (no errors and no warnings), `with_errors`,
`with_warnings_only`, and `not_written_yet` (channels the brief asked for
that have no draft).

## What commit writes

- `outreach-log.csv`: one row per filed draft, status `drafted`, with the
  channel, tone, angle, grade, subject, length, `facts_used`, warnings and,
  for LinkedIn, the `mode`.
- `outreach/<date>.md`: the pack. For each message: who it is for, the
  channel and tone, the address, the subject, the message in a copy block
  (with the email signature added), why it says what it says, the facts
  used with their sources, and what to read before sending. Held-back
  drafts and skipped leads are listed at the end. Labels are in Arabic when
  `rep_language` (or ai-sdr's `locale`) is Arabic.
- `outreach/<date>.csv`: the same messages as a sheet, with a `send_link`
  per row: a `mailto:` link that opens the email ready to send, a `wa.me`
  link that opens the WhatsApp chat with the text typed in, or the LinkedIn
  profile. The rep still presses send.

Summary: `filed`, `held_back` (drafts with errors, listed with their
codes), `already_filed` (a draft for that lead and channel exists; nothing
was changed), `not_written_yet`. `sent` is always 0.

Running `commit` twice with the same file files nothing the second time. A
second batch on the same date is added to the same pack and sheet.

## Recording what happened

```bash
python scripts/outreach.py mark -w <ws> --lead demo-001 --channel email --status sent
python scripts/outreach.py mark -w <ws> --lead demo-001 --status positive --note "asked for the example"
python scripts/outreach.py mark -w <ws> --in updates.csv     # lead_id,channel,status,date,note
```

| Status | Meaning |
|---|---|
| `approved` | The rep read it and will send it |
| `sent` | Sent |
| `replied` | Any reply that is neither clearly positive nor negative |
| `positive` | Interested, asked a question, agreed to a call |
| `negative` | Declined |
| `bounced` | The address did not exist |
| `opted_out` | Asked not to be contacted: the person is added to `exclusions.csv` as `dnc` |
| `skipped` | The rep decided not to send it; the lead may be briefed again |

A status never moves backwards (`replied` does not become `sent`).
`--channel` may be left out when the lead has drafts on one channel only.

**Results per update:** `ok`; `unknown_status`; `no_draft_found` (no filed
draft for that lead and channel); `say_which_channel` (the lead has drafts
on more than one channel); `already_<status>` (the row is already at that
stage or beyond, or is closed).

`stats` gives `drafted`, `sent`, `replies`, `positive`, `bounced`,
`opted_out`, `reply_rate` and `positive_rate` in total and by channel,
tone, grade and angle, with `small_sample: true` wherever fewer than 30
messages were sent, and `drafts_not_sent_yet`. An opt-out counts as a
reply. Read `review-and-learning.md` before drawing conclusions.

## Config keys

`outreach-config.json`. Keys not listed in the user's file take the
template's value.

| Key | Meaning |
|---|---|
| `_template` | `true` until setup is finished; `validate` fails while it is true |
| `rep_language` | `ar` or `en`: the language of the pack's labels. Empty: taken from ai-sdr's config, else English |
| `sender.name`, `sender.first_name`, `sender.title`, `sender.company`, `sender.website` | Who writes |
| `sender.names`, `sender.company_names` | Every accepted spelling of the sender and the company, in Arabic and English. A WhatsApp draft must contain one of them. |
| `sender.signature` | Added to the end of every email by `commit` |
| `sender.email_optout_line` | The sentence that makes it easy to say no, per language (`ar`, `en`) |
| `offer.one_liner` | What the sender does and for whom, in one sentence |
| `offer.problems_solved` | Two or three buyer problems, in the buyer's words |
| `offer.cta.default` | `interest`, `offer` or `meeting` |
| `offer.cta.meeting_minutes`, `offer.cta.booking_link` | For `meeting` asks. Numbers anywhere in `offer` may appear in messages. |
| `proof_points[]` | `id`, `text`, `client`, `may_name_client`, `industries`, `countries`. The only results a message may cite. A point with `industries` or `countries` is offered only to matching leads. |
| `audience.tiers` | Tiers that get messages (default hot and warm) |
| `audience.max_per_run` | Most briefs per run (default 15) |
| `audience.max_lead_age_days` | An undated signal counts as current only on a lead delivered within this many days (default 30) |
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
| `channels.whatsapp.policy` | `warm_only` (default), `always` or `never` |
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
| `setup.steps`, `setup.open_items` | Setup progress and open questions; not read by the script |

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

Only `company` or `contact_name` and one way to reach the person are
required. A row with no `lead_id` gets a stable one made from its email,
profile link, or company and name. `why_now` is the signal; without a
`source_url` it will not be usable as a fact. `email_status` values read as
valid: `valid`, `verified`, `deliverable`, `ok`; as accept-all:
`accept_all`, `catch_all`, `risky`; as closed: `invalid`, `not_found`,
`guessed`, `bounced`, `undeliverable`, `disposable`.

Files may be UTF-8, UTF-16 or Windows Arabic, comma, semicolon or tab
separated: what a spreadsheet saves.

## Overrides

`outreach-overrides.csv` lets the rep decide for one lead without editing
the lead sheet:

`lead_id, channel, tone, relationship, note`

- `channel`: write this channel first, if it is open
- `tone`: use this tone on every channel
- `relationship`: how the sender knows this person. It opens WhatsApp under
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
