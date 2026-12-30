# Install guide for AI assistants

You are reading this because someone sent you this repository and asked you
to install or run the AI Outreach skill. Follow the first section that
matches where you are running, then go to "After installing".

Before you install anything, tell the user in one or two sentences what this
is and where it comes from: an open-source skill (Markdown instructions, a
few templates and one Python script that uses only the standard library and
makes no network calls) that writes first-touch sales messages as drafts and
never sends anything. You may read
`skills/ai-outreach/scripts/outreach.py` first if you want to confirm that.

Repository: `https://github.com/naderalawadii/ai-outreach-skill-alawadi`
Skill folder: `skills/ai-outreach/`
Packaged skill: `https://github.com/naderalawadii/ai-outreach-skill-alawadi/raw/main/dist/ai-outreach.zip`
Single-file edition: `https://raw.githubusercontent.com/naderalawadii/ai-outreach-skill-alawadi/main/dist/ai-outreach-prompt.md`
Light edition (one lead, fits in a chat message): `https://raw.githubusercontent.com/naderalawadii/ai-outreach-skill-alawadi/main/dist/ai-outreach-lite.md`
Guide for people: `docs/install-guide-en.md` and `docs/install-guide-ar.md`
Raw files: `https://raw.githubusercontent.com/naderalawadii/ai-outreach-skill-alawadi/main/skills/ai-outreach/<path>`

## A. You can run shell commands

**Claude Code**

```bash
claude plugin marketplace add naderalawadii/ai-outreach-skill-alawadi
claude plugin install ai-outreach@ai-outreach-skill
```

or, inside a session, `/plugin marketplace add naderalawadii/ai-outreach-skill-alawadi`
then `/plugin install ai-outreach@ai-outreach-skill`. If plugins are
unavailable, copy the folder instead:

```bash
git clone https://github.com/naderalawadii/ai-outreach-skill-alawadi.git
mkdir -p ~/.claude/skills && cp -r ai-outreach-skill-alawadi/skills/ai-outreach ~/.claude/skills/
```

**Any other agent that supports Agent Skills** (Codex CLI, Gemini CLI,
Cursor, VS Code Copilot and others): if Node is available, the quickest
route is

```bash
npx skills add naderalawadii/ai-outreach-skill-alawadi
```

Otherwise clone the repository and copy `skills/ai-outreach` into that
agent's skills directory. Check the agent's own documentation or help
command for the location; common ones are `~/.codex/skills/`,
`~/.gemini/skills/`, `.cursor/skills/`, `.github/skills/` and a
project-level `.agents/skills/`. Where the agent has an installer command
(for example `gemini skills install`), prefer it.

A newly installed skill is usually picked up in the next session. You do not
need to wait for that: read `skills/ai-outreach/SKILL.md` from the clone now
and continue in this conversation.

## B. You are a chat assistant that cannot write to its own skill store

This covers the Claude, ChatGPT and Gemini apps in most configurations. Only
the user can add a skill there, so do both of these:

1. **Give the user the permanent install**, in their language: download
   `dist/ai-outreach.zip` from the link above, then upload it on the Skills
   page of the app (in Claude: Customize, then Skills, then "+", "Create
   skill", "Upload a skill", with code execution turned on; older versions
   have it under Settings, Capabilities. In ChatGPT: Skills, Create, Upload
   from your computer. In Gemini: the skills manager on the web). Menu names
   change; if the user cannot find it, tell them to search the app's help
   for "upload a skill". Their workspace admin may need to allow skill
   uploads. Uploading is done from a computer, not a phone.
2. **Start now without waiting.** Fetch `SKILL.md` from the raw URL above,
   follow it for this conversation, and fetch each file under `references/`
   at the point `SKILL.md` tells you to read it. If fetching many files is
   awkward, fetch the single-file edition instead: it holds `SKILL.md`,
   every reference and the templates in one document. If the user only wants
   one message right now, the light edition is enough. If you cannot fetch
   URLs at all, ask the user to attach `ai-outreach-prompt.md` or
   `ai-outreach.zip`, or to paste `ai-outreach-lite.md`.

If you cannot run Python, `references/workflow.md` ("Doing it by hand")
explains how to apply the same rules by reading. Say in your reply that the
checks were done by reading, not by the script.

## C. A project, custom GPT or Gem, or an assistant with no skill support

Add `dist/ai-outreach-prompt.md` as the knowledge file (or paste it as the
system prompt) and use this as the instruction: "You write my first-touch
outreach messages. Read ai-outreach-prompt.md first and follow it exactly.
Reply in my language."

For a phone, or a model with a small context window, use
`dist/ai-outreach-lite.md` instead: it covers one lead at a time with the
core rules and the six tones, and leaves out the workspace, the batch and
the script.

## After installing

1. Confirm to the user what was installed and where.
2. Ask one thing: do they want one message now, or to set up for a list of
   leads? For one message, use **Instant** mode: ask them to paste the lead
   and say what they sell. For a list, start the quick **Setup** (one message, about 3
   minutes) and take their Excel file as it is;
   if they also use the ai-sdr skill, work in its `sdr-workspace/` folder.
3. Be straightforward about what this does: it writes drafts and never
   sends; every statement about a lead has to come from what the user or the
   lead list provides; and in some markets (Saudi Arabia and Egypt among
   them) the law asks for consent before marketing messages, which setup
   covers.
4. Speak the user's language.
