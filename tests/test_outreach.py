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
import tempfile
import unittest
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
        self.assertEqual(self.one(briefs, "nodate")["grade"], "A")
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
        egyptian["body"] = egyptian["body"].replace("حابة أشاركك", "أبغى أشاركك الحين")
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
        self.assertIn("`consent_market`", pack)
        self.assertIn("`demo-008` Zad Foods: `excluded:client`", pack)
        with open(self.path("outreach", f"{DATE}.csv"), "rb") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        rows = outreach.read_csv(self.path("outreach", f"{DATE}.csv"))
        links = {r["lead_id"]: r["send_link"] for r in rows}
        self.assertTrue(links["demo-001"].startswith("mailto:fahad%40nakheel-logistics.test?subject="))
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
        self.assertEqual(result["summary"], {"filed": 4, "held_back": 1, "already_filed": 0,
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
        self.assertIn("dnc,,,emily@northwind-freight.test,Emily Carter,,opted out 2026-03-12 (email)", after)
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
        self.assertEqual(total["reply_rate"], 0.5)
        self.assertTrue(total["small_sample"])
        self.assertEqual(stats["drafts_not_sent_yet"], 1)
        self.assertEqual(stats["by_channel"]["linkedin"]["positive"], 1)
        self.assertEqual(stats["by_grade"]["A"]["sent"], 3)
        self.assertIsNone(stats["by_channel"]["whatsapp"]["reply_rate"])

    def test_a_damaged_log_is_refused(self):
        with open(self.path("outreach-log.csv"), "w", encoding="utf-8") as fh:
            fh.write("a,b,c\n1,2,3\n")
        self.assertIn("outreach-log.csv", self.brief(code=2)["error"])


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

    def test_every_code_is_documented(self):
        codes = set(re.findall(r'\b(?:err|warn|skip)\("([a-z_]+)', self.source))
        codes |= set(re.findall(r'flags\.append\("([a-z_]+)"\)', self.source))
        codes |= set(re.findall(r'"reason": "([a-z_]+)"', self.source))
        codes |= set(re.findall(r'return "([a-z_]+)"', self.source)) - {"ok", "arabic", "latin", "ar", "en"}
        codes |= set(outreach.FLAG_NOTES) | set(outreach.STATUSES) - {"drafted", "replaced"}
        codes |= {a for a, _ in outreach.ANGLE_MARKS} | {"role_problem", "relationship", "permission", "other_signal"}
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
        allowed = {"argparse", "csv", "datetime", "difflib", "hashlib", "io", "json", "os", "re", "sys", "tempfile",
                   "urllib.parse"}
        imports = set(re.findall(r"^import ([\w.]+)", read(SCRIPT), re.M))
        self.assertEqual(imports - allowed, set())
        for word in ("urllib.request", "socket", "http.client", "subprocess", "requests"):
            self.assertNotIn(word, read(SCRIPT))


if __name__ == "__main__":
    unittest.main()
