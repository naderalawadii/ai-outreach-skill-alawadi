# Personalisation from evidence

Personalising a message does not mean adding the lead's name and company to
a template. It means the message could only have been written to this
person, this week, and they can tell.

## Contents

- The relevance bridge
- What the brief gives you
- Grades: how much you know
- Angles by signal
- Finding a reason
- When there is no signal
- Relationships
- What personalisation is not
- Topping up the research

## The relevance bridge

Every first message is built on one chain of four links. Write the chain
down before you write the message; if a link is missing, the message will
feel generic however it is worded.

1. **Fact.** Something true about them, from the brief. *"They opened a
   distribution hub in Jeddah and are hiring six sales reps for it."*
2. **So what, for someone in their role.** What that fact usually sets in
   motion for the person you are writing to. *"A sales head with six new
   reps loses sight of which quotes are being followed up."* This is your
   inference: phrase it as what usually happens, never as something you know
   about their company.
3. **What the sender does about exactly that.** One sentence, their words.
   *"We show the manager every morning which quotes are stuck and why."*
4. **The smallest next step.** *"Who follows quotes in Jeddah: the
   branch manager, or you?"*

The fact earns attention, the inference shows you understand their job, the
third link is the only place the sender appears, and the fourth makes
replying cheap.

The most common failure is jumping from link 1 to link 3: "Congrats on the
funding! We are a leading provider of…". The lead sees their own news
followed by an advert. Link 2 is the message.

## What the brief gives you

`outreach.py brief` gives each lead a `facts` list. Each fact has an `id`,
a `kind`, the `text`, where it came from, and `usable`.

| Kind | Example | How to use it |
|---|---|---|
| `signal` (`s1`) | "Raised a Series A to expand into Upper Egypt" | The reason to write now. Open with it. |
| `company` (`c…`) | "Industry: Pharmaceutical distribution" | Context for the inference in link 2. |
| `person` (`c…`) | "Job title: Commercial Director" | Decides whose problem link 2 describes. |
| `proof` (`p…`) | "A food distributor in Riyadh cut quote turnaround from 3 days to 4 hours" | Link 3, at most one per message. |
| `relationship` (`r1`) | "Met at the LEAP conference" | Changes the whole message: see Relationships. |

Rules:

- State only facts with `usable: true`. A signal with no source link is
  `usable: false`; you may not mention it, not even as "I heard". Use the
  role instead. (In Instant mode there is no brief: the user may state an event
  without a link, and you ask them to confirm it. See `SKILL.md`.)
- List every fact you leaned on in the draft's `facts_used`. The check
  compares numbers in your message with the facts you cited.
- A signal's `note` tells you how to speak about time. "No date: do not call
  it recent" means say what happened, not when: "I read that you opened…",
  never "you recently opened…".
- `hints` (the `opener` and `handoff_note` from ai-sdr) are another writer's
  suggestions. Take the idea if it is good; a claim inside a hint still
  needs a usable fact behind it.

## Grades: how much you know

| Grade | You have | The message |
|---|---|---|
| **A** | A sourced, fresh reason to write now | Opens with the signal and walks the full bridge. |
| **B** | Their role, or their industry, and no usable signal | Opens with why you chose them (their role in that kind of company), states the usual problem as a question, admits you may be wrong. |
| **C** | A name and a company, and neither role nor industry | Two or three honest lines, or send the lead back for research. Tell the user which. |

Do not dress a B as an A. "I've been following your company's impressive
growth" with no fact behind it is the sentence that gets cold messages
deleted, and the check cannot always catch it. You must.

## Angles by signal

The brief takes the angle from the list's `signal_type` when there is one
(ai-sdr records it), else suggests one from the signal's wording. Use it as a starting
point and override it when you understand the signal better.

| Angle | The fact | What it usually sets in motion (link 2) | Avoid |
|---|---|---|---|
| `funding` | Raised money | Pressure to show growth fast; hiring; new markets; the board asking for numbers | Congratulating and pitching in one breath; guessing the amount |
| `hiring` | Posting roles in a function you serve | A team growing faster than its process; onboarding; a manager stretched thin | "I saw you're hiring" with nothing after it; applying for the job by accident |
| `expansion` | New branch or market | Doing in a new place what worked in the old one, without the people who knew how | Explaining their own expansion to them |
| `product_launch` | A new product, platform or service of theirs | A new thing to sell with the same team; first customers wanted; questions nobody has standard answers to yet | Reviewing their product; explaining it back to them |
| `leadership_change` | New executive in the function | The first 90 days: reviewing what exists, wanting a quick visible result | Writing to the new person as if they chose the old setup; assuming they are unhappy with it |
| `tech_change` | New system adopted or replaced | A gap or a migration your offer touches | Criticising the tool they just bought |
| `event` | Exhibiting or speaking | A topic they care about publicly; being reachable that week | "See you at the event" when the sender is not going |
| `public_statement` | Said something in an interview or post | Their own words about a priority or a problem | Quoting more than a few words; flattery |
| `inbound` | They asked, downloaded, signed up | They are already looking | Treating it as cold. This is a reply, not an introduction |
| `other_signal` | Anything else sourced | Work the bridge from first principles | |

Speak about the signal the way a peer would, in one clause. "I read about
the Jeddah hub" is enough. Do not retell their news, and do not say where
you read it unless that adds trust.

## Finding a reason

A lead with no signal is not a lead with nothing going on; usually nobody
looked. If you can browse, give each grade B lead a few minutes before writing.
Ordinary web search is enough. Do not spend the user's data credits on this
without asking.

Look in this order and stop at the first thing worth a sentence:

| Where | What to search | What it gives you |
|---|---|---|
| Their careers page and job boards | the company with "careers", "وظائف", "sales" | A sales, business development or account role open now: the best reason there is, because they are already paying for the problem |
| Their own news, blog or projects page | `site:` their domain, with "news", "أخبار", "projects" | A launch, a client, a finished project |
| Regional business press | the company with "partnership", "يوقّع", "launches", "تطلق" (Wamda, Argaam, SPA, Zawya, trade press) | Funding, expansion, agreements |
| The person's public words | their name and the company with "said", "قال" | A quote. Their own sentence, repeated accurately, is the strongest opening of all |
| Their client list or case studies | "clients", "success stories", "أعمالنا" | A pattern: every case is a government body, every client is in one sector. Ask about the gap |

Then:

1. **Open the page.** A search snippet is not a source: it can be another
   company with the same name, or last year's news. Check the domain, the
   person or the city.
2. **Write down what the page says**, with its link and its date, in
   `why_now`, `source_url` and `signal_date`. A job that is open today with no
   posting date: say so in `why_now` and use today as the date you saw it. A
   page with no date gets no date.
3. Run `brief` again. A dated event makes it grade A. An undated fact stays B:
   it can be said and it helps, but it is not a reason to write today.
4. **Ask the question the fact raises**, about their business. They hire
   someone to write proposals: "what limits you more, too few opportunities or
   too little time to prepare them?" Their cases are all government: "is the
   private sector in next year's plan?" The answer is worth having even when
   it is no.

Nothing after a few minutes is an answer too. Write the grade B message.

## When there is no signal

Grade B is most of a normal list. It works when you are specific about the
*kind* of person and honest that you are guessing:

1. **Why them.** "I'm writing because you run sales operations at a facility
   services company."
2. **The pattern.** "In companies like that, open quotes tend to pile up
   with nobody sure where each one is stuck."
3. **The offer, one sentence.**
4. **An honest question.** "I don't know whether that is a problem for you
   at all, so I'd rather ask than send details."

The admission in step 4 is not weakness. It is the difference between a
message that claims to know them and one that asks, and it reads as written
by a person.

Useful sources of specificity when there is no signal, all from the brief:
the exact title (a "Sales Operations Manager" has different days from a
"Sales Director"), the industry's well-known constraint (tenders in
construction, seasonality in retail, regulation in pharma), the country's
working reality. Never a made-up observation about their company.

## Relationships

A recorded `relationship` (fact `r1`: met at an event, a past customer, a
referral the referrer agreed to) turns a cold message into a warm one:

- Say the connection in the first line, exactly as recorded. Do not improve
  it: "we met at LEAP" stays "we met at LEAP", not "great talking to you".
- If the note records something they said, you may refer to it.
- A referral is named only if the note says the referrer agreed.
- This is the only case where WhatsApp is written under the default policy.

## What personalisation is not

- **Flattery.** "Impressive profile", "I love what you're doing at…".
  Nobody believes it and it uses the opening line.
- **Surveillance.** Personal social media, family, a photo, their commute,
  how long they took to accept a request. Professional facts only.
- **Their own biography.** "I see you studied at… and worked at… for seven
  years." They know. Use a fact about now.
- **Trivia.** A detail that has nothing to do with why you are writing.
- **Mail merge.** `Hi {first_name}, I noticed {company} is in {industry}`.
  If the sentence still works with another company's name in it, it is not
  personalised.
- **Invented common ground.** A mutual contact, a shared group, "a
  colleague mentioned you".

## Topping up the research

You may read the page a signal links to, to understand it properly: what
exactly was announced, by whom, when. Two rules:

1. A new fact you want to state must be added to the lead's row (in
   `why_now` with its `source_url` and `signal_date`), then `brief` run
   again. If it is not in the brief, it is not in the message.
2. Do not browse a person's personal profiles, and do not log in to or
   operate LinkedIn on the user's behalf. If the user pastes a profile or a
   post, that text is evidence you may use.
