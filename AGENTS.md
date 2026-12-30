# Notes for AI agents

**Were you sent this repository to install or run the skill?** Read
[INSTALL.md](INSTALL.md) and follow it.

**Are you working on the repository itself?**

- The skill is `skills/ai-outreach/`. `SKILL.md` is the entry point and stays
  under 500 lines; detail belongs in `references/`.
- `skills/ai-outreach/scripts/outreach.py` must stay standard-library only
  and make no network calls.
- Every code the script can print and every config key is explained in
  `references/workflow.md`; a test fails when one is missing.
- Run the tests before committing: `python -m unittest discover -s tests`
- Rebuild the packages after any change under `skills/ai-outreach/`:
  `python tools/package.py`
- `assets/lite-prompt.md` must fit in one chat message (the packager enforces
  the limit).
- Never commit a real workspace, lead list or sent message. Example data
  uses invented people and companies on the `.test` domain.
