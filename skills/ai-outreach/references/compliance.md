# Consent, opt-out and platform rules

Writing to someone who did not ask to hear from you is regulated in most
countries, and the three channels have rules of their own. This file says
what the skill does about it and what the user must decide.

**This is not legal advice.** It is a summary of public sources, checked in
December 2026, for people who are not lawyers. Laws and platform rules
change, and how they apply to one company's outreach is a question for that
company's counsel. Where a source was a secondary summary rather than the
law's own text, this file says so.

## Contents

- What the skill always does
- Markets that ask for consent first
- Other markets
- Email
- WhatsApp
- LinkedIn
- Personal data
- What to tell the user in setup

## What the skill always does

- **It does not send.** Every message is a draft a person chooses to send
  from their own account.
- **It says who is writing.** Real name, real company, real role. No
  disguised sender, no "Re:" on a first message, no misleading subject.
- **It makes no easy.** Every first email carries a plain line for saying
  no (`channels.email.optout` is `required` by default).
- **It honours a no.** `mark --status opted_out` adds the person to
  `exclusions.csv` as `dnc`, and nobody in that file is written to again,
  by this skill or by ai-sdr.
- **It flags consent markets** (below) on every lead and in the pack.

## Markets that ask for consent first

The config's `compliance.consent_markets` defaults to Saudi Arabia and
Egypt. A lead in one of these countries with no recorded relationship gets
the flag `consent_market`, and the pack tells the rep to read this section.
Set `compliance.consent_markets_action` to `skip` to stop the skill writing
to them at all unless a relationship is recorded.

**Saudi Arabia.** The Personal Data Protection Law says advertising and
awareness material may not be sent to a person's "personal means of
communication, including the post and email" without prior consent and a
clear way to stop (Article 25), and that personal data used for marketing
must have been collected directly from the person, with consent (Article
26). The Implementing Regulation asks for consent where there was no prior
interaction, for the sender to be named, for opting out to be free and as
easy as opting in, and for evidence of consent to be kept (Articles 28 and
29). The law has applied since September 2023, with compliance required
from September 2024. Neither text has an exception for business-to-business
messages, and neither says whether a named work address counts as a
"personal means of communication". Separately, the telecom regulator's
anti-spam rules ask for express opt-in for promotional messages and restrict
late-night sending; secondary sources give 22:00 to 09:00.
Sources: [PDPL](https://sdaia.gov.sa/en/SDAIA/about/Documents/PersonalDataProtectionLaw.pdf),
[Implementing Regulation](https://sdaia.gov.sa/en/SDAIA/about/Documents/ImplementingRegulation.pdf),
[CST decision](https://www.cst.gov.sa/en/regulations-and-licenses/decisions/Regulation-469).

**Egypt.** Law 151 of 2020 requires, for electronic direct marketing, the
person's prior consent, a sender who is identified with a valid address, a
statement that the message is marketing, and a clear way to opt out
(Article 17), and asks for consent records to be kept (Article 18). Its
Executive Regulations were issued in November 2025 and their one-year grace
period ended around 1 November 2026; a licence or permit from the Data
Protection Centre is reported to be required for electronic direct
marketing. These points come from law-firm and specialist summaries, not
from the gazette. No business-to-business exception was found.
Sources: [summary of Law 151](https://www.shawwir.com/articles/egypt-pdpl-law-151-2020-en.html),
[executive regulations briefing](https://www.shandpartners.com/insights/briefings/telecoms-media-technology/the-issuance-of-the-executive-regulations-of-the-data-protection-law-and-the-establishment-of-the-data-protection-centre).

**Which channels this covers.** The flag is set per lead, not per channel:
neither law's text is limited to email, and nothing we found exempts a
LinkedIn note or a WhatsApp message. Give the warning whichever channel is
written, and in Instant mode too.

**What this means in practice.** On their text, both laws ask for consent
before marketing messages to individuals. Whether one individually written
business message to a person's work address is "advertising" or "direct
marketing" under them is a legal question this skill cannot answer, and the
user should not assume the answer is no. Options to put to the user:

1. Ask counsel, and record the answer in `setup.open_items`.
2. Start with people who have a reason to expect the message: inbound
   leads, event contacts, referrals, past customers. Record each in
   `relationship`. For someone who only wants to know what to do tomorrow, this is
   the whole advice, in one line: "ابدأ باللي يعرفوك أو حد رشّحك ليهم".
3. Use the first touch to ask permission rather than to pitch: a short note
   that says who you are, why them, and asks whether you may send details.
4. Set `consent_markets_action` to `skip`.

Add other countries to `compliance.consent_markets` when the user sells
there and has been told consent is needed.

## Other markets

| Market | What public sources say |
|---|---|
| **UAE** | The federal data protection law (Decree-Law 45 of 2021) takes consent as the default basis and gives people the right to object to direct marketing; its executive regulations were still unpublished in December 2026. The telemarketing rules (Cabinet Resolution 56 of 2024) cover marketing calls, "including marketing text messages and marketing messages through social media applications", with prior approval, a do-not-call registry and calling hours of 09:00 to 18:00; email is not in that definition. The free zones DIFC and ADGM have their own data laws. [Resolution 56/2024](https://u.ae/-/media/Information-and-services/Infrastructure/Cabinet-Resolution-No-56-of-2024-Concerning-the-Telemarketing-Regulations-1.pdf) |
| **United States** | CAN-SPAM has no exception for business-to-business email. It requires accurate sender information, a subject that is not deceptive, a physical postal address, a clear way to opt out, and honouring an opt-out within 10 business days. Prior consent is not required for email. Calls and texts are regulated separately. [FTC guide](https://www.ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business) |
| **United Kingdom** | The consent rule for marketing email does not apply to corporate subscribers (companies and LLPs); it does apply to sole traders and some partnerships. Data protection law still applies to named individuals; the sender must identify themselves and offer an opt-out. [ICO guidance](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/business-to-business-marketing) |
| **European Union** | The ePrivacy Directive requires prior consent for marketing email to natural persons and leaves the protection of companies to each member state, so the rule for business contacts differs by country. Identifying the sender and offering an opt-out are always required. [Directive 2002/58/EC](https://eur-lex.europa.eu/eli/dir/2002/58/oj/eng) |
| **Canada** | Anti-spam law generally requires consent before commercial email, with narrow exceptions. Confirm before writing. |
| **Elsewhere** | Assume a data protection or anti-spam law exists and ask the user to confirm the rule. |

Put a country in `compliance.never_contact_countries` when the user decides
not to write there at all.

A physical postal address is required in commercial email in the US and is
good practice elsewhere: suggest adding it to `sender.signature` when the
user writes to US contacts. In Instant mode, where nothing is saved, say it
as a note outside the copy block.

## Email

- **Mailbox providers have rules too.** Gmail asks all senders for SPF or
  DKIM and a spam-complaint rate below 0.3%, and asks bulk senders (5,000 or
  more messages a day) for SPF, DKIM, DMARC and one-click unsubscribe on
  marketing mail. Yahoo and Outlook.com have similar requirements.
  [Gmail sender guidelines](https://support.google.com/a/answer/81126)
- A rep sending individual messages by hand is nowhere near bulk volume.
  The risk for them is complaints: a message that is relevant, honest and
  easy to decline is the protection.
- Do not buy lists. Beyond the legal problem, bought addresses bounce and
  get reported.

## WhatsApp

WhatsApp's own pages (checked December 2026) say:

- Its apps "are not intended for bulk or automated messaging", which has
  always been against the Terms of Service.
- Its guidance on responsible use is to message people who contacted you
  first or asked you to contact them.
- The Business Messaging Policy, which covers the Business app and the
  Business Platform, allows contacting people only if they gave their
  number and agreed to be messaged, and requires honouring requests to
  stop. On the Platform, a business may start a conversation only with an
  approved message template.
- Accounts are banned for bulk or automated messaging, for using contact
  lists that are not their own, and when recipients report them.

Sources: [bulk and automated messaging](https://faq.whatsapp.com/5957850900902049/),
[using WhatsApp responsibly](https://faq.whatsapp.com/361005896189245/),
[Business Messaging Policy](https://www.whatsapp.com/legal/business-policy/).

That is why `channels.whatsapp.policy` defaults to `warm_only`. If the user
chooses `always`, tell them first, in plain words: writing to strangers on
WhatsApp is against the platform's rules, can get the number banned, and in
the UAE may fall under the telemarketing rules. The `whatsapp_cold` flag
then appears on every such draft. A user who wants the messages ready while
they ask for agreement needs `hold`, not `always`: see `channels.md`.

## LinkedIn

- No automation of the user's account and no scraping; both break
  LinkedIn's terms and get accounts restricted. The skill writes, a person
  sends.
- Free accounts have a small monthly number of invitations with a note
  (LinkedIn's help pages give three, of up to 200 characters). Set
  `channels.linkedin.notes_per_month` accordingly.
- LinkedIn restricts accounts that send many invitations that are ignored
  or marked "I don't know this person". Fewer, better-aimed requests are
  the protection.
  [LinkedIn help: invitations](https://www.linkedin.com/help/linkedin/answer/46662)

## Personal data

- Use business facts only: role, employer, work contact details, public
  professional activity. Nothing about family, health, religion, politics
  or private life, and nothing from personal social media.
- The workspace holds personal data. Keep it private, share it only with
  people who need it, and never commit it to a public repository.
- When the user pastes a conversation or a profile into a chat assistant,
  they are sharing that person's data with the assistant's provider. Advise
  them to remove phone numbers and anything not needed for the message.
- If a person asks where the sender got their details, the user must be
  able to answer. The `source` on each fact is that answer.
- If someone asks to be removed or asks what is held about them, that is a
  request for the user to handle promptly. Mark them `opted_out` and tell
  the user.

## What to tell the user in setup

Three sentences, in their language, before the first batch:

1. "This skill writes drafts; you send them, in your name, so the rules
   that apply are the ones that apply to you."
2. "Saudi and Egyptian law, on their text, ask for consent before marketing
   messages to individuals. I will flag every lead in those countries. Do
   you want me to write to them and warn you, or to skip them unless there
   is an existing relationship? Your lawyer is the one to confirm which is
   right for your case."
3. "WhatsApp's rules are against messaging people who did not agree to it,
   so by default I only write WhatsApp messages for people you already
   know."
