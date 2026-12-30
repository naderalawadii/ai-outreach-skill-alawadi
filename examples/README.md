# Try the script without connecting anything

`demo/` is a made-up workspace. Every person and company in it is invented
and every address is on the reserved `.test` domain.

```bash
cp -r examples/demo ./outreach-demo
python skills/ai-outreach/scripts/outreach.py init   -w ./outreach-demo
python skills/ai-outreach/scripts/outreach.py brief  -w ./outreach-demo --date 2026-03-10
python skills/ai-outreach/scripts/outreach.py check  -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-bad.json
python skills/ai-outreach/scripts/outreach.py commit -w ./outreach-demo --date 2026-03-10 --in examples/demo/drafts-good.json
```

The pack is then at `outreach-demo/outreach/2026-03-10.md` and the sheet
with send links beside it.

## What `brief` decides

| Lead | Outcome | Why |
|---|---|---|
| `demo-001` Nakheel Logistics, Saudi Arabia | Email, `ar-SA`, grade A | A sourced, eight-day-old expansion signal. Flagged `consent_market`. |
| `demo-002` Delta Pharma, Egypt | LinkedIn note, `ar-EG`, grade A | The rep forced LinkedIn in `outreach-overrides.csv`. |
| `demo-003` Gulf Facility Services, UAE | Email, `ar-GULF`, grade B | No signal: written from the role and the industry. |
| `demo-004` Northwind Freight, US | Email, `en`, grade A | A sourced signal that is 54 days old: usable, but not as "recent". |
| `demo-005` Al Safwa Trading, Kuwait | Email, `ar-GULF`, grade B | The signal has no source link, so it may not be stated. |
| `demo-006` Cairo Paper Supplies | Skipped: `no_route` | Only a phone number, and WhatsApp needs a recorded relationship. |
| `demo-007` Petra Software, Jordan | WhatsApp, `ar-WHITE`, grade B | A relationship is recorded (met at a conference), which opens WhatsApp. |
| `demo-008` Zad Foods | Skipped: `excluded:client` | An existing client in `exclusions.csv`. |

## What `check` catches in `drafts-bad.json`

| Draft | Errors |
|---|---|
| `demo-001` | A placeholder left in, a fake "Re:" subject, a fact id that does not exist, numbers that are in no fact, "as agreed" with a stranger, a guarantee, another lead's company named, no way to decline |
| `demo-004` | An old signal called "last week", a made-up statistic, a client named without permission, hype wording, no way to decline |
| `demo-005` | A claim built on the unsourced signal, called "recent" |

`drafts-good.json` holds five messages for the same leads that pass, in five
tones. `demo-005` is left unwritten on purpose, so you can see
`not_written_yet` in the summary.

## Afterwards

```bash
python skills/ai-outreach/scripts/outreach.py mark  -w ./outreach-demo --lead demo-001 --status sent
python skills/ai-outreach/scripts/outreach.py mark  -w ./outreach-demo --lead demo-004 --status opted_out
python skills/ai-outreach/scripts/outreach.py stats -w ./outreach-demo
```

The opt-out adds the person to `exclusions.csv`, and the next `brief` skips
them.
