# Install guide: run AI Outreach on any LLM

[النسخة العربية](install-guide-ar.md)

This guide gets the skill running on whatever AI assistant you use, even one
with no skill support, and even from a phone.

## Which edition?

| Edition | File | What it does | Best for |
|---|---|---|---|
| **Lite** | [`ai-outreach-lite.md`](../dist/ai-outreach-lite.md) | One message for one lead, with the core rules and the six tones | A phone, a quick try, a small model |
| **Full (skill)** | [`ai-outreach.zip`](../dist/ai-outreach.zip) | Everything: setup, whole lists, the scripted checks, the pack, recording replies | Claude, ChatGPT, Gemini |
| **Full, one file** | [`ai-outreach-prompt.md`](../dist/ai-outreach-prompt.md) | The same skill without the script (checks are done by reading) | Any other LLM |

To download: open the file on GitHub and press **Download raw file**. To
copy: press **Copy raw file**.

---

## From a phone (one minute)

1. Open [`ai-outreach-lite.md`](../dist/ai-outreach-lite.md) and press
   **Copy raw file** (or select all the text and copy it).
2. Open any chat (Claude, ChatGPT, Gemini or another), paste and send.
3. It asks for the lead and what you sell. Send what you have, for example:

```text
Emily Carter, VP Sales at a freight company in Chicago. They appointed a new
Chief Revenue Officer in January (link: ...). I sell a tool that shows sales
managers which quotes are stuck. I want a LinkedIn note.
```

Want to keep it? In Claude make a **Project** and put the text in its
instructions; in ChatGPT a **custom GPT** or **Project**; in Gemini a
**Gem**. Then you do not paste it every time.

---

## The quick way to the full skill (try this first)

Send this to your assistant. If it can open links it will do the rest:

```text
Install and run the AI Outreach skill from this repo:
https://github.com/naderalawadii/ai-outreach-skill-alawadi
Read INSTALL.md and follow it, then start with me.
```

If it says it cannot open the link or install anything, use the manual steps
for your platform.

---

## Claude (web and desktop)

1. Download `ai-outreach.zip`.
2. In the sidebar open **Customize**, then **Skills**. (Older versions:
   **Settings**, then **Capabilities**.)
3. Press **+**, **Create skill**, **Upload a skill**, and choose the zip as
   it is, without unpacking it.
4. Make sure **Code execution and file creation** is on under **Settings**,
   **Capabilities**, so the script can run.
5. Open a new chat and write: `Use the ai-outreach skill and write a message
   for this lead` or `start the setup`.

The upload is done on the web or desktop; after that the skill is available
in your account on the phone too.

## Claude Code

```text
/plugin marketplace add naderalawadii/ai-outreach-skill-alawadi
/plugin install ai-outreach@ai-outreach-skill
```

Or without plugins:

```bash
git clone https://github.com/naderalawadii/ai-outreach-skill-alawadi.git
mkdir -p ~/.claude/skills && cp -r ai-outreach-skill-alawadi/skills/ai-outreach ~/.claude/skills/
```

## Claude Cowork

Same as Claude: upload `ai-outreach.zip` on the Skills page, or ask it to
install the plugin from the repository.

## ChatGPT

1. Download `ai-outreach.zip`.
2. Open **Skills**, **Create**, **Upload from your computer**, and choose
   the file.
3. Wait for the scan (a few seconds), open a new chat and write:
   `Use the ai-outreach skill`.

If your account has no Skills page: create a **Project**, upload
`ai-outreach-prompt.md` to it, and put this in the instructions:

```text
You write my first-touch outreach messages. Read ai-outreach-prompt.md first and follow it exactly. Reply in my language.
```

## Gemini

1. Download `ai-outreach.zip`.
2. On the web (not the phone app) open **Settings**, **Skills manager**, and
   upload the file.
3. Open a new chat and ask it to run AI Outreach.

If skills are not available to you: create a **Gem**, upload
`ai-outreach-prompt.md` as knowledge, and use the same instruction as above.

## Coding agents (Codex CLI, Gemini CLI, Cursor, VS Code Copilot and others)

The easiest route for any agent that supports Agent Skills:

```bash
npx skills add naderalawadii/ai-outreach-skill-alawadi
```

Or copy the `skills/ai-outreach` folder into the agent's skills directory
yourself:

| Agent | Usual folder |
|---|---|
| Codex CLI | `~/.codex/skills/` |
| Gemini CLI | `~/.gemini/skills/` (or `gemini skills install`) |
| Cursor | `.cursor/skills/` in the project |
| VS Code Copilot | `.github/skills/` in the project, or `~/.copilot/skills/` |

These locations change between versions; if the skill does not appear, check
the agent's documentation.

## Any other LLM (Grok, Perplexity, DeepSeek, Copilot, Le Chat, local models...)

1. Download `ai-outreach-prompt.md` (full) or `ai-outreach-lite.md` (light).
2. Attach the full one to your first message or add it to the assistant's
   knowledge files. Custom instructions boxes are too small for it: put the
   light one there.
3. Send with it:

```text
Read the attached file in full and work by it. I want to write a first message to a lead.
```

- **Local models (Ollama, LM Studio):** the full edition is about 45,000
  tokens, so choose a model with at least a 64K context. For a smaller model
  use the lite edition (about 1,500 tokens). Dialect quality varies a great
  deal from model to model.
- **Through an API:** send the file's content as the `system` message.

---

## After installing

**One message now?** Paste the lead and say what you sell. No setup.

**A whole list?**

1. **Run the setup** (one message, about 3 minutes; the full one takes 15, for
   a team or several markets): write `start the AI Outreach
   setup`. Have ready: one sentence on what you sell, the results you are
   allowed to mention, and two to five messages you wrote that got replies.
2. **Give it the leads.** If you use the
   [AI SDR skill](https://github.com/naderalawadii/ai-sdr-skill-alawadi) it
   reads `lead-sheet.csv` from the same workspace. Otherwise upload your
   Excel or CSV list as it is.
3. **Read the pack and send.** Every message comes with the facts it was
   built on, so you can check them, and a link that opens the email or the
   WhatsApp chat ready to go.
4. **Tell it who replied.** That is what improves the next batch.

## If something is stuck

| Problem | Fix |
|---|---|
| `python` is not found | Use `python3` on Mac and Linux, `py` on Windows |
| "is open in another program" | Close the file in Excel and run it again; nothing was lost |
| The skill does not start on its own | Name it: `use the ai-outreach skill` |
| The zip upload fails | Upload the file as downloaded, not unpacked or renamed. If it keeps failing, try another browser |
| There is no Skills page | Your account belongs to an organisation whose admin turned it off, or the plan does not include it. Use `ai-outreach-prompt.md` |
| It says it cannot run Python | Turn on code execution. If that is not available, the skill does the checks by reading and says so |
| The dialect is off | Put two to five real messages from that market in `voice.md`, with the words you use and avoid, and have someone from that market read the drafts |
| The messages read as generic | The lead has no sourced signal. Add a news item and its link to the list, or add more proof points in setup |
| It skips many leads | Ask: `why were these leads skipped?` It gives the reason for each (no valid email, existing client, a consent market...) |
| Leads get written to twice | The workspace is not stored in a lasting place. Ask it to move the workspace to a permanent folder or drive |

## Updating and removing

- **Update:** download the new `ai-outreach.zip` and upload it over the old
  one. In Claude Code: `claude plugin marketplace update ai-outreach-skill`
  then `claude plugin update ai-outreach@ai-outreach-skill`. Your workspace
  is not affected.
- **Remove:** delete the skill on the Skills page. Your workspace stays with
  you.
