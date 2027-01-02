# Review and learning

A first message is a guess about what a stranger cares about. The replies
are the only evidence of whether the guess was good. This mode records them
and changes the next batch, carefully.

## Recording outcomes

Ask the user, in whatever form is easy for them: which messages went out,
who replied, and what they said. A pasted list, a screenshot of an inbox or
"the first three were sent, Fahad said send it" are all fine. Then record
each one:

```bash
python scripts/outreach.py mark -w <ws> --lead <id> --status sent
python scripts/outreach.py mark -w <ws> --lead <id> --status positive --note "asked for the example"
```

For many at once, write a CSV (`lead_id,channel,status,date,note`) and use
`mark --in`; what "Copy my results" copies can be saved and passed as it is. If
nothing in the file could be read, the command fails and says so. The statuses
are in `workflow.md`.

Whoever replied needs an answer today: draft it ("Somebody replied" in
`SKILL.md`).

Things to do every time, without being asked:

- **An opt-out is recorded the same day.** `--status opted_out` adds the
  person to the do-not-contact list, with every address, profile and number
  this workspace knows for them, and cancels any other draft waiting for
  them. Any reply that asks to stop counts, however politely or rudely it is
  worded. Its messages leave the page, the sheet and the pack, so nobody sends
  one by mistake. If the result lists `add_to_exclusions_by_hand`, ask the user for
  an address and add the row yourself before doing anything else.
- **A plain no is a no.** The first message promised not to write again, so
  `--status negative` puts the person on the do-not-contact list too, and on the
  shared list if there is one. "Not now, try me in March" is not a no: mark it
  `replied` and put the date in the note.
- **"You have the wrong person" is `wrong_person`**, not a reply: the real lead
  has not been written to, and stays open for the corrected address.
- **A bounce is recorded** so the address is not trusted again, and the
  user is told if several bounced: that means the list's verification is
  weak.
- **A draft the rep chose not to send is `skipped`**, with the reason in
  the note. Reasons are data too.

If the user runs ai-sdr, remind them that its own `outcome` column is where
the lead's progress lives (replied, meeting, won). This skill's log is
about the message.

## Reading the stats

`outreach.py stats` gives totals and the same numbers by channel, tone,
evidence grade and angle.

Read them in this order:

1. **Was it sent?** `drafts_not_sent_yet` high after a week means the drafts
   are not what the rep wants to send. That is the first problem to solve:
   ask which ones they left and why, before touching anything else.
2. **Did it arrive?** More than a couple of bounces in twenty means the
   contact data needs attention, not the writing.
3. **Did anyone object?** Opt-outs and angry replies are worth reading word
   for word. One is normal. Several point to the wrong audience, the wrong
   channel or a message that claimed too much.
4. **Did people reply, and how?** `reply_rate` and `positive_rate`.
5. **Where?** By grade first: A should beat B. If it does not, the signals
   are not being turned into relevance (see `personalization.md`). Then by
   channel, tone and angle.

## How much to believe

`small_sample: true` means fewer than 30 messages were sent in that group.
At those numbers, chance explains most differences: 3 replies out of 10
against 1 out of 10 is not evidence that one tone works three times
better. Say this to the user in plain words whenever they ask "which one is
working":

> "Email got 3 replies from 12 and LinkedIn 1 from 9. That is too few to
> call. I would keep both going and look again after about 30 each."

Thirty is where a rate starts to mean something, not where a comparison is
settled: telling a 5% reply rate from a 10% one takes about 430 messages of
each. For most reps, reading twenty replies closely teaches more than any
rate.

Do not report a rate without the two numbers behind it. Do not rank tones
or angles from a handful of sends. Published benchmarks do not settle it
either: they come from other markets and mostly from English email.

## What to change, and how

One change at a time, so its effect can be seen.

| What the evidence shows | Change |
|---|---|
| Drafts are not being sent | Ask the rep why; fix `voice.md` first |
| Replies that say "who are you?" or "what is this about?" | The opening is not doing its job: sharpen the fact and the bridge |
| Replies that say "not my area" | The role is wrong: this goes back to targeting (ai-sdr's DMU), not to the wording |
| Polite refusals that mention timing | The signal or its freshness: lower `audience.signal_fresh_days`, send sooner after the brief |
| Positive replies concentrate on one angle or proof | Use it more; add the winning lines to `voice.md` |
| Opt-outs or complaints in one market or channel | Stop that channel there, raise it with the user, revisit `compliance.md` |
| Grade B does as well as grade A | The signals are decoration: rework how they are used |

After a positive reply, copy the message that earned it into `voice.md`
under "Messages I have sent that got replies", with the channel and market.
That section is what makes the next batch sound like the sender.

## Comparing two versions honestly

If the user wants to test two subject lines or two asks:

- Change one thing only, and put `"variant": "A"` or `"B"` in each draft:
  `stats` then counts them under `by_variant`.
- Split leads of the same tier and market between the two, alternating down
  the list rather than choosing.
- Decide beforehand how many sends each gets (at least 30) and what counts
  as a reply.
- Report both counts and say plainly when the difference is too small to
  mean anything.

## What this mode does not do

It does not write the second message. What to send someone who did not
reply, when, and how many times, is follow-up: a separate skill with its
own rules. Until then, one line is enough guidance: after about five working days
of silence, one short message on another channel that adds something new, then
stop. If the user asks for more here, say so, and record the outcomes so
that skill has them when it is installed.
