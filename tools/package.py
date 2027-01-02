#!/usr/bin/env python3
"""Build the three things people install from.

    python tools/package.py

dist/ai-outreach.zip        The skill folder as one uploadable file, with a single
                            top-level folder ai-outreach/ that holds SKILL.md.
dist/ai-outreach-prompt.md  The whole skill as one Markdown file, for assistants
                            with no skill support: attach it or use it as a
                            knowledge file.
dist/ai-outreach-lite.md    One short prompt that fits in a chat message, for
                            writing a single message from a phone.
"""
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "ai-outreach")
OUT = os.path.join(ROOT, "dist", "ai-outreach.zip")
PROMPT_OUT = os.path.join(ROOT, "dist", "ai-outreach-prompt.md")
LITE_OUT = os.path.join(ROOT, "dist", "ai-outreach-lite.md")
LITE_MAX_CHARS = 6000
REFERENCE_ORDER = [
    "setup-interview.md", "workflow.md", "personalization.md", "writing-rules.md",
    "channels.md", "tones.md", "examples.md", "compliance.md", "review-and-learning.md",
]
TEMPLATE_ORDER = ["outreach-config.json", "voice.md"]
CSV_TEMPLATES = ["leads.csv", "outreach-overrides.csv", "outreach-log.csv", "exclusions.csv"]

PROMPT_HEADER = """# AI Outreach: single-file edition

You write first-touch outreach messages for the user. This one file is the
complete AI Outreach skill, for assistants that cannot install skills.
Everything below is your operating manual: follow it for the rest of this
conversation.

How to read it:
- Part 1 is the entry point (`SKILL.md`). Start there.
- Part 2 holds the reference files. When Part 1 says to read
  `references/<name>.md`, go to the section with that file name below.
- Part 3 holds the workspace templates. When Part 1 says to create the
  workspace, create these documents for the user (as files if you can write
  files, otherwise as documents in the conversation or in their drive).
- The helper script `scripts/outreach.py` is not included here. Wherever the
  manual says to run it, apply the same rules by hand from
  `references/workflow.md` ("Doing it by hand") and say in your reply that
  the checks were done by reading, not by the script.
- You never send a message. You write drafts for the user to send.

- There is no messages page in this edition. Give each message in its own copy
  block, and keep a table in the chat of who was written to and who said no.
  Ask the user to save that table and paste it into any new chat.

Begin in the user's language. If they have not said what they want, follow
"The first minute" in Part 1.
"""

SKIP_DIRS = {"__pycache__", "evals"}


def main():
    if not os.path.exists(os.path.join(SKILL, "SKILL.md")):
        sys.exit("skills/ai-outreach/SKILL.md not found")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    files = []
    for folder, dirs, names in os.walk(SKILL):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if name.endswith(".pyc") or name == ".DS_Store":
                continue
            files.append(os.path.join(folder, name))
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            arc = "ai-outreach/" + os.path.relpath(path, SKILL).replace(os.sep, "/")
            info = zipfile.ZipInfo(arc, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if path.endswith(".py") else 0o644) << 16
            with open(path, "rb") as fh:
                archive.writestr(info, fh.read())
    print(f"wrote {os.path.relpath(OUT, ROOT)} ({len(files)} files, {os.path.getsize(OUT)} bytes)")
    with open(PROMPT_OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_prompt())
    print(f"wrote {os.path.relpath(PROMPT_OUT, ROOT)} ({os.path.getsize(PROMPT_OUT)} bytes)")
    lite = read("assets", "lite-prompt.md") + "\n"
    if len(lite) > LITE_MAX_CHARS:
        sys.exit(f"assets/lite-prompt.md is {len(lite)} characters; keep it under {LITE_MAX_CHARS} "
                 "so it fits in one chat message")
    with open(LITE_OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(lite)
    print(f"wrote {os.path.relpath(LITE_OUT, ROOT)} ({len(lite)} characters)")


def read(*parts):
    with open(os.path.join(SKILL, *parts), encoding="utf-8") as fh:
        return fh.read().strip()


def build_prompt():
    """SKILL.md, every reference and the templates in one document."""
    refs = sorted(os.listdir(os.path.join(SKILL, "references")))
    missing = [r for r in refs if r not in REFERENCE_ORDER]
    if missing:
        sys.exit(f"add these references to REFERENCE_ORDER: {missing}")
    skill = read("SKILL.md").split("---", 2)[2].strip()
    parts = [PROMPT_HEADER.strip(), "", "---", "", "# PART 1: SKILL.md", "", skill]
    parts += ["", "---", "", "# PART 2: REFERENCE FILES"]
    for name in REFERENCE_ORDER:
        parts += ["", "---", "", f"<!-- FILE: references/{name} -->", "", read("references", name)]
    parts += ["", "---", "", "# PART 3: WORKSPACE TEMPLATES"]
    for name in TEMPLATE_ORDER:
        body = read("assets", "templates", name)
        fence = "json" if name.endswith(".json") else "markdown"
        parts += ["", f"## Template: {name}", "", "````" + fence, body, "````"]
    for name in CSV_TEMPLATES:
        parts += ["", f"## Template: {name}", "", "`" + read("assets", "templates", name) + "`"]
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    main()
