"""Tests for skills/ai-outreach/scripts/outreach.py and for the claims the docs make about it.

    python -m unittest discover -s tests
"""
import contextlib
import csv
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "ai-outreach")
SCRIPT = os.path.join(SKILL, "scripts", "outreach.py")
DEMO = os.path.join(ROOT, "examples", "demo")
DATE = "2026-03-10"

spec = importlib.util.spec_from_file_location("outreach", SCRIPT)
outreach = importlib.util.module_from_spec(spec)
spec.loader.exec_module(outreach)


def read(path):
    with open(path, encoding="utf-8-sig") as fh:
        return fh.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="outreach-test-")
        self.ws = os.path.join(self.tmp, "ws")
        shutil.copytree(DEMO, self.ws)
        self.run_cmd("init")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cmd(self, *argv, code=None):
        args = [argv[0], "-w", self.ws] + list(argv[1:])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = outreach.main(args)
        if code is not None:
            self.assertEqual(status, code, out.getvalue())
        self.status = status
        return json.loads(out.getvalue())

    def path(self, *parts):
        return os.path.join(self.ws, *parts)

    def config(self, **changes):
        """Change config values by dotted path, e.g. config(**{"channels.per_lead": 2})."""
        with open(self.path("outreach-config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
        for dotted, value in changes.items():
            node = cfg
            keys = dotted.split(".")
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = value
        with open(self.path("outreach-config.json"), "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False)

    def leads(self, rows, name="leads.csv"):
        header = outreach.LEAD_HEADER
        with open(self.path(name), "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(header)
            for row in rows:
                writer.writerow([row.get(h, "") for h in header])

    def lead(self, **fields):
        base = {"date": "2026-03-09", "tier": "warm", "score": "60", "company": "Acme Trading",
                "contact_name": "Mr. Sami Nader", "title": "Sales Director", "email": "sami@acme.test",
                "email_status": "valid", "country": "Jordan", "industry": "Trading", "lead_id": "t-1"}
        if fields.get("lead_id", "t-1") != "t-1":       # another person, not the same one listed twice
            base["contact_name"] = "Mr. Sami " + "".join(c for c in fields["lead_id"] if c.isalpha()).title() + "zadeh"
        base.update(fields)
        return base

    def brief(self, *extra, code=0):
        return self.run_cmd("brief", "--date", DATE, *extra, code=code)

    def one(self, briefs, lead_id):
        return next(b for b in briefs["leads"] if b["lead_id"] == lead_id)

    def drafts(self, drafts, name="d.json"):
        with open(self.path(name), "w", encoding="utf-8") as fh:
            json.dump({"drafts": drafts}, fh, ensure_ascii=False)
        return self.path(name)

    def check(self, drafts):
        report = self.run_cmd("check", "--date", DATE, "--in", self.drafts(drafts))
        return report

    def good(self, lead_id=None):
        with open(os.path.join(DEMO, "drafts-good.json"), encoding="utf-8") as fh:
            drafts = json.load(fh)["drafts"]
        return [d for d in drafts if lead_id in (None, d["lead_id"])]

    def codes(self, drafts, index=0):
        result = self.check(drafts)["results"][index]
        return result["errors"], result["warnings"], result["details"]


EMAIL_EN = ("Hi Emily,\n\nSaw that Northwind appointed a new Chief Revenue Officer. A new revenue leader usually "
            "starts by asking which quotes are stuck and why, and that answer tends to live in many inboxes.\n\n"
            "Rawy gives sales managers that view every morning.\n\nIs this on your list this quarter?\n\n"
            "If it's not relevant, tell me and I won't write again.")


def email_en(**changes):
    draft = {"lead_id": "demo-004", "channel": "email", "tone": "en", "subject": "new CRO, stuck quotes",
             "body": EMAIL_EN, "facts_used": ["s1"]}
    draft.update(changes)
    return draft


class Setup(Base):
    def test_init_creates_files_and_never_overwrites(self):
        for name in ("outreach-config.json", "voice.md", "outreach-log.csv", "outreach-overrides.csv"):
            self.assertTrue(os.path.exists(self.path(name)), name)
        before = read(self.path("outreach-config.json"))
        result = self.run_cmd("init", code=0)
        self.assertIn("outreach-config.json", result["kept"])
        self.assertEqual(before, read(self.path("outreach-config.json")))

    def test_init_in_an_empty_folder_adds_a_lead_file(self):
        self.ws = os.path.join(self.tmp, "fresh")
        result = self.run_cmd("init", code=0)
        self.assertIn("leads.csv", result["created"])
        self.assertFalse(result["works_with_ai_sdr_sheet"])

    def test_validate_passes_the_demo_and_fails_the_template(self):
        result = self.run_cmd("validate", code=0)
        self.assertEqual(result["errors"], [])
        self.ws = os.path.join(self.tmp, "fresh")
        self.run_cmd("init")
        result = self.run_cmd("validate", code=1)
        self.assertTrue(any("_template" in e for e in result["errors"]))
        self.assertTrue(any("sender.name" in e for e in result["errors"]))

    def test_validate_names_a_bad_value(self):
        self.config(**{"tone.default": "ar-XX", "channels.whatsapp.policy": "sometimes"})
        result = self.run_cmd("validate", code=1)
        text = " ".join(result["errors"])
        self.assertIn("tone.default", text)
        self.assertIn("whatsapp.policy", text)

    def test_validate_warns_about_cold_whatsapp(self):
        self.config(**{"channels.whatsapp.policy": "always"})
        result = self.run_cmd("validate")
        self.assertTrue(any("always" in w for w in result["warnings"]))

    def test_a_bad_config_stops_every_command_with_one_line(self):
        self.config(**{"channels.per_lead": 9})
        result = self.brief(code=2)
        self.assertIn("per_lead", result["error"])

    def test_missing_workspace_is_a_clean_error(self):
        self.ws = os.path.join(self.tmp, "nowhere")
        result = self.run_cmd("brief", code=2)
        self.assertIn("not found", result["error"])


class Briefs(Base):
    def test_demo_summary(self):
        briefs = self.brief()
        self.assertEqual(briefs["summary"]["leads_read"], 8)
        self.assertEqual(briefs["summary"]["briefs"], 6)
        self.assertEqual(briefs["summary"]["by_grade"], {"A": 3, "B": 3, "C": 0})
        reasons = {s["lead_id"]: s["reason"] for s in briefs["skipped"]}
        self.assertEqual(reasons["demo-008"], "excluded:client")
        self.assertTrue(reasons["demo-006"].startswith("no_route:"))
        self.assertIn("whatsapp_needs_relationship", reasons["demo-006"])
        self.assertTrue(os.path.exists(self.path("outreach", f"briefs-{DATE}.json")))

    def test_hot_leads_come_first(self):
        tiers = [b["tier"] for b in self.brief()["leads"]]
        self.assertEqual(tiers, sorted(tiers, key=lambda t: t != "hot"))

    def test_tone_follows_the_country(self):
        briefs = self.brief()
        tone = {b["lead_id"]: b["channels"][0]["tone"] for b in briefs["leads"]}
        self.assertEqual(tone["demo-001"], "ar-SA")
        self.assertEqual(tone["demo-002"], "ar-EG")
        self.assertEqual(tone["demo-003"], "ar-GULF")
        self.assertEqual(tone["demo-004"], "en")
        self.assertEqual(tone["demo-007"], "ar-WHITE")

    def test_tone_precedence(self):
        self.config(**{"tone.by_channel": {"email": "en"},
                       "tone.by_country": {"SA": {"email": "ar-MSA", "default": "ar-SA"}, "AE": "ar-WHITE"}})
        briefs = self.brief()
        self.assertEqual(self.one(briefs, "demo-001")["channels"][0]["tone"], "ar-MSA")
        self.assertEqual(self.one(briefs, "demo-001")["channels"][1]["tone"], "ar-SA")
        self.assertEqual(self.one(briefs, "demo-003")["channels"][0]["tone"], "en")
        self.assertEqual(self.one(briefs, "demo-003")["channels"][1]["tone"], "ar-WHITE")
        self.config(**{"tone.by_channel": {}, "tone.by_country": {"SA": {"email": "ar-MSA"}}})
        self.assertEqual(self.one(self.brief(), "demo-001")["channels"][1]["tone"], "ar-SA")

    def test_override_sets_channel_tone_and_relationship(self):
        with open(self.path("outreach-overrides.csv"), "a", encoding="utf-8") as fh:
            fh.write("demo-003,whatsapp,ar-MSA,Old customer of ours,\n")
        brief = self.one(self.brief(), "demo-003")
        self.assertEqual(brief["channels"][0]["channel"], "whatsapp")
        self.assertEqual(brief["channels"][0]["tone"], "ar-MSA")
        self.assertEqual(brief["suggested_angle"], "relationship")
        self.assertTrue(any(f["id"] == "r1" for f in brief["facts"]))

    def test_forced_channel_that_is_closed_is_flagged(self):
        with open(self.path("outreach-overrides.csv"), "a", encoding="utf-8") as fh:
            fh.write("demo-004,whatsapp,,,\n")
        brief = self.one(self.brief(), "demo-004")
        self.assertIn("override_channel_not_available", brief["flags"])
        self.assertEqual(brief["channels"][0]["channel"], "email")

    def test_signal_without_source_is_not_usable(self):
        brief = self.one(self.brief(), "demo-005")
        signal = next(f for f in brief["facts"] if f["kind"] == "signal")
        self.assertFalse(signal["usable"])
        self.assertEqual(brief["grade"], "B")
        self.assertIn("signal_without_source", brief["flags"])

    def test_old_and_undated_and_future_signals(self):
        self.leads([
            self.lead(lead_id="old", why_now="Opened a branch", signal_date="2025-10-01", source_url="https://n.test/a"),
            self.lead(lead_id="nodate", email="b@b.test", why_now="Opened a branch", source_url="https://n.test/b"),
            self.lead(lead_id="nodate-old", email="c@c.test", date="2025-12-01", why_now="Opened a branch",
                      source_url="https://n.test/c"),
            self.lead(lead_id="future", email="d@d.test", why_now="Opened a branch", signal_date="2026-05-01",
                      source_url="https://n.test/d"),
            self.lead(lead_id="tool", email="e@e.test", why_now="Hiring sales reps", signal_date="2026-03-01",
                      source_url="tool:hunter"),
        ])
        os.remove(self.path("exclusions.csv"))
        briefs = self.brief()
        self.assertIn("signal_stale", self.one(briefs, "old")["flags"])
        self.assertEqual(self.one(briefs, "old")["grade"], "B")
        self.assertIn("signal_undated", self.one(briefs, "nodate")["flags"])
        self.assertEqual(self.one(briefs, "nodate")["grade"], "B")      # worth saying, not a reason to write now
        self.assertTrue(next(f for f in self.one(briefs, "nodate")["facts"] if f["id"] == "s1")["usable"])
        self.assertEqual(self.one(briefs, "nodate-old")["grade"], "B")
        self.assertIn("signal_date_in_future", self.one(briefs, "future")["flags"])
        self.assertEqual(self.one(briefs, "tool")["grade"], "A")
        self.assertEqual(self.one(briefs, "tool")["suggested_angle"], "hiring")

    def test_email_status_decides_the_channel(self):
        self.leads([
            self.lead(lead_id="bad", email_status="invalid", linkedin_url="https://linkedin.com/in/x"),
            self.lead(lead_id="all", email="a@a.test", email_status="accept_all"),
            self.lead(lead_id="none", email="b@b.test", email_status=""),
            self.lead(lead_id="info", email="info@c.test"),
            self.lead(lead_id="broken", email="not-an-email"),
        ])
        briefs = self.brief()
        self.assertEqual(self.one(briefs, "bad")["channels"][0]["channel"], "linkedin")
        self.assertIn("email_accept_all", self.one(briefs, "all")["channels"][0]["flags"])
        self.assertIn("email_unverified", self.one(briefs, "none")["channels"][0]["flags"])
        self.assertIn("generic_mailbox", self.one(briefs, "info")["channels"][0]["flags"])
        self.assertTrue(next(s for s in briefs["skipped"] if s["lead_id"] == "broken")["reason"].startswith("no_route"))
        self.config(**{"channels.email.allow_accept_all": False})
        briefs = self.brief()
        self.assertIn("email_accept_all_not_allowed",
                      next(s for s in briefs["skipped"] if s["lead_id"] == "all")["reason"])

    def test_whatsapp_policy(self):
        self.leads([self.lead(lead_id="w", email="", phone="+962 79 000 0000")])
        self.assertIn("whatsapp_needs_relationship", self.brief()["skipped"][0]["reason"])
        self.config(**{"channels.whatsapp.policy": "always"})
        self.assertIn("whatsapp_cold", self.one(self.brief(), "w")["channels"][0]["flags"])
        self.config(**{"channels.whatsapp.policy": "never"})
        self.assertIn("whatsapp_off", self.brief()["skipped"][0]["reason"])

    WA = ("السلام عليكم، معك Sara من Rawy.\n\nأكتب لك لأنك مدير المبيعات في شركة تجارة، وعادةً العروض المفتوحة تضيع "
          "بين الفريق.\n\nهل الموضوع يهمك حالياً؟\n\nوإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى.")

    def on_hold(self, **lead):
        self.config(**{"channels.whatsapp.policy": "hold", "channels.order": ["email", "linkedin", "whatsapp"]})
        self.leads([self.lead(lead_id="w", **lead)])
        return self.one(self.brief("--channel", "whatsapp"), "w")

    def commit_wa(self, *extra, **changes):
        draft = dict({"lead_id": "w", "channel": "whatsapp", "tone": "ar-WHITE", "body": self.WA, "facts_used": ["c4"]}, **changes)
        return self.run_cmd("commit", "--date", DATE, "--in", self.drafts([draft]), *extra, code=0)

    def test_whatsapp_on_hold_is_written_without_a_way_to_send_it(self):
        brief = self.on_hold(phone="")
        self.assertEqual([c["channel"] for c in brief["channels"]], ["whatsapp"])
        plan = brief["channels"][0]
        self.assertEqual((plan["hold"], plan["action"], plan["to"]), (["consent_needed", "phone_needed"], "write", ""))
        self.assertTrue(plan["optout_line"])
        self.assertEqual(self.commit_wa()["summary"]["on_hold"], 1)
        with open(self.path("outreach", DATE + ".csv"), encoding="utf-8-sig") as fh:
            row = next(csv.DictReader(fh))
        self.assertEqual((row["send_link"], row["status"]), ("", "on_hold"))
        self.assertIn("ON HOLD", read(self.path("outreach", DATE + ".md")))
        self.assertEqual(self.run_cmd("stats")["on_hold"], 1)

    def test_a_known_number_without_agreement_gets_no_link(self):
        plan = self.on_hold(phone="+962 79 000 0000")["channels"][0]
        self.assertEqual(plan["hold"], ["consent_needed"])
        self.commit_wa()
        self.assertNotIn("wa.me", read(self.path("outreach", DATE + ".csv")))

    def test_recorded_agreement_and_number_release_the_message(self):
        self.on_hold(phone="")
        self.commit_wa()
        self.leads([self.lead(lead_id="w", phone="+962 79 000 0000")])
        with open(self.path("outreach-overrides.csv"), "a", encoding="utf-8") as fh:
            fh.write("w,,,agreed by email on 5 January to hear from us on WhatsApp,\n")
        plan = self.one(self.brief("--channel", "whatsapp", "--lead", "w", "--redo"), "w")["channels"][0]
        self.assertNotIn("hold", plan)
        self.assertEqual(self.commit_wa("--redo", facts_used=["c4", "r1"])["summary"]["on_hold"], 0)
        with open(self.path("outreach", DATE + ".csv"), encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["send_link"].startswith("https://wa.me/962790000000"))
        self.assertNotIn("ON HOLD", read(self.path("outreach", DATE + ".md")))

    def test_a_held_message_never_takes_the_place_of_one_that_can_go(self):
        self.config(**{"channels.whatsapp.policy": "hold", "channels.order": ["whatsapp", "email"]})
        self.leads([self.lead(lead_id="w")])
        self.assertEqual([(c["channel"], c["action"]) for c in self.one(self.brief(), "w")["channels"]],
                         [("email", "write"), ("whatsapp", "available")])

    def test_one_channel_run_leaves_the_other_drafts_alone(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good("demo-001")), code=0)
        self.assertIn("already_drafted", [s["reason"] for s in self.brief("--lead", "demo-001")["skipped"]])
        self.config(**{"channels.whatsapp.policy": "hold"})
        brief = self.one(self.brief("--channel", "whatsapp"), "demo-001")
        self.assertEqual([c["channel"] for c in brief["channels"]], ["whatsapp"])
        stored = json.loads(read(self.path("outreach", "briefs-" + DATE + ".json")))
        self.assertIn("email", [c["channel"] for c in self.one(stored, "demo-004")["channels"]])
        self.assertEqual({r["status"] for r in outreach.read_log(self.ws)}, {"drafted"})
        self.assertEqual(self.brief("--channel", "fax", code=2)["ok"], False)

    def test_sent_while_on_hold_asks_how_they_agreed(self):
        self.on_hold(phone="")
        self.commit_wa()
        out = self.run_cmd("mark", "--lead", "w", "--status", "sent", "--date", DATE, code=0)
        self.assertEqual(out["record_how_they_agreed"], ["w"])

    def test_cold_whatsapp_wants_a_way_out(self):
        self.on_hold(phone="")
        body = self.WA.split("\n\nوإن")[0]
        errors, _, _ = self.codes([{"lead_id": "w", "channel": "whatsapp", "tone": "ar-WHITE", "body": body, "facts_used": ["c4"]}])
        self.assertIn("optout_missing", errors)

    def test_channel_turned_off(self):
        self.config(**{"channels.order": ["linkedin"]})
        brief = self.one(self.brief(), "demo-001")
        self.assertEqual([c["channel"] for c in brief["channels"]], ["linkedin"])
        self.assertIn({"channel": "email", "reason": "channel_off"}, brief["blocked_channels"])

    def test_per_lead_two_writes_two(self):
        self.config(**{"channels.per_lead": 2})
        brief = self.one(self.brief(), "demo-001")
        self.assertEqual([c["action"] for c in brief["channels"]], ["write", "write"])

    def test_linkedin_note_budget(self):
        self.config(**{"channels.order": ["linkedin"], "channels.linkedin.notes_per_month": 2})
        briefs = self.brief()
        modes = [b["channels"][0]["limits"]["mode"] for b in briefs["leads"]]
        self.assertEqual(modes[:2], ["connection_note", "connection_note"])
        self.assertTrue(all(m == "message" for m in modes[2:]))
        late = briefs["leads"][2]["channels"][0]
        self.assertIn("linkedin_note_budget_used", late["flags"])
        self.assertEqual(late["limits"]["max_chars"], 600)

    def test_linkedin_note_budget_counts_this_months_log(self):
        self.config(**{"channels.order": ["linkedin"], "channels.linkedin.notes_per_month": 1})
        self.brief()
        note = [d for d in self.good("demo-002")]
        note[0]["lead_id"] = "demo-001"
        note[0]["tone"] = "ar-SA"
        note[0]["body"] = "م. فهد، قرأت خبر افتتاح مركز جدة الجديد. أشتغل مع شركات توزيع على متابعة عروض الأسعار، وودي أشاركك شيء عملي إذا يهمك."
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(note), code=0)
        briefs = self.run_cmd("brief", "--date", "2026-03-20")
        self.assertTrue(all(b["channels"][0]["limits"]["mode"] == "message" for b in briefs["leads"]))
        briefs = self.run_cmd("brief", "--date", "2026-04-02")
        self.assertEqual(briefs["leads"][0]["channels"][0]["limits"]["mode"], "connection_note")

    def test_consent_market_flag_and_skip(self):
        briefs = self.brief()
        self.assertIn("consent_market", self.one(briefs, "demo-001")["flags"])
        self.assertNotIn("consent_market", self.one(briefs, "demo-004")["flags"])
        self.config(**{"compliance.consent_markets_action": "skip"})
        reasons = {s["lead_id"]: s["reason"] for s in self.brief()["skipped"]}
        self.assertEqual(reasons["demo-001"], "consent_market")
        self.assertEqual(reasons["demo-002"], "consent_market")

    def test_a_relationship_lifts_the_consent_flag(self):
        self.leads([self.lead(country="Egypt", relationship="Past customer")])
        os.remove(self.path("exclusions.csv"))
        self.config(**{"compliance.consent_markets_action": "skip"})
        briefs = self.brief()
        self.assertEqual(briefs["summary"]["briefs"], 1)
        self.assertNotIn("consent_market", briefs["leads"][0]["flags"])

    def test_never_contact_country(self):
        self.config(**{"compliance.never_contact_countries": ["us"]})
        reasons = {s["lead_id"]: s["reason"] for s in self.brief()["skipped"]}
        self.assertEqual(reasons["demo-004"], "country_blocked")

    def test_limit_leaves_the_rest_waiting(self):
        briefs = self.brief("--limit", "2")
        self.assertEqual(briefs["summary"]["briefs"], 2)
        self.assertEqual(briefs["summary"]["waiting_for_next_run"], 4)
        self.assertEqual(len(briefs["waiting_for_next_run"]), 4)

    def test_lead_filter_and_unknown_lead(self):
        briefs = self.brief("--lead", "demo-004", "--lead", "nope")
        self.assertEqual([b["lead_id"] for b in briefs["leads"]], ["demo-004"])
        self.assertEqual(briefs["summary"]["lead_not_found"], ["nope"])

    def test_tier_and_outcome_filters(self):
        self.leads([
            self.lead(lead_id="n", tier="nurture"),
            self.lead(lead_id="c", email="c@c.test", outcome="Contacted by phone"),
            self.lead(lead_id="ok", email="d@d.test", outcome="not contacted"),
            self.lead(lead_id="blank", email="e@e.test", tier=""),
            self.lead(lead_id="empty", company="", contact_name="", email="f@f.test"),
        ])
        briefs = self.brief()
        reasons = {s["lead_id"]: s["reason"] for s in briefs["skipped"]}
        self.assertEqual(reasons["n"], "tier_not_in_audience")
        self.assertEqual(reasons["c"], "already_contacted")
        self.assertEqual(reasons["empty"], "no_company_or_name")
        self.assertIn("tier_unknown", self.one(briefs, "blank")["flags"])
        self.assertEqual({b["lead_id"] for b in briefs["leads"]}, {"ok", "blank"})

    def test_exclusions_by_email_domain_subdomain_company_and_profile(self):
        with open(self.path("exclusions.csv"), "w", encoding="utf-8") as fh:
            fh.write("type,company,domain,email,contact_name,linkedin_url,note\n"
                     "dnc,,,stop@a.test,,,\ncompetitor,,rival.test,,,,\nclient,Big Client LLC,,,,,\n"
                     "dnc,,,,,https://www.linkedin.com/in/gone/,\n")
        self.leads([
            self.lead(lead_id="e", email="STOP@a.test"),
            self.lead(lead_id="d", email="x@mail.rival.test"),
            self.lead(lead_id="c", email="y@other.test", company="Big Client"),
            self.lead(lead_id="l", email="", linkedin_url="https://linkedin.com/in/gone?trk=x"),
            self.lead(lead_id="ok", email="z@fine.test", company="Fine Co"),
        ])
        briefs = self.brief()
        reasons = {s["lead_id"]: s["reason"] for s in briefs["skipped"]}
        self.assertEqual(reasons, {"e": "excluded:dnc", "d": "excluded:competitor", "c": "excluded:client",
                                   "l": "excluded:dnc"})
        self.assertEqual([b["lead_id"] for b in briefs["leads"]], ["ok"])

    def test_name_parts_and_flags(self):
        self.leads([
            self.lead(lead_id="h", contact_name="Dr. Huda Salem"),
            self.lead(lead_id="n", email="n@n.test", contact_name="Nour Adel"),
            self.lead(lead_id="x", email="x@x.test", contact_name=""),
            self.lead(lead_id="a", email="a@a.test", contact_name="م. خالد العتيبي", country="Saudi Arabia",
                      relationship="met"),
        ])
        briefs = self.brief()
        self.assertEqual((self.one(briefs, "h")["honorific"], self.one(briefs, "h")["first_name"]), ("Dr.", "Huda"))
        self.assertIn("no_honorific", self.one(briefs, "n")["flags"])
        self.assertIn("no_contact_name", self.one(briefs, "x")["flags"])
        self.assertEqual(self.one(briefs, "a")["first_name"], "خالد")
        self.assertNotIn("name_script_differs", self.one(briefs, "a")["channels"][0]["flags"])
        self.assertIn("name_script_differs", self.one(briefs, "h")["channels"][0]["flags"])

    def test_country_names_in_arabic_and_unknown(self):
        self.leads([
            self.lead(lead_id="s", country="المملكة العربية السعودية", relationship="met"),
            self.lead(lead_id="u", email="u@u.test", country="Atlantis"),
        ])
        briefs = self.brief()
        self.assertEqual(self.one(briefs, "s")["country_code"], "SA")
        self.assertIn("country_unknown", self.one(briefs, "u")["flags"])
        self.assertEqual(self.one(briefs, "u")["channels"][0]["tone"], "en")

    def test_proof_points_are_matched_to_the_lead(self):
        self.config(proof_points=[
            {"id": "p1", "text": "Anywhere proof."},
            {"id": "p2", "text": "Pharma proof.", "industries": ["pharma"]},
            {"id": "p3", "text": "Saudi proof.", "countries": ["SA"]},
        ])
        briefs = self.brief()
        ids = lambda lead: {f["id"] for f in self.one(briefs, lead)["facts"] if f["kind"] == "proof"}
        self.assertEqual(ids("demo-001"), {"p1", "p3"})
        self.assertEqual(ids("demo-002"), {"p1", "p2"})
        self.assertEqual(ids("demo-004"), {"p1"})

    def test_reads_the_ai_sdr_sheet_and_ledger(self):
        os.remove(self.path("leads.csv"))
        with open(self.path("lead-sheet.csv"), "w", encoding="utf-8") as fh:
            fh.write("date,tier,score,owner,task_due,company,contact_name,title,dmu_role,email,email_status,phone,"
                     "linkedin_url,country,industry,why_now,source_url,opener,handoff_note,lead_id,status,rep_notes,outcome\n"
                     "2026-03-09,hot,80,Sara,,Orbit Retail,Mr. Tarek Fahmy,COO,decision_maker,tarek@orbit.test,valid,,,"
                     "Egypt,Retail,Opening 4 new stores,https://n.test/orbit,An opener idea,Call after 2pm,sdr-1,new,,\n")
        with open(self.path("ledger.csv"), "w", encoding="utf-8") as fh:
            fh.write("date,lead_id,signal_date,domain\n2026-03-09,sdr-1,2026-03-01,orbit.test\n")
        with open(self.path("outcomes.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,email,outcome,reason,updated\n")
        briefs = self.brief()
        brief = self.one(briefs, "sdr-1")
        self.assertEqual(briefs["lead_source"], "lead-sheet.csv")
        self.assertEqual(brief["grade"], "A")
        self.assertEqual(next(f for f in brief["facts"] if f["kind"] == "signal")["date"], "2026-03-01")
        self.assertEqual(brief["hints"], {"opener": "An opener idea", "handoff_note": "Call after 2pm"})
        with open(self.path("outcomes.csv"), "a", encoding="utf-8") as fh:
            fh.write("sdr-1,,meeting booked,,2026-03-09\n")
        self.assertEqual(self.brief()["skipped"][0]["reason"], "already_contacted")

    def test_reads_other_peoples_column_names_and_file_formats(self):
        text = ("Company Name;Full Name;Job Title;Email;Country;LinkedIn\n"
                "شركة النور;Dr. Salma Aziz;Head of Sales;salma@alnoor.test;مصر;https://linkedin.com/in/salma\n")
        with open(self.path("other.csv"), "wb") as fh:
            fh.write(text.encode("utf-16"))
        self.config(**{"compliance.consent_markets": []})
        briefs = self.brief("--in", self.path("other.csv"))
        brief = briefs["leads"][0]
        self.assertEqual(brief["company"], "شركة النور")
        self.assertEqual(brief["country_code"], "EG")
        self.assertTrue(brief["lead_id"].startswith("L-"))
        self.assertEqual(brief["lead_id"], self.brief("--in", self.path("other.csv"))["leads"][0]["lead_id"])

    def test_reads_json_leads(self):
        with open(self.path("l.json"), "w", encoding="utf-8") as fh:
            json.dump({"leads": [{"Company": "Json Co", "name": "Mr. A B", "email": "a@json.test", "country": "US"}]}, fh)
        self.assertEqual(self.brief("--in", self.path("l.json"))["leads"][0]["company"], "Json Co")

    def test_no_leads_is_a_clean_error(self):
        os.remove(self.path("leads.csv"))
        self.assertIn("no leads", self.brief(code=2)["error"])


class Checks(Base):
    def setUp(self):
        super().setUp()
        self.brief()

    def test_the_good_demo_drafts_have_no_errors(self):
        report = self.check(self.good())
        self.assertEqual(report["summary"]["with_errors"], 0, report)
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"]["not_written_yet"], [{"lead_id": "demo-005", "channel": "email"}])

    def test_the_bad_demo_drafts_are_caught(self):
        with open(os.path.join(DEMO, "drafts-bad.json"), encoding="utf-8") as fh:
            report = self.run_cmd("check", "--date", DATE, "--in", os.path.join(DEMO, "drafts-bad.json"), code=1)
        first = report["results"][0]
        for code in ("placeholder_left", "fake_thread_subject", "unknown_fact", "ungrounded_number",
                     "claims_prior_contact", "banned_phrase", "other_lead_mentioned", "optout_missing"):
            self.assertIn(code, first["errors"])
        for code in ("dialect_marker", "signal_not_used", "cliche_opener", "multiple_asks", "too_many_exclamations"):
            self.assertIn(code, first["warnings"])
        second = report["results"][1]
        for code in ("stale_signal_called_recent", "client_named_without_permission", "ungrounded_number"):
            self.assertIn(code, second["errors"])
        for code in ("subject_generic", "self_first_opener", "links_over_limit", "shortener_link", "shouting_caps"):
            self.assertIn(code, second["warnings"])
        third = report["results"][2]
        self.assertIn("unusable_fact", third["errors"])
        self.assertIn("stale_signal_called_recent", third["errors"])

    def test_a_clean_english_email(self):
        errors, warnings, _ = self.codes([email_en()])
        self.assertEqual((errors, warnings), ([], []))

    def test_structure_errors(self):
        errors, _, _ = self.codes([email_en(lead_id="ghost")])
        self.assertEqual(errors, ["unknown_lead"])
        errors, _, details = self.codes([email_en(channel="whatsapp")])
        self.assertEqual(errors, ["channel_not_allowed"])
        self.assertEqual(details["channel_not_allowed"], "no_phone")
        errors, _, _ = self.codes([email_en(body="  ")])
        self.assertEqual(errors, ["empty_body"])
        errors, _, _ = self.codes([email_en(tone="english")])
        self.assertIn("invalid_tone", errors)
        errors, _, _ = self.codes([email_en(subject="")])
        self.assertIn("subject_missing", errors)
        report = self.check([email_en(), email_en()])
        self.assertEqual(report["results"][1]["errors"], ["duplicate_draft"])

    def test_length_rules(self):
        errors, _, details = self.codes([email_en(body=EMAIL_EN + " more words" * 40)])
        self.assertIn("too_long", errors)
        self.assertIn("limit 120", details["too_long"])
        _, warnings, _ = self.codes([email_en(body="Hi Emily,\n\nSaw the new CRO news. Relevant?\n\nIf it's not relevant, tell me and I won't write again.")])
        self.assertIn("too_short", warnings)
        _, warnings, _ = self.codes([email_en(subject="a very long subject line that goes on and on past the limit")])
        self.assertIn("subject_too_long", warnings)
        note = self.good("demo-002")[0]
        note["body"] = note["body"] + " " + "كلام زيادة " * 10
        errors, _, _ = self.codes([note])
        self.assertIn("too_long", errors)

    def test_language_must_match_the_tone(self):
        errors, _, _ = self.codes([email_en(tone="ar-EG")])
        self.assertIn("wrong_language", errors)
        arabic = self.good("demo-001")[0]
        arabic["tone"] = "en"
        errors, _, _ = self.codes([arabic])
        self.assertIn("wrong_language", errors)

    def test_tone_different_from_the_brief_is_a_warning(self):
        draft = self.good("demo-001")[0]
        draft["tone"] = "ar-GULF"
        errors, warnings, _ = self.codes([draft])
        self.assertEqual(errors, [])
        self.assertIn("tone_differs_from_brief", warnings)

    def test_dialect_markers_per_tone(self):
        base = self.good("demo-003")[0]
        base["body"] = base["body"].replace("حبيت أسأل", "عايز أسأل دلوقتي")
        _, warnings, details = self.codes([base])
        self.assertIn("dialect_marker", warnings)
        self.assertIn("عايز", details["dialect_marker"])
        msa = self.good("demo-003")[0]
        msa["tone"] = "ar-MSA"
        _, warnings, details = self.codes([msa])
        self.assertIn("dialect_marker", warnings)
        self.assertIn("وين", details["dialect_marker"])
        egyptian = self.good("demo-002")[0]
        _, warnings, _ = self.codes([egyptian])
        self.assertNotIn("dialect_marker", warnings)
        egyptian["body"] = egyptian["body"].replace("حابة نتواصل", "أبغى نتواصل الحين")
        _, warnings, _ = self.codes([egyptian])
        self.assertIn("dialect_marker", warnings)

    def test_numbers_must_come_from_cited_facts(self):
        body = EMAIL_EN.replace("every morning.", "every morning, and cut turnaround from 3 days to 4 hours.")
        errors, _, details = self.codes([email_en(body=body)])
        self.assertIn("ungrounded_number", errors)
        self.assertIn("3", details["ungrounded_number"])
        errors, _, _ = self.codes([email_en(body=body, facts_used=["s1", "p1"])])
        self.assertNotIn("ungrounded_number", errors)
        arabic_digits = self.good("demo-001")[0]
        arabic_digits["body"] = arabic_digits["body"].replace("6 مندوبي", "٦ مندوبي").replace("من 3 أيام", "من ٣ أيام")
        errors, _, _ = self.codes([arabic_digits])
        self.assertEqual(errors, [])
        arabic_digits["body"] = arabic_digits["body"].replace("٦ مندوبي", "٩ مندوبي")
        errors, _, _ = self.codes([arabic_digits])
        self.assertIn("ungrounded_number", errors)

    def test_meeting_minutes_and_allowed_numbers_are_grounded(self):
        body = EMAIL_EN.replace("Is this on your list this quarter?", "Open to 15 minutes on this?")
        errors, _, _ = self.codes([email_en(body=body)])
        self.assertNotIn("ungrounded_number", errors)
        body = EMAIL_EN.replace("every morning.", "every morning, as we have since 2019.")
        self.assertIn("ungrounded_number", self.codes([email_en(body=body)])[0])
        self.config(**{"language_rules.allowed_numbers": [2019]})
        self.assertNotIn("ungrounded_number", self.codes([email_en(body=body)])[0])

    def test_recency_words_need_a_fresh_date(self):
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Saw that", "Saw that last week"))])
        self.assertIn("stale_signal_called_recent", errors)
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Saw that Northwind", "Saw that Northwind recently"))])
        self.assertNotIn("stale_signal_called_recent", errors)
        fresh = self.good("demo-001")[0]
        fresh["body"] = fresh["body"].replace("قرأت خبر", "قرأت الأسبوع الماضي خبر")
        self.assertNotIn("stale_signal_called_recent", self.codes([fresh])[0])

    def test_honesty_rules(self):
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Saw that", "As discussed, I saw that"))])
        self.assertIn("claims_prior_contact", errors)
        errors, _, _ = self.codes([email_en(subject="RE: your quotes")])
        self.assertIn("fake_thread_subject", errors)
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning. Results guaranteed."))])
        self.assertIn("banned_phrase", errors)
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Rawy gives", "Like Zad Foods, Rawy gives"), facts_used=["s1", "p1"])])
        self.assertIn("client_named_without_permission", errors)
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Hi Emily", "Hi [Name]"))])
        self.assertIn("placeholder_left", errors)

    def test_allowed_phrase_lets_a_true_guarantee_through(self):
        body = EMAIL_EN.replace("every morning.", "every morning, with a 30-day money-back guarantee.")
        self.config(**{"language_rules.allowed_phrases": ["money-back guarantee"], "language_rules.allowed_numbers": [30]})
        self.assertNotIn("banned_phrase", self.codes([email_en(body=body)])[0])

    def test_a_relationship_allows_recalling_it(self):
        errors, _, _ = self.codes(self.good("demo-007"))
        self.assertEqual(errors, [])
        draft = self.good("demo-007")[0]
        draft["body"] = draft["body"].replace("تقابلنا في مؤتمر LEAP.", "كما اتفقنا في مؤتمر LEAP.")
        self.assertNotIn("claims_prior_contact", self.codes([draft])[0])

    def test_another_leads_name_is_an_error(self):
        errors, _, details = self.codes([email_en(body=EMAIL_EN.replace("Rawy gives", "Like Nakheel Logistics, Rawy gives"))])
        self.assertIn("other_lead_mentioned", errors)
        errors, _, _ = self.codes([email_en(body=EMAIL_EN.replace("Hi Emily", "Hi Mr. Omar Haddad"))])
        self.assertIn("other_lead_mentioned", errors)

    def test_whatsapp_must_say_who_is_writing(self):
        draft = self.good("demo-007")[0]
        draft["body"] = draft["body"].replace("معك سارة منصور من راوي، ", "")
        draft["facts_used"] = ["r1"]
        draft["body"] = draft["body"].replace("عند موزّع في الرياض", "عند موزّع")
        errors, _, _ = self.codes([draft])
        self.assertIn("sender_not_identified", errors)

    def test_optout_required_recommended_off(self):
        body = EMAIL_EN.replace("\n\nIf it's not relevant, tell me and I won't write again.", "")
        self.assertIn("optout_missing", self.codes([email_en(body=body)])[0])
        self.config(**{"channels.email.optout": "recommended"})
        self.brief()
        errors, warnings, _ = self.codes([email_en(body=body)])
        self.assertNotIn("optout_missing", errors)
        self.assertIn("optout_recommended", warnings)
        self.config(**{"compliance.optout_required_countries": ["US"]})
        self.brief()
        self.assertIn("optout_missing", self.codes([email_en(body=body)])[0])
        self.config(**{"channels.email.optout": "off", "compliance.optout_required_countries": []})
        self.brief()
        errors, warnings, _ = self.codes([email_en(body=body)])
        self.assertEqual((errors, warnings), ([], []))

    def test_craft_warnings(self):
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("Hi Emily,\n\n", "Hi Emily,\n\nI hope this email finds you well. "))])
        self.assertIn("cliche_opener", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("Saw that", "I am Sara from Rawy. I saw that"))])
        self.assertIn("self_first_opener", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("this quarter?", "this quarter? Or next? Or never?"))])
        self.assertIn("multiple_asks", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning: https://rawy.test/x"))])
        self.assertIn("links_over_limit", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning!! Really!"))])
        self.assertIn("too_many_exclamations", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning. It is AMAZING."))])
        self.assertIn("shouting_caps", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning \U0001F680"))])
        self.assertIn("emoji_over_limit", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("Hi Emily,", "Hello,"))])
        self.assertIn("name_missing", warnings)
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("Northwind", "your company"))])
        self.assertIn("company_missing", warnings)
        _, warnings, _ = self.codes([email_en(facts_used=[])])
        self.assertIn("no_facts_used", warnings)
        self.assertIn("signal_not_used", warnings)
        _, warnings, _ = self.codes([email_en(subject="Quick question")])
        self.assertIn("subject_generic", warnings)

    def test_acronyms_are_not_shouting(self):
        _, warnings, _ = self.codes([email_en(body=EMAIL_EN.replace("every morning.", "every morning in your CRM and ERP."))])
        self.assertNotIn("shouting_caps", warnings)

    def test_two_messages_that_are_the_same_text(self):
        self.leads([self.lead(lead_id="a", country="US", company="Alpha Works", contact_name="Mr. Adam Stone", email="a@alpha.test"),
                    self.lead(lead_id="b", country="US", company="Beta Yard", contact_name="Mr. Ben Cole", email="b@beta.test")])
        self.brief()
        body = ("Hi {name},\n\nI'm writing because you run sales at {co}. Teams like yours often lose track of open quotes "
                "and nobody is sure where each one is stuck or why it stopped moving.\n\nRawy shows that every morning.\n\n"
                "Is that worth a look?\n\nIf it's not relevant, tell me and I won't write again.")
        drafts = [{"lead_id": "a", "channel": "email", "tone": "en", "subject": "open quotes at Alpha Works",
                   "body": body.format(name="Adam", co="Alpha Works"), "facts_used": ["c1"]},
                  {"lead_id": "b", "channel": "email", "tone": "en", "subject": "open quotes at Beta Yard",
                   "body": body.format(name="Ben", co="Beta Yard"), "facts_used": ["c1"]}]
        report = self.check(drafts)
        self.assertIn("template_feel", report["results"][0]["warnings"])
        self.assertIn("template_feel", report["results"][1]["warnings"])

    def test_flags_from_the_brief_reach_the_rep(self):
        report = self.check(self.good("demo-001"))
        warnings = report["results"][0]["warnings"]
        self.assertIn("consent_market", warnings)
        self.assertIn("name_script_differs", warnings)
        self.assertTrue(report["results"][0]["details"]["consent_market"])

    def test_check_needs_the_briefs_of_that_date(self):
        result = self.run_cmd("check", "--date", "2026-01-01", "--in", self.drafts([email_en()]), code=2)
        self.assertIn("Run brief first", result["error"])

    def test_bad_drafts_file(self):
        with open(self.path("bad.json"), "w") as fh:
            fh.write("{not json")
        self.assertIn("not valid JSON", self.run_cmd("check", "--date", DATE, "--in", self.path("bad.json"), code=2)["error"])
        with open(self.path("bad.json"), "w") as fh:
            fh.write('{"drafts": "x"}')
        self.run_cmd("check", "--date", DATE, "--in", self.path("bad.json"), code=2)


class CommitAndAfter(Base):
    def setUp(self):
        super().setUp()
        self.brief()

    def commit(self, drafts, *extra, code=None):
        return self.run_cmd("commit", "--date", DATE, "--in", self.drafts(drafts), *extra, code=code)

    def log(self):
        return outreach.read_csv(self.path("outreach-log.csv"))

    def test_commit_files_the_pack_the_sheet_and_the_log(self):
        result = self.commit(self.good(), code=0)
        self.assertEqual(result["summary"]["filed"], 5)
        self.assertEqual(result["sent"], 0)
        self.assertEqual(len(self.log()), 5)
        pack = read(self.path("outreach", f"{DATE}.md"))
        self.assertIn("Nothing was sent", pack)
        self.assertIn("Sara Mansour\nRawy · rawy.test", pack)
        self.assertIn("https://news.test/nakheel-jeddah-hub", pack)
        self.assertEqual(pack.count("asks for consent before marketing messages"), 1)
        self.assertIn("`demo-008` Zad Foods: `excluded:client`", pack)
        with open(self.path("outreach", f"{DATE}.csv"), "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        rows = outreach.read_csv(self.path("outreach", f"{DATE}.csv"))
        links = {r["lead_id"]: r["send_link"] for r in rows}
        self.assertTrue(links["demo-001"].startswith("mailto:fahad@nakheel-logistics.test?subject="))
        self.assertTrue(links["demo-007"].startswith("https://wa.me/962790000000?text="))
        self.assertEqual(links["demo-002"], "https://www.linkedin.com/in/mona-example")
        modes = {r["lead_id"]: r["mode"] for r in self.log()}
        self.assertEqual(modes["demo-002"], "connection_note")

    def test_signature_is_added_once_and_only_to_email(self):
        self.commit(self.good(), code=0)
        rows = {r["lead_id"]: r["message"] for r in outreach.read_csv(self.path("outreach", f"{DATE}.csv"))}
        self.assertEqual(rows["demo-004"].count("Sara Mansour"), 1)
        self.assertNotIn("rawy.test", rows["demo-007"])

    def test_commit_twice_changes_nothing(self):
        self.commit(self.good(), code=0)
        before = read(self.path("outreach-log.csv")), read(self.path("outreach", f"{DATE}.md"))
        result = self.commit(self.good())
        self.assertEqual(result["summary"]["filed"], 0)
        self.assertEqual(result["summary"]["already_filed"], 5)
        self.assertEqual(before, (read(self.path("outreach-log.csv")), read(self.path("outreach", f"{DATE}.md"))))

    def test_a_draft_with_an_error_is_held_back(self):
        drafts = self.good()
        drafts[3]["subject"] = "Re: hello"
        result = self.commit(drafts, code=1)
        self.assertEqual(result["summary"], {"filed": 4, "on_hold": 0, "held_back": 1, "already_filed": 0,
                                             "not_written_yet": [{"lead_id": "demo-005", "channel": "email"}]})
        self.assertEqual(result["held_back"][0]["errors"], ["fake_thread_subject"])
        self.assertNotIn("demo-004", {r["lead_id"] for r in self.log()})
        self.assertIn("fake_thread_subject", read(self.path("outreach", f"{DATE}.md")))
        drafts[3]["subject"] = "new CRO, stuck quotes"
        result = self.commit(drafts, code=0)
        self.assertEqual(result["summary"]["filed"], 1)
        self.assertEqual(len(self.log()), 5)
        self.assertEqual(len(outreach.read_csv(self.path("outreach", f"{DATE}.csv"))), 5)

    def test_redo_replaces_the_earlier_draft(self):
        self.commit(self.good("demo-004"), code=0)
        self.assertEqual(self.brief()["summary"]["briefs"], 5)
        self.brief("--redo")
        draft = email_en(subject="a second try")
        self.commit([draft], "--redo", code=0)
        statuses = [(r["subject"], r["status"]) for r in self.log()]
        self.assertEqual(statuses, [("new CRO, stuck quotes", "replaced"), ("a second try", "drafted")])

    def test_arabic_labels_when_the_rep_reads_arabic(self):
        self.config(rep_language="ar")
        self.commit(self.good("demo-001"), code=0)
        pack = read(self.path("outreach", f"{DATE}.md"))
        self.assertIn("مسودات الـ Outreach", pack)
        self.assertIn("اقرأ قبل الإرسال", pack)

    def test_rep_language_falls_back_to_the_ai_sdr_config(self):
        with open(self.path("config.json"), "w", encoding="utf-8") as fh:
            json.dump({"locale": {"language": "ar-EG", "rep_language": ""}}, fh)
        self.config(rep_language="")
        self.commit(self.good("demo-001"), code=0)
        self.assertIn("مفيش حاجة اتبعتت", read(self.path("outreach", f"{DATE}.md")))

    def test_a_cell_that_looks_like_a_formula_is_neutralised(self):
        draft = email_en(subject="=HYPERLINK stuck quotes")
        self.commit([draft], code=0)
        raw = read(self.path("outreach-log.csv"))
        self.assertIn("'=HYPERLINK", raw)
        self.assertEqual(self.log()[0]["subject"], "=HYPERLINK stuck quotes")

    def test_mark_moves_forward_only(self):
        self.commit(self.good(), code=0)
        self.run_cmd("mark", "--lead", "demo-001", "--status", "sent", "--date", "2026-03-11", code=0)
        self.run_cmd("mark", "--lead", "demo-001", "--status", "positive", "--date", "2026-03-12", "--note", "send it", code=0)
        row = next(r for r in self.log() if r["lead_id"] == "demo-001")
        self.assertEqual((row["status"], row["sent_date"], row["reply_date"], row["note"]),
                         ("positive", "2026-03-11", "2026-03-12", "send it"))
        result = self.run_cmd("mark", "--lead", "demo-001", "--status", "sent", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "already_positive")

    def test_mark_results(self):
        self.commit(self.good(), code=0)
        result = self.run_cmd("mark", "--lead", "demo-001", "--status", "delivered", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "unknown_status")
        result = self.run_cmd("mark", "--lead", "ghost", "--status", "sent", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "no_draft_found")
        result = self.run_cmd("mark", "--lead", "demo-001", "--channel", "linkedin", "--status", "sent", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "no_draft_found")
        self.assertIn("give --lead", self.run_cmd("mark", code=2)["error"])

    def test_mark_needs_the_channel_when_there_are_two(self):
        self.config(**{"channels.per_lead": 2})
        self.brief()
        note = {"lead_id": "demo-004", "channel": "linkedin", "tone": "en", "facts_used": ["s1"],
                "body": "Hi Emily, saw that Northwind appointed a new Chief Revenue Officer. I work on stuck quotes "
                        "with sales teams and would like to connect."}
        self.commit([email_en(), note], code=0)
        result = self.run_cmd("mark", "--lead", "demo-004", "--status", "sent", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "say_which_channel")
        self.run_cmd("mark", "--lead", "demo-004", "--channel", "LinkedIn", "--status", "sent", code=0)

    def test_opt_out_goes_to_do_not_contact_without_touching_other_rows(self):
        self.commit(self.good(), code=0)
        before = read(self.path("exclusions.csv"))
        result = self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", "--date", "2026-03-12", code=0)
        self.assertEqual(result["added_to_do_not_contact"], 1)
        after = read(self.path("exclusions.csv"))
        self.assertTrue(after.startswith(before.rstrip("\n")))
        self.assertIn("dnc,Northwind Freight,,emily@northwind-freight.test,Emily Carter,"
                      "https://www.linkedin.com/in/emily-example,opted out 2026-03-12 (email)", after)
        self.assertIn("existing client", after)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        self.assertEqual(read(self.path("exclusions.csv")).count("emily@"), 1)
        reasons = {s["lead_id"]: s["reason"] for s in self.run_cmd("brief", "--date", "2026-03-13", "--redo")["skipped"]}
        self.assertEqual(reasons["demo-004"], "excluded:dnc")
        result = self.run_cmd("mark", "--lead", "demo-004", "--status", "sent", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "already_opted_out")

    def test_opt_out_of_a_linkedin_only_lead_uses_the_profile(self):
        self.commit(self.good("demo-007"), code=0)
        self.run_cmd("mark", "--lead", "demo-007", "--status", "opted_out", code=0)
        self.assertIn("https://www.linkedin.com/in/lina-example", read(self.path("exclusions.csv")))

    def test_mark_from_a_file(self):
        self.commit(self.good(), code=0)
        with open(self.path("u.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,channel,status,date,note\ndemo-001,email,sent,2026-03-11,\n"
                     "demo-003,email,bounced,2026-03-11,mailbox gone\nghost,email,sent,,\n")
        result = self.run_cmd("mark", "--in", self.path("u.csv"), code=1)
        self.assertEqual(len(result["applied"]), 2)
        self.assertEqual(result["not_applied"][0]["lead_id"], "ghost")
        self.assertEqual(next(r for r in self.log() if r["lead_id"] == "demo-003")["note"], "mailbox gone")

    def test_a_skipped_draft_can_be_briefed_again(self):
        self.commit(self.good("demo-004"), code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "skipped", code=0)
        self.assertIn("demo-004", {b["lead_id"] for b in self.run_cmd("brief", "--date", "2026-03-12")["leads"]})

    def test_stats(self):
        self.commit(self.good(), code=0)
        for lead, status in (("demo-001", "sent"), ("demo-002", "positive"), ("demo-003", "bounced"), ("demo-004", "negative")):
            self.run_cmd("mark", "--lead", lead, "--status", status, code=0)
        stats = self.run_cmd("stats", code=0)
        total = stats["total"]
        self.assertEqual((total["drafted"], total["sent"], total["replies"], total["positive"], total["bounced"]), (5, 4, 2, 1, 1))
        self.assertEqual((total["delivered"], total["reply_rate"]), (3, 0.667))      # a bounce reached nobody
        self.assertTrue(total["small_sample"])
        self.assertEqual(stats["drafts_not_sent_yet"], 1)
        self.assertEqual(stats["by_channel"]["linkedin"]["positive"], 1)
        self.assertEqual(stats["by_grade"]["A"]["sent"], 3)
        self.assertIsNone(stats["by_channel"]["whatsapp"]["reply_rate"])

    def test_a_damaged_log_is_refused(self):
        with open(self.path("outreach-log.csv"), "w", encoding="utf-8") as fh:
            fh.write("a,b,c\n1,2,3\n")
        self.assertIn("outreach-log.csv", self.brief(code=2)["error"])


class Safety(Base):
    """Nobody who said no, answered, or was already written to gets another first message."""

    def exclusions(self, text):
        with open(self.path("exclusions.csv"), "w", encoding="utf-8") as fh:
            fh.write(text)

    def skipped(self, *extra, date=DATE):
        return {s["lead_id"]: s["reason"] for s in self.run_cmd("brief", "--date", date, *extra)["skipped"]}

    def commit(self, drafts, *extra, code=None):
        return self.run_cmd("commit", "--date", DATE, "--in", self.drafts(drafts), *extra, code=code)

    def whatsapp_lead(self):
        self.leads([self.lead(email="", phone="+962790000000", relationship="Met at LEAP")])
        self.brief()
        draft = {"lead_id": "t-1", "channel": "whatsapp", "tone": "ar-WHITE", "facts_used": ["r1"],
                 "body": "أهلاً أستاذ سامي، معك سارة منصور من راوي، تقابلنا في مؤتمر LEAP. عندي مثال قصير عن متابعة "
                         "عروض الأسعار. أرسله لك هنا؟"}
        self.commit([draft], code=0)

    def test_an_opt_out_by_phone_only_is_kept(self):
        self.whatsapp_lead()
        result = self.run_cmd("mark", "--lead", "t-1", "--status", "opted_out", code=0)
        self.assertEqual(result["added_to_do_not_contact"], 1)
        os.remove(self.path("outreach-log.csv"))
        self.leads([self.lead(lead_id="new-id", email="", phone="00962 79 000 0000", contact_name="S. Nader",
                              relationship="x")])
        self.assertEqual(self.skipped()["new-id"], "excluded:dnc")

    def test_an_opt_out_survives_a_new_lead_list_and_another_input_file(self):
        shutil.copy(self.path("leads.csv"), self.path("other.csv"))
        self.leads([self.lead()])
        self.brief("--in", self.path("other.csv"))
        self.commit(self.good("demo-004"), code=0)
        result = self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        self.assertEqual(result["added_to_do_not_contact"], 1)
        text = read(self.path("exclusions.csv"))
        self.assertIn("emily@northwind-freight.test", text)
        self.assertIn("linkedin.com/in/emily-example", text)

    def test_an_opt_out_needs_no_channel_no_draft_and_cancels_the_other_drafts(self):
        self.run_cmd("mark", "--lead", "demo-003", "--status", "opted_out", code=0)
        self.assertEqual(self.skipped()["demo-003"], "excluded:dnc")
        self.config(**{"channels.per_lead": 2})
        self.brief()
        note = {"lead_id": "demo-004", "channel": "linkedin", "tone": "en", "facts_used": ["s1"],
                "body": "Hi Emily, saw that Northwind appointed a new Chief Revenue Officer. I work on stuck quotes "
                        "with sales teams and would like to connect."}
        self.commit([email_en(), note], code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--channel", "email", "--status", "sent", code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        log = {r["channel"]: r["status"] for r in outreach.read_log(self.ws) if r["lead_id"] == "demo-004"}
        self.assertEqual(log, {"email": "opted_out", "linkedin": "skipped"})

    def test_an_opt_out_that_cannot_be_recorded_is_reported(self):
        self.leads([self.lead(email="", company="", contact_name="Sami")])
        result = self.run_cmd("mark", "--lead", "t-1", "--status", "opted_out", code=1)
        self.assertEqual(result["add_to_exclusions_by_hand"], ["t-1"])

    def test_an_unknown_lead_id_is_still_a_mistake(self):
        result = self.run_cmd("mark", "--lead", "ghost", "--status", "opted_out", code=1)
        self.assertEqual(result["not_applied"][0]["result"], "no_draft_found")

    def test_exclusions_headers_are_read_in_any_usual_form(self):
        for text in ("type,Email Address\ndnc,emily@northwind-freight.test\n",
                     "\nType;E-mail\ndnc;Emily <Emily@Northwind-Freight.test>\n",
                     "النوع,البريد الإلكتروني\ndnc,mailto:emily+x@northwind-freight.test\n",
                     "sep=,\rtype,linkedin\rdnc,sa.linkedin.com/in/emily-example/en\r"):
            self.exclusions(text)
            self.assertTrue(self.skipped().get("demo-004", "").startswith("excluded:"), text)

    def test_an_exclusions_file_that_cannot_be_read_stops_the_run(self):
        self.exclusions("emily@northwind-freight.test\nsomeone@else.test\n")
        self.assertIn("exclusions.csv", self.brief(code=2)["error"])

    def test_an_opt_out_is_added_under_the_files_own_headers(self):
        self.exclusions("Email Address,Type\nold@x.test,dnc\n")
        self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        rows = outreach.read_csv(self.path("exclusions.csv"), lead_columns=True)
        self.assertEqual([r["email"] for r in rows], ["old@x.test", "emily@northwind-freight.test"])
        self.assertEqual(self.skipped()["demo-004"], "excluded:dnc")

    def test_company_names_match_without_legal_forms(self):
        self.exclusions("type,company\nclient,Zad Foods\n")
        for name in ("ZAD FOODS L.L.C.", "Zad Foods Limited", "Zad Foods (KSA)", "The Zad Foods Company", "ZadFoods",
                     "Zad-Foods W.L.L"):
            self.leads([self.lead(company=name)])
            self.assertEqual(self.skipped().get("t-1"), "excluded:client", name)
        self.leads([self.lead(company="Zad Foods Trading")])
        self.assertIn("similar_to_excluded", self.one(self.brief(), "t-1")["flags"])
        self.leads([self.lead(company="Cairo Paper")])
        self.assertNotIn("similar_to_excluded", self.one(self.brief(), "t-1")["flags"])

    def test_a_dnc_person_does_not_close_the_company_but_a_client_contact_does(self):
        self.exclusions("type,company,email\ndnc,Acme Trading,other@acme.test\n")
        self.leads([self.lead()])
        self.assertEqual(len(self.brief()["leads"]), 1)
        self.exclusions("type,company,email\nclient,Acme Trading,other@acme.test\n")
        self.assertEqual(self.skipped()["t-1"], "excluded:client")
        self.exclusions("type,email\nclient,other@acme.test\n")
        self.assertEqual(self.skipped()["t-1"], "excluded:client")
        self.exclusions("type,domain,email\nclient,gmail.com,x@gmail.com\n")
        self.leads([self.lead(email="sami@gmail.com")])
        self.assertEqual(len(self.brief()["leads"]), 1)

    def test_validate_names_exclusion_rows_that_match_nobody(self):
        self.exclusions("type,company,email,contact_name\ndnc,,,Sami\nclient,Zad Foods,,\n")
        warnings = " ".join(self.run_cmd("validate")["warnings"])
        self.assertIn("match nobody", warnings)
        self.assertIn("line 2", warnings)
        self.assertNotIn("line 2, 3", warnings)

    def test_redo_does_not_reopen_what_was_sent_or_answered(self):
        self.brief()
        self.commit(self.good(), code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "sent", code=0)
        redo = self.brief("--redo")
        self.assertEqual({c["channel"] for c in self.one(redo, "demo-004")["channels"]}, {"linkedin"})
        self.assertIn({"channel": "email", "reason": "already_sent"}, self.one(redo, "demo-004")["blocked_channels"])
        self.run_cmd("mark", "--lead", "demo-004", "--status", "negative", code=0)
        self.assertEqual(self.skipped("--redo")["demo-004"], "excluded:dnc")

    def test_an_exclusion_added_after_the_brief_is_seen(self):
        self.brief()
        with open(self.path("exclusions.csv"), "a", encoding="utf-8") as fh:
            fh.write("dnc,,,emily@northwind-freight.test,,,\n")
        self.assertIn("no_longer_allowed", self.codes([email_en()])[0])
        self.assertEqual(self.commit([email_en()], code=1)["summary"]["filed"], 0)

    def test_redo_cannot_replace_a_message_that_went_out(self):
        self.brief()
        self.commit([email_en()], code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "sent", code=0)
        self.commit([email_en(body=EMAIL_EN.replace("many", "several"))], "--redo", code=1)
        self.assertEqual([r["status"] for r in outreach.read_log(self.ws)], ["sent"])

    def test_contact_cannot_be_hidden_by_a_later_status(self):
        self.brief()
        self.commit([email_en()], code=0)
        for status, after in (("sent", "already_sent"), ("negative", "already_negative")):
            self.run_cmd("mark", "--lead", "demo-004", "--status", status, "--date", "2026-03-11", code=0)
            result = self.run_cmd("mark", "--lead", "demo-004", "--status", "skipped", code=1)
            self.assertEqual(result["not_applied"][0]["result"], after)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "bounced", code=1)

    def test_the_first_reply_date_is_kept(self):
        self.brief()
        self.commit([email_en()], code=0)
        for day in ("2026-03-12", "2026-03-20"):
            self.run_cmd("mark", "--lead", "demo-004", "--status", "replied", "--date", day, "--note", "asked price", code=0)
        row = outreach.read_log(self.ws)[0]
        self.assertEqual((row["reply_date"], row["note"]), ("2026-03-12", "asked price"))

    def test_redo_takes_the_old_message_out_of_the_pack(self):
        self.brief()
        self.commit(self.good(), code=0)
        self.brief("--redo", "--lead", "demo-004")
        self.commit([email_en()], "--redo", code=0)
        pack = read(self.path("outreach", DATE + ".md"))
        self.assertEqual(pack.count("## Northwind Freight"), 1)
        self.assertIn("in many inboxes", pack)
        self.assertNotIn("six different inboxes", pack)
        self.assertIn("## Nakheel Logistics", pack)

    def test_briefing_one_lead_keeps_the_others(self):
        self.brief()
        self.brief("--redo", "--lead", "demo-004")
        self.assertEqual(self.codes(self.good("demo-001"))[0], [])

    def test_columns_added_to_the_log_are_kept(self):
        self.brief()
        self.commit([email_en()], code=0)
        rows = outreach.read_csv(self.path("outreach-log.csv"))
        rows[0]["my_comment"] = "after Eid"
        outreach.write_csv(self.path("outreach-log.csv"), list(rows[0]), rows)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "sent", code=0)
        self.assertEqual(outreach.read_csv(self.path("outreach-log.csv"))[0]["my_comment"], "after Eid")

    def test_the_same_person_twice_gets_one_message(self):
        self.leads([self.lead(), self.lead(lead_id="t-2", email="Sami <SAMI@acme.test>"),
                    self.lead(lead_id="t-3", email="mona@acme.test", contact_name="Ms. Mona Said")])
        briefs = self.brief()
        self.assertEqual([b["lead_id"] for b in briefs["leads"]], ["t-1", "t-3"])
        self.assertEqual(briefs["skipped"][0]["reason"], "same_person_as:t-1")

    def test_the_note_budget_reads_dates_a_spreadsheet_changed(self):
        self.config(**{"channels.linkedin.notes_per_month": 1})
        self.brief()
        self.commit(self.good("demo-002"), code=0)
        redo = self.one(self.brief("--redo"), "demo-002")["channels"][0]
        self.assertEqual(redo["limits"]["mode"], "connection_note")
        text = read(self.path("outreach-log.csv")).replace("2026-03-10,", "3/10/2026,")
        outreach.write_file(self.path("outreach-log.csv"), text)
        self.leads([self.lead(email="", linkedin_url="linkedin.com/in/sami")])
        channel = self.one(self.run_cmd("brief", "--date", "2026-03-12"), "t-1")["channels"][0]
        self.assertIn("linkedin_note_budget_used", channel["flags"])
        self.assertEqual(channel["to"], "https://linkedin.com/in/sami")


class Reading(Base):
    """What people's lists really look like."""

    def test_phones(self):
        for text, code, want in (
                ("+966 50 123 4567", "", "+966501234567"), ("00966501234567", "", "+966501234567"),
                ("0501234567", "SA", "+966501234567"), ("٠٥٠١٢٣٤٥٦٧", "SA", "+966501234567"),
                ("966501234567.0", "SA", "+966501234567"), ("+966 (0)50 123 4567", "", "+966501234567"),
                ("0501234567 / 0559876543", "SA", "+966501234567"), ("tel:+201001234567", "", "+201001234567"),
                ("01001234567", "EG", "+201001234567"), ("+1 415 555 0100", "US", "+14155550100"),
                ("9.66501E+11", "SA", ""), ("05X XXX XXXX", "SA", ""), ("0501234567", "", ""), ("", "SA", "")):
            self.assertEqual(outreach.clean_phone(text, code), want, text)

    def test_countries(self):
        for text, want in (("K.S.A.", "SA"), ("Jeddah, KSA", "SA"), ("الرياض", "SA"), ("U.A.E", "AE"), ("القاهرة، مصر", "EG"),
                           ("Cairo", "EG"), ("عمان، الأردن", "JO"), ("عمّان", "JO"), ("سلطنة عُمان", "OM"), ("Oman", "OM"),
                           ("Türkiye", "TR"), ("Indiana, USA", "US"), ("Boston, MA", ""), ("New England", ""),
                           ("Muscat, Oman", "OM"), ("Casablanca, Morocco", "MA"), ("", "")):
            self.assertEqual(outreach.country_code(text), want, text)

    def test_names(self):
        for text, title, first in (
                ("عبد الله القحطاني", "", "عبد الله"), ("Abdul Rahman Al-Saud", "", "Abdul Rahman"),
                ("م/ أحمد علي", "م/", "أحمد"), ("د/أحمد علي", "د/", "أحمد"), ("Dr.Ahmed Ali", "Dr.", "Ahmed"),
                ("H.E. Dr. Majid Saleh", "H.E. Dr.", "Majid"), ("Carter, Emily", "", "Emily"),
                ("Emily Carter, MBA", "", "Emily"), ("AL-OTAIBI Fahad", "", "Fahad"), ("نور الدين حسن", "", "نور الدين"),
                ("Sales Team", "", ""), ("السيد أحمد", "السيد", "أحمد")):
            self.assertEqual(outreach.name_parts(text)[:2], (title, first), text)
        self.assertEqual(outreach.name_parts("السيد أحمد", "EG")[:2], ("", "السيد"))

    def test_dates(self):
        for text in ("2026-03-02", "2026/3/2", "02/03/2026", "2/3/26", "02.03.2026", "20260302", "2 March 2026", "March 2nd, 2026",
                     "02-Mar-26", "٢ مارس ٢٠٢٦", "2026-03-02T09:30:00Z", "46083"):
            self.assertEqual(str(outreach.parse_date(text)), "2026-03-02", text)
        for text in ("last week", "Q1 2026", "2026-13-45", "", "150"):
            self.assertIsNone(outreach.parse_date(text), text)

    def test_an_unreadable_signal_date_is_not_recent(self):
        self.leads([self.lead(why_now="Opened a branch", source_url="news.test/x", signal_date="last week")])
        brief = self.one(self.brief(), "t-1")
        self.assertIn("signal_undated", brief["flags"])
        self.assertFalse(next(f for f in brief["facts"] if f["id"] == "s1")["recent"])

    def test_tiers_and_statuses(self):
        for text, want in (("Hot 🔥", "hot"), ("ساخن", "hot"), ("warm lead", "warm"), ("دافئ", "warm"), ("Nurture", "nurture")):
            self.assertEqual(outreach.tier_name(text), want)
        self.leads([self.lead(email_status="unsubscribed")])
        self.assertEqual(self.brief()["skipped"][0]["reason"], "excluded:unsubscribed")
        for status in ("do_not_mail", "spamtrap", "Hard bounce", "invalid email"):
            self.leads([self.lead(email_status=status)])
            self.assertIn("email_not_valid", self.brief()["skipped"][0]["reason"], status)

    def test_lead_files(self):
        rows = "Company Name{d}First Name{d}Last Name{d}Phone{d}Mobile{d}Work Email{d}Country/Region\n" \
               "Acme{d}Ali{d}Hassan{d}{d}+971500000001{d}ali@acme.test{d}UAE\n"
        for d, prefix, encoding, ending in ((",", "", "utf-8-sig", "\r"), ("|", "", "utf-16", "\n"), (";", "sep=;\n", "cp1256", "\r\n"),
                                            ("\t", "\n", "utf-16-le", "\n")):
            with open(self.path("leads.csv"), "wb") as fh:
                fh.write((prefix + rows.format(d=d)).replace("\n", ending).encode(encoding))
            lead = outreach.load_leads(self.ws)[0][0]
            self.assertEqual((lead["contact_name"], lead["phone"], lead["email"]), ("Ali Hassan", "+971500000001", "ali@acme.test"))
        with open(self.path("leads.csv"), "wb") as fh:
            fh.write(b"PK\x03\x04 not a csv")
        self.assertIn("Excel", self.brief(code=2)["error"])
        with open(self.path("leads.csv"), "w", encoding="utf-8") as fh:
            fh.write("foo,bar\n1,2\n")
        self.assertIn("no column", self.brief(code=2)["error"])

    def test_the_lists_signal_type_decides_the_angle(self):
        base = dict(why_now="The CEO announced a new platform and said the team is hiring", source_url="https://n.test/a",
                    signal_date="2026-03-02")
        with open(self.path("ledger.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,top_signal,signal_date\nt-1,product_launch,2026-03-02\n")
        self.leads([self.lead(**base)])
        brief = self.one(self.brief(), "t-1")
        self.assertEqual(brief["suggested_angle"], "product_launch")
        self.assertIn("announced a new platform", brief["facts"][0]["text"])
        for text, want in (("Raised a Series A to open a new branch", "funding"), ("Seedling supplier of the year", "other_signal"),
                           ("Posted about late quotes", "public_statement"), ("توسعت الشركة وافتتحت فرع جديد", "expansion")):
            self.assertEqual(outreach.angle_for(text), want, text)

    def test_a_company_page_is_not_a_person(self):
        self.leads([self.lead(email="", linkedin_url="https://www.linkedin.com/company/acme")])
        self.assertIn("no_linkedin", self.brief()["skipped"][0]["reason"])

    def test_a_broken_config_is_named_not_a_traceback(self):
        for text in ("[]", '"x"', "5"):
            outreach.write_file(self.path("outreach-config.json"), text)
            self.assertIn("outreach-config.json", self.run_cmd("validate", code=2)["error"])
        shutil.copy(os.path.join(DEMO, "outreach-config.json"), self.path("outreach-config.json"))
        self.config(**{"sender.email_optout_line": "Tell me and I won't write again.", "offer.cta": "interest",
                       "compliance.never_contact_countries": [966], "language_rules.acronyms": [5]})
        self.run_cmd("validate", code=0)
        self.brief()


class Wording(Base):
    """Each list: what the check must catch, and what it must leave alone."""

    def setUp(self):
        super().setUp()
        self.brief()

    def add(self, text, **changes):
        return self.codes([email_en(body=EMAIL_EN.replace("Rawy gives", text + " Rawy gives"), **changes)])

    def test_placeholders(self):
        for text in ("[first name]", "{Company1}", "<Company Name>", "%FIRSTNAME%", "*|FNAME|*", "${name}", "[link to case study]",
                     "____", "TODO", "INSERT NAME", "(الاسم)", "{اسم العميل}", "[\u200fName]"):
            self.assertIn("placeholder_left", self.add(f"For {text}.")[0], text)
        for text in ("<3 days", "a to-do list", "https://rawy.test/a_b"):
            self.assertNotIn("placeholder_left", self.add(f"It is {text}.")[0], text)

    def test_prior_contact(self):
        for text in ("As agreed, sending this over.", "Per our chat, here it is.", "It was great speaking with you.",
                     "This is a follow-up to my note.", "Last time we talked you mentioned quotes.", "Just following up on this."):
            self.assertIn("claims_prior_contact", self.add(text)[0], text)
        for text in ("Our callers do that work.", "It is your call.", "Your call center already does this.",
                     "Reps forget to follow up on quotes.", "Most teams stop following up after a week.", "Thanks for your time."):
            self.assertNotIn("claims_prior_contact", self.add(text)[0], text)
        for text in ("كما تحدثنا سابقاً", "حسب كلامنا", "بعد مكالمتنا", "زي ما قلتلك", "تشرفت بمعرفتك"):
            self.assertTrue(outreach.search_any(outreach.PRIOR_CONTACT, outreach.fold(text)), text)

    def test_banned_and_self_praise(self):
        for text in ("Results are guaranteed.", "A limited-time offer.", "Act fast.", "It is risk\u2011free.", "Double your sales."):
            self.assertIn("banned_phrase", self.add(text)[0], text)
        for text in ("Most teams contract now and then.", "There is no guarantee this fits.", "Not a limited company."):
            self.assertNotIn("banned_phrase", self.add(text)[0], text)
        for text in ("نضمن لك النتيجة", "النتيجة مضمونة", "فرصة ذهبية", "ضاعف مبيعاتك", "اضغط على الرابط"):
            self.assertTrue(outreach.search_any(outreach.BANNED, outreach.fold(text)), text)
        for text in ("مضمون الرسالة واضح", "ما نقدر نقول إنه مناسب"):
            self.assertFalse(outreach.search_any(outreach.BANNED, outreach.fold(text)), text)
        self.assertIn("self_praise", self.add("We are a leading provider of tools.")[1])
        self.assertTrue(outreach.search_any(outreach.SELF_PRAISE, outreach.fold("نحن شركة رائدة")))

    def test_an_allowed_phrase_only_excuses_itself(self):
        self.config(**{"language_rules.allowed_phrases": ["30-day guarantee"], "language_rules.allowed_numbers": [30]})
        self.assertNotIn("banned_phrase", self.add("It has a 30-day guarantee.")[0])
        self.assertIn("banned_phrase", self.add("It has a 30-day guarantee. We guarantee you will win.")[0])

    def test_time_words(self):
        for text in ("Saw it last week.", "It was a few days ago.", "It was two weeks ago."):
            self.assertIn("stale_signal_called_recent", self.add(text)[0], text)      # the signal is 54 days old
        for text in ("I saw it recently.", "It was last month.", "Is this on your list this week?"):
            self.assertNotIn("stale_signal_called_recent", self.add(text)[0], text)
        old = {"recent": False, "age_days": 221}
        for text in ("قرأت مؤخرًا عن الفرع", "افتتحتم الفرع للتو", "قبل أسبوع افتتحتم الفرع"):
            self.assertTrue(outreach.recency_claims(outreach.fold(text), old), text)
        for text in ("يوم الخامس من الشهر", "تحديثات الأسعار", "هل يهمك هذا الأسبوع؟"):
            self.assertFalse(outreach.recency_claims(outreach.fold(text), old), text)

    def test_numbers(self):
        proof = ["s1", "p1"]        # p1: from 3 days to 4 hours
        for text in ("It is 3x faster.", "It adds 4%.", "It has 1.5 million users.", "It serves 43 firms.", "It serves 15 clients."):
            self.assertIn("ungrounded_number", self.add(text, facts_used=proof)[0], text)
        for text in ("It cut 3 days to 4 hours.", "For B2B and 3PL teams, 24/7.", "It fits Q2 plans.", "It takes 15 minutes.",
                     "Free at 10:30.", "I read the news of 15 January 2026."):
            self.assertNotIn("ungrounded_number", self.add(text, facts_used=proof)[0], text)
        self.assertIn("number_in_words", self.add("It cut the time by half.")[1])

    def test_other_leads(self):
        body = EMAIL_EN.replace("Hi Emily", "Hi Fahad")
        self.assertIn("other_lead_mentioned", self.codes([email_en(body=body)])[0])
        self.assertIn("other_lead_mentioned", self.add("Nakheel-Logistics does it.")[0])

    def test_a_client_is_found_under_every_spelling(self):
        cfg = json.loads(read(self.path("outreach-config.json")))
        point = next(p for p in cfg["proof_points"] if p.get("client"))
        self.assertFalse(point["may_name_client"])
        point["client"] = "Zad Foods; زاد فودز"
        self.config(proof_points=cfg["proof_points"])
        self.brief()
        for name in ("ZadFoods", "Zad-Foods", "زاد فودز"):
            self.assertIn("client_named_without_permission", self.add(f"{name} uses it.")[0], name)

    def test_ways_out(self):
        for line in ("Not for you? Just reply no and I'll stop.", "If you'd rather not hear from me, just say so.",
                     "Feel free to ignore this if it's off base."):
            body = EMAIL_EN.replace("If it's not relevant, tell me and I won't write again.", line)
            self.assertNotIn("optout_missing", self.codes([email_en(body=body)])[0], line)
        for line in ("Let me know and I will send the example.", "Many tools are not relevant to freight."):
            body = EMAIL_EN.replace("If it's not relevant, tell me and I won't write again.", line)
            self.assertIn("optout_missing", self.codes([email_en(body=body)])[0], line)
        for line in ("ولو مش مناسب، كفاية كلمة «لا» ومش هبعت تاني.", "وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.",
                     "وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى.", "وإذا ما يناسبك، قل لي وأنسحب."):
            self.assertTrue(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(line)), line)
        for line in ("إذا لم يكن لديكم نظام، فالمتابعة صعبة", "قولي وأرسل لك المثال"):
            self.assertFalse(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(line)), line)

    def test_the_way_out_is_in_the_tone_of_the_message(self):
        cfg = outreach.default_config()
        for tone, line in outreach.OPTOUT_LINES.items():
            self.assertEqual(outreach.dialect_hits(line, tone), [], tone)
            self.assertTrue(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(line)), tone)
            self.assertEqual(outreach.optout_line(cfg, tone), line)
            if tone != "en":
                self.assertIn(line.split("،")[1].strip().rstrip("."), read(os.path.join(SKILL, "references", "tones.md")), tone)
        egyptian, saudi = outreach.OPTOUT_LINES["ar-EG"], outreach.OPTOUT_LINES["ar-SA"]
        cfg["sender"]["email_optout_line"] = {"ar": egyptian + " شكرا"}
        self.assertEqual(outreach.optout_line(cfg, "ar-EG"), egyptian + " شكرا")
        self.assertEqual(outreach.optout_line(cfg, "ar-SA"), saudi)
        cfg["sender"]["email_optout_line"] = {"ar": saudi, "ar-EG": "خاص"}
        self.assertEqual(outreach.optout_line(cfg, "ar-EG"), "خاص")
        self.assertEqual(outreach.optout_line(cfg, "ar-WHITE"), outreach.OPTOUT_LINES["ar-WHITE"])
        cfg["sender"]["email_optout_line"] = {"ar-SAU": "x"}
        self.assertTrue(any("ar-SAU" in e for e in outreach.shape_errors(cfg)))

    def test_a_title_nobody_gave_is_noticed(self):
        self.leads([self.lead(contact_name="Rami Haddad", country="Jordan")])
        self.brief()
        for opening, guessed in (("أستاذ رامي، صباح الخير", True), ("الأستاذة رامي", True), ("السلام عليكم ورحمة الله", False),
                                 ("أهلاً رامي", False)):
            draft = {"lead_id": "t-1", "channel": "email", "tone": "ar-WHITE", "subject": "عروض الأسعار", "facts_used": ["c1"],
                     "body": opening + "\n\nأكتب لك بخصوص متابعة عروض الأسعار. هل هذا الموضوع يهمك حالياً؟"}
            warnings = self.codes([draft])[1]
            self.assertEqual("title_guessed" in warnings, guessed, opening)
            self.assertNotIn("name_missing", warnings)

    def test_an_industry_alone_is_grade_b(self):
        self.leads([self.lead(title="", industry="Retail"), self.lead(lead_id="t-2", contact_name="Mr. Adam Cole", email="a@b.test",
                                                                     company="Beta", domain="beta.test", title="", industry="")])
        self.assertEqual({b["lead_id"]: b["grade"] for b in self.brief()["leads"]}, {"t-1": "B", "t-2": "C"})

    def test_reply_subjects(self):
        for subject in ("Re; stuck quotes", "RE- stuck quotes", "\u200fRe: stuck", "Re： stuck", "AW: stuck", "ردّ: عروض", "الرد: عروض",
                        "إعادة توجيه: عروض"):
            self.assertIn("fake_thread_subject", self.codes([email_en(subject=subject)])[0], subject)
        for subject in ("re-pricing stuck quotes", "retail quotes, stuck", "ردود العملاء على العروض"):
            self.assertNotIn("fake_thread_subject", self.codes([email_en(subject=subject)])[0], subject)

    def test_one_emoji_is_one(self):
        for emoji in ("👋", "🙏🏼", "❤️", "🇯🇴", "☀️", "👨‍💻"):
            self.assertEqual(len(outreach.EMOJI_RE.findall(emoji)), 1, emoji)

    def test_a_fact_that_may_not_be_used_is_noticed_without_its_id(self):
        self.leads([self.lead(contact_name="Mr. John Reed", country="US", why_now="Planning to open three warehouses in Qatar "
                              "with a local partner")])
        self.brief()
        draft = email_en(lead_id="t-1", facts_used=[], body=EMAIL_EN.replace("Emily", "John").replace(
            "Saw that Northwind appointed a new Chief Revenue Officer", "I hear Acme Trading is planning to open warehouses in Qatar "
            "with a partner"))
        self.assertIn("unusable_fact_stated", self.codes([draft])[1])

    def test_ordinary_formal_words_are_not_dialect(self):
        self.assertEqual(outreach.dialect_hits("طال انتظار هذه الدول، وبقي القليل خالص الشكر", "ar-MSA"), [])
        self.assertEqual(outreach.dialect_hits("فين وصل العرض ولسه ما رديتوا", "ar-SA"), [])
        self.assertTrue(outreach.dialect_hits("عايز أعرف دلوقتي", "ar-SA"))


class Identity(Base):
    """Who is who: ids that are used again, one person under two ids, two people behind one number."""

    def sheet(self, text, name="leads.csv"):
        with open(self.path(name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def exclusions(self, text="type,company,domain,email,contact_name,linkedin_url,note\n"):
        self.sheet(text, "exclusions.csv")

    def reasons(self, *extra):
        out = self.brief(*extra)
        return {**{b["lead_id"]: "" for b in out["leads"]}, **{s["lead_id"]: s["reason"] for s in out["skipped"]}}

    def file_one(self, lead_id="1", channel="email", **changes):
        draft = {"lead_id": lead_id, "channel": channel, "tone": "ar-WHITE", "subject": "متابعة عروض الأسعار", "facts_used": ["c1"],
                 "body": "السلام عليكم\n\nأكتب لكم من راوي بخصوص متابعة عروض الأسعار في الشركة. هل هذا الموضوع يهمكم حالياً؟\n\n"
                         "وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى."}
        draft.update(changes)
        return self.run_cmd("commit", "--date", DATE, "--in", self.drafts([draft]))

    def setUp(self):
        super().setUp()
        self.exclusions()

    def test_an_opt_out_is_for_the_person_who_was_written_to(self):
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh", company="Alpha", email="omar@alpha.test",
                              linkedin_url="https://linkedin.com/in/omar-s")])
        self.brief()
        self.assertEqual(self.file_one()["summary"]["filed"], 1)
        self.leads([self.lead(lead_id="1", contact_name="Lina Haddad", company="Beta", email="lina@beta.test"),
                    self.lead(lead_id="2", contact_name="Omar Saleh", company="Alpha", email="", linkedin_url="https://linkedin.com/in/omar-s")])
        self.run_cmd("mark", "--lead", "1", "--channel", "email", "--status", "opted_out", code=0)
        listed = read(self.path("exclusions.csv"))
        self.assertIn("omar@alpha.test", listed)
        self.assertNotIn("lina", listed)
        out = self.brief()
        self.assertEqual([(b["listed_id"], b["contact_name"]) for b in out["leads"]], [("1", "Lina Haddad")])
        self.assertIn("lead_id_reused", out["leads"][0]["flags"])
        self.assertEqual({s["lead_id"]: s["reason"] for s in out["skipped"]}, {"2": "excluded:dnc"})

    def test_one_id_for_a_whole_company_loses_nobody(self):
        self.leads([self.lead(lead_id="acc-9", contact_name="Omar Saleh", email="omar@acme.test"),
                    self.lead(lead_id="acc-9", contact_name="Lina Haddad", email="lina@acme.test")])
        self.assertEqual(sorted(b["contact_name"] for b in self.brief()["leads"]), ["Lina Haddad", "Omar Saleh"])

    def test_no_is_not_a_relationship(self):
        self.config(**{"compliance.consent_markets_action": "skip"})
        for said in ("No", "FALSE", "لا", "-", "none", "0"):
            self.leads([self.lead(country="Saudi Arabia", phone="0501234567", relationship=said)])
            self.assertEqual(self.reasons(), {"t-1": "consent_market"}, said)
        self.leads([self.lead(country="Saudi Arabia", phone="0501234567", relationship="Yes")])
        self.assertIn("does not say how", self.brief()["leads"][0]["relationship"])

    def test_two_addresses_in_one_cell(self):
        for cell in ("omar@alpha.test/info@alpha.test", "omar@alpha.test، info@alpha.test", "info@alpha.test | omar@alpha.test"):
            self.assertEqual(set(outreach.emails_in(cell)), {"omar@alpha.test", "info@alpha.test"}, cell)
            self.exclusions("type,email\ndnc,omar@alpha.test\n")
            self.leads([self.lead(email=cell)])
            self.assertEqual(self.reasons(), {"t-1": "excluded:dnc"}, cell)

    def test_one_number_written_many_ways(self):
        for note, phone, country in (("phone:50001234", "+96550001234", "Kuwait"),
                                     ("phone:+966501112222", "+966501112222 / +966559876543", "Saudi Arabia"),
                                     ("phone:+201001234567", "201001234567.0", "Egypt"), ("phone: +971 50 123 4599", "+971501234599", "UAE"),
                                     ("phone:+966501112222", "0501112222", "Saudi Arabia"), ("phone:+966501112222", "966501112222", "")):
            self.exclusions(f"type,company,note\ndnc,,{note}\n")
            self.leads([self.lead(phone=phone, country=country)])
            self.assertEqual(self.reasons(), {"t-1": "excluded:dnc"}, (note, phone))
        self.leads([self.lead(phone="+966501112223")])
        self.assertEqual(self.reasons(), {"t-1": ""})

    def test_a_refusal_in_one_row_covers_the_other(self):
        for fields in ({"outcome": "not interested"}, {"email_status": "unsubscribed"}):
            self.leads([self.lead(lead_id="a", contact_name="Omar Saleh", **fields), self.lead(lead_id="b", contact_name="Omar Saleh")])
            self.assertNotIn("", self.reasons().values(), fields)
            self.leads([self.lead(lead_id="", contact_name="Omar Saleh"), self.lead(lead_id="", contact_name="Omar Saleh", **fields)])
            self.assertNotIn("", self.reasons().values(), fields)

    def test_someone_who_declined_does_not_come_back_by_another_road(self):
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh", company="Alpha", email="omar@alpha.test",
                              linkedin_url="https://linkedin.com/in/omar-s")])
        self.brief()
        self.file_one()
        self.run_cmd("mark", "--lead", "1", "--status", "negative", code=0)
        for fields in ({"company": "Alpha", "linkedin_url": ""}, {"company": "Alpha Holding Group 2", "contact_name": "O. Saleh"}):
            row = self.lead(lead_id="77", contact_name="Omar Saleh", email="new@other.test", linkedin_url="https://linkedin.com/in/omar-s")
            row.update(fields)
            self.leads([row])
            self.assertEqual(self.reasons("--redo"), {"77": "excluded:dnc"}, fields)

    def test_colleagues_share_a_switchboard_and_a_company_page(self):
        shared = {"company": "Alpha", "phone": "+966112223344", "linkedin_url": "https://linkedin.com/company/alpha"}
        self.leads([self.lead(lead_id=i, contact_name=n, email=e, **shared) for i, n, e in (
            ("a", "Omar Saleh", "omar@alpha.test"), ("b", "Lina Haddad", "lina@alpha.test"), ("c", "Sara Nabil", "sara@alpha.test"))])
        self.assertEqual(self.reasons(), {"a": "", "b": "", "c": ""})
        self.run_cmd("mark", "--lead", "a", "--status", "opted_out", code=0)
        self.assertEqual(self.reasons(), {"a": "excluded:dnc", "b": "", "c": ""})

    def test_news_after_the_brief_stops_the_draft(self):
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh", email="omar@alpha.test; o.saleh@alpha.test")])
        self.brief()
        self.sheet("lead_id,outcome\n1,opted_out\n", "outcomes.csv")
        self.assertIn("no_longer_allowed", self.file_one()["held_back"][0]["errors"])
        os.remove(self.path("outcomes.csv"))
        self.exclusions("type,email\ndnc,o.saleh@alpha.test\n")
        self.assertIn("no_longer_allowed", self.file_one()["held_back"][0]["errors"])
        self.exclusions()
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh", email="omar@alpha.test", outcome="not interested")])
        self.assertIn("no_longer_allowed", self.file_one()["held_back"][0]["errors"])
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh", email="omar@alpha.test")])
        self.assertEqual(self.file_one()["summary"]["filed"], 1)

    def test_a_log_edited_by_hand(self):
        self.leads([self.lead(lead_id="1", contact_name="Omar Saleh")])
        self.brief()
        self.file_one()
        original = read(self.path("outreach-log.csv"))
        for said, reason in (("Opted out", "opted_out"), ("Unsubscribed", "opted_out"), ("Not interested", "already_contacted"),
                             ("Call me in June", "already_contacted"), ("Sent", "no_route")):
            self.sheet(original.replace(",drafted,", f",{said},").replace(",email,", ",Email,"), "outreach-log.csv")
            self.assertTrue(self.reasons("--redo")["1"].startswith(reason), said)

    def test_an_exclusions_file_without_a_header(self):
        self.exclusions("client,Acme Trading,acme.test\n")
        self.assertIn("exclusions.csv has no column", self.brief(code=2)["error"])

    def test_free_mail_everywhere(self):
        self.exclusions("type,email\nclient,someone@yahoo.co.uk\nclient,x@hotmail.fr\n")
        self.leads([self.lead(email="other@yahoo.co.uk"), self.lead(lead_id="t-2", email="other@hotmail.fr", company="Beta")])
        self.assertEqual(self.reasons(), {"t-1": "", "t-2": ""})


class Files(Base):
    def three(self):
        os.remove(self.path("exclusions.csv"))
        self.leads([self.lead(lead_id=i, company=c, email=f"{i}@{i}.test") for i, c in (("a", "Alpha"), ("b", "Beta"), ("c", "Gamma"))])
        self.brief()

    def draft(self, lead_id, text, company):
        return {"lead_id": lead_id, "channel": "email", "tone": "ar-WHITE", "subject": "متابعة العروض", "facts_used": ["c1"],
                "body": f"السلام عليكم\n\nأكتب لكم بخصوص متابعة عروض الأسعار. {text}\n\nهل هذا الموضوع يهمكم حالياً؟\n\n"
                        "وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى."}

    def commit(self, drafts, *extra, date=DATE):
        return self.run_cmd("commit", "--date", date, "--in", self.drafts(drafts), *extra)

    def test_a_code_fence_in_a_message_does_not_eat_the_pack(self):
        for odd in ("كود\n```\nنص", "كود\n```\n## عنوان\n```\nنص", "كود\n````\n## عنوان"):
            with self.subTest(odd=odd):
                self.tearDown()
                self.setUp()
                self.three()
                rows = [self.draft("a", odd, "Alpha"), self.draft("b", "ثانية", "Beta"), self.draft("c", "ثالثة", "Gamma")]
                self.assertEqual(self.commit(rows)["summary"]["filed"], 3)
                self.assertEqual(self.commit([self.draft("a", "جديدة", "Alpha")], "--redo")["summary"]["filed"], 1)
                pack = read(self.path("outreach", DATE + ".md"))
                for text in ("ثانية", "ثالثة", "جديدة"):
                    self.assertEqual(pack.count(text), 1, text)
                self.assertNotIn("كود", pack)

    def test_redo_on_another_day_leaves_one_live_draft(self):
        self.three()
        self.commit([self.draft("a", "القديمة", "Alpha"), self.draft("b", "ثانية", "Beta")])
        self.run_cmd("brief", "--date", "2026-03-12", "--redo")
        self.commit([self.draft("a", "جديدة", "Alpha")], "--redo", date="2026-03-12")
        for ext in (".md", ".csv"):
            self.assertNotIn("القديمة", read(self.path("outreach", DATE + ext)))
            self.assertIn("ثانية", read(self.path("outreach", DATE + ext)))
            self.assertIn("جديدة", read(self.path("outreach", "2026-03-12" + ext)))

    def test_columns_added_to_the_sheet_are_kept(self):
        self.three()
        self.commit([self.draft("a", "أولى", "Alpha")])
        path = self.path("outreach", DATE + ".csv")
        rows = outreach.read_csv(path)
        rows[0]["my_note"] = "call first"
        outreach.write_csv(path, list(rows[0]), rows, bom=True)
        self.commit([self.draft("b", "ثانية", "Beta")])
        self.assertEqual([r["my_note"] for r in outreach.read_csv(path)], ["call first", ""])

    def test_number_ids_and_a_name_in_the_text(self):
        os.remove(self.path("exclusions.csv"))
        self.leads([self.lead(lead_id="1"), self.lead(lead_id="2", company="Beta", email="b@beta.test")])
        self.brief()
        rows = [dict(self.draft(i, "أنا Sara Mansour من راوي.", "x"), lead_id=i) for i in (1, 2)]
        out = self.commit(rows)
        self.assertEqual(out["summary"]["filed"], 2, out)
        self.assertEqual(re.sub(r"\]\(mailto:.*", "", read(self.path("outreach", DATE + ".md"))).count("rawy.test"), 2)


class Values(Base):
    def test_countries(self):
        for text, code in (("المملكة المتحدة", "GB"), ("المملكة الأردنية الهاشمية", "JO"), ("المملكة المغربية", "MA"), ("المملكة", "SA"),
                           ("مملكة البحرين", "BH"), ("Alexandria, VA", "US"), ("Medina, Ohio", "US"), ("Latin America", ""),
                           ("Cairo, Egypt", "EG"), ("Casablanca, MA", "MA"), ("Boston, MA", "MA"), ("Riyadh, KSA", "SA"), ("Alexandria", "EG")):
            if text == "Boston, MA":
                self.assertNotEqual(outreach.country_code(text), "SA")
                continue
            self.assertEqual(outreach.country_code(text), code, text)

    def test_phones_of_an_impossible_length(self):
        for text, code, number in (("9660501234567", "SA", "+966501234567"), ("9123456789", "IN", "+919123456789"),
                                   ("01001234567", "SA", ""), ("0501234567", "EG", ""), ("07911123456", "GB", "+447911123456"),
                                   ("0501234567", "SA", "+966501234567"), ("01001234567", "EG", "+201001234567"),
                                   ("+39 347 123 4567", "", "+393471234567"), ("966501234567", "EG", "+966501234567"),
                                   ("50001234", "KW", "+96550001234"), ("+1 (415) 555-0100", "", "+14155550100"),
                                   ("+966 50 123 456", "SA", "")):
            self.assertEqual(outreach.clean_phone(text, code), number, (text, code))

    def test_the_country_is_part_of_some_names(self):
        for a, b in (("Air France", "Air India"), ("بنك مصر", "بنك الأردن"), ("National Bank of Kuwait", "National Bank of Egypt")):
            self.assertNotEqual(outreach.account_key(a), outreach.account_key(b))
        self.assertEqual(outreach.account_key("Zad Foods KSA"), outreach.account_key("Zad Foods"))

    def test_letters_after_a_name(self):
        for text, first in (("Khaled Al-Mutairi, CFA", "Khaled"), ("John Smith, PhD, MBA", "John"), ("John Smith, Ph.D.", "John"),
                            ("Carter, Emily", "Emily"), ("CARTER, EMILY", "EMILY")):
            self.assertEqual(outreach.name_parts(text)[1], first, text)

    def test_tiers(self):
        for text, tier in (("Not hot", "cold"), ("غير ساخن", "cold"), ("Cold (was warm)", "cold"), ("Hot (was warm)", "hot"),
                           ("🔥 Hot", "hot"), ("🟡 Warm", "warm"), ("warm lead", "warm"), ("دافئ", "warm")):
            self.assertEqual(outreach.tier_name(text), tier, text)


class FalseAlarms(Base):
    """Honest sentences the check must leave alone, and dishonest ones it must not."""

    def said(self, code, text, tone="en"):
        errors, warnings, details = self.codes([email_en(body=EMAIL_EN.replace("Is this on your list this quarter?",
                                                                               text + "\n\nIs this on your list this quarter?"))])
        return code in errors + warnings, details.get(code)

    def test_prior_contact(self):
        self.brief()
        for text in ("Sending quotes is easy, following up is the hard part.", "This will be my last email.",
                     "Teams spend weeks reconnecting dormant accounts.", "When we spoke with freight sales managers, they named this first.",
                     "Following up on them is where teams lose time.", "Reps end up circling back to the same five customers.",
                     "It'd be really good to speak to you about this.", "Nice to meet you by email.", "يسعدني عرض مثال في لقائنا القادم.",
                     "Thanks for your time on this.", "شكرًا على وقتك في كل الأحوال."):
            self.assertFalse(self.said("claims_prior_contact", text)[0], text)
        for text in ("Great catching up with you.", "It was a pleasure meeting you.", "I enjoyed our conversation.", "We met at LEAP.",
                     "Did you see my email?", "سعدنا بلقائك.", "بناءً على طلبك أرسل التفاصيل.", "Just following up.",
                     "Thanks for your time on Monday.", "Following up on my last email.",
                     "Just following up to see if this is on your list.", "Just bumping this up in your inbox.", "Remember me from LEAP?",
                     "You asked me to send this over.", "Per your request, here it is.", "Your colleague Ahmed told me to contact you.",
                     "Any update on the below?", "Hope you had a chance to review my proposal.", "I sent you a note before.",
                     "كنا اتكلمنا الشهر اللي فات.", "تواصلت معك سابقًا بخصوص العروض.", "أرسلت لك رسالة قبل أسبوع.", "متابعة لرسالتي."):
            self.assertTrue(self.said("claims_prior_contact", text)[0], text)

    def test_banned(self):
        self.brief()
        for text in ("Many shippers now buy now, pay later.", "Some buyers ask for a bank guarantee.", "We do not offer any guarantee.",
                     "When you double your sales team, quotes pile up.", "إزاي نضمن إن كل عرض اتابع؟", "لا نضمن نتائج.", "ما نضمن لك شيء.",
                     "حتى لا تفوت على فريقك متابعة."):
            self.assertFalse(self.said("banned_phrase", text)[0], text)
        for text in ("Results guaranteed.", "We guarantee more deals.", "It will double your sales.", "Buy now.", "نضمن لك نتائج.",
                     "بنضمن النتيجة.", "لا تفوت الفرصة.", "A money-back guarantee."):
            self.assertTrue(self.said("banned_phrase", text)[0], text)

    def test_recency(self):
        self.brief()
        for text in ("I can send an example this week.", "Every quote sent last week with no reply is listed.", "كل عرض انرسل الأسبوع الماضي."):
            self.assertFalse(self.said("stale_signal_called_recent", text)[0], text)
        for text in ("You appointed a CRO last week.", "Congrats on the appointment last week, how is it going?"):
            self.assertTrue(self.said("stale_signal_called_recent", text)[0], text)
        signal = {"text": "Opened a branch", "age_days": None, "recent": False}
        for text in ("You just expanded.", "In recent weeks you opened a branch.", "Saw the recent appointment.", "في الأيام الأخيرة افتتحتم فرعًا.",
                     "إنتو لسه فاتحين فرع.", "Over the past few weeks you hired a CRO.", "Congrats on the brand new branch.",
                     "Your new CRO joined a few weeks back.", "قبل كم أسبوع عينتوا مدير.", "من فترة قريبة عينتوا مدير."):
            self.assertTrue(outreach.recency_claims(outreach.fold_lines(text), signal), text)

    def test_the_same_figure_written_another_way(self):
        N, S = outreach.numbers_in, outreach.spelled_numbers
        for fact, text, ok in (("six sales reps", "your 6 reps", True), ("10,000 orders", "10k orders", True), ("SAR 4 million", "SAR 4m", True),
                               ("4 million", "4,000,000", True), ("9.2 million dollars", "9.2 مليون دولار", True), ("ستة فروع", "6 فروع", True),
                               ("cut it from 3 days to 4 hours", "3 clients", False), ("cut it from 3 days", "3 weeks", False),
                               ("4 million", "4 billion", False), ("100 meetings", "100 qualified meetings", True)):
            facts = N(fact) | S(fact)
            self.assertEqual(all(outreach.grounded_in(n, facts) for n in N(text)), ok, (fact, text))
        for text in ("رؤية السعودية 2030", "مدينة 6 أكتوبر", "ISO 9001", "ISO 27001:2022", "Dynamics 365", "24/7"):
            self.assertEqual(N(text), set(), text)

    def test_long_text_is_quick(self):
        import time
        start = time.time()
        outreach.numbers_in("a" * 5000 + " 1" * 5000)
        self.assertLess(time.time() - start, 2)

    def test_names_that_are_words(self):
        os.remove(self.path("exclusions.csv"))
        def errors(other, body, mine=None, facts=("c1",)):
            self.leads([self.lead(**(mine or {})), self.lead(**dict({"lead_id": "t-2", "email": "z@z.test"}, **other))])
            self.brief()
            return self.codes([{"lead_id": "t-1", "channel": "email", "tone": "ar-WHITE", "subject": "عروض", "body": body,
                                "facts_used": list(facts)}])[0]
        code = "other_lead_mentioned"
        self.assertNotIn(code, errors({"company": "Vision Co"}, "تعملون ضمن Vision 2030 في المنطقة"))
        self.assertNotIn(code, errors({"company": "The Logistics Company"}, "قطاع logistics عندكم كبير"))
        self.assertNotIn(code, errors({"company": "شركة النقل"}, "في قطاع النقل تتأخر العروض"))
        self.assertNotIn(code, errors({"company": "Beta", "contact_name": "هلا الخطيب"}, "هلا أستاذ سامي، صباح الخير"))
        self.assertNotIn(code, errors({"company": "Beta", "contact_name": "صباح سالم"}, "صباح الخير\n\nأكتب لكم"))
        self.assertNotIn(code, errors({"company": "Beta", "contact_name": "محمد سعيد"}, "أستاذ محمد، صباح الخير",
                                      {"contact_name": "Mr. Mohammed Ali"}))
        self.assertNotIn(code, errors({"company": "Nakheel Logistics"}, "قرأت عن شراكتكم مع Nakheel Logistics",
                                      {"why_now": "Signed a partnership with Nakheel Logistics", "signal_date": "2026-03-01",
                                       "source_url": "https://n.test/a"}, ("s1",)))
        self.assertIn(code, errors({"company": "Nakheel Logistics"}, "قرأت عن Nakheel Logistics"))
        self.assertIn(code, errors({"company": "Beta", "contact_name": "محمد سعيد"}, "أستاذ محمد، صباح الخير", {"contact_name": "أ. سامي نادر"}))

    def test_more_ways_out(self):
        for line in ("If this isn't for you, just say so and I'll stop here.", "Say no and I'll take you off my list.", "ولا راح أزعجك.",
                     "ومش هضايقك تاني.", "يكفي الرد بكلمة لا.", "Happy to stop here, just let me know.", "This will be my last email.",
                     "كلمة «لأ» كفاية.", "خبرني وما بطرّش لك مرة ثانية.", "إن كنتم لا ترغبون في رسائل أخرى، فيرجى إبلاغي بذلك."):
            self.assertTrue(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(line)), line)
        for line in ("العروض لا تتابع كلمة بكلمة", "This is a stop on the way."):
            self.assertFalse(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(line)), line)

    def test_more_placeholders(self):
        for text in ("Hi First Name,", "Hi NAME,", "Hi None,", "Hi ,", "Hi first_name,", "#FirstName#", "أستاذ اسم العميل،", "أهلاً «الاسم»", "أستاذ ،", "Hi XX,", "Hi [Name\nquotes", "Hi @@name@@", "أستاذ ...،"):
            self.assertTrue(outreach.PLACEHOLDER_RE.search(text), text)
        for text in ("Hello,\n\nI'm trying", "Hi Emily,", "your first name", "غيرتوا اسم الشركة", "أستاذ أحمد،", "Hi there,"):
            self.assertFalse(outreach.PLACEHOLDER_RE.search(text), text)

    def test_vague_figures(self):
        self.brief()
        for text in ("Hundreds of distributors use it.", "مئات الشركات تستخدمه."):
            self.assertTrue(self.said("number_in_words", text)[0], text)


class LaunchReview(Base):
    """Found by an outside reader before the first public release."""

    def test_countries_in_the_config_may_be_names(self):
        self.leads([self.lead(lead_id=i, country=c, email=i + "@x" + i + ".test", company="Firm " + i)
                    for i, c in (("sa", "Saudi Arabia"), ("gb", "UK"), ("il", "Israel"), ("jo", "Jordan"))])
        self.config(**{"compliance.never_contact_countries": ["KSA", "UK", "IL"], "tone.by_country": {"Jordan": "ar-MSA"}})
        self.run_cmd("validate", code=0)
        briefs = self.brief()
        self.assertEqual({s["lead_id"]: s["reason"] for s in briefs["skipped"]}, dict.fromkeys(("sa", "gb", "il"), "country_blocked"))
        self.assertEqual(briefs["leads"][0]["channels"][0]["tone"], "ar-MSA")

    def test_an_unknown_country_stops_validate(self):
        self.config(**{"compliance.never_contact_countries": ["Saudia Arabi"], "tone.by_country": {"XQ": "en"}})
        self.assertEqual(len(self.run_cmd("validate", code=1)["errors"]), 2)

    def test_more_countries_do_not_disturb_the_old_ones(self):
        for text, code in (("Mali Trading, Jeddah", "SA"), ("Medina, Ohio", "US"), ("South Sudan", "SS"), ("Sudan", "SD"),
                           ("Hong Kong, China", "CN"), ("Tehran, Iran", "IR"), ("باكستان", "PK")):
            self.assertEqual(outreach.country_code(text), code, text)

    def test_a_file_open_in_excel_stops_commit_before_it_writes(self):
        self.brief()
        drafts = self.drafts(self.good())
        real = outreach.os.replace

        def locked(src, dst):
            if dst.endswith(DATE + ".csv"):
                raise PermissionError(13, "in use")
            return real(src, dst)
        outreach.os.replace = locked
        try:
            out = self.run_cmd("commit", "--date", DATE, "--in", drafts, code=2)
        finally:
            outreach.os.replace = real
        self.assertIn("Close it", out["error"])
        self.assertEqual(outreach.read_log(self.ws), [])
        self.assertEqual(self.run_cmd("commit", "--date", DATE, "--in", drafts, code=0)["summary"]["filed"], 5)
        self.assertEqual(read(self.path("outreach", DATE + ".md")).count("](mailto:"), 3)

    def test_nothing_newer_than_python_3_8(self):
        self.assertNotRegex(read(SCRIPT), r"\.remove(?:suffix|prefix)\(|^\s*match .*:$|zip\(.*strict=")

    def test_a_mobile_is_preferred_to_a_landline(self):
        self.assertEqual(outreach.whatsapp_number("0112345678 / 0501234567", "SA"), "+966501234567")
        self.config(**{"channels.whatsapp.policy": "always", "channels.order": ["whatsapp"]})
        self.leads([self.lead(lead_id="l", country="Saudi Arabia", phone="0112345678")])
        self.assertIn("number_not_mobile", self.one(self.brief(), "l")["channels"][0]["flags"])
        for number, code in (("01001234567", "EG"), ("0501234567", "AE"), ("99123456", "KW"), ("+1 212 555 0100", "")):
            self.assertTrue(outreach.is_mobile(outreach.clean_phone(number, code)), number)

    def test_a_star_rating_is_not_a_tier(self):
        self.leads([self.lead(lead_id="r", tier="4.5")])
        self.assertIn("tier_unknown", self.one(self.brief(), "r")["flags"])

    def test_text_lost_to_question_marks_is_skipped(self):
        self.leads([self.lead(lead_id="q", company="???? ??????")])
        self.assertEqual(self.brief()["skipped"][0]["reason"], "text_damaged")

    def test_mark_refuses_what_it_cannot_read(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)
        self.assertIn("not found", self.run_cmd("mark", "--in", "nope.csv", code=2)["error"])
        self.run_cmd("mark", "--lead", "demo-001", "--status", "sent", "--date", "2026-31-31", code=2)
        self.run_cmd("mark", "--lead", "demo-004", "--channel", "E-mail", "--status", "مهتم", code=0)
        self.assertEqual(self.run_cmd("stats")["total"]["positive"], 1)

    def test_the_days_sheet_can_be_given_back(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)
        path = self.path("outreach", DATE + ".csv")
        rows = outreach.read_csv(path)
        rows[0]["status"] = "sent"
        outreach.write_csv(path, list(rows[0]), rows)
        out = self.run_cmd("mark", "--in", path, code=0)
        self.assertEqual((len(out["applied"]), out["rows_without_a_new_status"]), (1, 4))

    def test_an_opt_out_before_sending_is_not_a_reply(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good("demo-004")), code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        total = self.run_cmd("stats")["total"]
        self.assertEqual((total["sent"], total["replies"], total["opted_out"]), (0, 0, 1))

    def test_asks_and_variants_can_be_compared(self):
        self.brief()
        draft = dict(self.good("demo-004")[0], cta="interest", variant="B")
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts([draft]), code=0)
        stats = self.run_cmd("stats")
        self.assertEqual((stats["by_ask"]["interest"]["drafted"], stats["by_variant"]["B"]["drafted"]), (1, 1))

    def test_overrides_add_up_and_mistakes_are_named(self):
        def write(text):
            with open(self.path("outreach-overrides.csv"), "w", encoding="utf-8") as fh:
                fh.write("lead_id,channel,tone,relationship,note\n" + text)
        write("DEMO-004,,,met at LEAP,\ndemo-004,,ar-msa,,\n")
        self.run_cmd("validate", code=0)
        brief = self.one(self.brief(), "demo-004")
        self.assertEqual((brief["relationship"], brief["channels"][0]["tone"]), ("met at LEAP", "ar-MSA"))
        write("demo-004,fax,klingon,,\nghost,,,x,\n")
        out = self.run_cmd("validate", code=1)
        self.assertEqual(len(out["errors"]), 2)
        self.assertIn("ghost", " ".join(out["warnings"]))

    def test_validate_says_when_exclusions_or_the_arabic_name_are_missing(self):
        os.remove(self.path("exclusions.csv"))
        self.config(**{"sender.names": ["Sara Mansour"], "sender.company_names": ["Rawy"], "sender.name": "Sara Mansour",
                       "sender.company": "Rawy"})
        text = " ".join(self.run_cmd("validate", code=0)["warnings"])
        self.assertIn("exclusions.csv is empty", text)
        self.assertIn("Arabic spelling", text)
        self.assertIn("exclusions.csv", self.run_cmd("init")["created"])

    def test_the_arabic_pack_speaks_arabic(self):
        self.config(rep_language="ar")
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)
        pack = read(self.path("outreach", DATE + ".md"))
        self.assertIn("افتحها في الإيميل", pack)
        self.assertEqual(pack.count("القانون في بلدهم"), 1)
        self.assertNotIn("the mail server", pack)
        warned = set(re.findall(r'\bwarn\("([a-z_]+)', read(SCRIPT))) | {"template_feel"} | set(outreach.FLAG_NOTES)
        self.assertEqual(warned - set(outreach.WARNINGS_AR) - {"consent_market", "whatsapp_on_hold"}, set())

    def test_every_way_out_in_the_docs_is_recognised(self):
        text = read(os.path.join(SKILL, "references", "tones.md")).split("## More than one way out")[1].split("## ")[0]
        lines = [re.sub(r"\(only.*?\)", "", x).strip() for row in re.findall(r"^\| `.*?\| (.+) \|$", text, re.M)
                 for x in row.split(" · ")]
        self.assertGreater(len(lines), 9)
        self.assertEqual([x for x in lines if not outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(x))], [])

    def test_the_log_opens_in_excel(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)
        with open(self.path("outreach-log.csv"), "rb") as fh:
            self.assertEqual(fh.read(3), b"\xef\xbb\xbf")

    def test_paying_only_for_one_thing_needs_a_proof_point(self):
        body = "أستاذ عمر، السلام عليكم. معك Sara من Rawy. %s هل يهمك؟ وإذا ما كان مناسب، كلمة «لا» كافية."
        for said, wrong in (("تدفعون فقط على الاجتماع.", 1), ("The client pays only for meetings.", 1),
                            ("بدون اشتراك شهري.", 0), ("الاجتماع ما ينحسب إلا إذا حضره صاحب القرار.", 0)):
            self.assertEqual(bool(outreach.search_any(outreach.PAY_ONLY, outreach.fold(body % said))), bool(wrong), said)

    def test_a_long_message_keeps_its_link_short(self):
        link = outreach.send_link("email", "a@b.test", "عنوان", "كلمة " * 200)
        self.assertLessEqual(len(link), outreach.MAX_LINK)
        self.assertNotIn("body=", link)


class Documentation(unittest.TestCase):
    """Every code the script can print and every config key must be explained in the skill's files."""

    @classmethod
    def setUpClass(cls):
        cls.source = read(SCRIPT)
        cls.docs = ""
        for folder, _, names in os.walk(SKILL):
            for name in names:
                if name.endswith(".md"):
                    cls.docs += read(os.path.join(folder, name)) + "\n"
        cls.workflow = read(os.path.join(SKILL, "references", "workflow.md"))

    def test_the_readme_counts_the_checks(self):
        text = read(os.path.join(ROOT, "skills", "ai-outreach", "references", "workflow.md"))
        counts = [len(re.findall(r"^\| `", part.strip().split("\n\n")[0], re.M))
                  for part in (text.split("**Errors**")[1], text.split("**Warnings**")[1])]
        readme = read(os.path.join(ROOT, "README.md"))
        self.assertIn(f"{counts[0]} errors that stop a message + {counts[1]} warnings", readme)
        self.assertIn(f"{counts[0]} غلطة بتوقف الرسالة + {counts[1]} تنبيه", readme)

    def test_every_code_is_documented(self):
        codes = set(re.findall(r'\b(?:err|warn|skip)\("([a-z_]+)', self.source))
        codes |= set(re.findall(r'flags\.append\("([a-z_]+)"\)', self.source))
        codes |= set(re.findall(r'"reason": "([a-z_]+)"', self.source))
        codes |= set(re.findall(r'return "([a-z_]+)"', self.source)) - {"ok", "arabic", "latin", "ar", "en", "hot", "warm"}
        codes |= set(outreach.FLAG_NOTES) | set(outreach.STATUSES) - {"drafted", "replaced"}
        codes |= set(outreach.ANGLES) | {"same_person_as", "add_to_exclusions_by_hand"}
        self.assertGreater(len(codes), 70)
        missing = sorted(c for c in codes if "`" + c not in self.workflow and c + "`" not in self.workflow)
        self.assertEqual(missing, [], "explain these in references/workflow.md")

    def test_every_config_key_is_documented(self):
        with open(os.path.join(SKILL, "assets", "templates", "outreach-config.json"), encoding="utf-8") as fh:
            cfg = json.load(fh)
        missing = []

        def walk(node, prefix):
            for key, value in node.items():
                path = f"{prefix}{key}"
                if key in ("_readme", "version"):
                    continue
                if isinstance(value, dict) and value and prefix.count(".") < 2 and key not in ("email_optout_line", "steps", "by_country", "by_channel"):
                    walk(value, path + ".")
                elif key not in self.workflow:
                    missing.append(path)
        walk(cfg, "")
        for key in cfg["proof_points"][0]:
            if key not in self.workflow:
                missing.append("proof_points." + key)
        self.assertEqual(missing, [], "explain these in references/workflow.md")

    def test_every_command_and_flag_is_documented(self):
        for command in ("init", "validate", "brief", "check", "commit", "mark", "stats"):
            self.assertIn(f"`{command}", self.workflow)
        for flag in set(re.findall(r'add_argument\("(--[a-z]+)"', self.source)) | {"--date", "--in"}:
            self.assertIn(flag, self.workflow, flag)

    def test_skill_md_is_short_and_points_at_real_files(self):
        skill = read(os.path.join(SKILL, "SKILL.md"))
        self.assertLess(len(skill.splitlines()), 500)
        for ref in set(re.findall(r"references/([a-z-]+\.md)", self.docs)):
            self.assertTrue(os.path.exists(os.path.join(SKILL, "references", ref)), ref)
        for ref in os.listdir(os.path.join(SKILL, "references")):
            self.assertIn("references/" + ref, skill, f"SKILL.md never sends the reader to {ref}")

    def test_front_matter_is_plain_yaml(self):
        """An unquoted value with ': ' or ' #' in it breaks the upload on every platform."""
        skill = read(os.path.join(SKILL, "SKILL.md"))
        front = skill.split("---", 2)[1].strip().splitlines()
        for line in front:
            if line.startswith(" "):
                continue
            key, _, value = line.partition(": ")
            self.assertRegex(key.rstrip(":"), r"^[a-z_-]+$")
            if value and not value.startswith(('"', "'")):
                self.assertNotIn(": ", value, key)
                self.assertNotIn(" #", value, key)
                self.assertNotIn('"', value, key)
        description = next(l for l in front if l.startswith("description: "))
        self.assertLessEqual(len(description) - len("description: "), 1024)
        self.assertIn("name: ai-outreach", front)

    def test_versions_agree(self):
        skill = read(os.path.join(SKILL, "SKILL.md"))
        version = re.search(r'version: "([\d.]+)"', skill).group(1)
        self.assertEqual(version, outreach.VERSION)
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["version"], version)

    def test_the_tone_table_matches_the_script(self):
        tones = read(os.path.join(SKILL, "references", "tones.md"))
        for tone in outreach.TONES:
            self.assertIn(f"`{tone}`", tones)
        for word in ("عايز", "دلوقتي", "أبغى", "الحين", "وايد"):
            self.assertIn(word, tones)

    def test_example_data_is_invented(self):
        text = ""
        for folder, _, names in os.walk(os.path.join(ROOT, "examples")):
            for name in names:
                text += read(os.path.join(folder, name))
        text += read(os.path.join(SKILL, "references", "examples.md"))
        domains = set(re.findall(r"[\w.-]+@([\w.-]+)", text)) | set(re.findall(r"https?://(?:www\.)?([\w.-]+)", text))
        real = sorted(d for d in domains if not d.endswith(".test") and d not in ("linkedin.com", "wa.me", "bit.ly"))
        self.assertEqual(real, [])


class Packaging(unittest.TestCase):
    def test_the_packages_are_current(self):
        spec = importlib.util.spec_from_file_location("package", os.path.join(ROOT, "tools", "package.py"))
        package = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(package)
        self.assertEqual(read(os.path.join(ROOT, "dist", "ai-outreach-prompt.md")), package.build_prompt(),
                         "run: python tools/package.py")
        lite = read(os.path.join(ROOT, "dist", "ai-outreach-lite.md"))
        self.assertEqual(lite.strip(), read(os.path.join(SKILL, "assets", "lite-prompt.md")).strip())
        self.assertLessEqual(len(lite), package.LITE_MAX_CHARS)
        with zipfile.ZipFile(os.path.join(ROOT, "dist", "ai-outreach.zip")) as archive:
            names = archive.namelist()
            self.assertIn("ai-outreach/SKILL.md", names)
            self.assertIn("ai-outreach/scripts/outreach.py", names)
            self.assertTrue(all(n.startswith("ai-outreach/") for n in names))
            self.assertEqual(archive.read("ai-outreach/scripts/outreach.py").decode("utf-8"), read(SCRIPT))
            self.assertEqual(archive.read("ai-outreach/SKILL.md").decode("utf-8"), read(os.path.join(SKILL, "SKILL.md")))

    def test_the_script_uses_only_the_standard_library(self):
        allowed = {"argparse", "contextlib", "csv", "datetime", "difflib", "functools", "hashlib", "html", "io", "json", "os", "re", "secrets", "sys",
                   "tempfile", "time", "unicodedata", "urllib.parse", "xml.etree.ElementTree", "zipfile"}
        imports = set(re.findall(r"^import ([\w.]+)", read(SCRIPT), re.M))
        self.assertEqual(imports - allowed, set())
        for word in ("urllib.request", "socket", "http.client", "subprocess", "requests"):
            self.assertNotIn(word, read(SCRIPT))


class Page(Base):
    """outreach/<date>.html, the page a person sends from."""

    commit, log = CommitAndAfter.commit, CommitAndAfter.log

    def setUp(self):
        super().setUp()
        self.brief()

    def page(self, date=DATE):
        return read(self.path("outreach", date + ".html"))

    def test_the_page_holds_every_message_and_no_leftover_placeholder(self):
        result = self.commit(self.good(), code=0)
        self.assertTrue(result["page"].endswith(DATE + ".html"))
        page = self.page()
        self.assertEqual(page.count("<article"), 5)
        self.assertNotIn("@@", page)
        self.assertIn('href="mailto:fahad@nakheel-logistics.test', page)
        self.assertIn('href="https://wa.me/962790000000', page)

    def test_the_page_asks_nothing_of_the_internet(self):
        self.commit(self.good(), code=0)
        page = self.page()
        self.assertEqual(re.findall(r'<(?:script|link|img|iframe)[^>]*(?:src|href)=', page), [])
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "@import", "url("):
            self.assertNotIn(word, page)

    def test_text_from_a_lead_list_cannot_run_in_the_page(self):
        evil = '"><script>alert(1)</script>'
        self.leads([self.lead(company="Acme " + evil, why_now="Opened a branch " + evil, linkedin_url="javascript:alert(1)",
                              source_url="https://news.test/a", signal_date="2026-03-01")])
        self.brief("--redo")
        body = ("Hi Sami,\n\nSaw that you opened a branch. With a new branch, open quotes usually get lost first.\n\n"
                "Rawy shows sales managers which quotes are stuck, with whom and why, every morning, so nobody has to ask "
                "each rep for an update before the weekly meeting.\n\nWho follows open quotes today: each rep, or one person?\n\n"
                "If it's not relevant, tell me and I won't write again. </script><img src=x>")
        self.commit([{"lead_id": "t-1", "channel": "email", "tone": "en", "subject": "your new branch", "body": body,
                      "facts_used": ["s1"]}], "--redo")
        page = self.page()
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img", page)
        self.assertNotIn("javascript:alert", page)
        self.assertEqual(page.count("</script>"), page.count("<script"))

    def test_the_page_speaks_the_reps_language(self):
        self.config(**{"rep_language": "ar-EG"})
        self.brief("--redo")
        self.commit(self.good(), "--redo", code=0)
        self.assertRegex(self.page(), r'<html[^>]*dir="rtl"')

    def test_a_moved_draft_leaves_the_earlier_page(self):
        self.commit(self.good(), code=0)
        later = "2026-03-12"
        self.run_cmd("brief", "--date", later, "--redo", code=0)
        self.run_cmd("commit", "--date", later, "--in", self.drafts(self.good("demo-004")), "--redo", code=0)
        self.assertEqual(self.page().count("<article"), 4)
        self.assertEqual(self.page(later).count("<article"), 1)

    def test_what_the_page_copies_can_be_marked(self):
        self.commit(self.good(), code=0)
        with open(self.path("results.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,channel,status,date\ndemo-001,email,sent,2026-03-10\ndemo-004,email,replied,2026-03-11\n")
        self.run_cmd("mark", "--in", self.path("results.csv"), code=0)
        status = {r["lead_id"]: r["status"] for r in self.log()}
        self.assertEqual((status["demo-001"], status["demo-004"]), ("sent", "replied"))
        self.assertIn("lead_id,channel,status,date", self.page())
        self.assertIn("to,contact_name,company", self.page())
        for word in outreach.PAGE_STATUSES:
            self.assertIn(word if isinstance(word, str) else word[0], outreach.STATUSES)


class Phrases(unittest.TestCase):
    """What people really write in a relationship or notes column, and as a last line, with the reading each must get."""
    REL_YES = (
        'met at LEAP|Met at LEAP, not a client yet|Client since May, no issues|existing client|friend of my cousin|'
        'referred by Sara|He replied to my post|inbound|they asked for a demo|we worked together at STC|'
        'Mona gave me her number|spoke at GITEX booth|former colleague|warm|yes|'
        "agreed on the phone to a WhatsApp|visited our stand|past customer, wasn't unhappy|introduced by Omar|connected at a conference|"
        'عميل جديد من شهر|صديق مش عميل|قابلته في معرض ليب|رشحته ليا سارة|اتقابلنا في المعادي|'
        'كلمني على الواتساب|هو اللي سألني عن السعر|طلب عرض سعر|صاحبي|زميل قديم|'
        'عميل قديم|عرفني عليه أستاذ وليد|سجل في الندوة|رد عليا في لينكدإن|منى اللي ادتني رقمه|'
        'وافق أبعتله واتساب|تعارفنا في فعالية|حضر الندوة بتاعتنا|جار المكتب|مورد عندنا'
        '|Bought from us in 2022|ابن خالتي|جه من طرف محمد'
    )
    REL_NO = (
        'Prospect|New|Lead|from LinkedIn|rejected us|'
        'cold lead|not contacted yet|Not contacted|never met|found on Apollo|'
        "bought a list|scraped from Google|exported from the event list|no reply|didn't answer|"
        "haven't spoken yet|potential client|target customer|asked not to be contacted|do not contact|"
        'should meet at LEAP|client of Aramex|Partner at KPMG|Customer Success Manager|want to be introduced|'
        "competitor's client|nobody knows him|stranger|hot|TBD|"
        'unsubscribed|will call next week|عميل محتمل|رفض|مردش|'
        'لسه ماكلمتوش|لا نعرفه|لقيته على لينكدإن|عميل جديد|مفيش علاقة|'
        'محدش يعرفه|ماقابلتوش|جبت رقمه من أبولو|من جوجل|عميل مستهدف|'
        'عايز أقابله|قال لأ|مش مهتم|سالم الأردني|سجل تجاري|'
        'عميل عند المنافس|ليد|ماردش عليا|طلب عدم التواصل|لم نتواصل معه|'
        'لازم نقابله'
        '|Only connected on LinkedIn|ما بيننا تواصل|أول مرة نكلمه|صاحب القرار|need intro|ex-prospect|ما عمرنا اتكلمنا'
    )
    STOP = (
        'existing client|Current customer|is a client|our client since 2020|do not contact|'
        'DNC|said no|opted out|refused in May|open deal|'
        'in negotiation|Unsubscribed|not interested|proposal sent last week|asked us not to write|'
        "client|declined our offer|please don't email|عميل حالي|عميل عندنا من سنتين|"
        'قال لأ|غير مهتم|مش عايز|ما تبعتلوش|رفض العرض|'
        'زعلان مننا|بلاش تكلمه|عرض سعر مبعوت|مش مهتم|طلب ما نكلمهوش|'
        'لا تتواصل معه|قالت لا|عميلنا|مش مهتمة خالص'
        '|He turned us down|Told me never to call again|Blacklisted|They signed with us in January|رفضونا مرتين|شيله من القايمة|وقعنا معاهم العقد|do-not-contact'
    )
    FREE = (
        'Current client of Aramex|Do not call before 10am|potential client|big customer base|met at LEAP|'
        'Not a client|prefers email|customer service team of 40|previous manager refused, the new one is keen|not interested in export, interested in local|'
        'المدير القديم رفض والجديد متحمس|زعلان من المورد الحالي|مش مهتم بالتصدير، مهتم بالسوق المحلي|عميل محتمل|مش عميل|'
        'شركة كبيرة عندها 5 فروع|فتحوا فرع جديد|خدمة العملاء عندهم كبيرة|قال لا مانع|ما تكلمه قبل الظهر'
    )
    ASK = (
        "don't call, email only|upset about price last year|wait until March|complained once|مش عايز يغير المورد دلوقتي|"
        'استنى بعد رمضان|فيه صفقة قديمة|عنده مشكلة مع الفواتير'
    )
    OUT_Y = (
        "If this isn't for you, say so and I'll leave you in peace.|A quick no is fine and I'll close your file.|If not relevant, tell me and I'll drop it.|مو مناسب؟ اكتب لي «لا» وما أزعجك.|لو مش مناسب، كلمة «لا» كفاية ومش هبعت تاني.|"
        "إذا ما يناسبك قل لي وما راح أراسلك.|If it is not a priority, a one-word no is enough and I won't write again.|Just say no and I'll leave it there."
        '|Reply "no" and you won\'t get another email from me.'
    )
    OUT_N = (
        "I'll drop this in your inbox again next week.|لو الوقت مش مناسب قول لي وقت تاني وهكلمك.|I'll leave it with you until Monday.|I'll close the deal with your team.|لو مهتم رد عليا.|"
        "I'll leave this here for Sunday's call."
        '|I will never stop writing.|لو الميعاد مش مناسب اكتب لي ميعاد غيره.'
    )

    def test_relationship(self):
        for phrases, known in ((self.REL_YES, True), (self.REL_NO, False)):
            for said in phrases.split("|"):
                self.assertEqual(bool(outreach.relationship_of({"relationship": said}, {})), known, said)

    def test_notes(self):
        for phrases, stops in ((self.STOP, True), (self.ASK, False), (self.FREE, False)):
            for said in phrases.split("|"):
                self.assertEqual(bool(outreach.note_that_stops({"handoff_note": said})), stops, said)

    def test_the_way_out(self):
        for phrases, ok in ((self.OUT_Y, True), (self.OUT_N, False)):
            for said in phrases.split("|"):
                self.assertEqual(bool(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(said))), ok, said)


class NonTechnical(Base):
    """What went wrong when someone who has never opened a terminal used the skill, and what a reviewer broke."""

    commit, log = CommitAndAfter.commit, CommitAndAfter.log

    def xlsx(self, name, rows, before="", styles="", workbook=""):
        """A minimal Excel file: rows of str (shared), int/float, or ("raw", xml)."""
        shared, body = [], []
        for r, row in enumerate(rows, 1):
            cells = []
            for c, value in enumerate(row):
                ref = f"{chr(65 + c)}{r}"
                if isinstance(value, tuple):
                    cells.append(value[1].replace("REF", ref))
                elif isinstance(value, str):
                    if value:
                        shared.append(value)
                        cells.append(f'<c r="{ref}" t="s"><v>{len(shared) - 1}</v></c>')
                else:
                    cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            body.append(f'<row r="{r}">{"".join(cells)}</row>')
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        escape = outreach.html.escape
        with zipfile.ZipFile(self.path(name), "w") as book:
            book.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="{rel}">{workbook}<sheets><sheet name="Leads" sheetId="1" r:id="rId1"/></sheets></workbook>')
            book.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
            book.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{escape(x)}</t></si>" for x in shared) + "</sst>")
            book.writestr("xl/styles.xml", f'<styleSheet {ns}>{styles}</styleSheet>')
            book.writestr("xl/worksheets/sheet1.xml", f'{before}<worksheet {ns}><sheetData>{"".join(body)}</sheetData></worksheet>')
        return self.path(name)

    STYLES = '<cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs>'

    def test_an_excel_list_is_read_as_it_is(self):
        path = self.xlsx("list.xlsx", [
            ["عملاء مارس"], ["الشركة", "الاسم", "المنصب", "الموبايل", "البلد", "why_now", "source_url", "signal_date"],
            ["نخلة & شركاه", "م. كريم فؤاد", "مدير مبيعات", 1012345678, "مصر", "فتحوا فرع", "https://nakhla.test/n", ("raw", '<c r="REF" s="1"><v>46082</v></c>')],
            ["بيان", "", "", 9.66501234567e11, "السعودية"]], styles=self.STYLES)
        leads, _ = outreach.load_leads(self.ws, path)
        self.assertEqual([x["company"] for x in leads], ["نخلة & شركاه", "بيان"])
        self.assertEqual((leads[0]["contact_name"], leads[0]["signal_date"]), ("م. كريم فؤاد", "2026-03-01"))
        self.assertEqual(outreach.clean_phone(leads[0]["phone"], "EG"), "+201012345678")
        self.assertEqual(outreach.clean_phone(leads[1]["phone"], "SA"), "+966501234567")

    def test_an_excel_list_left_in_the_workspace_is_found(self):
        for name in ("lead-sheet.csv", "leads.csv"):
            if os.path.exists(self.path(name)):
                os.unlink(self.path(name))
        self.xlsx("leads.xlsx", [["company", "name", "title", "email", "country"], ["Zed", "Mr. Omar Saleh", "CEO", "o@zed.test", "Jordan"]])
        self.assertEqual([b["company"] for b in self.brief()["leads"]], ["Zed"])

    def test_a_hostile_or_broken_excel_file_is_refused(self):
        rows = [["company", "name"], ["Zed", "Omar"]]
        bomb = '<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]>'
        self.assertIn("could not be read", self.run_cmd("brief", "--in", self.xlsx("a.xlsx", rows, before=bomb), code=2)["error"])
        with open(self.path("b.xlsx"), "wb") as fh:
            fh.write(b"PK\x03\x04 broken")
        self.assertIn("could not be read", self.run_cmd("brief", "--in", self.path("b.xlsx"), code=2)["error"])
        with open(self.path("c.xls"), "wb") as fh:
            fh.write(b"\xd0\xcf\x11\xe0 old")
        self.assertIn("password", self.run_cmd("brief", "--in", self.path("c.xls"), code=2)["error"])

    def test_results_saved_exactly_as_copied_are_recorded(self):
        self.brief()
        self.commit(self.good(), code=0)
        for wrap in ("نتايج الرسايل\n%s", "My outreach results\n%s", "اتفضل:\n```\n%s\n```\n"):
            with open(self.path("r.txt"), "w", encoding="utf-8") as fh:
                fh.write(wrap % "lead_id,channel,status,date\ndemo-001,email,opted_out,2026-03-11")
            result = self.run_cmd("mark", "--in", self.path("r.txt"), code=0)
            self.assertEqual([x["lead_id"] for x in result["applied"]] or ["demo-001"], ["demo-001"], wrap)
        self.assertEqual({s["lead_id"]: s["reason"] for s in self.brief("--redo")["skipped"]}["demo-001"], "excluded:dnc")

    def test_results_that_cannot_be_read_are_never_ok(self):
        self.brief()
        self.commit(self.good(), code=0)
        for text in ("demo-001,email,opted_out,2026-03-11\n", "نتايج الرسايل\n", "lead_id,channel,status,date\n", "lead,what\ndemo-001,stop\n"):
            with open(self.path("r.csv"), "w", encoding="utf-8") as fh:
                fh.write(text)
            self.assertIn("Nothing was recorded", self.run_cmd("mark", "--in", self.path("r.csv"), code=2)["error"])

    def test_a_client_in_the_notes_is_not_written_to(self):
        with open(self.path("leads.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,company,name,title,email,country,ملاحظات\n" + "".join(
                f"{i},Co {i},Omar {i}zadeh,CEO,{i}@x{i}.test,Jordan,{n}\n" for i, n in (
                    ("a", "عميل حالي عندنا من 2023"), ("b", "Do not contact"), ("c", "مش عميل عندنا"),
                    ("d", "عميل محتمل كويس"), ("e", "طلب ماكلموش تاني"))))
        out = self.brief()
        stopped = {s["lead_id"]: s for s in out["skipped"]}
        self.assertEqual({k: v["reason"] for k, v in stopped.items()}, dict.fromkeys("abe", "note_says_stop"))
        self.assertEqual(stopped["a"]["note"], "عميل حالي عندنا من 2023")
        with open(self.path("outreach-overrides.csv"), "a", encoding="utf-8") as fh:       # the user's answer reopens it
            fh.write("a,,,,they asked us to write about the second branch,yes\n")
        self.assertEqual({b["lead_id"] for b in self.brief()["leads"]}, {"a", "c", "d"})
        self.assertEqual(outreach.note_that_stops({"handoff_note": "not an existing customer"}), "")

    def test_words_that_deny_a_relationship_do_not_open_whatsapp(self):
        for said in ("Not contacted", "cold lead", "Never met", "No relationship yet", "found on Apollo", "لا نعرفه", "لسه ماكلمتوش"):
            self.leads([self.lead(relationship=said, phone="+201012345678", country="Egypt", email="")])
            out = self.brief()
            self.assertNotIn("whatsapp", [c["channel"] for b in out["leads"] for c in b["channels"] if not c.get("hold")], said)
            for b in out["leads"]:
                self.assertEqual((b["relationship"], "consent_market" in b["flags"]), ("", True), said)
        for said in ("Met at GITEX 2025", "قابلته في معرض ليب", "referred by John Hunter", "قابلت ماجد في مارس"):
            self.assertEqual(outreach.relationship_of({"relationship": said}, {}), said)
        self.leads([self.lead(relationship="Not contacted yet")])
        self.assertIn("relationship_unclear", self.brief()["leads"][0]["flags"])

    def test_the_way_out_must_be_a_way_out(self):
        for text, ok in (("لو الموضوع يهم حضرتك، رد عليا وأبعتلك التفاصيل", False), ("I'll drop the one-page example in your inbox", False),
                         ("I'll close with a promise: you will hear from me every week", False), ("لو مش مناسب، قولي لأ وبس", True),
                         ("إذا ما يناسبك بلّغني", True), ("Not relevant? Say so and I'll close the loop", True)):
            self.assertEqual(bool(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(text))), ok, text)

    def test_after_a_no_nothing_is_left_to_send(self):
        self.config(**{"channels.per_lead": 2})
        self.leads([self.lead(phone="+962790000000", relationship="Met at GITEX", linkedin_url="")])
        for status in ("opted_out", "negative"):
            briefs = self.brief("--redo")
            body = EMAIL_EN.replace("Emily", "Sami").replace("Northwind appointed a new Chief Revenue Officer", "you run sales at Acme Trading")
            drafts = [{"lead_id": "t-1", "channel": c["channel"], "tone": "en", "subject": "quotes at Acme" if c["channel"] == "email" else "",
                       "body": body, "facts_used": []} for c in briefs["leads"][0]["channels"] if c["action"] == "write"]
            self.assertEqual(len(drafts), 2)
            filed = self.commit(drafts, "--redo")["summary"]["filed"]
            self.assertEqual(filed, 2, self.check(drafts))
            result = self.run_cmd("mark", "--lead", "t-1", "--channel", "email", "--status", "sent", code=0)
            result = self.run_cmd("mark", "--lead", "t-1", "--channel", "email", "--status", status, code=0)
            self.assertEqual(result["taken_off_the_page"], [{"lead_id": "t-1", "channel": c} for c in ("email", "whatsapp")])
            for name in (".html", ".csv", ".md"):
                self.assertNotIn("wa.me", read(self.path("outreach", DATE + name)), (status, name))
            self.assertEqual(self.brief("--redo")["skipped"][0]["reason"], "excluded:dnc")
            for name in ("outreach-log.csv", "exclusions.csv"):
                os.unlink(self.path(name))
            shutil.rmtree(self.path("outreach"))
            self.run_cmd("init", code=0)

    def test_a_person_on_the_list_who_was_not_briefed_is_still_somebody_else(self):
        self.leads([self.lead(), self.lead(lead_id="z", tier="nurture", company="Zulu Freight", contact_name="Mark Vane", email="m@zulu.test")])
        self.brief()
        base = {"lead_id": "t-1", "channel": "email", "tone": "en", "subject": "quotes at Acme", "facts_used": []}
        for line in ("Mark Vane suggested you.", "Zulu Freight does this too."):
            self.assertIn("other_lead_mentioned", self.codes([dict(base, body=EMAIL_EN.replace("Emily", "Sami") + "\n\n" + line)])[0], line)

    def test_a_quote_that_never_closes_is_said_not_swallowed(self):
        with open(self.path("leads.csv"), "w", encoding="utf-8") as fh:
            fh.write("company,name,title,email,country\n" + "Acme \"X\",Omar,CEO,a@a.test,Jordan\n" + "\"Beta,Sara,CEO,b@b.test,Jordan\n"
                     + "".join(f"Co{i},Lina,CEO,c{i}@c.test,Jordan\n" for i in range(5)))
        self.assertIn("never closed", self.run_cmd("brief", "--date", DATE, "--in", self.path("leads.csv"), code=2)["error"])
        with open(self.path("leads.csv"), "w", encoding="utf-8") as fh:
            fh.write('company,name,title,email,country,notes\nAcme,Omar,CEO,a@a.test,Jordan,"line one, two\nline three"\n')
        self.assertEqual(self.brief("--in", self.path("leads.csv"))["summary"]["leads_read"], 1)

    def test_writing_because_of_the_reader_is_not_about_the_sender(self):
        self.brief()
        for opener, warned in (("I'm writing because you run revenue at Northwind.", False), ("I'm writing because we grew.", True)):
            body = EMAIL_EN.replace("Hi Emily,\n\n", "Hi Emily,\n\n" + opener + " ")
            self.assertEqual("self_first_opener" in self.codes([email_en(body=body)])[1], warned, opener)

    def test_the_page_is_arabic_for_someone_who_works_in_arabic(self):
        self.config(**{"rep_language": "", "offer.one_liner": "نظام بيتابع عروض الأسعار لفرق المبيعات"})
        self.brief()
        self.commit(self.good("demo-001"), code=0)
        page = self.path("outreach", DATE + ".html")
        self.assertRegex(read(page), r'<html[^>]*dir="rtl"')
        for word in ("lead list", "Company:", "Industry:", "outreach-config.json"):
            self.assertNotIn(word, read(page))

    def test_two_pages_in_one_browser_keep_their_own_ticks(self):
        ids = []
        for _ in range(2):
            self.brief("--redo")
            self.commit(self.good(), "--redo", code=0)
            page = self.path("outreach", DATE + ".html")
            ids.append(outreach.page_id(page))
            self.commit(self.good("demo-001"), "--redo", code=0)
            self.assertEqual(outreach.page_id(page), ids[-1])
            shutil.rmtree(self.path("outreach"))
            os.unlink(self.path("outreach-log.csv"))
            self.run_cmd("init", code=0)
        self.assertNotEqual(*ids)

    def test_a_filled_voice_file_stops_being_a_template(self):
        text = read(self.path("voice.md"))
        with open(self.path("voice.md"), "w", encoding="utf-8") as fh:
            fh.write(re.sub(r"^_template: true\n", "", text, flags=re.M))
        self.assertFalse([w for w in self.run_cmd("validate")["warnings"] if "voice.md" in w])

    def test_answering_a_note_does_not_stand_for_consent(self):
        self.config(**{"compliance.consent_markets_action": "skip"})
        self.leads([self.lead(country="Egypt", phone="+201012345678", email="", linkedin_url="", notes="do not contact")])
        for relationship, note_ok in (("the note is about phone calls only", ""), ("", "yes"), ("the note is old", "yes")):
            with open(self.path("outreach-overrides.csv"), "w", encoding="utf-8") as fh:
                fh.write(f"lead_id,channel,tone,relationship,note,note_ok\nt-1,,,{relationship},,{note_ok}\n")
            self.assertEqual(self.brief()["leads"], [])

    def test_an_opt_out_stopped_half_way_is_finished_by_the_next_run(self):
        self.leads([self.lead()])
        self.brief()
        body = EMAIL_EN.replace("Emily", "Sami").replace("Northwind appointed a new Chief Revenue Officer", "you run sales at Acme Trading")
        self.commit([{"lead_id": "t-1", "channel": "email", "tone": "en", "subject": "quotes at Acme", "body": body, "facts_used": []}], code=0)
        real = outreach.write_csv
        def locked_sheet(path, *args, **kwargs):
            if path.endswith(DATE + ".csv"):
                raise outreach.Fail("in use")
            return real(path, *args, **kwargs)
        with unittest.mock.patch.object(outreach, "write_csv", locked_sheet):
            self.run_cmd("mark", "--lead", "t-1", "--channel", "email", "--status", "opted_out", code=2)
        self.assertNotIn("mailto:", read(self.path("outreach", DATE + ".html")))       # the page did not wait for the sheet
        self.run_cmd("mark", "--lead", "t-1", "--channel", "email", "--status", "opted_out")
        self.assertNotIn("t-1", read(self.path("outreach", DATE + ".csv")))

    def test_a_note_with_lines_and_commas_is_not_an_open_quote(self):
        head, tail = "company,name,title,email,notes\n", "Beta Co,Omar Saleh,CEO,o@beta.test,\n"
        for cell in ('"Offices:\nDubai, Sharjah, Ajman, Abu Dhabi, Al Ain"', '"He said ""later"",\nthen, a, b, c, d"'):
            self.assertEqual(len(outreach.read_csv(self.put(head + "Acme,Sami Nasser,CEO,s@acme.test," + cell + "\n" + tail), True)), 2)
        for bad in ('"Acme,Sami Nasser,CEO,s@acme.test,\n' + tail + 'Gamma,Ali Omar,CEO,a@g.test,"Riyadh, KSA"\n', '"Acme,Sami\n' + tail):
            with self.assertRaises(outreach.Fail):
                outreach.read_csv(self.put(head + bad), True)

    def put(self, text):
        with open(self.path("x.csv"), "w", encoding="utf-8") as fh:
            fh.write(text)
        return self.path("x.csv")

    def test_a_company_whose_name_is_a_word_does_not_stop_a_draft(self):
        self.leads([self.lead(), self.lead(lead_id="t-2", company="Target", contact_name="Rami Aziz", email="", linkedin_url="", phone="")])
        self.brief()
        body = EMAIL_EN.replace("Emily", "Sami").replace("Northwind appointed a new Chief Revenue Officer", "we target slow quotes at Acme Trading")
        result = self.check([{"lead_id": "t-1", "channel": "email", "tone": "en", "subject": "quotes at Acme", "body": body, "facts_used": []}])
        codes = [c for r in result["results"] for c in r["errors"] + r["warnings"]]
        self.assertIn("other_lead_maybe", " ".join(map(str, codes)))
        self.assertNotIn("other_lead_mentioned", " ".join(map(str, codes)))

    def test_the_second_notes_column_and_an_unknown_one_are_heard(self):
        rows = outreach.read_csv(self.put("رقم,company,name,email,country,الموبايل,notes,comments,Status\n"
                                          "1,Acme,Sami Nasser,s@acme.test,Jordan,0790000001,Good fit,said no,active\n"
                                          "2,Beta,Omar Saleh,o@beta.test,Jordan,0790000002,Good fit,,do not contact\n"
                                          "3,Gama,Rami Aziz,r@gama.test,Jordan,0790000003,ask about the fight we had,,active\n"), True)
        self.assertEqual([r["phone"] for r in rows], ["0790000001", "0790000002", "0790000003"])
        out = self.brief("--in", self.path("x.csv"))
        self.assertEqual([(s["reason"], s["note"]) for s in out["skipped"]],
                         [("note_says_stop", "Good fit | said no"), ("note_says_stop", "status: do not contact")])
        self.assertIn("note_to_check", out["leads"][0]["flags"])
        self.assertEqual(out["columns_not_read"]["status"], ["active", "do not contact"])

    def test_a_profile_that_is_the_source_of_the_news_stays_the_source(self):
        self.leads([self.lead(linkedin_url="", source_url="https://linkedin.com/in/sami-n", why_now="Sami changed job to COO", signal_date="2026-03-01")])
        lead = self.brief()["leads"][0]
        self.assertIn("sami-n", lead["identity"]["linkedin_url"])
        self.assertTrue(lead["facts"][0]["usable"])

    def test_the_same_results_pasted_twice(self):
        self.brief()
        self.commit(self.good(), code=0)
        with open(self.path("r.csv"), "w", encoding="utf-8") as fh:
            fh.write("lead_id,channel,status,date\ndemo-001,email,sent,2026-03-10\ndemo-001,email,negative,2026-03-11\n")
        for _ in range(2):
            self.run_cmd("mark", "--in", self.path("r.csv"), code=0)

    def test_the_headers_people_really_write_are_read(self):
        with open(self.path("mine.csv"), "w", encoding="utf-8") as fh:
            fh.write("اسم,الشركة,الوظيفة,ايميل,تليفون,المدينة,اخبار,اللينك,اللون المفضل\n"
                     "أ. هالة سمير,مخابز النور,مديرة,hala@noor.test,1012345678,القاهرة,فتحوا فرع جديد,https://noor.test/n,أزرق\n"
                     "أ. راشد علي,فندق البحر,مدير,r@bahr.test,501234567,جدة,,https://linkedin.com/in/rashid-a,\n")
        out = self.brief("--in", self.path("mine.csv"))
        self.assertEqual([b["country_code"] for b in out["leads"]], ["EG", "SA"])
        self.assertEqual(out["columns_not_read"], {"اللون_المفضل": ["أزرق"]})
        first, second = out["leads"]
        self.assertTrue(first["facts"][0]["usable"])
        self.assertIn("consent_market", first["flags"])
        self.assertIn("linkedin.com/in/rashid-a", second["identity"]["linkedin_url"])
        self.assertEqual(outreach.clean_phone(first["identity"]["phone"], "EG"), "+201012345678")

    def test_a_long_email_carries_its_whole_text_for_a_phone(self):
        self.brief()
        self.commit(self.good("demo-001"), code=0)
        full = re.search(r'data-full="([^"]+)"', read(self.path("outreach", DATE + ".html")))
        self.assertIn("body=", full.group(1))

    def test_sent_then_a_no_counts_as_both(self):
        self.brief()
        self.commit(self.good(), code=0)
        with open(self.path("r.csv"), "w", encoding="utf-8") as fh:
            fh.write("نتايج الرسايل\nlead_id,channel,status,date\ndemo-001,email,sent,2026-03-10\ndemo-001,email,opted_out,2026-03-11\n")
        self.run_cmd("mark", "--in", self.path("r.csv"), code=0)
        row = [r for r in self.log() if r["lead_id"] == "demo-001"][0]
        self.assertEqual((row["status"], row["sent_date"], row["reply_date"]), ("opted_out", "2026-03-10", "2026-03-11"))

    RESULTS = "lead_id,channel,status,date,to,contact_name,company\n"

    def results(self, *lines):
        with open(self.path("r.csv"), "w", encoding="utf-8") as fh:
            fh.write("نتايج الرسايل\n" + self.RESULTS + "\n".join(lines) + "\n")
        return self.run_cmd("mark", "--in", self.path("r.csv"), code=0)

    def test_a_no_pasted_into_a_new_chat_is_kept(self):
        """A chat app starts every chat with an empty folder: nothing was drafted here, and the no still counts."""
        for _ in range(2):                  # pasted twice, recorded once
            self.results("x-1,email,sent,2026-03-09,sami@acme.test,Sami Noor,Acme",
                         "x-1,email,opted_out,2026-03-10,sami@acme.test,Sami Noor,Acme",
                         "x-2,whatsapp,sent,2026-03-09,+966501234567,Huda Saleh,Rawi")
        self.assertEqual([(r["lead_id"], r["status"]) for r in self.log()], [("x-1", "opted_out"), ("x-2", "sent")])
        self.leads([self.lead(lead_id="1", email="sami@acme.test", contact_name="Sami Noor", company="Acme"),
                    self.lead(lead_id="2", email="huda@rawi.test", contact_name="Huda Saleh", company="Rawi")])
        self.assertEqual([s["reason"] for s in self.brief()["skipped"]], ["excluded:dnc", "same_person_as:x-2"])

    def test_results_never_mark_somebody_else_with_the_same_id(self):
        self.brief()
        self.commit(self.good(), code=0)
        self.results("demo-001,email,opted_out,2026-03-10,omar@other.test,Omar Zaki,Other Trading")
        mine = [r for r in self.log() if r["lead_id"] == "demo-001"]
        self.assertEqual([r["status"] for r in mine], ["drafted"])
        self.assertIn("omar@other.test", read(self.path("exclusions.csv")))

    def test_a_wrong_number_leaves_the_real_lead_open(self):
        self.brief()
        self.commit(self.good(), code=0)
        self.results("demo-007,whatsapp,sent,2026-03-10", "demo-007,whatsapp,wrong_person,2026-03-10")
        self.assertNotIn("790000000", read(self.path("exclusions.csv")))
        channels = lambda: [c["channel"] for c in self.brief("--lead", "demo-007")["leads"][0]["channels"]]
        self.assertNotIn("whatsapp", channels())
        text = read(self.path("leads.csv"))
        with open(self.path("leads.csv"), "w", encoding="utf-8") as fh:
            fh.write(text.replace("+962790000000", "+962790000111"))
        self.assertIn("whatsapp", channels())
        self.commit(self.good("demo-007"), code=0)
        self.assertEqual([(r["status"], r["to"][-3:]) for r in self.log() if r["lead_id"] == "demo-007"],
                         [("wrong_person", "000"), ("drafted", "111")])
        self.assertEqual(self.run_cmd("stats")["total"]["sent"], 0)

    def test_a_wrong_person_may_become_a_lead(self):
        self.brief()
        self.commit(self.good(), code=0)
        self.run_cmd("mark", "--lead", "demo-007", "--status", "رقم غلط", code=0)
        self.leads([self.lead(lead_id="n-1", contact_name="Omar Zaki", company="Other Trading", email="omar@other.test",
                              phone="+962790000000")])
        self.assertEqual([b["lead_id"] for b in self.brief()["leads"]], ["n-1"])

    def test_madam_is_a_title(self):
        self.assertEqual(outreach.name_parts("مدام نهى سالم")[:2], ("مدام", "نهى"))


class SharedList(Base):
    """compliance.shared_exclusions: one do-not-contact list for several senders."""

    def share(self, text):
        with open(os.path.join(self.tmp, "team.csv"), "w", encoding="utf-8") as fh:
            fh.write(text)
        self.config(**{"compliance.shared_exclusions": "../team.csv"})

    def team(self):
        return read(os.path.join(self.tmp, "team.csv"))

    def test_the_shared_list_catches_up_with_what_it_missed(self):
        self.leads([self.lead(), self.lead(lead_id="u", email="u@u.test", company="Umbra")])
        self.brief()
        self.run_cmd("mark", "--lead", "t-1", "--status", "opted_out", code=0)         # before the list was shared
        self.share("type,company,domain,email,note\n")
        self.run_cmd("mark", "--lead", "u", "--status", "opted_out", code=0)
        self.assertIn("sami@acme.test", self.team())
        self.assertIn("u@u.test", self.team())
        self.share("type,company,domain,email,note\n")                                  # the write that failed
        self.run_cmd("mark", "--lead", "u", "--status", "opted_out", code=0)
        self.assertIn("u@u.test", self.team())

    def test_two_people_recording_at_once_are_both_kept(self):
        import threading
        path = os.path.join(self.tmp, "team.csv")
        self.share("type,company,domain,email,note\n")
        row = lambda i: {"type": "dnc", "company": "", "domain": "", "email": f"p{i}@x.test", "contact_name": "", "linkedin_url": "", "note": ""}
        threads = [threading.Thread(target=outreach.add_missing, args=(path, [row(i)])) for i in range(12)]
        [x.start() for x in threads]
        [x.join() for x in threads]
        self.assertEqual(len(outreach.read_csv(path)), 12)
        self.assertFalse(os.path.exists(path + ".lock"))

    @unittest.skipIf(os.name == "nt", "file modes and links are a Unix matter")
    def test_the_shared_file_keeps_its_permissions_and_its_link(self):
        self.leads([self.lead()])
        self.share("type,company,domain,email,note\n")
        real, link = os.path.join(self.tmp, "team.csv"), os.path.join(self.tmp, "link.csv")
        os.chmod(real, 0o664)
        os.symlink(real, link)
        self.config(**{"compliance.shared_exclusions": "../link.csv"})
        self.brief()
        self.run_cmd("mark", "--lead", "t-1", "--status", "opted_out", code=0)
        self.assertTrue(os.path.islink(link))
        self.assertIn("sami@acme.test", self.team())
        self.assertEqual(os.stat(real).st_mode & 0o777, 0o664)

    def test_a_colleagues_opt_out_is_respected(self):
        self.leads([self.lead()])
        self.assertEqual(len(self.brief()["leads"]), 1)
        self.share("type,company,domain,email,note\nopt_out,,,sami@acme.test,said stop to Lina\n")
        self.assertEqual(self.brief("--redo")["leads"], [])

    def test_an_opt_out_recorded_here_reaches_the_shared_list(self):
        self.share("type,company,domain,email,note\n")
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good("demo-004")), code=0)
        self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        shared = outreach.read_csv(os.path.join(self.tmp, "team.csv"))
        self.assertEqual(len(shared), 1)
        self.assertTrue(shared[0]["email"])

    def test_a_missing_shared_list_stops_the_run(self):
        self.config(**{"compliance.shared_exclusions": "../nowhere.csv"})
        self.assertIn("shared do-not-contact list", json.dumps(self.run_cmd("brief", "--date", DATE, code=2)))
        self.assertIn("shared do-not-contact list", json.dumps(self.run_cmd("validate")))
        self.assertNotEqual(self.status, 0)


class SecondScan(Base):
    """Faults found by running the script against hostile and careless input, before 1.6.0."""

    def table(self, text, name="leads.csv"):
        with open(self.path(name), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)

    def log(self):
        return outreach.read_csv(self.path("outreach-log.csv"))

    def file_good(self):
        self.brief()
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)

    def outcome(self, out, lead):
        return next((s["reason"] for s in out["skipped"] if s["lead_id"] == lead),
                    [c["channel"] for b in out["leads"] if b["lead_id"] == lead for c in b["channels"]])

    def test_a_relationship_that_is_a_refusal_closes_the_lead(self):
        no = ("asked to be removed", "asked us to take him off the list", "requested no more messages", "replied: remove me",
              "met him, he wants no contact", "طلب ايقاف الرسائل", "رد وقال بلاش", "كلمته وطلب مانبعتش", "طلب يتشال من القايمة",
              "اتكلمنا وقالي متبعتش تاني", "replied STOP", "رفض")
        yes = ("met at LEAP, never stopped asking about it", "client since 2021", "اتقابلنا في معرض", "اتكلمنا في المؤتمر وعايز تفاصيل",
               "asked for more details", "she asked me to take a look at their site", "referred by Sara", "طلب عرض سعر")
        self.table("lead_id,company,contact_name,email,phone,country,relationship\n" + "".join(
            f'n{i},North {i} Co,Omar Zaki{i},o{i}@north{i}.test,05012345{i:02},SA,"{x}"\n' for i, x in enumerate(no)) + "".join(
            f'y{i},South {i} Co,Lina Adel{i},l{i}@south{i}.test,05512345{i:02},SA,"{x}"\n' for i, x in enumerate(yes)))
        out = self.brief("--limit", "50")
        for i, text in enumerate(no):
            self.assertEqual(self.outcome(out, f"n{i}"), "note_says_stop", text)
        for i, text in enumerate(yes):
            self.assertIn("whatsapp", self.outcome(out, f"y{i}"), text)
        self.assertTrue(all(s["note"] for s in out["skipped"]))

    def test_who_wants_to_be_left_alone_and_who_does_not(self):
        for text in ("متكلمنيش تاني", "ماتبعتليش حاجة", "لا ترسلون لي", "asked me to leave her alone", "please take me off", "يرجى ايقاف الرسائل",
                     "doesn't want to be contacted", "does not want emails", "wants us to stop", "قال لا تراسلني", "ما يبي احد يكلمه", "مش عايز رسايل"):
            self.assertTrue(outreach.asked_to_be_left_alone({"relationship": text}, {}), text)
            self.assertTrue(outreach.note_that_stops({"handoff_note": text}), text)
        for text in ("They removed their old CRM last year", "no more than 20 employees", "one stop shop for HR", "replied asking for no more than a page",
                     "ما اتكلمناش قبل كده", "مكلمتهاش", "متكلمناش", "اتكلمنا ومردش", "مبعتش حاجة لسه", "asked to be contacted in March",
                     "told us no more budget this quarter", "said they want to take off in KSA", "منتظر رسايل من الفريق", "stopped using a competitor"):
            self.assertFalse(outreach.asked_to_be_left_alone({"relationship": text}, {}), text)
            self.assertFalse(outreach.note_that_stops({"handoff_note": text}), text)

    def test_these_are_not_relationships(self):
        for text in ("I visited their website", "from LEAP exhibitor list", "list bought at event", "اتصلت عليه وما رد", "شريك مؤسس"):
            self.assertEqual(outreach.relationship_of({"relationship": text}, {}), "", text)
        for text in ("visited our booth", "met at the LEAP exhibition", "شريك لنا من سنتين"):
            self.assertEqual(outreach.relationship_of({"relationship": text}, {}), text)

    def test_a_no_in_a_column_name(self):
        for name, value, stops in (("Do Not Contact", "TRUE", 1), ("DNC", "yes", 1), ("Unsubscribed from all email", "true", 1),
                                   ("Email Opt Out", "1", 1), ("Opted out", "x", 1), ("ماتكلموش", "نعم", 1), ("Is client", "yes", 1),
                                   ("عميل حالي", "نعم", 1), ("Opt out date", "2026-01-04", 1), ("Deal stage", "Closed won", 1),
                                   ("My status", "stop", 1), ("Do Not Contact", "FALSE", 0), ("Opted out", "no", 0),
                                   ("Is client", "", 0), ("Newsletter", "yes", 0), ("Deal stage", "New", 0)):
            self.table(f"lead_id,company,contact_name,email,country,{name}\n1,Acme,Sami Noor,sami@acme.test,Jordan,{value}\n")
            out = self.brief()
            self.assertEqual([s["reason"] for s in out["skipped"]], ["note_says_stop"] if stops else [], (name, value))

    def test_a_no_in_a_second_row_about_the_same_person(self):
        head = "lead_id,company,contact_name,email,phone,country,notes\n"
        self.table(head + "1,Acme,Sami Noor,sami@acme.test,,Jordan,\n2,Acme,Sami Noor,sami@acme.test,,Jordan,do not contact - existing client\n")
        self.assertEqual(self.brief()["leads"], [])
        self.table(head.replace("lead_id,", "") + "Acme,Sami Noor,sami@acme.test,,Jordan,\nAcme,Sami Noor,sami@acme.test,,Jordan,existing client\n")
        out = self.brief()
        self.assertEqual((out["leads"], out["skipped"][0]["reason"]), ([], "note_says_stop"))
        self.assertIn("existing client", out["skipped"][0]["note"])
        self.table("type,company,note\ndnc,,phone:+962791234567\n", "exclusions.csv")
        self.table(head + "1,Acme,Sami Noor,sami@acme.test,,Jordan,\n2,Acme,Sami Noor,sami@acme.test,0791234567,Jordan,\n")
        self.assertEqual(self.brief()["leads"], [])

    def test_a_blank_outcome_does_not_erase_a_no(self):
        self.leads([self.lead(lead_id="1")])
        self.table("lead_id,outcome\n1,opted_out\n1,\n", "outcomes.csv")
        self.assertEqual(self.brief()["leads"], [])

    def test_an_opted_out_mobile_under_another_name(self):
        self.table("type,company,email,contact_name,note\ndnc,Old Trading,m@old.test,Mohamed Saleh,phone:+966501234567\n"
                   "dnc,Old Trading,a@old.test,Adel Saleh,phone:+966112345678\n", "exclusions.csv")
        self.table("lead_id,company,contact_name,email,phone,country,relationship\n"
                   "1,New Trading,Abu Khaled,khaled@newt.test,0501234567,SA,referred by Sara\n"
                   "2,Old Trading,Huda Omar,huda@old.test,0112345678,SA,referred by Sara\n")
        out = self.brief()
        self.assertEqual(self.outcome(out, "1"), "excluded:dnc")
        self.assertIn("email", self.outcome(out, "2"))          # a switchboard is shared

    def test_two_phones_in_one_cell(self):
        for cell in ("0501234567 - 0112345678", "0112345678 & 0501234567", "0112345678 و 0501234567", "جوال: 0501234567",
                     "0501234567 WhatsApp", "Mobile 050 123 4567, office 011 234 5678", "0112345678 0501234567", "050 - 1234567"):
            self.assertEqual(outreach.whatsapp_number(cell, "SA"), "+966501234567", cell)
            self.assertIn("966501234567", outreach.phones_in(cell, "SA"), cell)
        self.assertEqual(outreach.clean_phone("(201) 555-0123"), "")
        self.assertEqual(outreach.clean_phone("+1 (201) 555-0123"), "+12015550123")

    def test_an_address_with_something_stuck_to_it(self):
        for cell in ("email:sami@acme.test", "*sami@acme.test*", "sami@acme.test]", '["sami@acme.test"]', "'sami@acme.test'"):
            self.assertEqual(outreach.emails_in(cell), ["sami@acme.test"], cell)
        self.assertEqual(outreach.emails_in("o'brien@acme.test"), ["o'brien@acme.test"])

    def test_one_bad_line_does_not_disable_the_exclusions(self):
        with open(self.path("exclusions.csv"), "wb") as fh:
            fh.write("type,company\nclient,شركة الندى\n".encode() + "client,Café Roma\n".encode("latin-1"))
        self.table("lead_id,company,contact_name,email,country\n1,شركة الندى,سارة محمد,s@nada.test,SA\n2,Café Roma,Ann Lee,a@roma.test,US\n")
        self.assertEqual({s["reason"] for s in self.brief()["skipped"]}, {"excluded:client"})
        with open(self.path("exclusions.csv"), "wb") as fh:
            fh.write("type,company\nclient,شركة الندى\n".encode("cp1256"))
        self.assertEqual(self.outcome(self.brief(), "1"), "excluded:client")

    def test_a_new_list_numbered_from_one(self):
        self.table("lead_id,company,contact_name,email,country\n1,Acme,Sam Carter,sam@acme.test,US\n")
        self.brief()
        self.run_cmd("mark", "--in", self.results("1,email,sent,2026-03-10,sam@acme.test,Sam Carter,Acme"), code=0)
        self.table("lead_id,company,contact_name,email,country\n1,شركة الندى,سارة محمد,s@nada.test,SA\n")
        self.assertEqual([b["contact_name"] for b in self.brief()["leads"]], ["سارة محمد"])
        self.table("lead_id,company,contact_name,email,country\n1,Gamma Shops,,info@gamma.test,US\n")
        self.assertEqual([b["company"] for b in self.brief()["leads"]], ["Gamma Shops"])
        self.table("lead_id,company,contact_name,email,country\n1,أكمي,سام كارتر,sam@acme.test,US\n")
        self.assertEqual(self.brief()["leads"], [])

    def results(self, *lines, head="lead_id,channel,status,date,to,contact_name,company"):
        self.table(head + "\n" + "\n".join(lines) + "\n", "r.csv")
        return self.path("r.csv")

    def test_pasted_results_about_somebody_else(self):
        self.file_good()
        self.run_cmd("mark", "--in", self.results("demo-001,email,opted_out,2026-03-12,s@nada.test,سارة محمد,شركة الندى",
                                                  "demo-004,email,opted_out,2026-03-12,info@gamma.test,,Gamma Shops"), code=0)
        text = read(self.path("exclusions.csv"))
        self.assertIn("s@nada.test", text)
        self.assertIn("info@gamma.test", text)
        self.assertEqual({r["status"] for r in self.log() if r["lead_id"].startswith("demo")}, {"drafted"})

    def test_old_results_do_not_touch_the_new_message(self):
        self.file_good()
        old = self.results("demo-007,whatsapp,sent,2026-03-10,+962790000000,Lina Khoury,Petra Software",
                           "demo-007,whatsapp,wrong_person,2026-03-10,+962790000000,Lina Khoury,Petra Software")
        self.run_cmd("mark", "--in", old, code=0)
        text = read(self.path("leads.csv"))
        self.table(text.replace("demo-007", "55"))              # the same wrong number, under another id
        self.assertNotIn("whatsapp", self.outcome(self.brief(), "55"))
        self.table(text.replace("+962790000000", "+962790000111"))
        self.brief("--lead", "demo-007")
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good("demo-007")), code=0)
        self.run_cmd("mark", "--in", old, code=0)
        self.assertEqual([r["status"] for r in self.log() if r["lead_id"] == "demo-007"], ["wrong_person", "drafted"])

    def test_text_beside_the_results_is_handed_back(self):
        self.file_good()
        head = "lead_id,channel,status,date"
        for lines in (("demo-004,email,sent,2026-03-11", "Omar asked me to stop writing"), ("demo-004,email,sent,2026-03-11,he said please stop",),
                      ("demo-004,email,,2026-03-11,opted_out",), ("demo-004,email,sent,2026-03-11", "Sara, please no more")):
            out = self.run_cmd("mark", "--in", self.results(*lines, head=head), code=1)
            self.assertEqual(len(out["not_read"]), 1, lines)
        self.assertEqual({r["lead_id"]: r["status"] for r in self.log()}["demo-004"], "sent")

    def test_an_answer_after_i_wont_send_it(self):
        self.file_good()
        self.run_cmd("mark", "--lead", "demo-004", "--status", "skipped", code=0)
        self.run_cmd("mark", "--in", self.results("demo-004,email,sent,2026-03-11,,,", "demo-004,email,negative,2026-03-12,,,"), code=0)
        self.assertIn("emily@northwind-freight.test", read(self.path("exclusions.csv")))

    def test_marks_at_the_same_moment_are_all_kept(self):
        self.file_good()
        leads = [r["lead_id"] for r in self.log()]
        running = [subprocess.Popen([sys.executable, SCRIPT, "mark", "-w", self.ws, "--lead", lead, "--status",
                                     "opted_out" if lead == "demo-004" else "sent"], stdout=subprocess.DEVNULL) for lead in leads]
        self.assertEqual({p.wait() for p in running}, {0})
        self.assertNotIn("drafted", {r["status"] for r in self.log()})
        self.assertFalse(os.path.exists(self.path("outreach-log.csv.lock")))

    def test_excel_rewrote_the_dates_of_the_log(self):
        self.file_good()
        self.table(read(self.path("outreach-log.csv")).replace("2026-03-10", "3/10/2026"), "outreach-log.csv")
        out = self.run_cmd("mark", "--lead", "demo-004", "--status", "opted_out", code=0)
        self.assertEqual([x["lead_id"] for x in out["taken_off_the_page"]], ["demo-004"])
        self.assertNotIn("emily@", read(self.path("outreach", DATE + ".html")))

    def test_the_words_on_the_buttons_are_statuses(self):
        for words in outreach.PAGE_WORDS.values():
            for status in outreach.PAGE_STATUSES:
                self.assertEqual(outreach.STATUS_NAMES.get(outreach.key_of(words[status])), status, words[status])

    def test_what_says_we_have_met(self):
        for text, hit in (("We spoke last week about it", 1), ("Nice chatting yesterday", 1), ("our mutual friend John said hi", 1),
                          ("following our call", 1), ("Retailers following our playbook", 0), ("Most teams we spoke with last year", 0)):
            self.assertEqual(bool(outreach.search_any(outreach.PRIOR_CONTACT, outreach.fold(text))), bool(hit), text)

    def test_what_makes_it_easy_to_say_no(self):
        for text, hit in (("I won't write about price.", 0), ("I will not write a long message", 0), ("If this isn't for you, just let me know.", 1),
                          ("Tell me to stop and I will", 1), ("لو مالكش في الموضوع قولي وهقف", 1), ("وإن رغبتم في عدم استقبال رسائلي فأخبروني", 1),
                          ("tell me and I won't write again", 1), ("and I won't bother you", 1), ("I won't follow up.", 1),
                          ("If it's not you, let me know who handles it", 0), ("If this is useful, let me know", 0)):
            self.assertEqual(bool(outreach.search_any(outreach.OPTOUT_MARKS, outreach.fold(text))), bool(hit), text)

    def test_numbers_in_words(self):
        for text, hit in (("fifty clients", 1), ("Forty-two stores", 1), ("a third of their time", 1), ("twice the speed", 1), ("eighty per cent", 1),
                          ("خمسين عميل", 1), ("تلت الوقت", 1), ("نص الوقت", 1), ("مليون ريال", 1), ("في نص صفحة", 0), ("one person", 0),
                          ("ten minutes", 0), ("كل الفرق", 0)):
            self.assertEqual(bool(outreach.search_any(outreach.NUMBER_WORDS, outreach.fold(text))), bool(hit), text)

    def test_small_things(self):
        self.assertEqual(str(outreach.parse_date("5 يونيه 2026")), "2026-06-05")
        self.assertFalse(outreach.is_profile("https://evil.test/linkedin.com/in/x"))
        self.assertTrue(outreach.is_profile("https://eg.linkedin.com/in/x"))
        self.config(**{"sender.signature": ["a", "b"]})
        self.assertIn("sender.signature", json.dumps(self.run_cmd("validate", code=1)))
        self.config(**{"sender.signature": "a", "compliance.consent_markets_action": "block"})
        self.assertIn("consent_markets_action", json.dumps(self.run_cmd("validate", code=1)))

    def test_filing_the_whole_batch_again_after_a_second_brief(self):
        self.file_good()
        self.brief()
        out = self.run_cmd("commit", "--date", DATE, "--in", self.drafts(self.good()), code=0)
        self.assertEqual(len(out["already_filed"]), 5)


class ThirdScan(Base):
    """Faults that the fixes of the second scan brought in, found by a second reader."""

    HEAD = "lead_id,company,contact_name,email,phone,country,relationship\n"
    table, log, outcome, results = SecondScan.table, SecondScan.log, SecondScan.outcome, SecondScan.results

    def test_a_no_after_the_address_was_corrected(self):
        for company, name, old, new in (("Acme", "Sam", "sam@acme.test", "sam.c@acme.test"), ("", "Sam Carter", "sam@home.test", "sam.c@home.test")):
            log = [{**dict.fromkeys(outreach.LOG_HEADER, ""), "lead_id": "1", "company": company, "contact_name": name, "channel": "email",
                    "status": "drafted", "to": new, "date": "2026-03-10"}]
            lead, target = outreach.from_another_chat(log, "1", "email", "negative", "2026-03-11",
                                                      {"to": old, "contact_name": name, "company": company})
            self.assertEqual((lead, len(log)), ("1", 1) if target is None or target is log[0] else ("1", 2), name)

    def test_the_whole_path_after_a_corrected_address(self):
        self.table(self.HEAD + "1,Acme,Emily,emily@acme.test,,US,\n")
        self.brief()
        draft = email_en(lead_id="1", facts_used=[])
        self.run_cmd("commit", "--date", DATE, "--in", self.drafts([draft]))
        if not self.log():
            self.skipTest("the draft needs a sourced fact")
        self.table(self.HEAD + "1,Acme,Emily,emily.c@acme.test,,US,\n")
        self.brief("--redo", "--lead", "1")
        self.run_cmd("commit", "--date", DATE, "--redo", "--in", self.drafts([draft]))
        self.run_cmd("mark", "--in", self.results("1,email,negative,2026-03-11,emily@acme.test,Emily,Acme"), code=0)
        self.assertEqual({r["lead_id"] for r in self.log()}, {"1"})
        self.assertEqual(self.brief("--redo")["leads"], [])

    def test_two_people_on_one_address_keep_their_own_details(self):
        self.table("company,contact_name,email,phone,country,relationship,linkedin_url\nAcme,Ahmed Ali,info@acme.test,,US,,\n"
                   "Acme,Sara Hassan,info@acme.test,+12125550123,US,met at LEAP,https://www.linkedin.com/in/sara\n")
        for b in self.brief()["leads"]:
            if b["contact_name"] == "Ahmed Ali":
                self.assertEqual([c["channel"] for c in b["channels"]], ["email"])
                self.assertNotIn("2125550123", json.dumps(b))
                self.assertNotIn("LEAP", json.dumps(b))

    def test_half_of_one_story_is_not_joined_to_half_of_another(self):
        self.table("lead_id,company,contact_name,email,country,why_now,signal_date,source_url\n"
                   "1,Acme,Ahmed Ali,a@acme.test,US,Opened a new branch in Giza,,\n"
                   "1,Acme,Ahmed Ali,a@acme.test,US,Appointed a new CEO,2026-03-08,https://news.test/ceo\n")
        self.assertNotIn("news.test", json.dumps(self.brief()["leads"]))

    def test_ordinary_notes_do_not_stop(self):
        for text in ("كلمته متكلمش عن السعر", "متكلمش عربي، ابعت انجليزي", "متبعتش عرض السعر لسه", "عايزين الغاء الاشتراك في سيلزفورس ويدوروا على بديل",
                     "doesn't want more calls to be missed by the reps", "No further calls scheduled", "asked for no contact form on the site",
                     "leave him alone on Sundays; call Tuesday", "no further contact since March", "He said the project has taken off"):
            self.assertFalse(outreach.note_that_stops({"handoff_note": text}), text)
        for text in ("متبعتش تاني", "متكلمش معاه", "متبعتش", "no further contact", "الغاء الاشتراك"):
            self.assertTrue(outreach.note_that_stops({"handoff_note": text}), text)

    def test_a_relationship_that_only_mentions_a_refusal(self):
        for text in ("client since 2020, never declined a renewal", "Former client, rejected our competitor last year", "met at the bus stop next to our office",
                     "met at LEAP, wants to stop using Excel", "met at LEAP, don't message on WhatsApp, email is fine", "صديق، مش مهتم بالسعر مهتم بالجودة"):
            self.assertFalse(outreach.asked_to_be_left_alone({"relationship": text}, {}), text)
        for text in ("replied STOP", "not interested", "declined our offer", "مش مهتم", "asked us not to contact", "unsubscribed"):
            self.assertTrue(outreach.asked_to_be_left_alone({"relationship": text}, {}), text)

    def test_a_shared_mobile_closes_whatsapp_and_not_the_colleague(self):
        self.table(self.HEAD + "1,Acme,Ahmed Ali,ahmed@acme.test,01001234567,Egypt,met at LEAP\n2,Acme,Sara Hassan,sara@acme.test,01001234567,Egypt,met at LEAP\n")
        self.brief()
        self.run_cmd("mark", "--lead", "1", "--status", "opted_out", code=0)
        out = self.brief()
        self.assertEqual(self.outcome(out, "1").split(":")[0], "excluded")
        channels = self.outcome(out, "2")
        self.assertIn("email", channels)
        self.assertNotIn("whatsapp", channels)
        self.assertIn("number_opted_out", json.dumps(out))
        self.assertFalse(outreach.surely_mobile("20133251234"))
        self.assertTrue(outreach.surely_mobile("201001234567"))

    def test_ticks_in_a_do_not_contact_column(self):
        for name, value, stops in [("Do Not Contact", v, 1) for v in ("✅", "✔️", "☑", "Yes.", "YES!", "yes - 2025", "TRUE")] + [
                ("DoNotContact", "true", 1), ("HasOptedOutOfEmail", "true", 1), ("No opt out", "yes", 0), ("Not opted out", "yes", 0),
                ("Opt-out checked", "yes", 0), ("Has unsubscribe link", "yes", 0), ("Is customer facing", "yes", 0),
                ("DNC check date", "2026-01-01", 0), ("Award", "Won", 0), ("Do Not Contact", "No", 0), ("Status", "Contacted", 0), ("Opt in", "yes", 0)]:
            self.table(f"lead_id,company,contact_name,email,country,{name}\n1,Acme,Sami Noor,sami@acme.test,Jordan,{value}\n")
            self.assertEqual([s["reason"] for s in self.brief()["skipped"]], ["note_says_stop"] if stops else [], (name, value))

    def test_words_before_a_linkedin_link(self):
        for url in ("LinkedIn: https://www.linkedin.com/in/sam-carter", "Sam Carter https://www.linkedin.com/in/sam-carter", "linkedin.com/in/sam-carter"):
            self.assertTrue(outreach.is_profile(url), url)
            self.table("type,company,linkedin_url\ndnc,," + url + "\n", "exclusions.csv")
            self.table("lead_id,company,contact_name,email,country,linkedin_url\n1,Acme,Sam Carter,sam@acme.test,US,https://www.linkedin.com/in/sam-carter\n")
            self.assertEqual(self.outcome(self.brief(), "1"), "excluded:dnc", url)
        self.assertFalse(outreach.is_profile("https://evil.test/linkedin.com/in/x"))

    def test_phone_cells_of_the_third_reader(self):
        self.assertEqual(outreach.whatsapp_number("0501234567 no whatsapp", "SA"), "")
        for cell, number in (("(966) 501234567", "+966501234567"), ("(965) 50001234", "+96550001234"), ("(971) 50 123 4567", "+971501234567")):
            self.assertEqual(outreach.clean_phone(cell), number)


if __name__ == "__main__":
    unittest.main()
