#!/usr/bin/env python3
"""Helper for the ai-outreach skill.

It does the parts of first-touch outreach that must not depend on judgement:
who may be written to, on which channel, in which tone, with which facts; and
whether a drafted message breaks a rule (too long, an invented number, a
placeholder left in, another lead's company name, a fake "Re:").

    python outreach.py init      -w <workspace> [--standalone]
    python outreach.py validate  -w <workspace>
    python outreach.py brief     -w <workspace> [--date D] [--limit N] [--lead ID] [--in FILE] [--redo]
    python outreach.py check     -w <workspace> --in drafts.json [--date D]
    python outreach.py commit    -w <workspace> --in drafts.json [--date D] [--redo]
    python outreach.py mark      -w <workspace> --lead ID --channel C --status S [--date D] [--note T]
    python outreach.py mark      -w <workspace> --in updates.csv
    python outreach.py stats     -w <workspace>

Standard library only. No network calls. It never sends anything.
"""
import argparse
import csv
import datetime as dt
import difflib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import urllib.parse

VERSION = "1.0.0"

TONES = ("ar-EG", "ar-SA", "ar-GULF", "ar-WHITE", "ar-MSA", "en")
CHANNELS = ("email", "linkedin", "whatsapp")
LINKEDIN_MODES = ("connection_note", "message", "inmail")
WHATSAPP_POLICIES = ("warm_only", "always", "never")
OPTOUT_MODES = ("required", "recommended", "off")
STATUSES = ("drafted", "approved", "sent", "replied", "positive", "negative",
            "bounced", "opted_out", "skipped", "replaced")
STATUS_RANK = {"drafted": 0, "approved": 1, "sent": 2, "replied": 3, "positive": 4, "negative": 4}
TERMINAL = ("bounced", "opted_out", "skipped", "replaced")
COUNTS_AS_SENT = ("sent", "replied", "positive", "negative", "bounced", "opted_out")
COUNTS_AS_REPLY = ("replied", "positive", "negative", "opted_out")

LOG_HEADER = ["date", "lead_id", "company", "contact_name", "channel", "tone", "angle", "grade",
              "status", "subject", "chars", "words", "facts_used", "warnings", "owner",
              "sent_date", "reply_date", "mode", "note"]
LEAD_HEADER = ["date", "tier", "score", "owner", "company", "contact_name", "title", "dmu_role",
               "email", "email_status", "phone", "linkedin_url", "country", "industry", "why_now",
               "signal_date", "source_url", "relationship", "lead_id", "outcome"]
OVERRIDE_HEADER = ["lead_id", "channel", "tone", "relationship", "note"]
EXCLUSION_HEADER = ["type", "company", "domain", "email", "contact_name", "linkedin_url", "note"]

ALIASES = {
    "lead_id": ("lead_id", "id", "leadid"),
    "date": ("date", "created", "delivered"),
    "tier": ("tier", "grade", "rating", "التصنيف"),
    "score": ("score", "النقاط"),
    "owner": ("owner", "rep", "assigned_to", "المسؤول"),
    "company": ("company", "company_name", "account", "organisation", "organization", "الشركة", "اسم_الشركة"),
    "contact_name": ("contact_name", "name", "full_name", "contact", "الاسم", "اسم_العميل"),
    "title": ("title", "job_title", "position", "role", "المسمى", "المسمى_الوظيفي", "الوظيفة"),
    "dmu_role": ("dmu_role", "buying_role"),
    "email": ("email", "work_email", "email_address", "الايميل", "البريد", "البريد_الالكتروني"),
    "email_status": ("email_status", "verification", "email_verification"),
    "phone": ("phone", "mobile", "whatsapp", "phone_number", "الهاتف", "الموبايل", "الجوال"),
    "linkedin_url": ("linkedin_url", "linkedin", "profile", "linkedin_profile", "لينكدان"),
    "country": ("country", "market", "الدولة", "البلد"),
    "industry": ("industry", "sector", "الصناعة", "القطاع", "المجال"),
    "why_now": ("why_now", "signal", "trigger", "top_signal", "reason", "السبب", "الاشارة"),
    "signal_date": ("signal_date", "trigger_date"),
    "source_url": ("source_url", "source", "link", "المصدر"),
    "relationship": ("relationship", "prior_contact", "warm", "علاقة"),
    "opener": ("opener",),
    "handoff_note": ("handoff_note", "note", "notes", "ملاحظات"),
    "outcome": ("outcome", "result", "النتيجة"),
    "domain": ("domain", "website"),
}

COUNTRIES = {
    "EG": ("eg", "egy", "egypt", "مصر", "جمهوريه مصر العربيه"),
    "SA": ("sa", "ksa", "sau", "saudi", "saudi arabia", "kingdom of saudi arabia", "السعوديه",
           "المملكه العربيه السعوديه", "المملكه"),
    "AE": ("ae", "uae", "are", "united arab emirates", "emirates", "الامارات", "الامارات العربيه المتحده",
           "dubai", "abu dhabi", "دبي", "ابوظبي", "ابو ظبي"),
    "KW": ("kw", "kwt", "kuwait", "الكويت"),
    "QA": ("qa", "qat", "qatar", "قطر"),
    "BH": ("bh", "bhr", "bahrain", "البحرين"),
    "OM": ("om", "omn", "oman", "عمان", "سلطنه عمان"),
    "JO": ("jo", "jor", "jordan", "الاردن"),
    "LB": ("lb", "lbn", "lebanon", "لبنان"),
    "IQ": ("iq", "irq", "iraq", "العراق"),
    "SY": ("sy", "syr", "syria", "سوريا"),
    "PS": ("ps", "pse", "palestine", "فلسطين"),
    "YE": ("ye", "yem", "yemen", "اليمن"),
    "LY": ("ly", "lby", "libya", "ليبيا"),
    "TN": ("tn", "tun", "tunisia", "تونس"),
    "DZ": ("dz", "dza", "algeria", "الجزائر"),
    "MA": ("ma", "mar", "morocco", "المغرب"),
    "SD": ("sd", "sdn", "sudan", "السودان"),
    "US": ("us", "usa", "united states", "united states of america", "america", "امريكا"),
    "GB": ("gb", "uk", "gbr", "united kingdom", "england", "britain", "بريطانيا"),
    "CA": ("ca", "can", "canada", "كندا"),
    "DE": ("de", "deu", "germany", "المانيا"),
    "FR": ("fr", "fra", "france", "فرنسا"),
    "TR": ("tr", "tur", "turkey", "turkiye", "تركيا"),
    "IN": ("in", "ind", "india", "الهند"),
}
DEFAULT_TONE_BY_COUNTRY = {
    "EG": "ar-EG", "SA": "ar-SA", "AE": "ar-GULF", "KW": "ar-GULF", "QA": "ar-GULF", "BH": "ar-GULF",
    "OM": "ar-GULF", "JO": "ar-WHITE", "LB": "ar-WHITE", "IQ": "ar-WHITE", "SY": "ar-WHITE",
    "PS": "ar-WHITE", "YE": "ar-WHITE", "LY": "ar-WHITE", "TN": "ar-WHITE", "DZ": "ar-WHITE",
    "MA": "ar-WHITE", "SD": "ar-WHITE",
}

HONORIFICS = ("dr", "dr.", "eng", "eng.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "prof", "prof.",
              "د", "د.", "م", "م.", "أ", "أ.", "ا.", "دكتور", "دكتوره", "مهندس", "مهندسه", "استاذ", "استاذه",
              "الدكتور", "الدكتوره", "المهندس", "المهندسه", "الاستاذ", "الاستاذه", "شيخ", "الشيخ")
GENERIC_MAILBOXES = ("info", "sales", "contact", "hello", "admin", "support", "hr", "careers", "jobs",
                     "marketing", "office", "team", "enquiries", "inquiries", "mail", "help", "service",
                     "customerservice", "cs", "pr", "media", "billing", "accounts", "noreply", "no-reply")
COMPANY_SUFFIXES = ("llc", "ltd", "inc", "co", "corp", "company", "group", "holding", "holdings", "plc",
                    "gmbh", "sa", "fz", "fzco", "fze", "wll", "شركه", "مجموعه", "موسسه", "القابضه",
                    "المحدوده", "ذ", "م", "ش")

ANGLE_MARKS = (
    ("inbound", ("inbound", "requested", "signed up", "downloaded", "filled", "visited our", "طلب", "سجل", "حمل")),
    ("funding", ("funding", "raised", "series ", "seed", "investment", "round", "تمويل", "جوله", "استثمار")),
    ("leadership_change", ("appointed", "joined as", "new ceo", "new cmo", "new head", "new vp", "promoted",
                           "named ", "عين", "تعيين", "انضم", "تولي", "رئيس جديد", "مدير جديد")),
    ("hiring", ("hiring", "job post", "vacancy", "vacancies", "open role", "recruit", "career", "وظيف", "توظيف",
                "يعين", "مطلوب", "شواغر")),
    ("expansion", ("expand", "new branch", "new office", "opened", "launch", "entering", "new market",
                   "توسع", "فرع جديد", "افتتاح", "افتتح", "اطلاق", "اطلق", "سوق جديد", "دخول")),
    ("tech_change", ("migrat", "switched to", "adopt", "implemented", "new crm", "tech stack", "integration",
                     "نظام جديد", "تحول رقمي", "انتقل", "ترحيل")),
    ("event", ("exhibit", "conference", "summit", "expo", "speaking", "booth", "معرض", "موتمر", "قمه")),
    ("public_statement", ("said", "posted", "interview", "announced", "wrote", "podcast", "صرح", "قال",
                          "كتب", "اعلن", "مقابله", "بودكاست")),
)

PLACEHOLDER_RE = re.compile(
    r"\{\{.*?\}\}|\{[A-Za-z_ ]{2,30}\}|\[(?:name|first ?name|company|title|industry|signal|x+|insert[^\]]*|"
    r"اسم[^\]]*|الاسم|الشركه|الشركة)\]|<(?:name|first_?name|company)>|\bXXX+\b|\bTBD\b|\bLorem\b",
    re.IGNORECASE)
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co/", "goo.gl", "rb.gy", "cutt.ly", "ow.ly", "is.gd", "lnkd.in")
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
ARABIC_LETTER_RE = re.compile(r"[\u0621-\u064A\u066E-\u06D3]")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
ARABIC_TOKEN_RE = re.compile(r"[\u0621-\u064A]+")

BANNED = ("guarantee", "risk-free", "risk free", "act now", "limited time", "last chance", "once in a lifetime",
          "click here", "double your", "triple your", "no obligation", "100% ", "buy now", "winner",
          "مضمون", "ضمان 100", "فرصه لا تعوض", "لفتره محدوده", "اخر فرصه", "اضغط هنا", "ضاعف مبيعاتك",
          "ضاعف ارباحك", "بدون اي مخاطره", "عرض لا يفوت")
CLICHES = ("hope this email finds you well", "hope this message finds you well", "hope you're doing well",
           "hope you are doing well", "i hope you are well", "i hope all is well", "i wanted to reach out",
           "just reaching out", "i am reaching out", "i'm reaching out", "i came across your profile",
           "allow me to introduce", "let me introduce myself", "to whom it may concern",
           "اتمني ان تكون بخير", "اتمني ان تكونوا بخير", "ارجو ان تكون بخير", "اتمني ان تصلك رسالتي",
           "اتمني ان تجدك رسالتي", "اسمح لي ان اعرفك بنفسي", "اسمحلي اعرفك بنفسي", "اود ان اعرفكم بنفسي",
           "الي من يهمه الامر")
PRIOR_CONTACT = ("as discussed", "as we discussed", "following up", "follow up on", "following our",
                 "per our conversation", "great meeting you", "nice meeting you", "as promised",
                 "circling back", "when we spoke", "our last call", "our call", "thanks for your time",
                 "زي ما اتفقنا", "كما اتفقنا", "حسب اتفاقنا", "بناء علي حديثنا", "بناء علي مكالمتنا",
                 "بناء علي اجتماعنا", "متابعه لحديثنا", "متابعه لمكالمتنا", "استكمالا لحديثنا",
                 "تشرفت بلقائك", "سعدت بلقائك", "زي ما وعدتك", "كما وعدتك", "في مكالمتنا", "في اجتماعنا")
RECENCY = ("recently", "earlier this month", "just announced", "just raised", "just launched", "just joined",
           "just opened", "موخرا", "حديثا")
RECENCY_DAYS = ("last week", "this week", "yesterday", "days ago", "the other day",
                "قبل ايام", "من كام يوم", "الاسبوع الماضي", "الاسبوع اللي فات", "هذا الاسبوع",
                "الاسبوع ده", "امس", "امبارح", "من يومين", "قبل يومين")
FLAG_NOTES = {
    "consent_market": "this country's law asks for consent before marketing messages: read references/compliance.md",
    "name_script_differs": "the name is in another script in the lead list: check how it is spelled in the message",
    "email_accept_all": "the mail server accepts every address, so this one may bounce",
    "email_unverified": "this address was never verified",
    "generic_mailbox": "a shared mailbox, not a person: the message should not use a personal name",
    "whatsapp_cold": "no recorded relationship: an unexpected WhatsApp gets numbers reported",
    "linkedin_note_budget_used": "no connection notes left this month: send the request without a note, "
                                 "then this message once it is accepted",
}
GENERIC_SUBJECTS = ("quick question", "hello", "hi", "introduction", "intro", "partnership", "collaboration",
                    "business opportunity", "opportunity", "touching base", "checking in", "proposal",
                    "تعاون", "فرصه تعاون", "فرصه", "عرض", "عرض خاص", "مرحبا", "تعارف", "شراكه", "استفسار")
OPTOUT_MARKS = ("unsubscribe", "opt out", "opt-out", "won't write again", "will not write again",
                "won't follow up", "not relevant", "no longer wish", "remove you", "stop hearing",
                "tell me and i", "let me know and i", "say the word",
                "الغاء الاشتراك", "لو مش مناسب", "لو الموضوع مش", "اذا لم يكن", "ان لم يكن", "اذا ما كان",
                "مش هبعتلك", "مش هراسلك", "لن اراسلك", "لن اتواصل", "ما راح ازعجك", "ما راح اراسلك",
                "بلغني و", "قولي و", "قل لي و", "عدم التواصل", "ايقاف الرسائل")
SELF_FIRST = ("i ", "i'm ", "i am ", "we ", "we're ", "my ", "our ", "انا ", "نحن ", "احنا ", "شركتنا ",
              "معك ", "معاك ", "اسمي ")
GREETING_LINE = ("hi", "hello", "dear", "hey", "good morning", "good afternoon", "السلام عليكم", "مرحبا",
                 "اهلا", "هلا", "صباح الخير", "مساء الخير", "تحيه طيبه", "استاذ", "م.", "د.", "عزيزي")

EG_MARKERS = {"عايز", "عاوز", "عايزين", "عاوزين", "عايزه", "دلوقتي", "ازاي", "كده", "ده", "دي", "دول",
              "بتاع", "بتاعت", "بتاعه", "بتاعك", "بتاعتك", "بتوع", "اوي", "ايه", "فين", "امتي", "برضه",
              "برضو", "حضرتك", "النهارده", "علشان", "اهو", "اهي", "لسه", "بقي", "خالص"}
GULF_MARKERS = {"وش", "ايش", "ابغي", "ابغا", "نبغي", "تبغي", "تبغون", "يبغي", "الحين", "وايد", "شلون",
                "شلونك", "زين", "ودي", "ودنا", "حياك", "حياكم", "تكفي", "عساك", "عساكم", "ابشر", "دحين",
                "مشكور", "مشكورين", "هالشي", "يعطيك", "يعطيكم", "طال", "اشوفك"}
SHARED_DIALECT = {"اللي", "مش", "مو", "عشان", "ليش", "وين", "شو", "هيك", "كتير", "شوي", "شويه", "هاد",
                  "هذي", "ليه", "كمان", "لسا", "هلق", "بدي", "بدنا"}
KUWAITI_EMIRATI = {"وايد", "شلون", "شلونك"}
STRONG_FOR_WHITE = {"عايز", "عاوز", "عايزين", "دلوقتي", "ازاي", "اوي", "برضه", "برضو", "النهارده", "كده",
                    "وش", "ابغي", "ابغا", "نبغي", "الحين", "وايد", "شلون", "دحين", "تكفي", "ايش"}

LABELS = {
    "en": {"title": "Outreach drafts", "to": "To", "subject": "Subject", "message": "Message",
           "why": "Why this message", "facts": "Facts used (check them before sending)",
           "read": "Read before sending", "held": "Held back (fix and commit again)",
           "skipped": "Not written", "nothing": "Nothing was sent. These are drafts for you to send.",
           "lead": "Lead", "channel": "Channel", "tone": "Tone", "angle": "Angle", "grade": "Evidence"},
    "ar": {"title": "مسودات الـ Outreach", "to": "إلى", "subject": "العنوان", "message": "الرسالة",
           "why": "ليه الرسالة دي", "facts": "المعلومات المستخدمة (راجعها قبل الإرسال)",
           "read": "اقرأ قبل الإرسال", "held": "متوقفة (تتصلح وتتسجل تاني)",
           "skipped": "ماتكتبش ليهم", "nothing": "مفيش حاجة اتبعتت. دي مسودات تبعتها انت.",
           "lead": "Lead", "channel": "القناة", "tone": "النبرة", "angle": "الزاوية", "grade": "الدليل"},
}


class Fail(Exception):
    """A problem the user can fix; printed as one line, exit code 2."""


# ---------------------------------------------------------------- text helpers

_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
                       "ـ": "", "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6",
                       "٧": "7", "٨": "8", "٩": "9", "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
                       "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9", "٪": "%", "’": "'", "‘": "'",
                       "“": '"', "”": '"', "؟": "?", "،": ","})
_TASHKEEL = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def fold(text):
    """Lower-case, Arabic letters and digits normalised, spaces collapsed: for comparing, never for output."""
    text = _TASHKEEL.sub("", str(text or "")).translate(_FOLD).lower()
    return re.sub(r"\s+", " ", text).strip()


def key_of(text):
    return re.sub(r"[^\w]+", "_", fold(text)).strip("_")


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple)):
        return [v for v in value if v not in (None, "")]
    if isinstance(value, str):
        return [p.strip() for p in re.split(r"[;,|\n]", value) if p.strip()]
    return [value]


def as_bool(value):
    if isinstance(value, bool):
        return value
    return fold(value) in ("1", "true", "yes", "y", "on", "نعم", "اه", "ايوه")


def as_int(value, default):
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def parse_date(text):
    text = str(text or "").strip()[:10]
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def is_source(text):
    text = str(text or "").strip().lower()
    return bool(re.match(r"https?://[^\s/]+\.[^\s/]+", text) or re.match(r"tool:\S+", text))


def script_of(text):
    arabic = len(ARABIC_LETTER_RE.findall(text or ""))
    latin = len(LATIN_LETTER_RE.findall(text or ""))
    if not arabic and not latin:
        return ""
    return "arabic" if arabic >= latin else "latin"


def arabic_share(text):
    arabic = len(ARABIC_LETTER_RE.findall(text or ""))
    latin = len(LATIN_LETTER_RE.findall(text or ""))
    return arabic / (arabic + latin) if arabic + latin else 0.0


def numbers_in(text):
    return {re.sub(r"[.,]", "", n) for n in NUMBER_RE.findall(fold(text))}


def core_company(name):
    words = [w for w in re.split(r"[^\w]+", fold(name)) if w and w not in COMPANY_SUFFIXES]
    return " ".join(words)


def contains_phrase(haystack, phrase):
    """Whole-phrase match on folded text, so 'Acme' does not match inside 'Acmeville'."""
    if not phrase:
        return False
    return re.search(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", haystack) is not None


# ---------------------------------------------------------------- file helpers

def read_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp1256", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def write_file(path, text, bom=False):
    """Write through a temporary file so an interrupted run never leaves half a file."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def csv_delimiter(text):
    first = text.split("\n", 1)[0]
    return max((",", ";", "\t"), key=lambda d: (first.count(d), d == ","))


def read_csv(path, lead_columns=False):
    """Rows as dicts keyed by the header. With lead_columns, a lead list's own column names
    (Company Name, الشركة, Job Title ...) are read as the names this script uses."""
    if not os.path.exists(path):
        return []
    text = read_text(path)
    if not text.strip():
        return []
    reader = csv.reader(io.StringIO(text), delimiter=csv_delimiter(text))
    rows = [r for r in reader]
    if not rows:
        return []
    lookup = {key_of(a): canon for canon, names in ALIASES.items() for a in names} if lead_columns else {}
    header = [lookup.get(key_of(h), key_of(h)) for h in rows[0]]
    out = []
    for row in rows[1:]:
        if not any(str(c).strip() for c in row):
            continue
        item = {}
        for i, name in enumerate(header):
            if name and name not in item:
                item[name] = unsafe_cell(row[i].strip()) if i < len(row) else ""
        out.append(item)
    return out


def safe_cell(value):
    """A cell a spreadsheet will not run as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def unsafe_cell(text):
    return text[1:] if text[:2] in ("'=", "'+", "'-", "'@") else text


def write_csv(path, header, rows, bom=False):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(row.get(col, "")) for col in header])
    write_file(path, buf.getvalue(), bom=bom)


def append_csv(path, header, rows):
    """Add rows to the end of a file without rewriting the rows already in it."""
    if not os.path.exists(path) or not read_text(path).strip():
        write_csv(path, header, rows)
        return
    text = read_text(path)
    delimiter = csv_delimiter(text)
    own = [key_of(h) for h in next(csv.reader(io.StringIO(text), delimiter=delimiter))]
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    for row in rows:
        writer.writerow([safe_cell(row.get(col, "")) for col in own])
    write_file(path, text.rstrip("\r\n") + "\n" + buf.getvalue())


def read_json(path, what):
    if not os.path.exists(path):
        raise Fail(f"{what} not found: {path}")
    try:
        return json.loads(read_text(path))
    except ValueError as exc:
        raise Fail(f"{what} is not valid JSON ({exc}): {path}")


def templates_dir():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "templates")


# ---------------------------------------------------------------- config

def deep_merge(base, extra):
    out = dict(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def default_config():
    return json.loads(read_text(os.path.join(templates_dir(), "outreach-config.json")))


def shape_errors(cfg):
    """Mistakes that would make every later step wrong. Returned as plain sentences."""
    errors = []
    for section in ("sender", "offer", "audience", "channels", "tone", "language_rules", "compliance"):
        if not isinstance(cfg.get(section), dict):
            errors.append(f"'{section}' must be an object")
    if errors:
        return errors
    ch = cfg["channels"]
    order = as_list(ch.get("order"))
    for name in order:
        if name not in CHANNELS:
            errors.append(f"channels.order has an unknown channel '{name}' (use email, linkedin, whatsapp)")
    for name in CHANNELS:
        if not isinstance(ch.get(name), dict):
            errors.append(f"channels.{name} must be an object")
    if errors:
        return errors
    if ch["linkedin"].get("mode") not in LINKEDIN_MODES:
        errors.append("channels.linkedin.mode must be connection_note, message or inmail")
    if ch["whatsapp"].get("policy") not in WHATSAPP_POLICIES:
        errors.append("channels.whatsapp.policy must be warm_only, always or never")
    if ch["email"].get("optout") not in OPTOUT_MODES:
        errors.append("channels.email.optout must be required, recommended or off")
    for path, low in (("email.min_words", 1), ("email.max_words", 20), ("email.subject_max_chars", 10),
                      ("linkedin.note_max_chars", 50), ("linkedin.message_max_chars", 100),
                      ("linkedin.inmail_max_chars", 100), ("whatsapp.max_chars", 80)):
        section, field = path.split(".")
        if as_int(ch[section].get(field), -1) < low:
            errors.append(f"channels.{path} must be a number of at least {low}")
    if as_int(ch["email"].get("min_words"), 0) >= as_int(ch["email"].get("max_words"), 0):
        errors.append("channels.email.min_words must be below max_words")
    if as_int(ch.get("per_lead"), 0) not in (1, 2, 3):
        errors.append("channels.per_lead must be 1, 2 or 3")
    tone = cfg["tone"]
    if tone.get("default") not in TONES:
        errors.append("tone.default must be one of " + ", ".join(TONES))
    for label, table in (("by_country", tone.get("by_country") or {}), ("by_channel", tone.get("by_channel") or {})):
        if not isinstance(table, dict):
            errors.append(f"tone.{label} must be an object")
            continue
        for key, value in table.items():
            values = value.values() if isinstance(value, dict) else [value]
            if label == "by_channel" and key not in CHANNELS:
                errors.append(f"tone.by_channel has an unknown channel '{key}'")
            if isinstance(value, dict) and any(k not in CHANNELS and k != "default" for k in value):
                errors.append(f"tone.by_country.{key} has an unknown channel (use email, linkedin, whatsapp, default)")
            for v in values:
                if v not in TONES:
                    errors.append(f"tone.{label}.{key} is '{v}', which is not a tone ({', '.join(TONES)})")
    if not isinstance(cfg.get("proof_points", []), list):
        errors.append("proof_points must be a list")
    return errors


def load_config(ws):
    path = os.path.join(ws, "outreach-config.json")
    if not os.path.exists(path):
        raise Fail(f"outreach-config.json not found in {ws}. Run: outreach.py init -w {ws}")
    cfg = deep_merge(default_config(), read_json(path, "outreach-config.json"))
    errors = shape_errors(cfg)
    if errors:
        raise Fail("outreach-config.json: " + "; ".join(errors))
    return cfg


def rep_language(ws, cfg):
    lang = str(cfg.get("rep_language") or "").lower()
    if not lang:
        sdr = os.path.join(ws, "config.json")
        if os.path.exists(sdr):
            try:
                locale = json.loads(read_text(sdr)).get("locale", {})
                lang = str(locale.get("rep_language") or locale.get("language") or "").lower()
            except (ValueError, AttributeError):
                lang = ""
    return "ar" if lang.startswith("ar") or "arab" in lang or "egypt" in lang else "en"


# ---------------------------------------------------------------- leads

def country_code(text):
    folded = fold(text)
    if not folded:
        return ""
    for code, names in COUNTRIES.items():
        if folded in names:
            return code
    for code, names in COUNTRIES.items():
        if any(len(n) > 3 and contains_phrase(folded, n) for n in names):
            return code
    return folded.upper() if re.fullmatch(r"[a-z]{2}", folded) else ""


def email_domain(email):
    email = str(email or "").strip().lower()
    return email.rsplit("@", 1)[1] if email.count("@") == 1 else ""


def clean_domain(text):
    text = re.sub(r"^https?://", "", str(text or "").strip().lower())
    return re.sub(r"^www\.", "", text).split("/")[0]


def lead_id_for(lead):
    basis = (lead.get("email") or lead.get("linkedin_url")
             or f"{lead.get('company', '')}|{lead.get('contact_name', '')}")
    return "L-" + hashlib.sha1(fold(basis).encode("utf-8")).hexdigest()[:10]


def lead_source_path(ws, explicit=None):
    if explicit:
        if not os.path.exists(explicit):
            raise Fail(f"lead file not found: {explicit}")
        return explicit
    for name in ("lead-sheet.csv", "leads.csv"):
        path = os.path.join(ws, name)
        if os.path.exists(path) and read_csv(path, lead_columns=True):
            return path
    raise Fail("no leads found. Put them in lead-sheet.csv (the ai-sdr sheet) or leads.csv, or pass --in FILE")


def load_leads(ws, explicit=None):
    path = lead_source_path(ws, explicit)
    if path.lower().endswith(".json"):
        data = read_json(path, "lead file")
        raw = data.get("leads", data) if isinstance(data, dict) else data
        if not isinstance(raw, list):
            raise Fail("the lead file must hold a list of leads, or an object with a 'leads' list")
        lookup = {key_of(a): canon for canon, names in ALIASES.items() for a in names}
        leads = [{lookup.get(key_of(k), key_of(k)): ("" if v is None else str(v).strip())
                  for k, v in item.items()} for item in raw if isinstance(item, dict)]
    else:
        leads = read_csv(path, lead_columns=True)
    ledger = {r.get("lead_id"): r for r in read_csv(os.path.join(ws, "ledger.csv"), lead_columns=True)
              if r.get("lead_id")}
    outcomes = {}
    for row in read_csv(os.path.join(ws, "outcomes.csv")):
        for field in ("lead_id", "email"):
            if row.get(field):
                outcomes[fold(row[field])] = row.get("outcome", "")
    seen = set()
    out = []
    for lead in leads:
        extra = ledger.get(lead.get("lead_id"), {})
        for field in ("signal_date", "domain", "why_now", "source_url"):
            if not lead.get(field) and extra.get(field):
                lead[field] = extra[field]
        if not lead.get("lead_id"):
            lead["lead_id"] = lead_id_for(lead)
        if lead["lead_id"] in seen:
            continue
        seen.add(lead["lead_id"])
        later = outcomes.get(fold(lead["lead_id"])) or outcomes.get(fold(lead.get("email")))
        if later:
            lead["outcome"] = later
        out.append(lead)
    return out, path


def read_exclusions(ws):
    rows = read_csv(os.path.join(ws, "exclusions.csv"))
    index = {"email": {}, "domain": {}, "company": {}, "linkedin": {}}
    for row in rows:
        kind = key_of(row.get("type")) or "excluded"
        if row.get("email"):
            index["email"][fold(row["email"])] = kind
        if row.get("domain"):
            index["domain"][clean_domain(row["domain"])] = kind
        if row.get("company") and not row.get("email") and not row.get("linkedin_url"):
            index["company"][core_company(row["company"])] = kind
        if row.get("linkedin_url"):
            index["linkedin"][linkedin_key(row["linkedin_url"])] = kind
    return index


def linkedin_key(url):
    url = re.sub(r"[?#].*$", "", str(url or "").strip().lower())
    return re.sub(r"^https?://(www\.|[a-z]{2}\.)?", "", url).rstrip("/")


def excluded_as(lead, index):
    if fold(lead.get("email")) in index["email"]:
        return index["email"][fold(lead.get("email"))]
    if lead.get("linkedin_url") and linkedin_key(lead["linkedin_url"]) in index["linkedin"]:
        return index["linkedin"][linkedin_key(lead["linkedin_url"])]
    for domain in (email_domain(lead.get("email")), clean_domain(lead.get("domain"))):
        parts = domain.split(".") if domain else []
        for i in range(max(len(parts) - 1, 0)):
            if ".".join(parts[i:]) in index["domain"]:
                return index["domain"][".".join(parts[i:])]
    company = core_company(lead.get("company"))
    if company and company in index["company"]:
        return index["company"][company]
    return ""


def read_overrides(ws):
    out = {}
    for row in read_csv(os.path.join(ws, "outreach-overrides.csv")):
        if row.get("lead_id"):
            out[row["lead_id"]] = row
    return out


def read_log(ws):
    path = os.path.join(ws, "outreach-log.csv")
    rows = read_csv(path)
    if rows and not {"lead_id", "channel", "status"} <= set(rows[0]):
        raise Fail("outreach-log.csv does not have the columns this skill writes (lead_id, channel, status). "
                   "Restore it from a copy rather than editing the header.")
    return rows


def not_contacted(outcome):
    key = key_of(outcome)
    return key in ("", "new", "not_contacted", "no_contact", "not_yet", "open", "لسه", "لم_يتم", "جديد")


def name_parts(full):
    words = [w for w in str(full or "").replace(",", " ").split() if w]
    honorific = ""
    while words and fold(words[0]) in [fold(h) for h in HONORIFICS]:
        honorific = (honorific + " " + words.pop(0)).strip()
    return honorific, (words[0] if words else "")


def angle_for(text):
    folded = fold(text)
    for angle, marks in ANGLE_MARKS:
        if any(fold(m) in folded for m in marks):
            return angle
    return "other_signal"


def tone_for(cfg, code, channel, override=""):
    if override in TONES:
        return override, "override"
    tone = cfg["tone"]
    table = deep_merge(DEFAULT_TONE_BY_COUNTRY, {k.upper(): v for k, v in (tone.get("by_country") or {}).items()})
    entry = table.get(code)
    if isinstance(entry, dict) and entry.get(channel) in TONES:
        return entry[channel], "by_country"
    if (tone.get("by_channel") or {}).get(channel) in TONES:
        return tone["by_channel"][channel], "by_channel"
    if isinstance(entry, dict) and entry.get("default") in TONES:
        return entry["default"], "by_country"
    if isinstance(entry, str):
        return entry, "by_country"
    if DEFAULT_TONE_BY_COUNTRY.get(code) in TONES:
        return DEFAULT_TONE_BY_COUNTRY[code], "by_country"
    return tone["default"], "default"


def channel_plan(cfg, lead, override, flags, budget=None):
    """Which channels this lead may be written to, in order, and why the others are closed."""
    ch = cfg["channels"]
    allowed, blocked = [], []
    relationship = (override.get("relationship") or lead.get("relationship") or "").strip()
    for name in [c for c in as_list(ch.get("order")) if c in CHANNELS] + [c for c in CHANNELS
                                                                           if c not in as_list(ch.get("order"))]:
        conf = ch[name]
        if name not in as_list(ch.get("order")) or not as_bool(conf.get("enabled", True)):
            blocked.append({"channel": name, "reason": "channel_off"})
            continue
        if name == "email":
            email = (lead.get("email") or "").strip()
            status = key_of(lead.get("email_status"))
            if not email:
                blocked.append({"channel": name, "reason": "no_email"})
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                blocked.append({"channel": name, "reason": "email_not_valid"})
            elif status in ("invalid", "undeliverable", "not_found", "guessed", "bounced", "disposable"):
                blocked.append({"channel": name, "reason": "email_not_valid"})
            elif status in ("accept_all", "catch_all", "catchall", "risky") and not as_bool(conf.get("allow_accept_all", True)):
                blocked.append({"channel": name, "reason": "email_accept_all_not_allowed"})
            else:
                item_flags = []
                if status in ("accept_all", "catch_all", "catchall", "risky"):
                    item_flags.append("email_accept_all")
                elif status not in ("valid", "verified", "deliverable", "ok"):
                    item_flags.append("email_unverified")
                if email.split("@")[0].lower() in GENERIC_MAILBOXES:
                    item_flags.append("generic_mailbox")
                optout = conf.get("optout", "recommended")
                if lead["country_code"] and lead["country_code"] in [c.upper() for c in as_list(
                        cfg["compliance"].get("optout_required_countries"))]:
                    optout = "required"
                allowed.append({"channel": name, "to": email, "flags": item_flags, "limits": {
                    "min_words": as_int(conf.get("min_words"), 40), "max_words": as_int(conf.get("max_words"), 120),
                    "subject_max_chars": as_int(conf.get("subject_max_chars"), 50),
                    "max_links": as_int(conf.get("max_links"), 0), "optout": optout}})
        elif name == "linkedin":
            url = (lead.get("linkedin_url") or "").strip()
            if "linkedin.com/" not in url.lower():
                blocked.append({"channel": name, "reason": "no_linkedin"})
            else:
                mode = conf.get("mode", "connection_note")
                limit = {"connection_note": "note_max_chars", "message": "message_max_chars",
                         "inmail": "inmail_max_chars"}[mode]
                allowed.append({"channel": name, "to": url, "flags": [], "limits": {
                    "mode": mode, "max_chars": as_int(conf.get(limit), 200),
                    "subject_max_chars": as_int(conf.get("inmail_subject_max_chars"), 60) if mode == "inmail" else 0}})
        else:
            phone = re.sub(r"[^\d+]", "", lead.get("phone") or "")
            policy = conf.get("policy", "warm_only")
            if not phone or len(re.sub(r"\D", "", phone)) < 8:
                blocked.append({"channel": name, "reason": "no_phone"})
            elif policy == "never":
                blocked.append({"channel": name, "reason": "whatsapp_off"})
            elif policy == "warm_only" and not relationship:
                blocked.append({"channel": name, "reason": "whatsapp_needs_relationship"})
            else:
                allowed.append({"channel": name, "to": phone, "flags": [] if relationship else ["whatsapp_cold"],
                                "limits": {"max_chars": as_int(conf.get("max_chars"), 450),
                                           "max_emojis": as_int(conf.get("max_emojis"), 1)}})
    forced = override.get("channel", "").strip().lower()
    if forced in CHANNELS:
        if any(a["channel"] == forced for a in allowed):
            allowed.sort(key=lambda a: a["channel"] != forced)
        else:
            flags.append("override_channel_not_available")
    per_lead = as_int(ch.get("per_lead"), 1)
    for i, item in enumerate(allowed):
        item["action"] = "write" if i < per_lead else "available"
        if item["channel"] == "linkedin" and item["limits"]["mode"] == "connection_note" \
                and item["action"] == "write" and budget is not None and budget.get("notes_left") is not None:
            if budget["notes_left"] > 0:
                budget["notes_left"] -= 1
            else:
                item["limits"] = {"mode": "message", "subject_max_chars": 0,
                                  "max_chars": as_int(ch["linkedin"].get("message_max_chars"), 600)}
                item["flags"].append("linkedin_note_budget_used")
    return allowed, blocked, relationship


def facts_for(cfg, lead, run_date):
    """The only statements a message may make about this lead, each with where it came from."""
    facts, flags = [], []
    fresh_days = as_int(cfg["audience"].get("signal_fresh_days"), 90)
    lead_age = as_int(cfg["audience"].get("max_lead_age_days"), 30)
    signal = (lead.get("why_now") or "").strip()
    signal_ok = False
    if signal:
        source = (lead.get("source_url") or "").strip()
        sdate = parse_date(lead.get("signal_date"))
        ldate = parse_date(lead.get("date"))
        fact = {"id": "s1", "kind": "signal", "text": signal, "source": source,
                "date": sdate.isoformat() if sdate else "", "usable": True, "recent": False,
                "age_days": (run_date - sdate).days if sdate else None}
        if not is_source(source):
            fact.update(usable=False, why_not="no source link, so it may not be stated as a fact")
            flags.append("signal_without_source")
        elif sdate and (run_date - sdate).days > fresh_days:
            fact["note"] = f"dated {sdate.isoformat()}: older than {fresh_days} days, do not call it recent"
            flags.append("signal_stale")
        elif sdate and sdate > run_date:
            fact.update(usable=False, why_not="dated in the future")
            flags.append("signal_date_in_future")
        elif not sdate and not (ldate and (run_date - ldate).days <= lead_age):
            fact["note"] = "no date: do not call it recent"
            flags.append("signal_undated")
        else:
            fact["recent"] = bool(sdate)
            if not sdate:
                fact["note"] = "no date on the signal itself: say what happened, not when"
                flags.append("signal_undated")
            signal_ok = True
        facts.append(fact)
    for key, label in (("company", "Company"), ("industry", "Industry"), ("country", "Country"),
                       ("title", "Job title"), ("dmu_role", "Role in the purchase")):
        if (lead.get(key) or "").strip():
            facts.append({"id": "c" + str(sum(f["kind"] != "signal" for f in facts) + 1),
                          "kind": "person" if key in ("title", "dmu_role") else "company",
                          "text": f"{label}: {lead[key].strip()}", "source": "lead list", "usable": True})
    industry, code = fold(lead.get("industry")), lead.get("country_code", "")
    for i, point in enumerate(cfg.get("proof_points") or []):
        if not isinstance(point, dict) or not str(point.get("text") or "").strip():
            continue
        industries = [fold(x) for x in as_list(point.get("industries"))]
        countries = [str(x).upper() for x in as_list(point.get("countries"))]
        if industries and not any(x and (x in industry or industry in x) for x in industries if industry):
            continue
        if countries and code not in countries:
            continue
        facts.append({"id": str(point.get("id") or f"p{i + 1}"), "kind": "proof", "text": point["text"].strip(),
                      "source": "outreach-config.json", "usable": True,
                      "client": str(point.get("client") or "").strip(),
                      "may_name_client": as_bool(point.get("may_name_client"))})
    if signal_ok:
        grade = "A"
    elif (lead.get("title") or "").strip() and ((lead.get("industry") or "").strip() or (lead.get("company") or "").strip()):
        grade = "B"
    else:
        grade = "C"
    return facts, grade, flags


def build_briefs(ws, cfg, run_date, explicit=None, only=None, limit=None, redo=False):
    leads, source_path = load_leads(ws, explicit)
    exclusions = read_exclusions(ws)
    overrides = read_overrides(ws)
    already = {r["lead_id"] for r in read_log(ws) if r.get("status") not in ("replaced", "skipped")}
    tiers = [fold(t) for t in as_list(cfg["audience"].get("tiers"))]
    never = [c.upper() for c in as_list(cfg["compliance"].get("never_contact_countries"))]
    max_run = limit if limit is not None else as_int(cfg["audience"].get("max_per_run"), 15)
    consent = [c.upper() for c in as_list(cfg["compliance"].get("consent_markets"))]
    consent_skip = fold(cfg["compliance"].get("consent_markets_action")) == "skip"
    per_month = as_int(cfg["channels"]["linkedin"].get("notes_per_month"), 0)
    budget = {"notes_left": None}
    if per_month > 0:
        used = sum(1 for r in read_log(ws) if r.get("channel") == "linkedin" and r.get("mode") == "connection_note"
                   and r.get("status") not in ("replaced", "skipped") and (r.get("date") or "")[:7] == run_date.isoformat()[:7])
        budget["notes_left"] = max(per_month - used, 0)
    briefs, skipped, waiting = [], [], []
    order = {"hot": 0, "warm": 1}

    def rank(lead):
        return (order.get(fold(lead.get("tier")), 2), -as_int(lead.get("score"), 0), lead.get("date") or "")

    for lead in sorted(leads, key=rank):
        lid = lead["lead_id"]
        if only and lid not in only:
            continue
        lead["country_code"] = country_code(lead.get("country"))

        def skip(reason):
            skipped.append({"lead_id": lid, "company": lead.get("company", ""), "reason": reason})

        tier = fold(lead.get("tier"))
        if not (lead.get("company") or "").strip() and not (lead.get("contact_name") or "").strip():
            skip("no_company_or_name")
            continue
        if tier and tiers and tier not in tiers:
            skip("tier_not_in_audience")
            continue
        kind = excluded_as(lead, exclusions)
        if kind:
            skip("excluded:" + kind)
            continue
        if lead["country_code"] and lead["country_code"] in never:
            skip("country_blocked")
            continue
        if not not_contacted(lead.get("outcome")):
            skip("already_contacted")
            continue
        if lid in already and not redo:
            skip("already_drafted")
            continue
        flags = []
        override = overrides.get(lid, {})
        known = (override.get("relationship") or lead.get("relationship") or "").strip()
        if lead["country_code"] in consent and not known:
            if consent_skip:
                skip("consent_market")
                continue
            flags.append("consent_market")
        if len(briefs) >= max_run:
            probe, closed, _ = channel_plan(cfg, lead, override, [])
            if probe:
                waiting.append(lid)
            else:
                skip("no_route:" + ",".join(sorted({b["reason"] for b in closed})))
            continue
        allowed, blocked, relationship = channel_plan(cfg, lead, override, flags, budget)
        if not allowed:
            skip("no_route:" + ",".join(sorted({b["reason"] for b in blocked})))
            continue
        facts, grade, fact_flags = facts_for(cfg, lead, run_date)
        flags += fact_flags
        if relationship:
            facts.append({"id": "r1", "kind": "relationship", "text": relationship, "source": "rep", "usable": True})
        if not tier:
            flags.append("tier_unknown")
        if not lead["country_code"]:
            flags.append("country_unknown")
        honorific, first = name_parts(lead.get("contact_name"))
        if not first:
            flags.append("no_contact_name")
        elif not honorific:
            flags.append("no_honorific")
        for item in allowed:
            item["tone"], item["tone_from"] = tone_for(cfg, lead["country_code"], item["channel"],
                                                       override.get("tone", "").strip())
            if first and script_of(first) and script_of(first) != ("latin" if item["tone"] == "en" else "arabic"):
                item["flags"].append("name_script_differs")
        signal_usable = any(f["kind"] == "signal" and f["usable"] for f in facts)
        angle = angle_for(lead.get("why_now")) if signal_usable else (
            "relationship" if relationship else "role_problem" if grade == "B" else "permission")
        briefs.append({
            "lead_id": lid, "company": lead.get("company", ""), "contact_name": lead.get("contact_name", ""),
            "first_name": first, "honorific": honorific, "title": lead.get("title", ""),
            "dmu_role": lead.get("dmu_role", ""), "country": lead.get("country", ""),
            "country_code": lead["country_code"], "industry": lead.get("industry", ""),
            "tier": lead.get("tier", ""), "score": lead.get("score", ""), "owner": lead.get("owner", ""),
            "relationship": relationship, "grade": grade, "suggested_angle": angle,
            "channels": allowed, "blocked_channels": blocked, "facts": facts,
            "hints": {k: lead[k] for k in ("opener", "handoff_note") if (lead.get(k) or "").strip()},
            "flags": flags})
    sender = cfg["sender"]
    return {
        "date": run_date.isoformat(), "version": VERSION, "lead_source": os.path.basename(source_path),
        "sender": {k: sender.get(k, "") for k in ("name", "first_name", "title", "company", "website", "signature")},
        "offer": cfg["offer"],
        "leads": briefs, "skipped": skipped, "waiting_for_next_run": waiting,
        "summary": {"leads_read": len(leads), "briefs": len(briefs), "skipped": len(skipped),
                    "waiting_for_next_run": len(waiting),
                    "messages_to_write": sum(1 for b in briefs for c in b["channels"] if c["action"] == "write"),
                    "by_grade": {g: sum(b["grade"] == g for b in briefs) for g in ("A", "B", "C")}}}


# ---------------------------------------------------------------- checking drafts

def first_sentence_after_greeting(body):
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    while lines and (len(lines[0]) <= 40 and any(fold(lines[0]).startswith(fold(g)) for g in GREETING_LINE)):
        lines.pop(0)
    return fold(lines[0]) + " " if lines else ""


def dialect_hits(body, tone):
    tokens = set()
    for token in ARABIC_TOKEN_RE.findall(_TASHKEEL.sub("", body)):
        folded = fold(token)
        tokens.add(folded)
        if len(folded) > 3 and folded[0] in ("و", "ف"):
            tokens.add(folded[1:])
    if tone == "ar-EG":
        wrong = GULF_MARKERS - {"يعطيك", "يعطيكم", "طال", "اشوفك", "هالشي"}
    elif tone == "ar-SA":
        wrong = EG_MARKERS | KUWAITI_EMIRATI
    elif tone == "ar-GULF":
        wrong = EG_MARKERS
    elif tone == "ar-WHITE":
        wrong = STRONG_FOR_WHITE
    elif tone == "ar-MSA":
        wrong = EG_MARKERS | GULF_MARKERS | SHARED_DIALECT
    else:
        return []
    return sorted(tokens & wrong)


def check_drafts(cfg, briefs, drafts):
    by_lead = {b["lead_id"]: b for b in briefs.get("leads", [])}
    rules = cfg["language_rules"]
    banned = [fold(p) for p in BANNED + tuple(as_list(rules.get("extra_banned_phrases")))]
    allowed_phrases = [fold(p) for p in as_list(rules.get("allowed_phrases"))]
    acronyms = {a.upper() for a in as_list(rules.get("acronyms"))} | {
        "CRM", "ICP", "SDR", "B2B", "B2C", "CEO", "CFO", "CTO", "CMO", "COO", "KSA", "UAE", "SAAS", "ERP",
        "HR", "ROI", "KPI", "API", "AI", "IT", "PDPL", "GCC", "MENA", "VP", "USA", "LLC", "SEO", "POS"}
    sender = cfg["sender"]
    sender_names = [fold(x) for x in as_list(sender.get("names")) + [sender.get("first_name"), sender.get("name")]
                    + as_list(sender.get("company_names")) + [sender.get("company")] if str(x or "").strip()]
    offer = cfg["offer"]
    base_numbers = (numbers_in(json.dumps(offer, ensure_ascii=False)) | numbers_in(" ".join(sender_names))
                    | {re.sub(r"[.,]", "", str(n)) for n in as_list(rules.get("allowed_numbers"))})
    results, seen_pairs = [], set()
    for draft in drafts:
        errors, warnings, details = [], [], {}

        def err(code, text=""):
            if code not in errors:
                errors.append(code)
                details[code] = text

        def warn(code, text=""):
            if code not in warnings and code not in errors:
                warnings.append(code)
                details[code] = text

        lid = str(draft.get("lead_id") or "")
        channel = fold(draft.get("channel"))
        tone = str(draft.get("tone") or "")
        subject = str(draft.get("subject") or "").strip()
        body = str(draft.get("body") or "").strip()
        result = {"lead_id": lid, "channel": channel, "tone": tone, "errors": errors, "warnings": warnings,
                  "details": details, "chars": len(body), "words": len(body.split()),
                  "subject_chars": len(subject)}
        results.append(result)
        brief = by_lead.get(lid)
        if not brief:
            err("unknown_lead", "no brief for this lead_id; run brief first")
            continue
        plan = next((c for c in brief["channels"] if c["channel"] == channel), None)
        if not plan:
            reason = next((b["reason"] for b in brief["blocked_channels"] if b["channel"] == channel), "not a channel")
            err("channel_not_allowed", reason)
            continue
        if (lid, channel) in seen_pairs:
            err("duplicate_draft", "two drafts for the same lead and channel")
            continue
        seen_pairs.add((lid, channel))
        result["company"] = brief["company"]
        result["grade"] = brief["grade"]
        if tone not in TONES:
            err("invalid_tone", "use one of " + ", ".join(TONES))
            tone = plan["tone"]
        elif tone != plan["tone"]:
            warn("tone_differs_from_brief", f"brief says {plan['tone']}")
        if not body:
            err("empty_body")
            continue
        text = (subject + "\n" + body)
        folded = fold(text)
        folded_body = fold(body)
        limits = plan["limits"]
        for flag in plan.get("flags", []) + [f for f in brief.get("flags", []) if f == "consent_market"]:
            warn(flag, FLAG_NOTES.get(flag, ""))

        hit = PLACEHOLDER_RE.search(text)
        if hit:
            err("placeholder_left", hit.group(0))

        # length
        if channel == "email":
            if not subject:
                err("subject_missing")
            elif len(subject) > limits["subject_max_chars"]:
                warn("subject_too_long", f"{len(subject)} characters, limit {limits['subject_max_chars']}")
            if result["words"] > limits["max_words"]:
                err("too_long", f"{result['words']} words, limit {limits['max_words']}")
            elif result["words"] < limits["min_words"]:
                warn("too_short", f"{result['words']} words, expected at least {limits['min_words']}")
        else:
            if len(body) > limits["max_chars"]:
                err("too_long", f"{len(body)} characters, limit {limits['max_chars']}")
            if channel == "linkedin" and limits.get("mode") == "inmail" and not subject:
                err("subject_missing")
            if channel == "linkedin" and limits.get("subject_max_chars") and len(subject) > limits["subject_max_chars"]:
                warn("subject_too_long", f"{len(subject)} characters, limit {limits['subject_max_chars']}")
        if subject:
            if re.match(r"\s*(re|fw|fwd|رد)\s*:", subject, re.IGNORECASE):
                err("fake_thread_subject", "a first message is not a reply")
            if fold(subject).strip(" ?!.") in [fold(s) for s in GENERIC_SUBJECTS]:
                warn("subject_generic", subject)

        # language
        share = arabic_share(body)
        if tone == "en" and share > 0.15:
            err("wrong_language", "the tone is English but the message is mostly Arabic")
        elif tone != "en" and share < 0.4:
            err("wrong_language", f"the tone is {tone} but less than 40% of the letters are Arabic")
        marks = dialect_hits(body, tone)
        if marks:
            warn("dialect_marker", "words that belong to another register: " + "، ".join(marks))

        # facts
        fact_by_id = {f["id"]: f for f in brief["facts"]}
        used = [str(x) for x in as_list(draft.get("facts_used"))]
        for fid in used:
            if fid not in fact_by_id:
                err("unknown_fact", fid)
            elif not fact_by_id[fid]["usable"]:
                err("unusable_fact", f"{fid}: {fact_by_id[fid].get('why_not', '')}")
        good = [fact_by_id[f] for f in used if f in fact_by_id and fact_by_id[f]["usable"]]
        if not used:
            warn("no_facts_used", "facts_used is empty, so nothing in the message can be traced")
        if brief["grade"] == "A" and not any(f["kind"] == "signal" for f in good):
            warn("signal_not_used", "this lead has a sourced reason to write now and the message does not use it")
        signal = next((f for f in brief["facts"] if f["kind"] == "signal"), None)
        if signal and (signal in good or not signal["usable"]):
            said = [w for w in RECENCY + RECENCY_DAYS if fold(w) in folded] if not signal.get("recent") else [
                w for w in RECENCY_DAYS if fold(w) in folded and (signal.get("age_days") or 0) > 14]
            if said:
                when = f"is dated {signal['date']}" if signal.get("date") else "has no date"
                err("stale_signal_called_recent", f"'{said[0]}' but the signal {when}")
        grounded = set(base_numbers) | numbers_in(brief["company"]) | numbers_in(brief["contact_name"])
        for fact in good:
            grounded |= numbers_in(fact["text"]) | numbers_in(fact.get("date", ""))
        loose = sorted(n for n in numbers_in(URL_RE.sub(" ", text)) if n not in grounded)
        if loose:
            err("ungrounded_number", "numbers that are in no fact you cited: " + ", ".join(loose))
        for fact in brief["facts"]:
            if fact["kind"] == "proof" and fact.get("client") and not fact.get("may_name_client"):
                if contains_phrase(folded, fold(fact["client"])):
                    err("client_named_without_permission", fact["client"])

        # honesty
        if not brief.get("relationship"):
            said = [p for p in PRIOR_CONTACT if fold(p) in folded]
            if said:
                err("claims_prior_contact", f"'{said[0]}' but there is no recorded relationship")
        said = [p for p in banned if p and p in folded and not any(a and p in a and a in folded for a in allowed_phrases)]
        if said:
            err("banned_phrase", said[0])
        for other in briefs.get("leads", []):
            if other["lead_id"] == lid:
                continue
            mine, theirs = core_company(brief["company"]), core_company(other["company"])
            if len(theirs) >= 4 and theirs != mine and theirs not in mine and mine not in theirs \
                    and contains_phrase(folded, theirs):
                err("other_lead_mentioned", other["company"])
            their_name = fold(other["contact_name"])
            if len(their_name) >= 6 and their_name != fold(brief["contact_name"]) and contains_phrase(folded, their_name):
                err("other_lead_mentioned", other["contact_name"])

        # craft
        said = [c for c in CLICHES if fold(c) in folded]
        if said:
            warn("cliche_opener", said[0])
        if channel == "email" and first_sentence_after_greeting(body).startswith(SELF_FIRST):
            warn("self_first_opener", "the first sentence is about the sender, not the reader")
        questions = folded_body.count("?")
        if questions > (2 if channel == "email" else 1):
            warn("multiple_asks", f"{questions} questions; a first message asks for one thing")
        links = URL_RE.findall(text)
        max_links = limits.get("max_links", 0 if channel != "linkedin" or limits.get("mode") == "connection_note" else 1)
        if len(links) > max_links:
            warn("links_over_limit", f"{len(links)} links, limit {max_links}")
        if any(s in link.lower() for link in links for s in SHORTENERS):
            warn("shortener_link", "link shorteners look like spam and hide where they go")
        if text.count("!") > 1:
            warn("too_many_exclamations")
        caps = [w for w in re.findall(r"\b[A-Z]{4,}\b", text) if w not in acronyms
                and fold(w) not in fold(brief["company"]) and fold(w) not in " ".join(sender_names)]
        if caps:
            warn("shouting_caps", caps[0])
        emojis = len(EMOJI_RE.findall(text))
        if emojis > (limits.get("max_emojis", 0)):
            warn("emoji_over_limit", f"{emojis} emoji, limit {limits.get('max_emojis', 0)}")
        first = fold(brief["first_name"])
        if first and "generic_mailbox" not in plan.get("flags", []) and "name_script_differs" not in plan.get("flags", []) \
                and not contains_phrase(folded, first):
            warn("name_missing", "the person's name is not in the message")
        company = core_company(brief["company"])
        if company and script_of(brief["company"]) == script_of(body) and brief["grade"] in ("A", "B") \
                and not contains_phrase(folded, company) and company.split(" ")[0] not in folded:
            warn("company_missing", "the company is not named")
        if channel == "whatsapp" and sender_names and not any(contains_phrase(folded, n) for n in sender_names):
            err("sender_not_identified", "a WhatsApp from an unknown number must say who is writing")
        if channel == "email":
            lines = [fold(x) for x in as_list(sender.get("email_optout_lines"))
                     + list((sender.get("email_optout_line") or {}).values()) if str(x or "").strip()]
            has_optout = any(l in folded for l in lines) or any(fold(m) in folded for m in OPTOUT_MARKS)
            if not has_optout and limits["optout"] == "required":
                err("optout_missing", "this market needs a way to say no in the first email")
            elif not has_optout and limits["optout"] == "recommended":
                warn("optout_recommended", "add one plain line that makes it easy to say no")
        result["_strip"] = [fold(brief["company"]), fold(brief["contact_name"]), first]

    # the same message sent to everyone
    for i, a in enumerate(results):
        for b in results[i + 1:]:
            if "_strip" not in a or "_strip" not in b or a["channel"] != b["channel"] or a["lead_id"] == b["lead_id"]:
                continue
            ta = strip_tokens(next(d for d in drafts if d.get("lead_id") == a["lead_id"]
                                   and fold(d.get("channel")) == a["channel"]), a["_strip"])
            tb = strip_tokens(next(d for d in drafts if d.get("lead_id") == b["lead_id"]
                                   and fold(d.get("channel")) == b["channel"]), b["_strip"])
            if len(ta) > 60 and difflib.SequenceMatcher(None, ta, tb).ratio() >= 0.85:
                for item, other in ((a, b), (b, a)):
                    if "template_feel" not in item["warnings"]:
                        item["warnings"].append("template_feel")
                        item["details"]["template_feel"] = "almost the same text as the message to " + other.get("company", other["lead_id"])
    for r in results:
        r.pop("_strip", None)
    expected = {(b["lead_id"], c["channel"]) for b in briefs.get("leads", []) for c in b["channels"]
                if c["action"] == "write"}
    missing = sorted(expected - {(r["lead_id"], r["channel"]) for r in results})
    return {"results": results,
            "summary": {"drafts": len(results), "clean": sum(not r["errors"] and not r["warnings"] for r in results),
                        "with_errors": sum(bool(r["errors"]) for r in results),
                        "with_warnings_only": sum(bool(r["warnings"]) and not r["errors"] for r in results),
                        "not_written_yet": [{"lead_id": l, "channel": c} for l, c in missing]}}


def strip_tokens(draft, tokens):
    text = fold(draft.get("body"))
    for token in sorted((t for t in tokens if t), key=len, reverse=True):
        text = text.replace(token, " ")
    return re.sub(r"\s+", " ", text)


def load_drafts(path):
    data = read_json(path, "drafts file")
    drafts = data.get("drafts", data) if isinstance(data, dict) else data
    if not isinstance(drafts, list) or not all(isinstance(d, dict) for d in drafts):
        raise Fail("the drafts file must hold a list of drafts, or an object with a 'drafts' list")
    return drafts


def briefs_path(ws, run_date):
    return os.path.join(ws, "outreach", f"briefs-{run_date.isoformat()}.json")


def load_briefs(ws, run_date):
    path = briefs_path(ws, run_date)
    if not os.path.exists(path):
        raise Fail(f"no briefs for {run_date.isoformat()}. Run brief first (with the same --date).")
    return read_json(path, "briefs file")


# ---------------------------------------------------------------- commands

def cmd_init(args):
    ws = args.workspace
    os.makedirs(os.path.join(ws, "outreach"), exist_ok=True)
    created, kept = [], []
    names = ["outreach-config.json", "voice.md", "outreach-log.csv", "outreach-overrides.csv"]
    has_sheet = os.path.exists(os.path.join(ws, "lead-sheet.csv"))
    if args.standalone or not has_sheet:
        names.append("leads.csv")
    for name in names:
        target = os.path.join(ws, name)
        if os.path.exists(target):
            kept.append(name)
            continue
        write_file(target, read_text(os.path.join(templates_dir(), name)))
        created.append(name)
    return {"ok": True, "workspace": ws, "created": created, "kept": kept,
            "works_with_ai_sdr_sheet": has_sheet,
            "next": "Run the setup interview, fill outreach-config.json and voice.md, then run validate."}


def cmd_validate(args):
    ws = args.workspace
    path = os.path.join(ws, "outreach-config.json")
    if not os.path.exists(path):
        raise Fail(f"outreach-config.json not found in {ws}. Run: outreach.py init -w {ws}")
    cfg = deep_merge(default_config(), read_json(path, "outreach-config.json"))
    errors, warnings = shape_errors(cfg), []
    if not errors:
        sender, offer, ch = cfg["sender"], cfg["offer"], cfg["channels"]
        if as_bool(cfg.get("_template")):
            errors.append("_template is still true: finish setup, then set it to false")
        if not str(sender.get("name") or "").strip():
            errors.append("sender.name is empty")
        if not str(sender.get("company") or "").strip():
            errors.append("sender.company is empty")
        if not str(offer.get("one_liner") or "").strip():
            errors.append("offer.one_liner is empty: one sentence on what you do and for whom")
        if not [p for p in cfg.get("proof_points") or [] if isinstance(p, dict) and str(p.get("text") or "").strip()]:
            warnings.append("no proof_points: messages will have no result or client to point to")
        for i, point in enumerate(cfg.get("proof_points") or []):
            if isinstance(point, dict) and str(point.get("client") or "").strip() and "may_name_client" not in point:
                warnings.append(f"proof_points[{i}] names a client but does not say may_name_client")
        if as_bool(ch["email"].get("enabled", True)) and ch["email"].get("optout") != "off" and not any(
                str(v or "").strip() for v in (sender.get("email_optout_line") or {}).values()):
            warnings.append("sender.email_optout_line is empty: write the one line you use to make it easy to say no")
        if as_bool(ch["email"].get("enabled", True)) and not str(sender.get("signature") or "").strip():
            warnings.append("sender.signature is empty: emails will end with no name or company")
        if ch["whatsapp"].get("policy") == "always" and as_bool(ch["whatsapp"].get("enabled", True)):
            warnings.append("whatsapp.policy is 'always': cold WhatsApp gets numbers reported and banned; "
                            "see references/compliance.md")
        if as_int(ch["linkedin"].get("note_max_chars"), 200) > 300:
            warnings.append("linkedin.note_max_chars is above 300, the most LinkedIn has allowed in a connection note")
        if fold((offer.get("cta") or {}).get("default")) == "meeting" and not str(
                (offer.get("cta") or {}).get("booking_link") or "").strip():
            warnings.append("offer.cta.default is 'meeting' with no booking_link: the message can only propose times")
        voice = os.path.join(ws, "voice.md")
        if not os.path.exists(voice):
            warnings.append("voice.md is missing: run init")
        elif "_template: true" in read_text(voice):
            warnings.append("voice.md is still the template: fill it in setup step 3")
        try:
            load_leads(ws)
        except Fail as exc:
            warnings.append(str(exc))
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def cmd_brief(args):
    ws = args.workspace
    cfg = load_config(ws)
    run_date = parse_date(args.date) if args.date else dt.date.today()
    if not run_date:
        raise Fail("--date must look like 2026-03-10")
    only = set(as_list(args.lead)) or None
    briefs = build_briefs(ws, cfg, run_date, args.infile, only, args.limit, args.redo)
    if only:
        found = {b["lead_id"] for b in briefs["leads"]} | {s["lead_id"] for s in briefs["skipped"]}
        briefs["summary"]["lead_not_found"] = sorted(only - found)
    write_file(briefs_path(ws, run_date), json.dumps(briefs, ensure_ascii=False, indent=2) + "\n")
    out = dict(briefs)
    out["briefs_file"] = briefs_path(ws, run_date)
    return out


def cmd_check(args):
    ws = args.workspace
    cfg = load_config(ws)
    run_date = parse_date(args.date) if args.date else dt.date.today()
    if not run_date:
        raise Fail("--date must look like 2026-03-10")
    report = check_drafts(cfg, load_briefs(ws, run_date), load_drafts(args.infile))
    report["ok"] = report["summary"]["with_errors"] == 0
    return report


def send_link(channel, to, subject, body):
    if channel == "email":
        return "mailto:" + urllib.parse.quote(to) + "?" + urllib.parse.urlencode(
            {"subject": subject, "body": body}, quote_via=urllib.parse.quote)
    if channel == "whatsapp":
        return "https://wa.me/" + re.sub(r"\D", "", to) + "?text=" + urllib.parse.quote(body)
    return to


def cmd_commit(args):
    ws = args.workspace
    cfg = load_config(ws)
    run_date = parse_date(args.date) if args.date else dt.date.today()
    if not run_date:
        raise Fail("--date must look like 2026-03-10")
    briefs = load_briefs(ws, run_date)
    drafts = load_drafts(args.infile)
    report = check_drafts(cfg, briefs, drafts)
    by_lead = {b["lead_id"]: b for b in briefs["leads"]}
    log = read_log(ws)
    filed, held, repeated = [], [], []
    signature = str(cfg["sender"].get("signature") or "").strip()
    existing = {(r["lead_id"], r["channel"]) for r in log if r.get("status") not in ("replaced", "skipped")}
    today = {(r["lead_id"], r["channel"]) for r in log if r.get("date") == run_date.isoformat()
             and r.get("status") not in ("replaced", "skipped")}
    for draft, result in zip(drafts, report["results"]):
        lid, channel = result["lead_id"], result["channel"]
        if result["errors"]:
            held.append({"lead_id": lid, "channel": channel, "company": result.get("company", ""),
                         "errors": result["errors"], "details": {e: result["details"].get(e, "") for e in result["errors"]}})
            continue
        if (lid, channel) in existing:
            if not args.redo or (lid, channel) in today and not args.redo:
                repeated.append({"lead_id": lid, "channel": channel})
                continue
            for row in log:
                if row["lead_id"] == lid and row["channel"] == channel and row.get("status") in ("drafted", "approved"):
                    row["status"] = "replaced"
        brief = by_lead[lid]
        plan = next(c for c in brief["channels"] if c["channel"] == channel)
        body = str(draft.get("body") or "").strip()
        if channel == "email" and signature and fold(signature.splitlines()[0]) not in fold(body):
            body = body + "\n\n" + signature
        subject = str(draft.get("subject") or "").strip()
        row = {"date": run_date.isoformat(), "lead_id": lid, "company": brief["company"],
               "contact_name": brief["contact_name"], "channel": channel, "tone": result["tone"],
               "angle": key_of(draft.get("angle")) or brief["suggested_angle"], "grade": brief["grade"],
               "status": "drafted", "subject": subject, "chars": len(body), "words": len(body.split()),
               "facts_used": " ".join(str(x) for x in as_list(draft.get("facts_used"))),
               "warnings": " ".join(result["warnings"]), "owner": brief.get("owner", ""),
               "sent_date": "", "reply_date": "", "mode": plan["limits"].get("mode", ""), "note": ""}
        log.append(row)
        existing.add((lid, channel))
        filed.append({"row": row, "brief": brief, "plan": plan, "body": body, "result": result,
                      "why": str(draft.get("why") or draft.get("notes") or "").strip()})
    if filed or any(r.get("status") == "replaced" for r in log):
        write_csv(os.path.join(ws, "outreach-log.csv"), LOG_HEADER, log)
    pack = pack_path = sheet_path = ""
    if filed or held:
        lang = rep_language(ws, cfg)
        pack_path = os.path.join(ws, "outreach", f"{run_date.isoformat()}.md")
        sheet_path = os.path.join(ws, "outreach", f"{run_date.isoformat()}.csv")
        previous = []
        if os.path.exists(sheet_path):
            previous = [r for r in read_csv(sheet_path)
                        if (r.get("lead_id"), r.get("channel")) not in {(f["row"]["lead_id"], f["row"]["channel"]) for f in filed}]
        sheet_rows = previous + [{
            "lead_id": f["row"]["lead_id"], "company": f["row"]["company"], "contact_name": f["row"]["contact_name"],
            "title": f["brief"]["title"], "owner": f["row"]["owner"], "channel": f["row"]["channel"],
            "tone": f["row"]["tone"], "to": f["plan"]["to"], "subject": f["row"]["subject"], "message": f["body"],
            "send_link": send_link(f["row"]["channel"], f["plan"]["to"], f["row"]["subject"], f["body"]),
            "read_before_sending": " ".join(f["result"]["warnings"]), "status": "drafted"} for f in filed]
        write_csv(sheet_path, ["lead_id", "company", "contact_name", "title", "owner", "channel", "tone", "to",
                               "subject", "message", "send_link", "read_before_sending", "status"], sheet_rows, bom=True)
        pack = render_pack(LABELS[lang], run_date, filed, held, briefs, os.path.exists(pack_path) and read_text(pack_path))
        write_file(pack_path, pack)
    return {"ok": not held, "date": run_date.isoformat(),
            "filed": [{"lead_id": f["row"]["lead_id"], "channel": f["row"]["channel"], "company": f["row"]["company"],
                       "warnings": f["result"]["warnings"]} for f in filed],
            "held_back": held, "already_filed": repeated,
            "summary": {"filed": len(filed), "held_back": len(held), "already_filed": len(repeated),
                        "not_written_yet": report["summary"]["not_written_yet"]},
            "pack": pack_path, "sheet": sheet_path, "sent": 0,
            "note": "Nothing was sent. The pack and the sheet hold drafts for a person to send."}


def render_pack(L, run_date, filed, held, briefs, previous_text):
    lines = []
    if previous_text and previous_text.strip():
        lines += [previous_text.rstrip(), "", "---", ""]
    else:
        lines += [f"# {L['title']}: {run_date.isoformat()}", "", f"> {L['nothing']}", ""]
    for f in filed:
        row, brief, plan = f["row"], f["brief"], f["plan"]
        who = " · ".join(x for x in (brief["contact_name"], brief["title"]) if x)
        lines += [f"## {brief['company']}" + (f": {who}" if who else ""), "",
                  f"- **{L['lead']}:** `{row['lead_id']}` · {brief.get('tier') or '-'} · {brief.get('score') or '-'}",
                  f"- **{L['channel']}:** {row['channel']} · **{L['tone']}:** {row['tone']} · "
                  f"**{L['angle']}:** {row['angle']} · **{L['grade']}:** {row['grade']}",
                  f"- **{L['to']}:** {plan['to']}"]
        if row["subject"]:
            lines += ["", f"**{L['subject']}:** {row['subject']}"]
        lines += ["", f"**{L['message']}:**", "", "```text", f["body"], "```", ""]
        if f["why"]:
            lines += [f"**{L['why']}:** {f['why']}", ""]
        used = [x for x in brief["facts"] if x["id"] in row["facts_used"].split()]
        if used:
            lines.append(f"**{L['facts']}:**")
            lines += [f"- `{x['id']}` {x['text']}" + (f" ({x['source']}"
                      + (f", {x['date']}" if x.get("date") else "") + ")" if x.get("source") else "") for x in used]
            lines.append("")
        if f["result"]["warnings"]:
            lines.append(f"**{L['read']}:**")
            lines += [f"- `{w}`" + (f": {f['result']['details'][w]}" if f["result"]["details"].get(w) else "")
                      for w in f["result"]["warnings"]]
            lines.append("")
    if held:
        lines += [f"## {L['held']}", ""]
        lines += [f"- `{h['lead_id']}` {h['company']} ({h['channel']}): " + ", ".join(
            f"`{e}`" + (f" {h['details'][e]}" if h["details"].get(e) else "") for e in h["errors"]) for h in held]
        lines.append("")
    if briefs.get("skipped") and not (previous_text and previous_text.strip()):
        lines += [f"## {L['skipped']}", ""]
        lines += [f"- `{s['lead_id']}` {s['company']}: `{s['reason']}`" for s in briefs["skipped"]]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def apply_mark(ws, log, lead, channel, status, when, note, exclusions_added):
    status = key_of(status)
    if status not in STATUSES or status in ("drafted", "replaced"):
        return "unknown_status"
    rows = [r for r in log if r.get("lead_id") == lead and (not channel or r.get("channel") == channel)
            and r.get("status") != "replaced"]
    if not rows:
        return "no_draft_found"
    if not channel and len({r["channel"] for r in rows}) > 1:
        return "say_which_channel"
    row = rows[-1]
    current = row.get("status", "drafted")
    if current in TERMINAL and status != current:
        return "already_" + current
    if status in STATUS_RANK and current in STATUS_RANK and STATUS_RANK[status] < STATUS_RANK[current]:
        return "already_" + current
    row["status"] = status
    if status in COUNTS_AS_SENT and not row.get("sent_date"):
        row["sent_date"] = when
    if status in COUNTS_AS_REPLY:
        row["reply_date"] = when
    if note:
        row["note"] = (row.get("note", "") + " " + note).strip()
    if status == "opted_out":
        exclusions_added.append(row)
    return "ok"


def cmd_mark(args):
    ws = args.workspace
    load_config(ws)
    log = read_log(ws)
    if not log:
        raise Fail("outreach-log.csv is empty: nothing has been drafted yet")
    today = (parse_date(args.date) or dt.date.today()).isoformat() if args.date else dt.date.today().isoformat()
    updates = []
    if args.infile:
        for row in read_csv(args.infile):
            updates.append((row.get("lead_id", ""), fold(row.get("channel")), row.get("status", ""),
                            (parse_date(row.get("date")) or dt.date.fromisoformat(today)).isoformat(),
                            row.get("note") or ""))
    elif args.lead and args.status:
        updates.append((args.lead, fold(args.channel), args.status, today, args.note or ""))
    else:
        raise Fail("give --lead, --status (and --channel), or --in updates.csv")
    applied, refused, opted = [], [], []
    for lead, channel, status, when, note in updates:
        outcome = apply_mark(ws, log, lead, channel, status, when, note, opted)
        (applied if outcome == "ok" else refused).append(
            {"lead_id": lead, "channel": channel, "status": key_of(status), "result": outcome})
    if applied:
        write_csv(os.path.join(ws, "outreach-log.csv"), LOG_HEADER, log)
    added = 0
    if opted:
        leads = {}
        try:
            leads = {l["lead_id"]: l for l in load_leads(ws)[0]}
        except Fail:
            pass
        path = os.path.join(ws, "exclusions.csv")
        rows, new_rows = read_csv(path), []
        known = {fold(r.get("email")) for r in rows if r.get("email")} | {
            linkedin_key(r.get("linkedin_url")) for r in rows if r.get("linkedin_url")}
        for row in opted:
            lead = leads.get(row["lead_id"], {})
            email, url = (lead.get("email") or "").strip(), (lead.get("linkedin_url") or "").strip()
            if (email and fold(email) in known) or (not email and url and linkedin_key(url) in known):
                continue
            if not email and not url:
                continue
            new_rows.append({"type": "dnc", "company": "", "domain": "", "email": email,
                         "contact_name": row.get("contact_name", ""), "linkedin_url": url if not email else "",
                         "note": f"opted out {row.get('reply_date', '')} ({row['channel']})"})
            known.add(fold(email) if email else linkedin_key(url))
            added += 1
        if added:
            append_csv(path, EXCLUSION_HEADER, new_rows)
    return {"ok": not refused, "applied": applied, "not_applied": refused, "added_to_do_not_contact": added}


def cmd_stats(args):
    ws = args.workspace
    load_config(ws)
    log = [r for r in read_log(ws) if r.get("status") != "replaced"]

    def block(rows):
        sent = [r for r in rows if r.get("status") in COUNTS_AS_SENT]
        replies = [r for r in sent if r.get("status") in COUNTS_AS_REPLY]
        positive = [r for r in sent if r.get("status") == "positive"]
        return {"drafted": len(rows), "sent": len(sent), "replies": len(replies), "positive": len(positive),
                "bounced": sum(r.get("status") == "bounced" for r in sent),
                "opted_out": sum(r.get("status") == "opted_out" for r in sent),
                "reply_rate": round(len(replies) / len(sent), 3) if sent else None,
                "positive_rate": round(len(positive) / len(sent), 3) if sent else None,
                "small_sample": len(sent) < 30}

    def split(field):
        return {value: block([r for r in log if (r.get(field) or "-") == value])
                for value in sorted({r.get(field) or "-" for r in log})}

    waiting = [r for r in log if r.get("status") in ("drafted", "approved")]
    return {"ok": True, "total": block(log), "by_channel": split("channel"), "by_tone": split("tone"),
            "by_grade": split("grade"), "by_angle": split("angle"),
            "drafts_not_sent_yet": len(waiting),
            "note": "A rate with small_sample true rests on fewer than 30 sent messages: treat it as a hint, "
                    "not as proof that one tone or angle works better."}


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="ai-outreach helper. It never sends anything.")
    sub = parser.add_subparsers(dest="command")

    def add(name, func, **flags):
        p = sub.add_parser(name)
        p.add_argument("-w", "--workspace", required=True)
        p.set_defaults(func=func)
        if flags.get("date"):
            p.add_argument("--date")
        if flags.get("infile"):
            p.add_argument("--in", dest="infile", required=flags["infile"] == "required")
        return p

    add("init", cmd_init).add_argument("--standalone", action="store_true")
    add("validate", cmd_validate)
    p = add("brief", cmd_brief, date=True, infile="optional")
    p.add_argument("--limit", type=int)
    p.add_argument("--lead", action="append")
    p.add_argument("--redo", action="store_true")
    add("check", cmd_check, date=True, infile="required")
    add("commit", cmd_commit, date=True, infile="required").add_argument("--redo", action="store_true")
    p = add("mark", cmd_mark, date=True, infile="optional")
    p.add_argument("--lead")
    p.add_argument("--channel", default="")
    p.add_argument("--status")
    p.add_argument("--note")
    add("stats", cmd_stats)
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        if not os.path.isdir(args.workspace) and args.command != "init":
            raise Fail(f"workspace folder not found: {args.workspace}")
        result = args.func(args)
    except Fail as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
