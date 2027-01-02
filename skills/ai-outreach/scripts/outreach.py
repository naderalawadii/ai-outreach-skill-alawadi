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
import contextlib
import csv
import datetime as dt
import difflib
import functools
import hashlib
import html
import io
import json
import os
import re
import secrets
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile

VERSION = "1.6.1"

TONES = ("ar-EG", "ar-SA", "ar-GULF", "ar-WHITE", "ar-MSA", "en")
CHANNELS = ("email", "linkedin", "whatsapp")
LINKEDIN_MODES = ("connection_note", "message", "inmail")
WHATSAPP_POLICIES = ("warm_only", "hold", "always", "never")
OPTOUT_MODES = ("required", "recommended", "off")
STATUSES = ("drafted", "approved", "sent", "replied", "positive", "negative",
            "bounced", "opted_out", "skipped", "wrong_person", "replaced")
STATUS_RANK = {"drafted": 0, "approved": 1, "sent": 2, "replied": 3, "positive": 4, "negative": 4}
# what a person may type in the log's status column
STATUS_NAMES = {"opt_out": "opted_out", "optout": "opted_out", "unsubscribed": "opted_out", "unsubscribe": "opted_out",
                "stop": "opted_out", "do_not_contact": "opted_out", "dnc": "opted_out", "not_interested": "negative",
                "declined": "negative", "rejected": "negative", "no": "negative", "interested": "positive",
                "meeting": "positive", "booked": "positive", "reply": "replied", "answered": "replied", "bounce": "bounced",
                "draft": "drafted", "on_hold": "drafted", "": "drafted",
                "اتبعتت": "sent", "تم_الارسال": "sent", "ارسلت": "sent", "رد": "replied", "مهتم": "positive",
                "مهتمه": "positive", "مش_مهتم": "negative", "مش_مهتمه": "negative", "غير_مهتم": "negative",
                "غير_مهتمه": "negative", "رفض": "negative", "ماتبعتش": "skipped", "no_reply": "sent",
                "wrong_number": "wrong_person", "not_them": "wrong_person", "رقم_غلط": "wrong_person", "الرقم_غلط": "wrong_person",
                "مش_هو": "wrong_person", "شخص_غلط": "wrong_person"}
CHANNEL_NAMES = {"wa": "whatsapp", "whats_app": "whatsapp", "whats": "whatsapp", "واتساب": "whatsapp", "واتس": "whatsapp",
                 "e_mail": "email", "mail": "email", "ايميل": "email", "الايميل": "email", "linked_in": "linkedin",
                 "li": "linkedin", "لينكدان": "linkedin", "لينكد_ان": "linkedin"}
TERMINAL = ("bounced", "opted_out", "skipped", "wrong_person", "replaced")
NOT_WRITTEN = ("skipped", "wrong_person", "replaced")                 # the lead has not had this message
COUNTS_AS_SENT = ("sent", "replied", "positive", "negative", "bounced", "opted_out")
STAYS_AWAY = {"opted_out": "opted out", "negative": "said no"}       # the message promised not to write again
COUNTS_AS_REPLY = ("replied", "positive", "negative", "opted_out")

LOG_HEADER = ["date", "lead_id", "company", "contact_name", "channel", "tone", "angle", "grade",
              "status", "subject", "chars", "words", "facts_used", "warnings", "owner",
              "sent_date", "reply_date", "mode", "note", "to", "cta", "variant"]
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
    "company": ("company", "company_name", "account", "account_name", "organisation", "organization", "employer", "الشركة",
                "شركة", "اسم_الشركة", "شركته", "المؤسسة", "الجهة", "العميل"),
    "contact_name": ("contact_name", "name", "full_name", "contact", "contact_person", "person", "الاسم", "اسم", "الاسم_الكامل",
                     "الاسم_بالكامل", "اسم_العميل", "المسؤول_في_الشركة", "الشخص", "جهة_الاتصال"),
    "first_name": ("first_name", "firstname", "given_name", "الاسم_الاول"),
    "last_name": ("last_name", "lastname", "surname", "family_name", "الاسم_الاخير", "اسم_العائلة"),
    "title": ("title", "job_title", "position", "role", "المسمى", "المسمى_الوظيفي", "الوظيفة", "وظيفته", "المنصب", "منصبه",
              "شغلته", "الدور"),
    "dmu_role": ("dmu_role", "buying_role"),
    "email": ("email", "work_email", "email_address", "e_mail", "business_email", "primary_email", "email_1",
              "الايميل", "ايميل", "ايميله", "الميل", "البريد", "بريد", "البريد_الالكتروني"),
    "email_status": ("email_status", "verification", "email_verification"),
    "phone": ("phone", "mobile", "whatsapp", "phone_number", "mobile_number", "mobile_phone", "direct_phone",
              "whatsapp_number", "telephone", "tel", "cell", "الهاتف", "هاتف", "الموبايل", "موبايل", "الجوال", "جوال", "التليفون",
              "تليفون", "تلفون", "التلفون", "الرقم", "رقمه", "رقم_التليفون", "رقم_التلفون", "الواتساب", "واتساب", "رقم_الهاتف",
              "رقم_الموبايل", "رقم_الجوال", "رقم_الواتساب"),
    "linkedin_url": ("linkedin_url", "linkedin", "profile", "linkedin_profile", "linkedin_profile_url",
                     "person_linkedin_url", "contact_linkedin_url", "profile_url", "لينكدان", "لينكد_ان"),
    "country": ("country", "market", "country_region", "الدولة", "دولة", "البلد", "بلد"),
    "city": ("city", "location", "town", "governorate", "region", "المدينة", "مدينة", "المحافظة", "المنطقة", "الموقع", "العنوان", "المكان"),
    "industry": ("industry", "sector", "الصناعة", "القطاع", "المجال"),
    "why_now": ("why_now", "signal", "trigger", "reason", "news", "latest_news", "recent_news", "السبب", "الاشارة", "الخبر", "خبر",
                "اخبار", "الاخبار", "اخر_الاخبار", "اخر_خبر", "جديدهم"),
    "signal_type": ("signal_type", "top_signal", "trigger_type"),
    "signal_date": ("signal_date", "trigger_date", "news_date", "تاريخ_الخبر"),
    "source_url": ("source_url", "signal_source", "source", "link", "url", "news_link", "المصدر", "اللينك", "لينك", "لينك_الخبر", "الرابط", "رابط",
                   "رابط_الخبر"),
    "relationship": ("relationship", "prior_contact", "warm", "علاقة", "العلاقة", "اعرفه_منين", "تعرفه_منين"),
    "opener": ("opener",),
    "handoff_note": ("handoff_note", "note", "notes", "comment", "comments", "remarks", "ملاحظات", "ملاحظة", "الملاحظات", "تعليق", "تعليقات"),
    "outcome": ("outcome", "result", "النتيجة"),
    "domain": ("domain", "website"),
}

COUNTRIES = {
    "EG": ("eg", "egy", "egypt", "مصر", "جمهوريه مصر العربيه"),
    "SA": ("sa", "ksa", "sau", "saudi", "saudi arabia", "kingdom of saudi arabia", "السعوديه",
           "المملكه العربيه السعوديه", "المملكه", "arabia"),
    "AE": ("ae", "uae", "are", "united arab emirates", "emirates", "الامارات", "الامارات العربيه المتحده",
           "dubai", "abu dhabi", "دبي", "ابوظبي", "ابو ظبي"),
    "KW": ("kw", "kwt", "kuwait", "الكويت"),
    "QA": ("qa", "qat", "qatar", "قطر"),
    "BH": ("bh", "bhr", "bahrain", "البحرين"),
    "OM": ("om", "omn", "oman", "عمان", "سلطنه عمان"),
    "JO": ("jo", "jor", "jordan", "الاردن", "المملكه الاردنيه الهاشميه", "المملكه الاردنيه"),
    "LB": ("lb", "lbn", "lebanon", "لبنان"),
    "IQ": ("iq", "irq", "iraq", "العراق"),
    "SY": ("sy", "syr", "syria", "سوريا"),
    "PS": ("ps", "pse", "palestine", "فلسطين"),
    "YE": ("ye", "yem", "yemen", "اليمن"),
    "LY": ("ly", "lby", "libya", "ليبيا"),
    "TN": ("tn", "tun", "tunisia", "تونس"),
    "DZ": ("dz", "dza", "algeria", "الجزائر"),
    "MA": ("ma", "mar", "morocco", "المغرب", "المملكه المغربيه"),
    "SD": ("sd", "sdn", "sudan", "السودان"),
    "US": ("us", "usa", "united states", "united states of america", "america", "امريكا"),
    "GB": ("gb", "uk", "gbr", "united kingdom", "england", "britain", "scotland", "wales", "great britain",
           "بريطانيا", "المملكه المتحده", "انجلترا"),
    "CA": ("ca", "can", "canada", "كندا"),
    "DE": ("de", "deu", "germany", "المانيا"),
    "FR": ("fr", "fra", "france", "فرنسا"),
    "TR": ("tr", "tur", "turkey", "turkiye", "türkiye", "تركيا"),
    "IN": ("in", "ind", "india", "الهند"),
}
# A city stands for its country only when the cell names no country.
CITIES = {
    "SA": ("riyadh", "jeddah", "jidda", "dammam", "khobar", "al khobar", "dhahran", "makkah", "mecca", "madinah",
           "medina", "الرياض", "جده", "الدمام", "الخبر", "الظهران", "مكه", "مكه المكرمه", "المدينه المنوره"),
    "EG": ("cairo", "new cairo", "giza", "alexandria", "القاهره", "القاهره الجديده", "الجيزه", "الاسكندريه"),
    "AE": ("sharjah", "ajman", "الشارقه", "عجمان"),
    "KW": ("kuwait city", "مدينه الكويت"), "QA": ("doha", "الدوحه"), "BH": ("manama", "المنامه"),
    "OM": ("muscat", "مسقط"), "JO": ("amman", "عمان الاردن"), "LB": ("beirut", "بيروت"),
    "IQ": ("baghdad", "erbil", "بغداد", "اربيل"), "MA": ("casablanca", "rabat", "الدار البيضاء", "الرباط"),
    "TN": ("tunis",), "SD": ("khartoum", "الخرطوم"), "LY": ("tripoli", "طرابلس"), "DZ": ("algiers",),
}
# Two letters after a comma are as likely a US state as a country ("Boston, MA"), so only these count there.
SAFE_TWO_LETTERS = ("eg", "sa", "ae", "kw", "qa", "bh", "jo", "lb", "us", "uk", "gb")
US_STATES = set(("al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh "
                 "ok or pa ri sc sd tn tx ut vt va wa wv wi wy dc").split())
US_STATE_NAMES = ("alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida",
                  "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine", "maryland",
                  "massachusetts", "michigan", "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada",
                  "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio",
                  "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota", "tennessee",
                  "texas", "utah", "vermont", "virginia", "washington", "west virginia", "wisconsin", "wyoming")
CALLING_CODES = {"EG": "20", "SA": "966", "AE": "971", "KW": "965", "QA": "974", "BH": "973", "OM": "968",
                 "JO": "962", "LB": "961", "IQ": "964", "SY": "963", "PS": "970", "YE": "967", "LY": "218",
                 "TN": "216", "DZ": "213", "MA": "212", "SD": "249", "US": "1", "CA": "1", "GB": "44",
                 "DE": "49", "FR": "33", "TR": "90", "IN": "91"}
# the rest of the world: read only when the whole name stands alone, so "Mali Trading, Jeddah" stays Saudi
MORE_COUNTRIES = {
    "IL": ("israel", "اسراييل",), "IR": ("iran", "ايران",), "ES": ("spain", "اسبانيا",),
    "IT": ("italy", "ايطاليا",), "NL": ("netherlands", "the netherlands", "holland", "هولندا",),
    "BE": ("belgium", "بلجيكا",), "CH": ("switzerland", "سويسرا",), "AT": ("austria", "النمسا",),
    "SE": ("sweden", "السويد",), "NO": ("norway", "النرويج",), "DK": ("denmark", "الدنمارك",),
    "FI": ("finland", "فنلندا",), "IE": ("ireland", "ايرلندا",), "PT": ("portugal", "البرتغال",),
    "PL": ("poland", "بولندا",), "CZ": ("czech republic", "czechia", "التشيك",), "SK": ("slovakia",),
    "HU": ("hungary", "المجر",), "RO": ("romania", "رومانيا",), "BG": ("bulgaria", "بلغاريا",),
    "GR": ("greece", "اليونان",), "CY": ("cyprus", "قبرص",), "MT": ("malta", "مالطا",),
    "HR": ("croatia", "كرواتيا",), "RS": ("serbia", "صربيا",), "SI": ("slovenia",),
    "BA": ("bosnia and herzegovina", "bosnia",), "AL": ("albania",), "MK": ("north macedonia",),
    "ME": ("montenegro",), "XK": ("kosovo",), "EE": ("estonia",), "LV": ("latvia",), "LT": ("lithuania",),
    "LU": ("luxembourg",), "IS": ("iceland",), "MC": ("monaco",), "LI": ("liechtenstein",),
    "UA": ("ukraine", "اوكرانيا",), "BY": ("belarus",), "MD": ("moldova",),
    "RU": ("russia", "russian federation", "روسيا",), "AM": ("armenia", "ارمينيا",),
    "AZ": ("azerbaijan", "اذربيجان",), "GE": ("republic of georgia", "جورجيا",), "KZ": ("kazakhstan", "كازاخستان",),
    "UZ": ("uzbekistan", "اوزبكستان",), "TM": ("turkmenistan",), "KG": ("kyrgyzstan",), "TJ": ("tajikistan",),
    "AF": ("afghanistan", "افغانستان",), "PK": ("pakistan", "باكستان",), "BD": ("bangladesh", "بنجلاديش",),
    "LK": ("sri lanka",), "NP": ("nepal",), "BT": ("bhutan",), "MV": ("maldives",), "CN": ("china", "الصين",),
    "HK": ("hong kong", "هونج كونج",), "MO": ("macau", "macao",), "TW": ("taiwan", "تايوان",),
    "JP": ("japan", "اليابان",), "KR": ("south korea", "korea", "republic of korea", "كوريا الجنوبيه", "كوريا",),
    "KP": ("north korea", "كوريا الشماليه",), "MN": ("mongolia",), "SG": ("singapore", "سنغافوره",),
    "MY": ("malaysia", "ماليزيا",), "ID": ("indonesia", "اندونيسيا",), "TH": ("thailand", "تايلاند",),
    "VN": ("vietnam", "فيتنام",), "PH": ("philippines", "the philippines", "الفلبين",), "KH": ("cambodia",),
    "LA": ("laos",), "MM": ("myanmar",), "BN": ("brunei",), "AU": ("australia", "استراليا",),
    "NZ": ("new zealand", "نيوزيلندا",), "FJ": ("fiji",), "PG": ("papua new guinea",), "MX": ("mexico", "المكسيك",),
    "BR": ("brazil", "البرازيل",), "AR": ("argentina", "الارجنتين",), "CL": ("chile", "تشيلي",),
    "CO": ("colombia", "كولومبيا",), "PE": ("peru",), "VE": ("venezuela",), "EC": ("ecuador",), "BO": ("bolivia",),
    "PY": ("paraguay",), "UY": ("uruguay",), "CR": ("costa rica",), "PA": ("panama", "بنما",), "GT": ("guatemala",),
    "HN": ("honduras",), "SV": ("el salvador",), "NI": ("nicaragua",), "DO": ("dominican republic",),
    "CU": ("cuba", "كوبا",), "JM": ("jamaica",), "TT": ("trinidad and tobago",), "BS": ("bahamas",),
    "BB": ("barbados",), "HT": ("haiti",), "PR": ("puerto rico",), "ZA": ("south africa", "جنوب افريقيا",),
    "NG": ("nigeria", "نيجيريا",), "KE": ("kenya", "كينيا",), "GH": ("ghana", "غانا",),
    "ET": ("ethiopia", "اثيوبيا",), "ER": ("eritrea", "اريتريا",), "DJ": ("djibouti", "جيبوتي",),
    "SO": ("somalia", "الصومال",), "SS": ("south sudan", "جنوب السودان",), "MR": ("mauritania", "موريتانيا",),
    "KM": ("comoros", "جزر القمر",), "SN": ("senegal", "السنغال",),
    "CI": ("ivory coast", "cote d'ivoire", "ساحل العاج",), "CM": ("cameroon", "الكاميرون",),
    "UG": ("uganda", "اوغندا",), "TZ": ("tanzania", "تنزانيا",), "RW": ("rwanda", "رواندا",), "ZM": ("zambia",),
    "ZW": ("zimbabwe",), "AO": ("angola",), "MZ": ("mozambique",), "NA": ("namibia",), "BW": ("botswana",),
    "ML": ("mali",), "NE": ("niger",), "TD": ("chad", "تشاد",), "BF": ("burkina faso",), "BJ": ("benin",),
    "TG": ("togo",), "GN": ("guinea",), "GA": ("gabon",), "CG": ("congo",),
    "CD": ("dr congo", "democratic republic of the congo",), "MG": ("madagascar",), "MU": ("mauritius",),
    "SC": ("seychelles",), "MW": ("malawi",), "LR": ("liberia",), "SL": ("sierra leone",), "GM": ("gambia",),
    "CV": ("cape verde",),
}
KNOWN_CODES = set(COUNTRIES) | set(MORE_COUNTRIES)
# how a mobile number starts, after the country's code; a number that starts otherwise is a landline or a call centre
MOBILE_STARTS = {"20": "1", "966": "5", "971": "5", "965": "569", "974": "3567", "973": "36", "968": "79", "962": "7",
                 "964": "7", "963": "9", "970": "5", "967": "7", "218": "9", "216": "2459", "213": "567", "212": "67",
                 "249": "19"}
# digits after the calling code, without the leading 0. A number of any other length is a mistake in the list
NATIONAL_LENGTHS = {"20": (8, 9, 10), "966": (9,), "971": (8, 9), "965": (8,), "974": (8,), "973": (8,), "968": (8,),
                    "962": (8, 9), "961": (7, 8), "964": (8, 9, 10), "963": (8, 9), "970": (8, 9), "967": (7, 8, 9),
                    "218": (8, 9), "216": (8,), "213": (8, 9), "212": (9,), "249": (9,), "1": (10,), "44": (9, 10),
                    "49": (7, 8, 9, 10, 11), "33": (9,), "90": (10,), "91": (10,)}
FREE_MAIL = ("gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "msn.com",
             "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com", "ymail.com", "mac.com", "mail.com",
             "zoho.com", "mail.ru", "qq.com", "163.com", "web.de", "t-online.de", "orange.fr", "free.fr", "wanadoo.fr",
             "btinternet.com", "comcast.net", "verizon.net", "att.net", "sbcglobal.net", "rediffmail.com", "maktoob.com")
FREE_MAIL_RE = re.compile(r"(?:yahoo|hotmail|outlook|live|gmx|yandex|ymail|msn|aol|rocketmail)\.[a-z]{2,3}(?:\.[a-z]{2})?")
DEFAULT_TONE_BY_COUNTRY = {
    "EG": "ar-EG", "SA": "ar-SA", "AE": "ar-GULF", "KW": "ar-GULF", "QA": "ar-GULF", "BH": "ar-GULF",
    "OM": "ar-GULF", "JO": "ar-WHITE", "LB": "ar-WHITE", "IQ": "ar-WHITE", "SY": "ar-WHITE",
    "PS": "ar-WHITE", "YE": "ar-WHITE", "LY": "ar-WHITE", "TN": "ar-WHITE", "DZ": "ar-WHITE",
    "MA": "ar-WHITE", "SD": "ar-WHITE",
}

HONORIFICS = ("dr", "eng", "engr", "mr", "mrs", "ms", "miss", "mme", "madam", "madame", "prof", "sheikh", "shaikh", "sheikha", "h.e",
              "د", "م", "ا", "دكتور", "دكتوره", "مهندس", "مهندسه", "استاذ", "استاذه", "شيخ", "شيخه", "السيد",
              "السيده", "مدام", "انسه", "الانسه", "الدكتور", "الدكتوره", "المهندس", "المهندسه", "الاستاذ", "الاستاذه", "الشيخ", "الشيخه")
NOT_A_PERSON = ("team", "sales", "info", "hr", "department", "admin", "office", "manager", "support", "قسم", "فريق",
                "اداره", "المبيعات")
CREDENTIALS = ("phd", "mba", "emba", "md", "cpa", "cfa", "cma", "cia", "acca", "fcca", "pmp", "msc", "bsc", "ma", "ba", "bs",
               "ms", "llb", "llm", "cipd", "cissp", "ceng", "peng", "pe", "jr", "sr", "ii", "iii", "iv")
# words that name a kind of organisation: "National Bank of Kuwait" without its country is every national bank
GENERIC_NAMES = {"air", "airways", "airlines", "bank", "national", "central", "commercial", "islamic", "arab", "united", "general",
                 "of", "the", "for", "and", "telecom", "post", "petroleum", "oil", "gas", "energy", "insurance", "university",
                 "ministry", "authority", "exchange", "trade", "trading", "steel", "cement", "food", "foods", "media", "news",
                 "times", "expo", "visit", "invest", "startup", "بنك", "البنك", "الوطني", "الاهلي", "المركزي", "التجاري",
                 "طيران", "الطيران", "وزاره", "هييه", "جامعه", "اتصالات", "بريد", "بترول", "تامين", "اسمنت", "حديد"}
GENERIC_MAILBOXES = ("info", "sales", "contact", "hello", "admin", "support", "hr", "careers", "jobs",
                     "marketing", "office", "team", "enquiries", "inquiries", "mail", "help", "service",
                     "customerservice", "cs", "pr", "media", "billing", "accounts", "noreply", "no-reply")
COMPANY_SUFFIXES = ("llc", "ltd", "limited", "inc", "incorporated", "co", "corp", "corporation", "company", "group",
                    "holding", "holdings", "plc", "gmbh", "sa", "sae", "fz", "fzco", "fze", "fzllc", "wll", "spc",
                    "bsc", "psc", "pjsc", "jsc", "saog", "saoc", "est", "establishment", "شركه", "مجموعه",
                    "موسسه", "القابضه", "المحدوده", "ذ", "م", "ش", "ذمم", "شمم", "شذمم")

ANGLES = ("funding", "hiring", "expansion", "product_launch", "leadership_change", "tech_change", "event",
          "public_statement", "inbound", "other_signal", "role_problem", "relationship", "permission")
# what a lead list may call the same thing
ANGLE_NAMES = {"new_leader": "leadership_change", "leadership": "leadership_change", "new_hire": "leadership_change",
               "launch": "product_launch", "new_product": "product_launch", "new_market": "expansion",
               "job_post": "hiring", "jobs": "hiring", "investment": "funding", "technology": "tech_change"}
ANGLE_MARKS = (
    ("inbound", ("inbound", "requested", "signed up", "downloaded", "filled", "visited our", "طلب", "سجل", "حمل")),
    ("funding", ("funding", "raised", "raises", "series", "seed", "investment", "invested", "تمويل", "جوله",
                 "استثمار", "pre-seed")),
    ("leadership_change", ("appointed", "appoints", "joined as", "new ceo", "new cmo", "new head", "new vp",
                           "promoted", "named", "عين", "تعيين", "انضم", "تولي", "رئيس جديد", "مدير جديد")),
    ("product_launch", ("launched", "launches", "launch of", "unveiled", "unveils", "new product", "اطلاق", "اطلق",
                        "اطلقت", "منتج جديد", "منصه جديده")),
    ("hiring", ("hiring", "job post", "job posts", "vacancy", "vacancies", "open role", "open roles", "recruiting",
                "careers", "وظيفه", "وظايف", "توظيف", "شواغر")),
    ("expansion", ("expand", "expands", "expanding", "expanded", "expansion", "new branch", "new office", "opened",
                   "opens", "entering", "new market", "headquarters", "توسع", "التوسع", "توسعه", "فرع جديد",
                   "افتتاح", "افتتح", "افتتحت", "سوق جديد", "دخول", "المقر", "مقر")),
    ("tech_change", ("migrated", "migrating", "migration", "switched to", "adopted", "implemented", "new crm",
                     "tech stack", "integration", "نظام جديد", "تحول رقمي", "ترحيل")),
    ("event", ("exhibiting", "exhibition", "conference", "summit", "expo", "speaking", "booth", "معرض", "موتمر",
               "قمه")),
)
STATEMENT_MARKS = ("said", "posted", "interview", "announced", "wrote", "podcast", "صرح", "قال", "كتب", "اعلن",
                   "اعلنت", "مقابله", "بودكاست")

# Anything in brackets, braces or merge-tag marks: a real message has none of them.
PLACEHOLDER_RE = re.compile(
    r"\{\{.*?\}\}|\$?\{[^{}\n]{1,40}\}|\[[^\[\]\n]{1,60}\]|<[^\W\d_][^<>\n@/]{1,40}>|%[A-Za-z]+_?[A-Za-z]*%|"
    r"\*\|.{1,40}?\|\*|\$(?:first|last|full)?_?name\b|_{3,}|\bXX+\b|@@\w+@@|\[(?:first |last |full )?name\b|\byour (?:company )?name here\b|(?:[أا]ستاذة?|عزيزي) ?(?:\.{2,}|…)|\bTBD\b|(?-i:\bTODO\b)|\bLorem\b|"
    r"(?-i:\bFIRST_?NAME\b)|\binsert (?:your |the )?(?:name|company|title|link|date)\b|"
    r"\((?:first ?name|name|company|your name|الاسم|اسمك|اسم العميل|اسم الشركة)\)|(?<!\w)فلان(?!\w)|"
    r"\b(?:first|last|full|company)_name\b|#[A-Za-z_]+#|«(?:الاسم|اسمك|اسم العميل|اسم الشركة)»|"
    r"(?-i:\b(?:First|Last|Company|Your) Name\b)|(?-i:\b(?:Hi|Hello|Dear|Hey) (?:NAME|Name|None|null|undefined|nan|NaN)\b)|"
    r"(?:^|\n)[ \t]*(?:hi|hello|dear|hey|[أا]ستاذة?|عزيزي|عزيزتي) +[,،]|(?:[أا]ستاذة?|عزيزي|عزيزتي) اسم العميل",
    re.IGNORECASE)
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co/", "goo.gl", "rb.gy", "cutt.ly", "ow.ly", "is.gd", "lnkd.in")
EMOJI_RE = re.compile("[\U0001F1E6-\U0001F1FF]{2}|"
                      "[\U0001F000-\U0001F3FA\U0001F400-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]"
                      "(?:[\U0001F3FB-\U0001F3FF\uFE0F]*\u200D[\U0001F000-\U0001FAFF\u2600-\u27BF])*")
EMAIL_RE = re.compile(r"[^@\s<>;,/|،؛:*\[\]()\"]+@[^@\s<>;,/|،؛:*\[\]()\"']+\.[^@\s<>;,/|،؛.:*\[\]()\"']{2,}")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
ARABIC_LETTER_RE = re.compile(r"[\u0621-\u064A\u066E-\u06D3]")
LATIN_LETTER_RE = re.compile(r"[A-Za-z]")
ARABIC_TOKEN_RE = re.compile(r"[\u0621-\u064A]+")

# Searched in folded text (lower case, plain Arabic letters, straight quotes and hyphens).
# Each is a regular expression; \\b is avoided next to Arabic, where a prefix letter may be attached.
_NOT = r"(?<!no )(?<!not )(?<!don't )(?<!can't )(?<!cannot )(?<!won't )(?<!never )"
_NOT_AR = r"(?<!لا )(?<!ما )(?<!مش )(?<!لن )(?<!كيف )(?<!ازاي )(?<!عشان )(?<!علشان )(?<!حتي )"
BANNED = (_NOT + r"\bguaranteed\b", r"\b(?:money[- ]back|results?|100%|satisfaction|roi|our) guarantee\b",
          r"(?:\b(?:we|i|to)|'ll|\bcan) guarantee\b", _NOT + r"\bguarantees? (?:you|your|that|results?|more|a|an|\d)\b", r"\brisk[- ]free\b", r"\bact (?:now|fast)\b",
          r"\blimited[- ]time (?:offer|only|deal|price|discount)", r"\bfor a limited time\b", r"\blast chance\b",
          r"\bonce in a lifetime\b", r"\bclick here\b", r"\b(?:doubles?|triples?|10x) your (?:\w+ )?(?:sales(?! (?:team|force|staff|head))|revenues?|pipeline|leads|"
          r"profits?|results|roi|meetings|bookings|conversions?|business|income)\b", r"\bno obligation\b",
          r"(?<!not )\b100 ?(?:%|percent)", r"\bbuy now\b(?!,? pay later)", r"\bdon't miss out\b", r"\boffer ends\b",
          r"(?:نتيجه|نتايج|النتيجه|النتايج|عايد|ارباح|مبيعات|نجاح)\w* (?:\w+ )?مضمون", r"مضمونه? (?:100|ميه)",
          _NOT_AR + r"(?<!\w)(?:و|ب|ه|س|بن|هن)?نضمن(?:لك|لكم)?(?!\w)",
          r"(?<!خطاب )(?<!\w)ب?ضمان (?:100|كامل)", r"لا تعوض", r"لفتره محدوده", r"اخر فرصه", r"فرصه ذهبيه", r"(?<!حتي )(?<!كي )(?<!لكي )(?<!بحيث )لا تفوت(?!وا? علي)",
          r"اضغط (?:هنا|علي الرابط)", r"ضاعف\w* (?:مبيعات|ارباح)", r"بدون (?:اي )?مخاطره", r"عرض حصري")
PAY_ONLY = (r"\b(?:pay|pays|paying|paid|charge|charges|charged)(?: \w+)? only\b", r"\bonly (?:pay|pays|paying|charge)\b",
            r"(?<!\w)(?:ال)?(?:دفع|تدفع|تدفعون|تدفعوا|بتدفع|بتدفعوا|ندفع)(?: \w+)? فقط(?!\w)",
            r"(?<!\w)(?:مش |ما )(?:ه|ح)?(?:تدفع|بتدفع)\w* (?:غير|الا)(?!\w)")
SELF_PRAISE = (r"\b(?:leading|premier|top) (?:provider|company|platform|agency)\b", r"\bbest[- ]in[- ]class\b",
               r"\bworld[- ]class\b", r"\binnovative solutions?\b", r"\bcutting[- ]edge\b", r"\brevolutionary\b",
               r"\bthe best (?:\w+ )?(?:in the|on the) (?:market|region|world)\b", r"(?:^|\s)#1\b", r"\bnumber one\b",
               r"(?:شركه|منصه|وكاله|موسسه) رايده", r"الشركه الرايده", r"حلول (?:متكامله|مبتكره)",
               r"(?:الافضل|افضل \w+|الاول|الاولي) في (?:السوق|المجال|المملكه|المنطقه|مصر|الخليج|العالم)")
CLICHES = ("hope this email finds you well", "hope this message finds you well", "hope you're doing well",
           "hope you are doing well", "i hope you are well", "i hope all is well", "i wanted to reach out",
           "just reaching out", "i am reaching out", "i'm reaching out", "i came across your profile",
           "allow me to introduce", "let me introduce myself", "to whom it may concern",
           "اتمني ان تكون بخير", "اتمني ان تكونوا بخير", "ارجو ان تكون بخير", "اتمني ان تصلك رسالتي",
           "اتمني ان تجدك رسالتي", "اسمح لي ان اعرفك بنفسي", "اسمحلي اعرفك بنفسي", "اود ان اعرفكم بنفسي",
           "الي من يهمه الامر")
_TALK = r"(?:call|chat|meeting|conversation|discussion|e-?mail|note|message)"
_TALK_AR = r"(?:اتفاقنا|كلامنا|حديثنا|مكالمتنا|اجتماعنا|لقاينا|مقابلتنا|محادثتنا)"
PRIOR_CONTACT = (
    r"\bas (?:we )?(?:discussed|agreed|spoke about|talked about)\b", r"\bas promised\b",
    r"\bas i (?:mentioned|said|promised)\b", r"\bper our " + _TALK, r"\bper our \w+ " + _TALK,
    r"\bfollow(?:ing)?[- ]up (?:on|to|from|with) (?:my|our) ", r"\bfollowing our (?:\w+ ){0,2}(?:demo|session|introduction|" + _TALK[3:],
    r"\bwe (?:spoke|talked|chatted) (?:last|yesterday|earlier|before|recently|on \w+day)\b", r"\bour mutual (?:friend|contact|connection|colleague)\b",
    r"\b(?:great|good|nice|lovely) (?:meeting|speaking|talking|chatting|catching up) (?:yesterday|earlier|today|last \w+|on \w+day)\b",
    r"(?:^|[.!?\n:,] ?)(?:i'?m |i am |just |quick(?:ly)? )*(?:following up|circling back|checking back)\b"
    r"(?!(?: (?:on|with) (?:\w+ ){0,2}\w+)? (?:is|are|was|takes?|gets?|becomes?|eats?|costs?|can|by hand|manually|properly|quickly|late)\b)",
    r"\b(?:i'm|i am|wanted to|thought i'd|let me) (?:just )?circl(?:ing|e) back\b", r"\bbumping (?:this|my)\b", r"\bremember me\b",
    r"\byou asked (?:me|us) (?:to|for)\b", r"\bper your request\b", r"\b(?:told|asked|suggested) (?:me|i|that i) (?:to )?(?:contact|write|reach|speak|e-?mail)",
    r"\bany (?:update|news|thoughts) on (?:the below|my|this\?)", r"\b(?:chance|time) to (?:see|read|review|look at) my\b",
    r"\b(?:the|my) (?:proposal|e-?mail|message|note|offer) i sent\b", r"\bi (?:sent|wrote|e-?mailed|messaged) (?:to )?you\b",
    r"\bthanks for connecting with me\b",
    r"(?:^|[.!?\n,] ?|\b(?:was|were) )(?:so |really |very )?(?:great|good|nice|lovely) (?:meeting|speaking|talking|chatting|catching up|to meet|"
    r"to speak|to talk|to catch up) (?:to |with )?you\b(?! (?:by|over|via|here)\b)", r"\bpleasure (?:meeting|speaking|talking|to meet) (?:to |with )?you\b",
    r"\bi (?:really )?enjoyed (?:our|meeting|speaking|talking|chatting)\b", r"\bwe met (?:at|in|on|last|during|yesterday)\b",
    r"\bdid you (?:see|get|receive|read) my\b", r"\bas (?:you )?requested\b", r"\bas per your (?:request|message|e-?mail)\b",
    r"بناء علي طلب(?:ك|كم)(?!\w)", r"(?<!\w)(?:وصلتك|وصلك|شفت|قريت|قرات) (?:رسالتي|ايميلي|الايميل بتاعي)", r"\bthanks (?:again )?for (?:the|our) (?:\w+ )?" + _TALK,
    r"\bthanks (?:again )?for your time (?:yesterday|today|earlier|last \w+|on (?:the|our|\w+day)\b)",
    r"\b(?:when|last time) we (?:spoke|talked|met|chatted)\b(?! (?:with|to) (?!you\b))",
    r"(?<!will be )(?<!is )(?<!'ll be )(?<!be )\b(?:our|my) (?:last|recent|previous|earlier) " + _TALK,
    r"\bafter our " + _TALK, r"\breconnect(?:ing)?(?: with you|[.,!?\n]|$)", r"\bin reply to your\b",
    r"(?<!\w)(?:زي|مثل|حسب|كما|مثلما) ?(?:ما )?(?:اتفقنا|اتكلمنا|تكلمنا|تحدثنا|وعدتك|وعدتكم|قلتلك|قلت لك|ذكرت لك)",
    r"(?<!\w)(?:حسب|بناء علي|بخصوص|بعد|في|من) " + _TALK_AR + r"(?! (?:ان |اذا |لو |القادم|الجاي|القادمه|الجايه))",
    r"(?<!\w)(?:كنا|كنت) (?:اتكلمنا|تكلمنا|كلمتك|تحدثنا|راسلتك|تواصلنا|تواصلت)", r"تواصلت معك(?:م)? (?:سابقا|قبل|من قبل)",
    r"(?<!\w)(?:ارسلت|بعت|رسلت|بعثت) ?(?:لك|لكم) (?:رساله|ايميل|عرض|بريد)", r"(?:بخصوص|علي) (?:الايميل|الرساله|العرض) (?:اللي|الذي|التي) (?:بعت|ارسلت|رسلت)",
    r"(?:متابعه|الحاقا|اشاره) (?:ل|الي )(?:رسالتي|ايميلي|بريدي)", r"(?:متابعه|استكمالا|تكمله) ل" + _TALK_AR,
    r"(?:تشرفت|اتشرفت|سعدت|سررت|تشرفنا|اتشرفنا|سعدنا|سررنا) ب(?:لقايك|لقايكم|معرفتك|معرفتكم|مقابلتك|الحديث معك|التحدث معك|الكلام معك)",
    r"شكرا علي وقت(?:ك|كم) (?:امس|امبارح|في (?:المكالمه|الاجتماع|الاتصال|المقابله|اللقاء|المعرض|الموتمر))", r"رسال(?:تي|تك) السابقه", r"ردا علي رسالتك")
# (longest age in days the words are true for, the words); "" means never true of an undated or stale signal
RECENCY = (
    (14, (r"last week", r"this week", r"this past week", r"yesterday", r"this morning", r"days ago", r"the other day",
          r"a week ago", r"قبل ايام", r"قبل كم يوم", r"من كام يوم", r"من كم يوم", r"الاسبوع الماضي",
          r"الاسبوع اللي فات", r"هذا الاسبوع", r"هالاسبوع", r"الاسبوع ده", r"قبل اسبوع", r"من اسبوع", r"امس",
          r"امبارح", r"البارحه", r"من يومين", r"قبل يومين", r"في الايام الماضيه", r"هالايام")),
    (31, (r"weeks ago", r"this month", r"earlier this month", r"قبل اسبوعين", r"من اسبوعين", r"هذا الشهر",
          r"الشهر ده")),
    (62, (r"last month", r"a month ago", r"الشهر الماضي", r"الشهر اللي فات", r"قبل شهر", r"من شهر")),
    (None, (r"recently", r"lately", r"brand[- ]new", r"(?:your|the) most recent", r"fresh news", r"news today", r"today's news",
            r"(?:over |in )?the (?:past|last) (?:few|couple of) (?:days|weeks|months)", r"(?:few|couple of) (?:days|weeks|months) back",
            r"من فتره قريبه", r"قبل كم (?:اسبوع|شهر)", r"من كام (?:اسبوع|شهر)", r"بالامس", r"just (?:announced|raised|launched|joined|opened|hired|closed|moved|appointed|expanded|signed|won|released|"
            r"started|began|completed|secured|landed|become|became|entered|acquired|promoted)",
            r"in recent (?:days|weeks|months)", r"(?:the|your) recent",
            r"(?:الايام|الاسابيع|الشهور|الاشهر|الفتره) الاخيره", r"لسه (?:فاتحين|قافلين|معينين|مطلقين|معلنين|منزلين|داخلين|واخدين)",
            r"newly (?:appointed|opened|launched)", r"موخرا", r"حديثا", r"للتو", r"تو(?:ك|كم)", r"من قريب",
            r"قبل فتره قصيره")),
)
NUMBER_WORDS = (r"\b(?:by|over|than) a (?:third|quarter|fifth)\b", r"\b(?:a|two|three) dozen\b", r"(?<!\w)(?:للربع|الي الربع)(?! ال)",
                r"\b(?:dozens|hundreds|thousands|millions) of\b", r"(?<!\w)(?:عشرات|ميات|الاف|ملايين) ال\w+",
                r"\b(?:by|in) half\b", r"\b(?:doubled?|tripled?|tenfold)\b", r"\b(?:two|three|four|five|ten) times\b",
                r"\btwice as\b", r"\b(?:ten|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred) percent\b",
                r"(?<!\w)(?:ل|ب)?(?:النصف|النص|الضعف|الثلث|التلت)(?!\w)", r"(?<!\w)(?:ضعفين|اضعاف)(?!\w)",
                r"(?:عشره|عشرين|تلاتين|ثلاثين|اربعين|خمسين|ستين|سبعين|تمانين|ثمانين|تسعين|ميه) (?:في|ب) ?ال(?:ميه|مايه)",
                r"\b(?:ten|eleven|twelve|fifteen|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ]\w+)?|(?:a|one|two|three|five) (?:hundred|thousand|million)) "
                r"(?:\w+ )?(?:per ?cent|clients|customers|companies|stores|shops|branches|sites|reps|people|employees|meetings|leads|deals|teams|countries|dollars|riyals|hours)\b",
                r"\b(?:a|one) (?:third|quarter|fifth|tenth) (?:of|more|less|faster)\b", r"\btwice the \w+",
                r"(?<!\w)(?:عشر|عشره|عشرين|تلاتين|ثلاثين|اربعين|خمسين|ستين|سبعين|تمانين|ثمانين|تسعين|ميه|ميت|ميتين|مايه|الف|الفين|مليون|مليونين|مليار) "
                r"(?:عميل|شركه|فرع|محل|متجر|مندوب|موظف|دوله|اجتماع|صفقه|ساعه|ريال|جنيه|درهم|دولار|دينار)(?!\w)",
                r"(?<!\w)(?:نص|نصف|تلت|ثلث|ربع) (?:ال)?(?:وقت|تكلفه|ميزانيه|مبيعات|عملاء|فريق|صفقات|عروض)(?!\w)")
PAGE_WORDS = {
    "en": {"title": "Your messages", "counts": "{ready} written for you to read and send, {hold} on hold", "filter": "Channel", "all": "All",
           "email": "Email", "linkedin": "LinkedIn", "whatsapp": "WhatsApp", "copy": "Copy the message",
           "copy_subject": "Copy the subject", "open_email": "Open in email", "open_whatsapp": "Open in WhatsApp",
           "open_linkedin": "Copy and open the profile", "open_email_paste": "Copy and open an email", "copied": "Copied",
           "paste_now": "Copied. Paste it into the email", "paste_now_linkedin": "Copied. Paste it on their profile",
           "copy_failed": "Select the text and copy it", "more": "Why this message, and what to check", "track": "What happened?",
           "sent": "I sent it", "replied": "They replied", "positive": "Interested", "negative": "Said no",
           "opted_out": "Asked me to stop", "bounced": "Email bounced", "skipped": "I won't send it", "wrong_person": "Not them, wrong contact",
           "results": "Copy my results", "results_hint": "Mark what you sent, then copy the results and paste them in the chat that made this page",
           "marked": "% marked", "results_title": "My outreach results"},
    "ar": {"title": "رسايلك", "counts": "{ready} مكتوبين تقراهم وتبعتهم، {hold} موقوفين", "filter": "القناة", "all": "الكل",
           "email": "إيميل", "linkedin": "LinkedIn", "whatsapp": "واتساب", "copy": "انسخ الرسالة",
           "copy_subject": "انسخ العنوان", "open_email": "افتحها في الإيميل", "open_whatsapp": "افتحها في الواتساب",
           "open_linkedin": "انسخ وافتح البروفايل", "open_email_paste": "انسخ وافتح إيميل", "copied": "اتنسخت",
           "paste_now": "اتنسخت. الصقها في الإيميل", "paste_now_linkedin": "اتنسخت. الصقها في الـ Chat بتاعه",
           "copy_failed": "علّم على النص وانسخه", "more": "ليه الرسالة دي، وإيه اللي تراجعه", "track": "حصل إيه؟",
           "sent": "بعتها", "replied": "رد عليا", "positive": "مهتم", "negative": "قال لأ",
           "opted_out": "طلب ماكلموش تاني", "bounced": "الإيميل رجع", "skipped": "مش هبعتها", "wrong_person": "طلع حد تاني",
           "results": "انسخ النتايج", "results_hint": "علّم على اللي بعته، وبعدها انسخ النتايج والصقها في المحادثة اللي طلّعتلك الصفحة",
           "marked": "علّمت على %", "results_title": "نتايج الرسايل"},
}
for _words in PAGE_WORDS.values():          # the words on the page's own buttons
    STATUS_NAMES.update({re.sub(r"[^\w]+", "_", _words[x].lower().replace("أ", "ا").replace("إ", "ا")).strip("_"): x
                         for x in ("sent", "replied", "positive", "negative", "opted_out", "bounced", "skipped", "wrong_person")})
PAGE_STATUSES = ("sent", "replied", "positive", "negative", "opted_out", "bounced", "wrong_person", "skipped")
FLAG_NOTES = {
    "consent_market": "this country's law asks for consent before marketing messages: read references/compliance.md",
    "name_script_differs": "the name is in another script in the lead list: check how it is spelled in the message",
    "email_accept_all": "the mail server accepts every address, so this one may bounce",
    "email_unverified": "nobody checked that this address works: send it, and tap 'Email bounced' if it comes back",
    "generic_mailbox": "a shared mailbox, not a person: the message should not use a personal name",
    "whatsapp_cold": "no recorded relationship: an unexpected WhatsApp gets numbers reported",
    "number_not_mobile": "this looks like a landline or a call-centre number: check that it has WhatsApp",
    "whatsapp_on_hold": "written ahead, not to be sent yet: record how they agreed and their number, then run brief again",
    "linkedin_note_budget_used": "no connection notes left this month: send the request without a note, "
                                 "then this message once it is accepted",
}
WARNINGS_AR = {
    "note_to_check": "مكتوب عنه في ملفك",
    "name_script_differs": "الاسم في ملفك بحروف تانية: اتأكد إنه مكتوب صح في الرسالة",
    "email_accept_all": "السيرفر بيقبل أي عنوان، فالإيميل ممكن يرجع",
    "email_unverified": "مش متأكدين إن الإيميل ده شغال. ابعت عادي، ولو رجعلك علّم على «الإيميل رجع»",
    "generic_mailbox": "ده إيميل عام للشركة مش بتاع شخص",
    "whatsapp_cold": "مفيش علاقة مسجلة: رسالة واتساب مفاجئة ممكن تجيب بلاغ على رقمك",
    "number_not_mobile": "الرقم شكله أرضي أو Call Center: اتأكد إن عليه واتساب",
    "linkedin_note_budget_used": "رصيد الـ Notes خلص الشهر ده: ابعت الطلب من غير Note، والرسالة دي بعد ما يقبل",
    "tone_differs_from_brief": "اللهجة غير اللي الـ Brief اختارها",
    "subject_too_long": "العنوان طويل", "subject_generic": "العنوان عام وبيتبعت لأي حد",
    "too_short": "الرسالة أقصر من المتوقع", "dialect_marker": "كلمات من لهجة تانية",
    "number_in_words": "رقم مكتوب بالكلام: اتأكد إن ليه مصدر", "self_praise": "كلام مدح في نفسك",
    "payment_terms_unproven": "بتقول إن العميل بيدفع على حاجة واحدة بس، ومفيش Proof Point بيقول كده",
    "unusable_fact_stated": "الرسالة ذاكرة معلومة مالهاش مصدر", "no_facts_used": "مفيش معلومة متسجلة وراها",
    "signal_not_used": "فيه خبر عنهم بمصدر والرسالة ماستخدمتهوش", "cliche_opener": "بداية محفوظة",
    "self_first_opener": "أول جملة عنك مش عنه", "multiple_asks": "أكتر من سؤال في رسالة واحدة",
    "links_over_limit": "لينكات أكتر من المسموح", "shortener_link": "لينك مختصر شكله Spam",
    "too_many_exclamations": "علامات تعجب كتير", "shouting_caps": "كلمة كلها Capital", "emoji_over_limit": "إيموجي زيادة",
    "other_lead_maybe": "فيها اسم شركة تانية في ملفك، أو كلمة شبهه", "name_missing": "اسمه مش في الرسالة", "title_guessed": "اللقب بيحدد راجل ولا ست ومش موجود في ملفك: اتأكد",
    "company_missing": "اسم الشركة مش مذكور", "optout_recommended": "ضيف سطر يسهّل عليه يقول لأ",
    "template_feel": "شبه رسالة تانية جداً",
}
GENERIC_SUBJECTS = ("quick question", "hello", "hi", "introduction", "intro", "partnership", "collaboration",
                    "business opportunity", "opportunity", "touching base", "checking in", "proposal",
                    "تعاون", "فرصه تعاون", "فرصه", "عرض", "عرض خاص", "مرحبا", "تعارف", "شراكه", "استفسار")
OPTOUT_MARKS = (
    r"\bunsubscribe\b", r"\bopt(?:ing)?[- ]?out\b",
    # "I won't write again" closes the door; "I won't write about price" does not
    r"\b(?:won't|will not|i'll stop|never) (?:write|writing|e-?mail|e-?mailing|contact|contacting|message|messaging|follow up|reach out|bother|hear)"
    r"(?= (?:to |from |with )?(?:you|me|us|again|any ?more|further|back|another)\b|\W*$|[.,;:!)]| (?:and|or|if|but)\b)",
    r"\bif (?:this|it|that|now|the timing)(?:\b.{0,12}|)(?:n't|\bnot)\b[^.?!]{0,40}\b(?:tell me|let me know|say so)\b(?!.{0,20}\b(?:when|what|who|if|which|how)\b)",
    r"\btell me to stop\b", r"(?<!\w)و?(?:هقف|هوقف)(?!\w)", r"عدم (?:استقبال|تلقي|استلام)",
    r"(?<!never )\bstop (?:writing|e-?mailing|messaging)\b", r"\b(?:won't|will not) (?:get|receive) (?:another|any more|anything else)\b", r"\bleave (?:you (?:alone|in peace|be)|it there)\b", r"\bi'll stop\b",
    r"\bi'll (?:drop|close|leave) (?:it|this|(?:the|your) (?:thread|loop|matter|subject|topic|file|conversation))(?: (?:there|here|at that|for good))?\s*(?:$|[.,;!])",
    r"\b(?:take|remove) you (?:off|from)\b", r"\bjust say (?:so|no)\b",
    r"\bbe (?:my|the) (?:last|only) (?:e-?mail|message|note)\b", r"\bignore this (?:e-?mail|message|note)\b", r"\bhappy to stop\b",
    r"\bprefer (?:that )?(?:i|we) (?:didn't|don't|not)\b", r"(?:ما|ولا) ب(?:طرش|راسل|رسل|كتب|تواصل|زعج)",
    r"\brather not hear\b", r"\breply (?:with )?(?:no|stop)\b", r"\bno worries if not\b",
    r"\bfeel free to ignore\b", r"\bone word(?: back)? and i\b",
    r"لن (?:اراسل|اكرر|اتواصل|اكتب|ازعج)", r"(?<!\w)و?ما (?:ا|ن)(?:راسل|زعج|كرر|رسل|تواصل)", r"(?:ما|ولا|لا) راح (?:اراسل|ازعج|اكرر|اتواصل|اكتب)",
    r"مش ه(?:راسل|بعت|كتب|زعج|كلم|كرر|تواصل|ضايق)", r"(?:يكفي|تكفي|كفايه|فكلمه|كلمه) .{0,20}[\"«]?(?<!\w)لا(?!\w)[\"»]?(?: كافيه| كفايه|[.,]| و|$)", r"الغاء الاشتراك", r"عدم التواصل", r"ايقاف الرسايل",
    # "if it is NOT for you, tell me". Without the "not" the same words are an invitation to buy.
    r"(?<!\w)(?:و|ف)?(?:لو|اذا|ان|كان|كانت) .{0,30}?(?<!\w)(?:مش|مو|موب|مب|مهب|مهوب|غير|لم|ليس|لا|ما ?)"
    r".{0,25}?(?:مناسب|يناسب|يهم|مهتم|حابب|تبي|تبغي|ودك|عايز|ترغب|محله|وقته|وقتها|اولويه).{0,40}?"
    r"(?:بلغ|بلاغ|قول|قل |خبر|عرف|رد |رد علي|اكتب|وهقف|وانسحب|هوقف|نوقف)"
    r"(?!.{0,25}(?:وقت|معاد|ميعاد|موعد|متي|امتي|هكلم|اكلمك|اتصل))")
SELF_FIRST = ("i ", "i'm ", "i am ", "we ", "we're ", "my ", "our ", "انا ", "نحن ", "احنا ", "شركتنا ",
              "معك ", "معاك ", "اسمي ")
GREETING_LINE = ("hi", "hello", "dear", "hey", "good morning", "good afternoon", "السلام عليكم", "مرحبا",
                 "اهلا", "هلا", "صباح الخير", "مساء الخير", "تحيه طيبه", "استاذ", "م.", "د.", "عزيزي")

EG_MARKERS = {"عايز", "عاوز", "عايزين", "عاوزين", "عايزه", "دلوقتي", "ازاي", "كده", "ده", "دي",
              "بتاع", "بتاعت", "بتاعه", "بتاعك", "بتاعتك", "بتوع", "اوي", "ايه", "فين", "امتي", "برضه",
              "برضو", "حضرتك", "النهارده", "علشان", "لسه", "مش", "هبعت", "هبعتلك", "ابعتلك"}
# also said in the west of Saudi Arabia, so they are not a mistake in a Saudi message
HIJAZI_TOO = {"فين", "لسه", "برضو", "برضه", "ايه"}
# ordinary words of formal Arabic that happen to look like dialect
MSA_TOO = {"ايه", "زين", "ودي", "طال", "مشكور", "مشكورين", "يعطيك", "يعطيكم", "ابشر", "حياك", "حياكم"}
GULF_MARKERS = {"وش", "ايش", "ابغي", "ابغا", "نبغي", "تبغي", "تبغون", "يبغي", "الحين", "وايد", "شلون",
                "شلونك", "زين", "ودي", "ودنا", "حياك", "حياكم", "عساك", "عساكم", "ابشر", "دحين",
                "مشكور", "مشكورين", "هالشي", "يعطيك", "يعطيكم", "طال", "اشوفك"}
SHARED_DIALECT = {"اللي", "مش", "مو", "عشان", "ليش", "وين", "شو", "هيك", "كتير", "شوي", "شويه", "هاد",
                  "هذي", "ليه", "كمان", "لسا", "هلق", "بدي", "بدنا"}
KUWAITI_EMIRATI = {"وايد", "شلون", "شلونك"}
STRONG_FOR_WHITE = {"عايز", "عاوز", "عايزين", "دلوقتي", "ازاي", "اوي", "برضه", "برضو", "النهارده", "كده",
                    "وش", "ابغي", "ابغا", "نبغي", "الحين", "وايد", "شلون", "دحين", "ايش", "هبعت", "هبعتلك", "ابعتلك"}

# the line that makes no easy, in each register: used when the config has none that fits the message's tone
OPTOUT_LINES = {
    "ar-EG": "ولو الموضوع مش مناسب، كفاية كلمة «لا» ومش هبعت تاني.",
    "ar-SA": "وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.",
    "ar-GULF": "وإذا ما كان مناسب، كلمة «لا» كافية وما راح أراسلك مرة ثانية.",
    "ar-WHITE": "وإن لم يكن مناسباً، فكلمة «لا» كافية ولن أراسلك مرة أخرى.",
    "ar-MSA": "وإن لم يكن مناسبًا، فيكفي أن تخبروني ولن أراسلكم مجددًا.",
    "en": "If it's not relevant, tell me and I won't write again.",
}
# titles that say whether the reader is a man or a woman
GENDERED_TITLE_RE = re.compile(r"(?<!\w)(?:ال)?(?:استاذه?|سيده?|مهندسه?|دكتوره?)(?!\w)|\b(?:mr|mrs|ms|miss|sir|madam)\b")

LABELS = {
    "en": {"title": "Outreach drafts", "to": "To", "subject": "Subject", "message": "Message",
           "why": "Why this message", "facts": "Facts used (check them before sending)",
           "read": "Read before sending", "held": "Held back (fix and commit again)",
           "skipped": "Not written", "nothing": "Nothing was sent. These are drafts for you to send.",
           "open_email": "Open it in your mail program", "open_whatsapp": "Open it in WhatsApp",
           "paste": "the message is too long for a link: copy it from above and paste it",
           "consent": "Before sending to {}: their countries' law asks for consent before marketing messages. Start with the "
                      "people who know you or were referred to you, and leave the rest until they agree or a lawyer says yes.",
           "hold": "ON HOLD, do not send yet. Still needed",
           "consent_needed": "their agreement to be written to on WhatsApp", "phone_needed": "their number",
           "lead": "Lead", "channel": "Channel", "tone": "Tone", "angle": "Angle", "grade": "Evidence"},
    "ar": {"title": "مسودات الـ Outreach", "to": "إلى", "subject": "العنوان", "message": "الرسالة",
           "why": "ليه الرسالة دي", "facts": "المعلومات المستخدمة (راجعها قبل الإرسال)",
           "read": "اقرأ قبل الإرسال", "held": "متوقفة (تتصلح وتتسجل تاني)",
           "skipped": "ماتكتبش ليهم", "nothing": "مفيش حاجة اتبعتت. دي مسودات تبعتها انت.",
           "open_email": "افتحها في الإيميل", "open_whatsapp": "افتحها في الواتساب",
           "paste": "الرسالة أطول من إنها تتحط في لينك: انسخها من فوق والصقها",
           "consent": "قبل ما تبعت لـ {}: القانون في بلدهم بيطلب موافقة قبل الرسايل التسويقية. ابدأ باللي يعرفوك أو حد رشّحك ليهم، "
                      "وسيب الباقي لحد ما يوافقوا أو تسأل محامي.",
           "hold": "موقوفة، ماتتبعتش دلوقتي. لسه ناقص",
           "consent_needed": "موافقته إنك تراسله واتساب", "phone_needed": "رقمه",
           "lead": "Lead", "channel": "القناة", "tone": "النبرة", "angle": "الزاوية", "grade": "الدليل"},
}


class Fail(Exception):
    """A problem the user can fix; printed as one line, exit code 2."""


# ---------------------------------------------------------------- text helpers

_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
                       "ـ": "", "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6",
                       "٧": "7", "٨": "8", "٩": "9", "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
                       "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9", "٪": "%", "’": "'", "‘": "'",
                       "“": '"', "”": '"', "؟": "?", "،": ",", "؛": ";", "٫": ".", "٬": ",",
                       "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-"})
_TASHKEEL = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_INVISIBLE = re.compile("[\u00AD\u061C\u200B-\u200F\u202A-\u202E\u2060-\u2069\uFEFF]")


def visible(text):
    """The text without the characters nobody can see, which hide a word from a search."""
    return _INVISIBLE.sub("", str(text or ""))


def fold(text):
    """Lower-case, Arabic letters and digits normalised, spaces collapsed: for comparing, never for output."""
    return fold_text(visible(text))


@functools.lru_cache(maxsize=20000)
def fold_text(text):
    text = unicodedata.normalize("NFC", _TASHKEEL.sub("", text))
    if re.search("[\uFB50-\uFDFF\uFE70-\uFEFC\uFF01-\uFF5E]", text):
        text = unicodedata.normalize("NFKC", text)
    text = text.translate(_FOLD).lower()
    return re.sub(r"\s+", " ", text).strip()


def undot(text):
    """L.L.C. -> LLC, K.S.A. -> KSA."""
    return re.sub(r"(?<![\w.])(?:\w\.){2,}\w?(?!\w)", lambda m: m.group(0).replace(".", ""), text)


def search_any(patterns, text):
    """The first of these expressions found in the text, as the words that were found."""
    for pattern in patterns:
        hit = re.search(pattern, text)
        if hit:
            return hit.group(0).strip(" .,:!?\n") or hit.group(0)
    return ""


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
    except (TypeError, ValueError, OverflowError):
        return default


def config_country(text):
    """A country as the user wrote it in the config (KSA, Egypt, مصر, IL, 966) as a two-letter code."""
    calling = re.sub(r"^\+|^00", "", str(text).strip())
    return next((c for c, n in CALLING_CODES.items() if n == calling), "") or country_code(str(text)) or str(text).strip().upper()


def codes_of(value):
    return [config_country(c) for c in as_list(value)]


def unknown_countries(value):
    return [str(c) for c in as_list(value) if config_country(c) not in KNOWN_CODES]


def tones_by_country(cfg):
    return {config_country(k): v for k, v in (cfg["tone"].get("by_country") or {}).items()}


ARABIC_MONTHS = {"يناير": "jan", "فبراير": "feb", "مارس": "mar", "ابريل": "apr", "مايو": "may", "يونيو": "jun", "يونيه": "jun", "يوليه": "jul",
                 "يوليو": "jul", "اغسطس": "aug", "سبتمبر": "sep", "اكتوبر": "oct", "نوفمبر": "nov", "ديسمبر": "dec"}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def parse_date(text):
    """A date, however a CRM or a spreadsheet wrote it. 02/03/2026 is read day first."""
    text = fold(text)
    if not text:
        return None
    for arabic, latin in ARABIC_MONTHS.items():
        text = text.replace(arabic, latin)
    try:
        hit = re.match(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)", text)
        if hit:
            return dt.date(int(hit.group(1)), int(hit.group(2)), int(hit.group(3)))
        hit = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", text)
        if hit:
            return dt.date(int(hit.group(1)), int(hit.group(2)), int(hit.group(3)))
        hit = re.match(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})(?!\d)", text)
        if hit:
            day, month, year = (int(x) for x in hit.groups())
            if month > 12 >= day:
                day, month = month, day
            return dt.date(year + 2000 if year < 100 else year, month, day)
        hit = re.match(r"(\d{1,2})(?:st|nd|rd|th)?[ -]([a-z]{3})[a-z]*\.?[ ,-]+(\d{4}|\d{2})(?!\d)", text)
        if hit and hit.group(2) in MONTHS:
            year = int(hit.group(3))
            return dt.date(year + 2000 if year < 100 else year, MONTHS.index(hit.group(2)) + 1, int(hit.group(1)))
        hit = re.match(r"([a-z]{3})[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})(?!\d)", text)
        if hit and hit.group(1) in MONTHS:
            return dt.date(int(hit.group(3)), MONTHS.index(hit.group(1)) + 1, int(hit.group(2)))
        if re.fullmatch(r"\d{5}(?:\.\d+)?", text) and 36000 < float(text) < 60000:
            return dt.date(1899, 12, 30) + dt.timedelta(days=int(float(text)))   # a spreadsheet's day number
    except ValueError:
        return None
    return None


def log_date(text, today):
    """A date in the log, which a spreadsheet may have rewritten month first: 3/10/2026 for 10 March.
    The log holds no future dates, so a future one was meant the other way round."""
    when = parse_date(text)
    if when and when > today and when.day <= 12:
        other = dt.date(when.year, when.day, when.month)
        return other if other <= today else when
    return when


def clean_source(text):
    """A link (https:// added when the list left it out) or tool:<name>. Anything else is not a source."""
    text = visible(text).strip()
    hit = re.match(r"tool:\s*(\S+)", text, re.IGNORECASE)
    if hit:
        return "tool:" + hit.group(1)
    if re.match(r"https?://[^\s/]+\.[^\s/]+", text, re.IGNORECASE):
        return text
    if re.fullmatch(r"(?:www\.)?[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}(?:/\S+)", text) or re.fullmatch(
            r"www\.[\w-]+(?:\.[\w-]+)+/?", text):
        return "https://" + text
    return ""


def is_source(text):
    return bool(clean_source(text))


def emails_in(text):
    """Every address in a cell: '<a@x.test>', 'mailto:a@x.test' and 'Name <a@x.test>; b@x.test' all count."""
    text = re.sub(r"mailto:", " ", visible(text), flags=re.IGNORECASE)
    return [m.group(0).strip(".'\"()") for m in EMAIL_RE.finditer(text.split("?")[0])]


def clean_email(text):
    found = emails_in(text)
    return found[0] if found else visible(text).strip()


def email_key(email):
    """The mailbox behind an address, so a+news@x.test is a@x.test on a do-not-contact list."""
    email = fold(email)
    if email.count("@") != 1:
        return email
    local, domain = email.split("@")
    local = local.split("+")[0] or local
    if domain in ("gmail.com", "googlemail.com"):
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


PHONE_LABELS = re.compile(r"\b(?:tel|telephone|phone|mobile|mob|cell|whats ?app|wa|work|office|direct|home|number|no\.)(?!\w)[:.]?"
                          r"|(?<!\w)(?:ال)?(?:جوال|موبايل|واتس ?اب|واتس|تليفون|تلفون|هاتف|رقم|محمول|مكتب|خلوي|نقال)(?!\w):?")


def split_phones(text):
    """The numbers in a cell, one by one, without the words beside them ("Mobile: 050..., office 011...")."""
    def digits(part):
        return len(re.findall(r"\d", part))

    text = PHONE_LABELS.sub(" ", re.sub(r"\(0\)", "", fold(text)))
    out = []
    for part in re.split(r"[/;,|\n&:]|\bor\b|\band\b|(?<= )(?:او|و)(?= )|(?<=\d{9}) +(?=[+0]\d{8})", text):
        pieces = re.split(r" - ?| ?- ", part)           # "050 - 1234567" is one number, "0501234567 - 0112345678" is two
        out += pieces if len(pieces) > 1 and all(digits(x) >= 7 for x in pieces) else [part]
    return [re.sub(r"(\d)\.0$", r"\1", part.strip()) for part in out if digits(part) >= 7]


def clean_phone(text, code=""):
    """An international number (+966501234567), or "" when it cannot be told what the number is."""
    text = next(iter(split_phones(text)), "")
    if not text or re.search(r"\d(?:\.\d+)?e\+?\d", text):   # 9.66E+11: a spreadsheet has already lost the digits
        return ""
    text = re.split(r"\b(?:ext|x)\b|تحويله", text)[0]
    if re.search(r"[^\W\d_]", text):
        return ""
    international = re.match(r"[\s('=]*\+", text) is not None
    digits = re.sub(r"\D", "", text)
    if digits.startswith("00"):
        digits, international = digits[2:], True
    own, area = CALLING_CODES.get(code, ""), re.match(r"\W*\((\d{3})\)", text)
    if own and not international:
        rest = re.sub("^0", "", digits)
        if len(rest) in ((10,) if own == "20" else NATIONAL_LENGTHS[own]) and not (
                digits.startswith(own) and len(digits) - len(own) in NATIONAL_LENGTHS[own]):
            return "+" + own + rest
    if digits.startswith("0") or (not international and area and not (
            area.group(1) in NATIONAL_LENGTHS and len(digits) - 3 in NATIONAL_LENGTHS[area.group(1)])):     # (201) 555-0123 is not in Egypt
        return ""
    for calling in sorted(NATIONAL_LENGTHS, key=len, reverse=True):
        if digits.startswith(calling):
            rest = re.sub("^0", "", digits[len(calling):])
            return "+" + calling + rest if len(rest) in NATIONAL_LENGTHS[calling] else ""
    return "+" + digits if international and 10 <= len(digits) <= 15 else ""


def is_mobile(number):
    """False only when the country's numbering says this is a landline or a call centre."""
    digits = re.sub(r"\D", "", number)
    for calling in sorted(MOBILE_STARTS, key=len, reverse=True):
        if digits.startswith(calling):
            return digits[len(calling):][:1] in MOBILE_STARTS[calling]
    return True


def surely_mobile(digits):
    """A whole international number that the country's numbering gives to mobiles only: one person's, not a switchboard."""
    return any(digits.startswith(c) and len(digits) - len(c) in NATIONAL_LENGTHS[c] and digits[len(c)] in MOBILE_STARTS[c]
               and len(digits) >= (12 if c == "20" else 11) for c in MOBILE_STARTS)


def whatsapp_number(text, code=""):
    """The number in the cell most likely to have WhatsApp: a mobile before a landline."""
    if re.search(r"\b(?:no|not on|without) whats|(?:مفيش|مافيش|بدون|ماعندوش|معندوش|ما عنده|مش عليه|لا يوجد) (?:عليه )?(?:ال)?واتس", fold(text)):
        return ""
    numbers = [n for n in (clean_phone(part, code) for part in split_phones(text)) if n]
    return next((n for n in numbers if is_mobile(n)), numbers[0] if numbers else "")


def phones_in(text, code=""):
    """The digits of every number in a cell, as fully as they can be told, for comparing."""
    out = []
    for part in split_phones(text):
        digits = re.sub(r"\D", "", clean_phone(part, code) or re.split(r"\b(?:ext|x)\b|تحويله", part)[0]).lstrip("0")
        if 8 <= len(digits) <= 15:
            out.append(digits)
    return out


def same_phone(a, b):
    """50001234 on one list is +965 5000 1234 on another."""
    return a.endswith(b) or b.endswith(a)


def script_of(text):
    arabic = len(ARABIC_LETTER_RE.findall(text or ""))
    latin = len(LATIN_LETTER_RE.findall(text or ""))
    if not arabic and not latin:
        return ""
    return "arabic" if arabic >= latin else "latin"


def arabic_share(text):
    text = re.sub(r"\S+@\S+", " ", URL_RE.sub(" ", text or ""))
    arabic = len(ARABIC_LETTER_RE.findall(text or ""))
    latin = len(LATIN_LETTER_RE.findall(text or ""))
    return arabic / (arabic + latin) if arabic + latin else 0.0


SCALES = ((r"[ -]?(?:k\b|thousand\b|الف(?!\w)|الاف(?!\w))", 1000), (r"[ -]?(?:m\b|mn\b|million\b|مليون(?!\w)|ملايين(?!\w))", 10 ** 6),
          (r"[ -]?(?:bn\b|b\b|billion\b|مليار(?!\w))", 10 ** 9))
# what a figure counts: "3 days" in a fact does not vouch for "3 clients" or "3 weeks"
UNITS = (("%", r" ?(?:%|percent\b|(?:في|ب) ?ال(?:ميه|مايه))"), ("x", r" ?(?:x\b|times\b|اضعاف|مرات|ضعف)"),
         ("min", r"[ -]?(?:min|دقيق|دقايق)"), ("hour", r"[ -]?(?:h\b|hrs?\b|hours?\b|ساع)"),
         ("day", r"[ -]?(?:days?\b|يوم|ايام)"), ("week", r"[ -]?(?:weeks?\b|اسبوع|اسابيع)"),
         ("month", r"[ -]?(?:months?\b|شهر|شهور|اشهر)"), ("year", r"[ -]?(?:years?\b|سنه|سنوات|سنين|عام)"),
         ("client", r" (?:\w+ )?(?:clients?|customers?|companies|distributors|عميل|عملاء|شركه|شركات|موزع)"))
NAMES_WITH_FIGURES = re.compile(
    r"\b24/7\b|\blast 12 months\b|\b\d{1,2}:\d{2}\b|\b(?:office|microsoft|dynamics) 365\b|\bvision 2030\b|رويه (?:المملكه |السعوديه )?2030"
    r"|\b(?:iso|iec|saso|en)(?:/iec)?[ -]?\d+(?::\d+)?|(?<!\d)6 اكتوبر|\b6th of october\b|(?<!\d)10 رمضان")


def numbers_in(text):
    """The figures in a text as (value, kind): kind is "%", "x" (times), a unit from UNITS, or "".
    10k, 10,000 and 10 thousand are the same figure.

    Figures that are part of a name (B2B, 3PL, Q2, COVID-19, 24/7, Vision 2030, 1st) are not claims
    and are left out."""
    text = NAMES_WITH_FIGURES.sub(" ", fold(text))
    out = set()
    for hit in NUMBER_RE.finditer(text):
        before, after = text[max(hit.start() - 12, 0):hit.start()], text[hit.end():hit.end() + 40]
        if re.search(r"[a-z]$", before) and not re.search(r"(?:usd|sar|aed|egp|kwd|qar|bhd|omr|jod|eur|gbp)$", before):
            continue
        if re.search(r"[a-z]{3}-$", before) or re.match(r"(?:pl|g|d|fa|st|nd|rd|th)\b", after):
            continue
        raw, scale = hit.group(0), 1
        for pattern, size in SCALES:
            unit = re.match(pattern, after)
            if unit:
                scale, after = size, after[unit.end():]
                break
        kind = next((name for name, pattern in UNITS if re.match(pattern, after)), "")
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", raw):
            parts = [raw.replace(",", "")]
        elif len(re.findall(r"[.,]", raw)) > 1:
            parts = re.split(r"[.,]", raw)
        else:
            parts = [raw.replace(",", ".")]
        for part in parts:
            whole, _, rest = part.partition(".")
            if scale > 1 and len(part) < 16:
                digits = len(str(scale)) - 1
                whole, rest = whole + (rest + "0" * digits)[:digits], rest[digits:]
            rest = rest.rstrip("0")
            out.add(((whole.lstrip("0") or "0") + ("." + rest if rest else ""), kind))
    return out


SMALL_NUMBERS = dict(zip("two three four five six seven eight nine ten eleven twelve".split(), range(2, 13)))
SMALL_NUMBERS.update({"ثلاث": 3, "تلات": 3, "اربع": 4, "خمس": 5, "ست": 6, "سبع": 7, "ثماني": 8, "تماني": 8, "تسع": 9, "عشر": 10,
                      "ثمان": 8, "تمان": 8})


def spelled_numbers(text):
    """Small figures a fact writes as words ("six sales reps"), so the message may write the digit."""
    words = [re.sub("ه$", "", w) if ARABIC_LETTER_RE.search(w) else w for w in words_of(text)]
    return {(str(SMALL_NUMBERS[w]), "") for w in words if w in SMALL_NUMBERS}


def without_date(text, when):
    """The text without this one date, so that its day is not read as a figure, and "15 January" in a
    fact does not vouch for "15 clients"."""
    month = MONTHS[when.month - 1]
    names = [month + "[a-z]*"] + [re.escape(a) for a, latin in ARABIC_MONTHS.items() if latin == month]
    name = "(?:" + "|".join(names) + ")"
    return re.sub(rf"(?<!\d){when.day}(?:st|nd|rd|th)?(?: of)? {name}|{name}\.? {when.day}(?:st|nd|rd|th)?(?!\d)"
                  rf"|(?<!\d)0?{when.day}/0?{when.month}(?!\d)", " ", fold(text))


def grounded_in(number, facts):
    """A percentage or a multiple needs a fact that says the same percentage or multiple, and a figure
    with a unit is not vouched for by the same figure in another unit."""
    value, kind = number
    if kind in ("%", "x"):
        return number in facts
    return any(value == v and (k == kind or not k or (not kind and k not in ("min", "%", "x"))) for v, k in facts)


def words_of(name):
    return [w for w in re.split(r"[^\w]+", undot(fold(name))) if w]


def core_company(name):
    """The part of a company's name that tells it apart: no LLC, Ltd, شركة, المحدودة."""
    words = words_of(name)
    core = [w for w in words if w not in COMPANY_SUFFIXES]
    if len(core) > 1 and core[0] == "the":
        core = core[1:]
    return " ".join(core or words)


def account_key(name):
    """core_company without a country at the end, so "Zad Foods KSA" is the client "Zad Foods". The country
    stays where it is what tells the name apart: Air France, بنك مصر."""
    words = core_company(name).split()
    places = {w for names in COUNTRIES.values() for w in names if " " not in w}
    short = list(words)
    while len(short) > 1 and short[-1] in places:
        short.pop()
    return "".join(words if set(short) <= GENERIC_NAMES else short)


def names_company(folded, name):
    """Whether a folded text names this company, also written as one word or with hyphens."""
    core = core_company(name)
    if not core:
        return False
    if contains_phrase(folded, core):
        return True
    joined = core.replace(" ", "")
    return " " in core and len(joined) >= 7 and re.search(
        r"(?<!\w)" + r"[\s_-]*".join(re.escape(w) for w in core.split()) + r"(?!\w)", folded) is not None


def is_common_word(core):
    places = {w for table in (COUNTRIES, CITIES) for names in table.values() for w in names}
    if re.sub("^ال", "", core) in ("نقل", "تجاره", "اغذيه", "مقاولات", "تسويق", "تقنيه", "صحه", "طاقه", "تعليم", "عقار", "عقارات",
                                   "استشارات", "مبيعات", "توزيع", "شحن", "سياحه", "سفر", "صناعه", "زراعه", "خدمات", "حلول",
                                   "رويه", "نمو", "امل", "نور", "مستقبل", "ابداع", "تميز", "جوده", "ثقه", "لوجستيات", "لوجستيه"):
        return True
    return core in places or core in ("vision", "logistics", "trading", "foods", "food", "retail", "solutions", "systems",
                                      "digital", "technology", "tech", "health", "medical", "energy", "media", "design",
                                      "delta", "summit", "pioneer", "modern", "advanced", "quality", "express", "growth",
                                      "capital", "ventures", "consulting", "marketing", "services", "gulf", "global", "arab", "smart", "future", "first", "east", "middle east",
                                      "الخليج", "المستقبل", "العربيه", "العالميه", "الاول")


def contains_phrase(haystack, phrase):
    """Whole-phrase match on folded text, so 'Acme' does not match inside 'Acmeville'."""
    if not phrase or phrase not in haystack:         # most phrases are not there: no need to build a pattern
        return False
    return re.search(r"(?<![\w])" + re.escape(phrase) + r"(?![\w])", haystack) is not None


# ---------------------------------------------------------------- file helpers

XLSX_MAX_BYTES = 80_000_000             # unpacked: a list of leads is never this big, a zip bomb is


def xlsx_part(book, name):
    """One XML part of an Excel file. A document type is refused: Excel never writes one, and it is
    how an XML file makes its reader open other files or run out of memory."""
    raw = book.read(name)
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw or b"\x00" in raw[:200]:
        raise ValueError("unexpected content in " + name)
    return ET.fromstring(raw)


def local_name(node):
    return node.tag.rsplit("}", 1)[-1]


def children(node, name):
    return [child for child in node.iter() if local_name(child) == name] if node is not None else []


def xlsx_is_date(code):
    """Whether a number format shows a date (yyyy-mm-dd), after what is quoted or in brackets is dropped."""
    return re.search(r"[yd]", re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", code.lower())) is not None


def xlsx_number(text, is_date, base):
    """20 not 20.0, 966501234567 not 9.66501234567E+11, and a date as 2026-03-10."""
    try:
        value = float(text)
    except ValueError:
        return text
    if is_date and 1 <= value < 2958466:
        try:
            return (base + dt.timedelta(days=int(value))).isoformat()
        except OverflowError:
            return text
    return str(int(value)) if value == int(value) and abs(value) < 1e15 else text


def xlsx_sheets(path):
    """[(sheet name, its rows)], the empty ones left out. Formulas give the value Excel last showed."""
    with zipfile.ZipFile(path) as book:
        if sum(info.file_size for info in book.infolist()) > XLSX_MAX_BYTES:
            raise ValueError("too large")
        parts = set(book.namelist())
        shared = ["".join(t.text or "" for run in item if local_name(run) in ("t", "r")
                          for t in ([run] if local_name(run) == "t" else children(run, "t")))
                  for item in xlsx_part(book, "xl/sharedStrings.xml")] if "xl/sharedStrings.xml" in parts else []
        dated = []
        if "xl/styles.xml" in parts:
            styles = xlsx_part(book, "xl/styles.xml")
            own = {f.get("numFmtId"): f.get("formatCode") or "" for f in children(styles, "numFmt")}
            for block in children(styles, "cellXfs"):
                dated = [xlsx_is_date(own[x.get("numFmtId")]) if x.get("numFmtId") in own
                         else x.get("numFmtId") in ("14", "15", "16", "17", "22") for x in children(block, "xf")]
        workbook = xlsx_part(book, "xl/workbook.xml")
        base = dt.date(1904, 1, 1) if any(p.get("date1904") in ("1", "true") for p in children(workbook, "workbookPr")) \
            else dt.date(1899, 12, 30)
        targets = {r.get("Id"): r.get("Target") or "" for r in xlsx_part(book, "xl/_rels/workbook.xml.rels")}
        found = []
        for sheet in children(workbook, "sheet"):
            target = targets.get(next((v for k, v in sheet.attrib.items() if k.endswith("}id")), ""), "")
            name = target.lstrip("/") if target.startswith("/") else "xl/" + target
            if name not in parts or "worksheet" not in name:
                continue
            rows = []
            for row in children(xlsx_part(book, name), "row"):
                cells = {}
                for at, cell in enumerate(c for c in row if local_name(c) == "c"):
                    letters = re.match(r"[A-Z]+", cell.get("r") or "")
                    column = functools.reduce(lambda n, c: n * 26 + ord(c) - 64, letters.group(0), 0) - 1 if letters else at
                    if column > 500:
                        continue
                    value = next((v.text or "" for v in cell if local_name(v) == "v"), "")
                    kind, style = cell.get("t") or "n", as_int(cell.get("s"), 0)
                    if kind == "s":
                        value = shared[int(value)] if value.isdigit() and int(value) < len(shared) else ""
                    elif kind == "inlineStr":
                        value = "".join(t.text or "" for t in children(cell, "t"))
                    elif kind == "b":
                        value = "TRUE" if value == "1" else "FALSE"
                    elif kind == "e":
                        value = ""
                    elif kind in ("n", "d") and value:
                        value = xlsx_number(value, style < len(dated) and dated[style], base)
                    cells[column] = value.strip()
                if any(cells.values()):
                    rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
            if rows:
                found.append((sheet.get("name") or "", rows))
    return found


def xlsx_list(path):
    """(the rows of the sheet that holds the list, {another sheet: its number of rows}). The list is the first
    sheet with columns this script knows, else the first with anything in it."""
    known = {key_of(a) for names in ALIASES.values() for a in names}
    found = xlsx_sheets(path)
    for name, rows in found:
        # a title above the table ("Leads March") is not the header
        for at, row in enumerate(rows[:10]):
            if len({key_of(c) for c in row} & known) >= 2:
                return rows[at:], {n: len(r) for n, r in found if r is not rows}
    return (found[0][1], {n: len(r) for n, r in found[1:]}) if found else ([], {})


def xlsx_text(path):
    try:
        rows = xlsx_list(path)[0]
    except Fail:
        raise
    except Exception as exc:                # a damaged or protected file fails in many ways; the answer is the same
        raise Fail(f"{os.path.basename(path)} could not be read as an Excel file ({type(exc).__name__}). Open it, choose "
                   "Save As, CSV UTF-8, and use that file")
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def read_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:4] == b"PK\x03\x04":
        return xlsx_text(path)
    if raw[:4] == b"\xd0\xcf\x11\xe0":
        raise Fail(f"{os.path.basename(path)} is an old (.xls) or password-protected Excel file. Save it as .xlsx or CSV "
                   "without a password and use that")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    if len(raw) > 3 and raw[1:40:2].count(0) > len(raw[1:40:2]) / 3:
        return raw.decode("utf-16-le", "replace")
    if raw[:2000].count(0) > 20:
        raise Fail(f"{os.path.basename(path)} is not a text file. Save the list as CSV (UTF-8)")
    raw = raw.replace(b"\x00", b"")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:              # one pasted line in another encoding must not garble every other line
        lines = raw.split(b"\n")
        fine = sum(not line.isascii() and line.decode("utf-8", "replace").count("\ufffd") == 0 for line in lines)
        broken = sum("\ufffd" in line.decode("utf-8", "replace") for line in lines)
        if fine >= broken:
            return "\n".join(line.decode("cp1256" if "\ufffd" in line.decode("utf-8", "replace") else "utf-8", "replace")
                             for line in lines).lstrip("\ufeff")
    for enc in ("cp1256", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


IN_USE = "{} is open in another program (Excel?) or read-only. Close it and run the same command again"


UMASK = os.umask(0)
os.umask(UMASK)


@contextlib.contextmanager
def locked(path):
    """One writer at a time. Two colleagues recording an opt-out in the same second must both be kept."""
    lock, deadline = os.path.realpath(path) + ".lock", time.monotonic() + 20
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(lock) > 60:       # its owner stopped half way
                    os.unlink(lock)
                    continue
        except PermissionError:             # Windows says this while the other side is deleting it
            if not os.access(os.path.dirname(lock), os.W_OK):
                raise Fail(f"cannot write in the folder of {os.path.basename(path)}. Nothing was recorded there: "
                           "fix the folder's permissions and run the same command again")
        if time.monotonic() > deadline:
            raise Fail(f"{os.path.basename(path)} is being written by someone else. Run the same command again")
        time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.unlink(lock)


def write_file(path, text, bom=False):
    """Write through a temporary file so an interrupted run never leaves half a file."""
    path = os.path.realpath(path)           # a link to a shared list stays a link
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    try:
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".tmp-")
    except PermissionError:
        raise Fail(IN_USE.format(os.path.basename(path)))
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as fh:
            fh.write(text)
        # a temporary file is private to its owner: colleagues who could open the old one can open the new one
        os.chmod(tmp, os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o666 & ~UMASK)
        os.replace(tmp, path)
    except BaseException as exc:
        if os.path.exists(tmp):
            os.unlink(tmp)
        if isinstance(exc, PermissionError):
            raise Fail(IN_USE.format(os.path.basename(path)))
        raise


def must_be_writable(*paths):
    """Excel locks the file it has open. Find that out before anything is written, not half way."""
    for path in paths:
        if path and os.path.exists(path):
            try:
                with open(path, "r+b"):
                    pass
            except PermissionError:
                raise Fail(IN_USE.format(os.path.basename(path)))


def csv_text(path):
    """The file's text with one kind of line ending, and without the 'sep=;' line Excel adds."""
    text = read_text(path).replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"^\s*sep=.\n", "", text).lstrip("\n")


def csv_delimiter(text):
    first = re.sub(r'"[^"]*"', "", text.split("\n", 1)[0])
    return max((",", ";", "\t", "|"), key=lambda d: (first.count(d), d == ","))


def header_of(text):
    return column_names(next(csv.reader(io.StringIO(text), delimiter=csv_delimiter(text)), []), True)


def column_names(header, known_names):
    lookup = {key_of(a): canon for canon, names in ALIASES.items() for a in names} if known_names else {}
    return [lookup.get(key_of(h), key_of(h)) for h in header]


def open_quote(text, delimiter):
    """The line where a quote is opened and not closed, so that the next people on the list fall into one cell;
    0 when there is none. A cell with line breaks of its own is fine: its closing quote ends the cell."""
    for cell in re.finditer(r'(?:\A|(?<=[\n' + re.escape(delimiter) + r']))"([^"]*(?:""[^"]*)*)("?)', text):
        after = text[cell.end():cell.end() + 20].lstrip(" ")
        if "\n" in cell.group(1).rstrip("\n") and not (cell.group(2) and after[:1] in ("", "\n", delimiter)):
            return text.count("\n", 0, cell.start()) + 1
    return 0


def read_csv(path, lead_columns=False):
    """Rows as dicts keyed by the header. With lead_columns, a lead list's own column names
    (Company Name, الشركة, Job Title ...) are read as the names this script uses."""
    if not os.path.exists(path):
        return []
    text = csv_text(path)
    if not text.strip():
        return []
    delimiter = csv_delimiter(text)
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter)]
    while rows and not any(c.strip() for c in rows[0]):
        rows.pop(0)
    if not rows:
        return []
    header = column_names(rows[0], lead_columns)
    lost = open_quote(text, delimiter) if lead_columns else 0
    if lost:
        raise Fail(f"{os.path.basename(path)}, line {lost}: a quote mark (\") is opened and never closed, so the rows "
                   "after it are read as one cell. Remove it and run again")
    exact = [key_of(h) for h in rows[0]]
    # two columns may mean the same thing (Phone and Mobile): the exact name first, then the first one filled
    order = sorted(range(len(header)), key=lambda i: header[i] != exact[i])
    out = []
    for row in rows[1:]:
        if not any(str(c).strip() for c in row):
            continue
        item = {name: "" for name in header if name}
        for i in order:
            value = unsafe_cell(row[i].strip()) if header[i] and i < len(row) else ""
            if not value or (lead_columns and header[i] == "phone" and header[i] != exact[i] and sum(c.isdigit() for c in value) < 6):
                continue                    # "الرقم" may be the row's number, not a phone
            if not item[header[i]]:
                item[header[i]] = value
            elif lead_columns and header[i] == "handoff_note" and value not in item[header[i]]:
                item[header[i]] += " | " + value        # notes in two columns: the second may hold the no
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
    """Add rows to the end of a file without rewriting the rows already in it. A column the file
    does not have is added at the end when a new row has something to put in it."""
    if not os.path.exists(path) or not read_text(path).strip():
        write_csv(path, header, rows, bom=True)
        return
    text = csv_text(path)
    delimiter = csv_delimiter(text)
    own = column_names(next(csv.reader(io.StringIO(text), delimiter=delimiter)), True)
    own = ["note" if name == "handoff_note" else name for name in own]
    missing = [name for name in header if name not in own and any(row.get(name) for row in rows)]
    if missing:
        old = [r for r in csv.reader(io.StringIO(text), delimiter=delimiter) if any(c.strip() for c in r)]
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
        writer.writerow(old[0] + missing)
        for row in old[1:]:
            writer.writerow(row + [""] * (len(own) + len(missing) - len(row)))
        text, own = buf.getvalue(), own + missing
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    for row in rows:
        writer.writerow([safe_cell(row.get(col, "")) for col in own])
    write_file(path, text.rstrip("\n") + "\n" + buf.getvalue(), bom=True)      # Excel shows Arabic only with it


def read_json(path, what):
    if not os.path.exists(path):
        raise Fail(f"{what} not found: {path}")
    try:
        return json.loads(read_text(path))
    except ValueError as exc:
        raise Fail(f"{what} is not valid JSON ({exc}): {path}")


def read_config(path):
    data = read_json(path, "outreach-config.json")
    if not isinstance(data, dict):
        raise Fail("outreach-config.json must hold one object: { ... }")
    cfg = deep_merge(default_config(), data)
    if isinstance(cfg.get("sender"), dict) and isinstance(cfg["sender"].get("email_optout_line"), str):
        line = cfg["sender"]["email_optout_line"]
        cfg["sender"]["email_optout_line"] = {"ar" if arabic_share(line) > 0.5 else "en": line}
    if isinstance(cfg.get("offer"), dict) and isinstance(cfg["offer"].get("cta"), str):
        cfg["offer"]["cta"] = {"default": cfg["offer"]["cta"]}
    return cfg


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
        errors.append("channels.whatsapp.policy must be warm_only, hold, always or never")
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
            if label == "by_country" and unknown_countries([key]):
                errors.append(f"tone.by_country has '{key}', which is not a country this script knows: use a code (SA, EG, GB)")
            for v in values:
                if v not in TONES:
                    errors.append(f"tone.{label}.{key} is '{v}', which is not a tone ({', '.join(TONES)})")
    for field in ("consent_markets", "optout_required_countries", "never_contact_countries"):
        for name in unknown_countries(cfg["compliance"].get(field)):     # a typo here would write to a country you closed
            errors.append(f"compliance.{field} has '{name}', which is not a country this script knows: use a code (SA, EG, GB)")
    if not isinstance(cfg.get("proof_points", []), list) or not all(
            isinstance(p, dict) for p in cfg.get("proof_points", [])):
        errors.append('proof_points must be a list of objects like {"id": "p1", "text": "..."}')
    if not isinstance(cfg["sender"].get("email_optout_line") or {}, dict):
        errors.append('sender.email_optout_line must be an object like {"ar": "...", "en": "..."}')
    else:
        for key in cfg["sender"].get("email_optout_line") or {}:
            if key not in ("ar", "en") + tuple(TONES):
                errors.append(f"sender.email_optout_line.{key} is not a language (ar, en) or a tone ({', '.join(TONES)})")
    for field in ("name", "first_name", "title", "company", "website", "signature"):
        if not isinstance(cfg["sender"].get(field) or "", str):
            errors.append(f"sender.{field} must be text in quotes")
    if fold(cfg["compliance"].get("consent_markets_action") or "flag") not in ("flag", "skip"):
        errors.append("compliance.consent_markets_action must be flag or skip")
    if not isinstance(cfg["offer"].get("cta") or {}, dict):
        errors.append("offer.cta must be an object")
    return errors


def load_config(ws):
    path = os.path.join(ws, "outreach-config.json")
    if not os.path.exists(path):
        raise Fail(f"outreach-config.json not found in {ws}. Run: outreach.py init -w {ws}")
    cfg = read_config(path)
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
    if not lang:                            # nobody said: the language they described their business in
        lang = "ar" if arabic_share(str(cfg["offer"].get("one_liner") or "")) > 0.5 else "en"
    return "ar" if lang.startswith("ar") or "arab" in lang or "egypt" in lang else "en"


# ---------------------------------------------------------------- leads

def country_code(text):
    raw = visible(text)
    folded = undot(fold(text))
    if not folded:
        return ""
    if re.search("عم\u0651ان", raw):      # عمّان the city, not عُمان the country
        return "JO"
    for code, names in COUNTRIES.items():
        if folded in names:
            return code
    parts = [p.strip() for p in re.split(r"[,;/|()-]", folded) if p.strip()]
    if len(parts) > 1 and parts[-1] in US_STATES and parts[-1].upper() not in COUNTRIES:
        return "US"                         # "Alexandria, VA"
    for part in reversed(parts):            # "Cairo, Egypt": the country comes last
        for code, names in COUNTRIES.items():
            if part in names and (len(part) > 2 or len(parts) == 1 or part in SAFE_TWO_LETTERS):
                return code
    if any(part in US_STATE_NAMES for part in parts):       # "Medina, Ohio"
        return "US"
    for part in reversed(parts):
        for code, names in CITIES.items():
            if part in names:
                return code
    for part in [folded] + parts[::-1]:
        for code, names in MORE_COUNTRIES.items():
            if part in names:
                return code
    text_only = re.sub(r"new england|(?:latin|south|central|north) america|امريكا (?:اللاتينيه|الجنوبيه|الوسطي|الشماليه)", " ", folded)
    for table in (COUNTRIES, CITIES):       # the longest name wins: المملكة المتحدة is not المملكة
        found = max(((len(n), code) for code, names in table.items() for n in names
                     if len(n) > 3 and contains_phrase(text_only, n)), default=None)
        if found:
            return found[1]
    return folded.upper() if re.fullmatch(r"[a-z]{2}", folded) else ""


def email_domain(email):
    email = clean_email(email).lower()
    return email.rsplit("@", 1)[1] if email.count("@") == 1 else ""


def clean_domain(text):
    text = re.sub(r"^https?://", "", visible(text).strip().lower()).lstrip("@")
    return re.sub(r"^www\.", "", text).split("/")[0].split(":")[0].strip(". ")


def is_free_mail(domain):
    return domain in FREE_MAIL or FREE_MAIL_RE.fullmatch(domain) is not None


def is_profile(url):
    """A person's page. A company's page says nothing about who the person is."""
    return re.search(r"(?:^|[\s(<:\"'])(?:https?://)?(?:[\w-]+\.)*linkedin\.com/(?:mwlite/)?(?:in|pub|sales)/", str(url or ""), re.IGNORECASE) is not None


def lead_id_for(lead):
    basis = (lead.get("email") or lead.get("linkedin_url")
             or f"{lead.get('company', '')}|{lead.get('contact_name', '')}")
    return "L-" + hashlib.sha1(fold(basis).encode("utf-8")).hexdigest()[:10]


def lead_source_path(ws, explicit=None):
    if explicit:
        if not os.path.exists(explicit):
            raise Fail(f"lead file not found: {explicit}")
        return explicit
    for name in ("lead-sheet.csv", "leads.csv", "leads.xlsx"):
        path = os.path.join(ws, name)
        if os.path.exists(path) and read_csv(path, lead_columns=True):
            return path
    raise Fail("no leads found. Put them in lead-sheet.csv (the ai-sdr sheet), leads.csv or leads.xlsx, or pass --in FILE")


def unread_columns(path):
    """{column: its first few different values} for the columns of the user's own list that this script does not know."""
    if path.lower().endswith(".json") or os.path.basename(path) == "lead-sheet.csv":
        return {}
    out = {}
    for row in read_csv(path, lead_columns=True):
        for name, value in row.items():
            if value and name not in ALIASES and value[:80] not in out.setdefault(name, []) and len(out[name]) < 5:
                out[name].append(value[:80])
    return {name: values for name, values in out.items() if values}


def different_people(a, b):
    """Whether two records that share a phone number, or a lead_id, are plainly two people: neither the
    name nor an address nor a profile is the same."""
    mine, theirs = (set(words_of(" ".join(name_parts(x.get("contact_name"))[2]))) for x in (a, b))
    if not mine or not theirs or mine <= theirs or theirs <= mine:
        return False
    names = [fold(x.get("contact_name")) for x in (a, b)]
    if script_of(names[0]) != script_of(names[1]) or difflib.SequenceMatcher(None, *names).ratio() >= 0.8:
        return False                        # the same name spelled another way
    ways = [{email_key(e) for e in emails_in(x.get("email"))}
            | ({linkedin_key(x["linkedin_url"])} if is_profile(x.get("linkedin_url")) else set()) for x in (a, b)]
    return not ways[0] & ways[1]


def another_lead(a, b):
    """Whether one lead_id stands for two people: a new list that numbers its rows from 1 again, or results from
    another chat. Stricter than different_people, which cannot compare names in two scripts or a missing name."""
    if set(person_keys(a)) & set(person_keys(b)):
        return False
    if different_people(a, b):
        return True
    names = [fold(x.get("contact_name")) for x in (a, b)]
    if all(names) and script_of(names[0]) == script_of(names[1]):
        return False                        # the same name, and nothing that says it is not the same person
    companies = [account_key(x.get("company")) for x in (a, b)]
    if not all(companies) or companies[0] == companies[1]:
        return False
    return script_of(companies[0]) == script_of(companies[1]) or any(
        a.get(field) and b.get(field) for field in ("email", "linkedin_url", "phone"))


def log_person(row):
    """Who a row of the log is about."""
    to, channel = row.get("to") or "", row.get("channel")
    return {"company": row.get("company", ""), "contact_name": row.get("contact_name", ""),
            "email": to if channel == "email" else "", "linkedin_url": to if channel == "linkedin" else "",
            "phone": to if channel == "whatsapp" else ""}


def read_outcomes(ws):
    out = {}
    for row in read_csv(os.path.join(ws, "outcomes.csv")):
        for field in ("lead_id", "email"):
            if row.get(field):
                out[fold(row[field])] = row.get("outcome") or out.get(fold(row[field]), "")
    return out


NOTE_JOIN = " || "          # between the notes of two rows about one person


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
    if leads and not {"company", "contact_name", "first_name", "email", "linkedin_url"} & set().union(*leads):
        raise Fail(f"{os.path.basename(path)} has no column this script knows (company, contact_name, email, "
                   "linkedin_url ...). Its first row must hold the column names")
    ledger = {r.get("lead_id"): r for r in read_csv(os.path.join(ws, "ledger.csv"), lead_columns=True)
              if r.get("lead_id")}
    outcomes = read_outcomes(ws)
    logged = {}
    for row in read_log(ws):
        logged.setdefault(row["lead_id"], log_person(row))
    seen = {}
    out = []
    for lead in leads:
        extra = ledger.get(lead.get("lead_id"), {})
        for field in ("signal_date", "signal_type", "domain", "why_now", "source_url"):
            if not lead.get(field) and extra.get(field):
                lead[field] = extra[field]
        if not (lead.get("contact_name") or "").strip():
            lead["contact_name"] = " ".join(
                x.strip() for x in (lead.get("first_name"), lead.get("last_name")) if (x or "").strip())
        if not country_code(lead.get("country")) and country_code(lead.get("city")):
            lead["country"] = lead["city"]
        if is_profile(lead.get("source_url")) and not lead.get("linkedin_url"):     # their profile, in a column called "link"
            lead["linkedin_url"] = lead["source_url"]
            if not lead.get("why_now"):     # with news beside it, it is where the news was seen
                lead["source_url"] = ""
        lead["all_emails"] = emails_in(lead.get("email"))
        lead["email"] = clean_email(lead.get("email"))
        lead["company"] = re.sub(r"\s+", " ", lead.get("company") or "").strip()
        if not lead.get("lead_id"):
            lead["lead_id"] = lead_id_for(lead)
        listed = lead["lead_id"]
        if any(another_lead(lead, other) for other in (logged.get(listed), seen.get(listed)) if other):
            # the list numbers its rows, or gives one id to a whole company: this is somebody else
            lead["lead_id"], lead["listed_id"] = lead_id_for(lead), listed
        first = seen.get(lead["lead_id"])
        if first is not None:               # the same person twice: a refusal in either row counts
            if not_contacted(first.get("outcome")) and not not_contacted(lead.get("outcome")):
                first["outcome"] = lead["outcome"]
            if refused_mail(lead):
                first["email_status"] = lead["email_status"]
            note = lead.get("handoff_note")         # and so does a note
            if note and note not in (first.get("handoff_note") or ""):
                first["handoff_note"] = NOTE_JOIN.join(x for x in (first.get("handoff_note"), note) if x)
            if fold(first.get("contact_name")) == fold(lead.get("contact_name")):   # info@ on two rows can be two people
                news = ("why_now", "signal_type", "signal_date", "source_url")      # one piece of news, never half of each
                for field, value in lead.items():
                    if value and not first.get(field) and field not in news:
                        first[field] = value
                if not first.get("why_now"):
                    first.update({field: lead.get(field) or "" for field in news})
            continue
        seen[lead["lead_id"]] = lead
        later = outcomes.get(fold(lead["lead_id"])) or next(
            (outcomes[fold(e)] for e in lead["all_emails"] if outcomes.get(fold(e))), "")
        if later:
            lead["outcome"] = later
        out.append(lead)
    return out, path


PERSON_KINDS = ("dnc", "do_not_contact", "opted_out", "unsubscribed", "person")


def row_phones(row):
    """The numbers in an exclusions row: in a phone column, or in its note as "phone:+966..."."""
    code = country_code(row.get("country"))
    noted = re.findall(r"phone:\s*(\+?\d[\d ()-]*\d)", fold(row.get("handoff_note")))
    return [p for text in [row.get("phone") or ""] + noted for p in phones_in(text, code)]


def protects_nobody(row):
    """A row of exclusions.csv that matches no one: a dnc with only a first name, a row with only a type."""
    return not (emails_in(row.get("email")) or is_profile(row.get("linkedin_url")) or row_phones(row)
                or person_key(row.get("contact_name") or "", row.get("company"))
                or not (row.get("contact_name") and key_of(row.get("type")) in PERSON_KINDS)
                and (account_key(row.get("company")) or clean_domain(row.get("domain"))))


def person_key(name, company):
    words = words_of(" ".join(name_parts(name)[2]))
    account = account_key(company)
    return " ".join(words) + "|" + account if len(words) > 1 and account else ""


def shared_exclusions(ws):
    """The path of the do-not-contact list this workspace shares with colleagues, or ''."""
    config = os.path.join(ws, "outreach-config.json")
    if not os.path.exists(config):
        return ""
    compliance = read_config(config).get("compliance")
    named = str(compliance.get("shared_exclusions") or "").strip() if isinstance(compliance, dict) else ""
    return os.path.normpath(os.path.join(ws, os.path.expanduser(named))) if named else ""


def exclusion_rows(path):
    rows = read_csv(path, lead_columns=True)
    known = {"email", "domain", "company", "linkedin_url", "contact_name", "phone"}
    if os.path.exists(path) and csv_text(path).strip() and not known & set(header_of(csv_text(path))):
        raise Fail(f"{os.path.basename(path)} has no column this script knows (type, company, domain, email, contact_name, "
                   "linkedin_url, note), so nobody on it would be protected. Its first row must hold the column names")
    return rows


def read_exclusions(ws):
    """exclusions.csv and the list shared with colleagues, read the way the ai-sdr skill reads it: a client, competitor, partner or open-deal
    row closes the whole company; a dnc row that names a person closes that person only."""
    rows, shared = exclusion_rows(os.path.join(ws, "exclusions.csv")), shared_exclusions(ws)
    if shared and not os.path.exists(shared):       # going on without it would write to people who said stop to a colleague
        raise Fail(f"the shared do-not-contact list was not found: {shared} (compliance.shared_exclusions)")
    return exclusion_index(rows + (exclusion_rows(shared) if shared else []))


def exclusion_index(rows):
    index = {"email": {}, "domain": {}, "company": {}, "linkedin": {}, "phone": [], "person": {}}
    for row in rows:
        kind = key_of(row.get("type")) or "excluded"
        emails, person = emails_in(row.get("email")), row.get("contact_name") or ""
        profile = is_profile(row.get("linkedin_url"))
        phones = row_phones(row)
        for email in emails:
            index["email"][email_key(email)] = kind
        if profile:
            index["linkedin"][linkedin_key(row["linkedin_url"])] = kind
        index["phone"] += [(phone, kind, row) for phone in phones]
        if person_key(person, row.get("company")):
            index["person"][person_key(person, row.get("company"))] = kind
        if kind in PERSON_KINDS and (emails or person or row.get("linkedin_url") or phones):
            continue
        # a client known only by a contact's address is still a client: close the domain behind it
        for domain in re.split(r"[\s,;|]+", row.get("domain") or "") + [email_domain(e) for e in emails]:
            if clean_domain(domain) and not is_free_mail(clean_domain(domain)):
                index["domain"][clean_domain(domain)] = kind
        if account_key(row.get("company")):
            index["company"][account_key(row["company"])] = kind
    return index


def linkedin_key(url):
    url = urllib.parse.unquote(re.sub(r"[?#].*$", "", visible(url).strip())).lower()
    hit = re.search(r"linkedin\.com/(?:mwlite/)?(?:in|pub)/([^/\s]+)", url)
    if hit:
        return "in/" + hit.group(1)
    return re.sub(r"^(?:https?://)?(?:[a-z]{1,3}\.)?", "", url).rstrip("/")


def excluded_as(lead, index):
    for email in lead.get("all_emails") or emails_in(lead.get("email")):
        if email_key(email) in index["email"]:
            return index["email"][email_key(email)]
    if is_profile(lead.get("linkedin_url")) and linkedin_key(lead["linkedin_url"]) in index["linkedin"]:
        return index["linkedin"][linkedin_key(lead["linkedin_url"])]
    for mine in phones_in(lead.get("phone"), country_code(lead.get("country"))):
        for phone, kind, row in index["phone"]:
            # a switchboard is shared: one person's opt-out does not close their colleagues
            if same_phone(mine, phone):
                two = bool(emails_in(lead.get("email")) and emails_in(row.get("email")) and different_people(lead, row))
                same_company = account_key(lead.get("company")) == account_key(row.get("company"))
                if not two or (surely_mobile(max(mine, phone, key=len)) and not same_company):
                    return kind
    if person_key(lead.get("contact_name"), lead.get("company")) in index["person"]:
        return index["person"][person_key(lead.get("contact_name"), lead.get("company"))]
    for domain in [email_domain(e) for e in emails_in(lead.get("email"))] + [clean_domain(lead.get("domain"))]:
        parts = domain.split(".") if domain else []
        for i in range(max(len(parts) - 1, 0)):
            if ".".join(parts[i:]) in index["domain"]:
                return index["domain"][".".join(parts[i:])]
    return index["company"].get(account_key(lead.get("company")) or "-", "")


def number_opted_out(lead, index):
    """A mobile two colleagues share, and one of them said stop: nothing more goes to that number."""
    return any(same_phone(mine, phone) and surely_mobile(max(mine, phone, key=len))
               for mine in phones_in(lead.get("phone"), country_code(lead.get("country"))) for phone, _, _ in index["phone"])


def close_to_excluded(lead, index):
    """An excluded company with nearly the same name: a person decides whether it is the same one."""
    mine = account_key(lead.get("company"))
    for theirs in index["company"]:
        if min(len(mine), len(theirs)) >= 5 and (
                mine.startswith(theirs) or theirs.startswith(mine)
                or difflib.SequenceMatcher(None, mine, theirs).ratio() >= 0.88):
            return True
    return False


def identity_blocked(identity, exclusions):
    """Whether someone in a brief has been put on the do-not-contact list since it was written."""
    return excluded_as({"email": identity.get("email"), "linkedin_url": identity.get("linkedin_url"),
                        "phone": identity.get("phone"), "contact_name": identity.get("contact_name"),
                        "country": identity.get("country"),
                        "company": identity.get("company"), "domain": identity.get("domain")}, exclusions)


def read_overrides(ws):
    out = {}
    for row in read_csv(os.path.join(ws, "outreach-overrides.csv")):
        lid = fold(row.get("lead_id"))
        if lid:                                 # two rows about one lead add up; the later one wins where both speak
            mine = out.setdefault(lid, {})
            mine.update({k: v for k, v in row.items() if v or k not in mine})
            mine["channel"] = channel_name(mine.get("channel"))
            mine["tone"] = tone_name(mine.get("tone"))
    return out


def channel_name(text):
    return CHANNEL_NAMES.get(key_of(text), fold(text))


def tone_name(text):
    """ar-msa, AR_EG: the tone however its capitals were typed."""
    return next((t for t in TONES if fold(t) == fold(text).replace("_", "-")), str(text or "").strip())


def read_log(ws):
    path = os.path.join(ws, "outreach-log.csv")
    rows = read_csv(path)
    if rows and not {"lead_id", "channel", "status"} <= set(rows[0]):
        raise Fail("outreach-log.csv does not have the columns this skill writes (lead_id, channel, status). "
                   "Restore it from a copy rather than editing the header.")
    for row in rows:                        # edited by hand in a spreadsheet: "Opted out", "Sent", "Email"
        status = key_of(row.get("status"))
        row["status"], row["channel"] = STATUS_NAMES.get(status, status), fold(row.get("channel"))
    return rows


def write_log(ws, log):
    """Columns someone added to the log are kept, after this script's own."""
    extra = [name for name in (log[0] if log else {}) if name not in LOG_HEADER]
    write_csv(os.path.join(ws, "outreach-log.csv"), LOG_HEADER + extra, log, bom=True)


def not_contacted(outcome):
    key = key_of(outcome)
    return key in ("", "new", "not_contacted", "no_contact", "not_yet", "open", "لسه", "لم_يتم", "جديد")


def name_parts(full, code=""):
    """(title as written, first name, the words of the name without titles)."""
    text = re.sub(r"\s+", " ", visible(full)).strip()
    head, comma, tail = text.partition(",")
    if not comma:
        head, comma, tail = text.partition("،")
    if comma:       # "Carter, Emily" is Emily Carter; "Emily Carter, MBA" is not
        after = [w for w in re.split(r"[\s,،]+", tail.replace(".", "")) if w]
        degrees = all(fold(w) in CREDENTIALS or (w.isupper() and w.isascii() and len(w) <= 6 and not head.isupper()
                                                 and len(head.split()) > 1) for w in after)
        text = head if degrees else f"{tail.strip()} {head.strip()}"
    honorific = []
    if re.match(r"H\.\s?E\.?\s", text, re.IGNORECASE):
        honorific, text = ["H.E."], re.sub(r"^H\.\s?E\.?\s+", "", text, flags=re.IGNORECASE)
    while True:
        hit = re.match(r"([^\W\d_]+)\s*[./]\s*(?=[^\W\d_])|(\S+)\s+", text)
        word = (hit.group(1) or hit.group(2)) if hit else ""
        key = fold(word).rstrip("./")
        if not hit or key not in HONORIFICS:
            break
        if key == "السيد" and code == "EG":     # in Egypt this is as likely a first name
            break
        honorific.append(hit.group(0).replace(" ", "") if hit.group(1) else word)
        text = text[hit.end():]
    words = [w for w in text.split() if re.search(r"[^\W\d_]", w)]
    if not words or any(fold(w) in NOT_A_PERSON for w in words) or "&" in text:
        return " ".join(honorific), "", []
    if len(words) == 2 and re.match(r"(?:al|el)-", fold(words[0])) and not re.match(r"(?:al|el)-", fold(words[1])):
        words = [words[1], words[0]]        # "AL-OTAIBI Fahad": the family name was written first
    size, first = 1, fold(words[0])
    if first in ("عبد", "ابو", "abd", "abdul", "abdel", "abdal", "abu") and len(words) > 1:
        size = 3 if fold(words[1]) in ("al", "el", "ال") and len(words) > 2 else 2
    elif len(words) > 1 and fold(words[1]) == "الدين":
        size = 2
    elif len(words) > 2 and fold(words[1]) in ("al", "el") and fold(words[2]) in ("din", "deen"):
        size = 3
    return " ".join(honorific), " ".join(words[:size]), words


def tier_name(text):
    """The first tier the cell names: "Cold (was warm)" is cold, and so is "not hot"."""
    folded = fold(text)
    hit = re.search(r"(\b(?:not|non|no longer)[ -]+|(?<!\w)(?:غير|مش|ليس|مو) )?(?:(warm|دافي|\U0001F7E1)"
                    r"|(?<![a-z])(hot)(?![a-z])|(ساخن|سخن|\U0001F525)|(?<![a-z])cold(?![a-z])|بارد|\u2744)", folded)
    if hit:
        return "cold" if hit.group(1) or not any(hit.groups()[1:]) else "warm" if hit.group(2) else "hot"
    return re.sub(r"[^\w ]", "", folded).strip()


def angle_for(text, kind=""):
    named = ANGLE_NAMES.get(key_of(kind), key_of(kind))
    if named in ANGLES:
        return named
    folded = fold(text)
    best = (len(folded) + 1, "")
    for angle, marks in ANGLE_MARKS:
        for mark in marks:
            hit = re.search(r"(?<!\w)(?:[وفبل]?ال|[وفبل])?" + re.escape(fold(mark)) + r"(?!\w)", folded)
            if hit and hit.start() < best[0]:
                best = (hit.start(), angle)
    if best[1]:
        return best[1]
    if any(contains_phrase(folded, fold(m)) for m in STATEMENT_MARKS):
        return "public_statement"
    return "other_signal"


def tone_for(cfg, code, channel, override=""):
    if override in TONES:
        return override, "override"
    tone = cfg["tone"]
    table = deep_merge(DEFAULT_TONE_BY_COUNTRY, tones_by_country(cfg))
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


BAD_EMAIL = ("invalid", "undeliverable", "not_found", "not_valid", "guess", "bounce", "disposable", "do_not_mail",
             "spamtrap", "spam_trap", "abuse", "blocked")
NOTE_NOT = (r"(?<!not )(?<!not a )(?<!not an )(?<!never )(?<!no )(?<!isn't a )(?<!isn't an )(?<!مش )(?<!مو )(?<!ليس )(?<!غير )(?<!كان )"
            r"(?<!potential )(?<!target )(?<!possible )(?<!prospective )")
NOTE_HARMLESS = (       # taken out first: words about somebody else, or about when and how to call
    r"\b(?:(?:current|existing|active) )?(?:client|customer)s? of (?!ours\b|us\b|mine\b)\w+", r"\bcustomer (?:service|success|support|care|base|experience)\b",
    r"\b(?:do not|don't|dont|never) (?:call|phone|ring) (?:before|after|during|between|at|on)\b[^.;]*",
    r"\b(?:previous|former|old|last) \w+(?: \w+)? (?:refused|declined|rejected|said no)\b", r"\bnot interested in\b[^.;]*?\binterested in\b",
    r"\b(?:potential|prospective|possible|target) (?:client|customer)s?\b",
    r"(?<!\w)(?:عميل|عميله|زبون) (?:محتمل|محتمله|متوقع|مستهدف|عند (?!نا)\w+)(?!\w)", r"خدمه (?:العملاء|عملاء)",
    r"(?<!\w)(?:ال)?(?:مدير|مسؤول|مسوول|مالك)\w* (?:القديم|القديمه|السابق|السابقه|اللي قبله) (?:رفض|رفضت|قال لا)(?!\w)",
    r"(?<!\w)زعلان\w* من \w+", r"(?<!\w)(?:مش|غير|مو) مهتم\w* ب[^.؛;]*?(?<!مش )(?<!غير )(?<!مو )(?<!\w)مهتم\w*",
    r"(?<!\w)(?:ما ?|لا )(?:تكلم|تتصل)\w* (?:قبل|بعد|اثناء|وقت)[^.؛;]*")
_ACTS_AR = r"(?:راسل|رسل|كلم|تواصل)"
_LATER = r"(?! (?:since|scheduled|planned|booked|until|till|yet|needed|required|form|page|details|info|on|before|after)\b)"
_ENDS_AR = r"(?= (?:تاني|ثاني|مره تانيه|خلاص|ليه|له|لي|لها|معاه|معاها|رسايل|حاجه|اي حاجه)(?! لسه)(?!\w)|\W*$|[.,،;؛])"
LEAVE_ALONE = (         # somebody who wants to hear no more, in a note or in the relationship column
    r"\b(?:ask(?:ed|s)?|want(?:ed|s)?|request(?:ed|s)?|repl(?:ied|y)|said|told)\b.{0,25}\b(?:removed|remove (?:me|him|her|them|us)|(?:be|get) taken off|take (?:me|him|her|them|us) off|"
    r"left alone|no (?:further )?contact" + _LATER + r"|no more(?=\W*$|[.,;]))\b|\bwants? (?:us|me) to stop\b",
    r"\b(?:take|taken|took) (?:me|him|her|them|us) off\b",
    r"\b(?:doesn't|does not|don't|do not|didn't|did not|not) want(?:ing)? (?:to be (?:contacted|e-?mailed|messaged|called|written)|(?:any |more |our )*(?:messages?|e-?mails?|calls?|contact|texts?|spam)(?! (?:to|from|in|per|logged|that|lost|missed)\b))\b",
    r"(?<!\w)(?:ما|مش|مو|لا) ?(?:يبي|يبغي|تبي|تبغي|عايز\w*|عاوز\w*|يريد|تريد) (?:(?:اي )?(?:احد|حد) )?(?:يكلم|يراسل|يتواصل|نكلم|نراسل|نتواصل|رسايل|تواصل)", r"(?<!\w)لا (?:(?:ت|ن)(?:رسل|راسل)|تتواصل)",
    r"\bno (?:more|further) (?:messages?|e-?mails?|contact|calls?|texts?)\b" + _LATER, r"\b(?:leave|left) (?:me|him|her|them|us) alone\b" + _LATER,
    r"(?<!\w)(?:ا?يقاف|وقف|الغاء|يوقف|نوقف) (?:ال)?(?:رسايل|رساله|مراسله|تواصل|اشتراك)(?!\w)(?! (?:في|مع|بتاع|الحالي|القديم))", r"(?<!\w)(?:يتشال|يتشطب|نشيله|نشيلها|اشيله|اشيلها)(?!\w)",
    r"(?<!\w)(?:قال\w*|رد|ردت|طلب|طلبت)(?: \w+)? بلاش(?!\w)",
    # "don't send him", with a pronoun, is always about the messages; "متكلمش" alone may be "he did not say"
    r"(?<!\w)م(?:ا ?)?(?:ت|ن)بعت\w+ش(?!\w)", r"(?<!\w)م(?:ا ?)?(?:ت|ن)" + _ACTS_AR + r"\w+(?<!نا)(?<!ت)ش(?!\w)",
    r"(?<!\w)م(?:ا ?)?(?:ت|ن)(?:بعت|" + _ACTS_AR[3:] + r"ش" + _ENDS_AR)
NOTE_STOPS = LEAVE_ALONE + (          # a note in the user's own list that says a first message would be a mistake
    NOTE_NOT + r"\b(?:existing|current|active|already an?|our|is an?|is our) (?:client|customer)\b",
    NOTE_NOT + r"\b(?:client|customer) (?:of ours|since)\b", r"^\W*(?:client|customer)\W*$",
    NOTE_NOT + r"\b(?:open|live|active) (?:deal|opportunity)\b", r"\bin negotiation\b", r"\bproposal sent\b",
    r"\b(?:do not|don't|dont|never) (?:contact|write|e-?mail|message)\b", r"\b(?:unsubscribed|dnc|opted out|said no|refused|declined|rejected|blacklisted|blocked us|turned (?:us|me|it) down)\b",
    r"\b(?:never|not) to (?:call|contact|write|e-?mail|message)\b", r"\bsigned (?:with us|the contract)\b", r"\bremove (?:him|her|them|from)\b",
    r"\bnot interested\b", r"\basked (?:us |me )?(?:to stop|not to)\b",
    NOTE_NOT + r"(?<!\w)(?:عميل|عميله|عميلنا|زبون|زبونه|زبوننا)(?: ?(?:حالي|حاليه|عندنا|قديم|لينا|لنا|معانا|معنا|فعلي))(?!\w)",
    NOTE_NOT + r"(?<!\w)(?:عميلنا|عميلتنا|زبوننا|من عملائنا|من عملاءنا|متعاقدين معانا|شغالين معانا|بيشتغلوا معانا)(?!\w)",
    r"^\W*(?:عميل|زبون)\W*$",
    r"(?<!\w)(?:صفقه|عرض سعر|عرض) (?:مفتوح|مفتوحه|شغال|شغاله|اتبعت|مبعوت)(?!\w)", r"(?<!\w)(?:بنتفاوض|في التفاوض)(?!\w)",
    r"(?<!\w)(?:رفض|رفضت|رفضوا|رفضون[اي]|زعلان|زعلانه|زعلان مننا)(?!\w)",
    r"(?<!\w)(?:شيله|شيلها|شيلوه|احذفه|استبعده|بلوك)(?!\w)", r"(?<!\w)(?:وقعنا|موقعين|متعاقدين) (?:معاه\w*|معهم|معه|العقد)(?!\w)", r"(?<!\w)(?:قال|قالت|قالوا|قالي|قالتلي|رد|ردت) (?:لا|لاء|لاا+)(?!\w)(?! (?:مانع|باس|يوجد|مشكله))",
    r"(?<!\w)(?:مش|مو|ما) ?(?:عايز\w*|عاوز\w*|يبي|يبغي|تبي|تبغي|يريد)(?: (?:حاجه|شي|شيء|خدمه|الخدمه|يتواصل|نكلم\w*|حد يكلم\w*|رسايل|تواصل))?\W*(?:$|[.,؛])",
    r"(?<!\w)(?:طلب|طلبت|قال|قالت|قالوا).{0,15}(?:ما ?(?:ا|ن|ح|ت)?كلم|ما ?نتواصل|عدم التواصل|بلاش|مش مهتم|ما ?ابعت|ما ?نبعت)",
    r"(?<!\w)(?:لا تتواصل|لا تراسل|ممنوع التواصل|بلاش نكلم|بلاش تكلم|ما ?نكلم|ما ?تكلم|ما ?حدش يكلم|محدش يكلم)",
    r"(?<!\w)(?:ما|لا) ?(?:ت|ن)(?:بعت|رسل|راسل)\w*", r"(?<!\w)(?:مش|غير|مو) مهتم")
def note_that_stops(lead):
    """The user's own words that say this is a client, an open deal or someone who said no: from the notes, or
    from a short column this script does not know ("Status: do not contact"). No list of words is complete, so
    a note that does not stop the message is still shown to the user (note_to_check)."""
    for name, value in [("", lead.get("handoff_note"))] + [
            (k, v) for k, v in lead.items() if k not in ALIASES and k not in OWN_FIELDS and isinstance(v, str) and len(v) <= 60]:
        text = fold(value).replace("-", " ")
        for harmless in NOTE_HARMLESS:
            text = re.sub(harmless, " ; ", text)
        if any(search_any(NOTE_STOPS, part.strip()) for part in text.split(NOTE_JOIN.strip()) if part.strip()):
            return f"{name}: {value}" if name else value
        title = fold(name).replace("_", " ")
        if name and re.search(r"\b(?:deal|stage|status|outcome|result)\b|حاله|مرحله", title) and search_any(STATUS_STOPS, text):
            return f"{name}: {value}"
        # "Do not contact: yes": here the no is in the column's name
        ticked = text.split(" ")[0].strip(".!,:\ufe0f") in ("x", "✓", "✔", "✅", "☑", "صح", "checked") or as_bool(
            text.split(" ")[0].strip(".!,:")) or parse_date(value)
        if name and ticked and not re.search(NOT_A_STOP, title) and search_any(NOTE_STOPS + COLUMN_STOPS, title):
            return f"{name}: {value}"
    return ""


NOT_A_STOP = r"\b(?:no|not) (?:opt|dnc|unsub)|\b(?:checked|check|link|facing|reviewed)\b"
STATUS_STOPS = (r"^\W*(?:stop|stopped|closed[- ]won|won|churned)\W*$",)
COLUMN_STOPS = (r"do ?not ?(?:contact|e?mail|call)|optedout|(?:^| )optout|(?:^|has|is)unsubscribed",
                r"\bopt(?:ed|s)?[- ]?out\b", r"\b(?:is|already) (?:an? |our )?(?:client|customer)\b", r"\bunsubscribe\b", r"\bblacklist(?:ed)?\b",
                r"(?<!\w)(?:ماتكلم|متكلم|ماتراسل|متراسل|لا ت)\w*")
OWN_FIELDS = {"lead_id", "listed_id", "country_code", "first_name", "last_name", "domain", "tier", "owner", "score"}


# a status that says the person refused mail, not that the address is wrong
REFUSED_EMAIL = ("unsubscrib", "opted_out", "opt_out", "do_not_contact", "complain")


def refused_mail(lead):
    return any(word in key_of(lead.get("email_status")) for word in REFUSED_EMAIL)


# Text in the relationship column opens WhatsApp and stands for consent, so it has to say something that is a
# relationship. What is denied, or is about somebody else, is taken out first: "met at LEAP, not a client yet"
# is a meeting, "never met" is nothing. If no meeting, client, referral or request is left, the rep is asked.
DENIED = (
    r"\b(?:not|never|no|nor|without|cannot|\w+n't|havent|didnt|dont|hasnt|wasnt|isnt)\b(?: (?:yet|a|an|any|been|be|have|had|our|really|ever|to))*(?: [\w']+)?",
    r"\b(?:potential|prospective|possible|future|target|cold|new|competitor'?s?) (?:client|customer|lead|contact|partner)s?\b(?! since)",
    r"\b(?:client|customer|partner|supplier)s? (?:of|at|in|with) (?!ours\b|us\b|mine\b|my\b|our\b)\w+", r"\bcustomer (?:success|service|support|care|experience)\b",
    r"\bevents? (?:manager|planner|company|coordinator|management)\b", r"\bwell[- ]known\b", r"\bknown (?:brand|company|for)\b",
    r"\b(?:found|scraped|sourced|exported|bought|purchased|pulled|downloaded from|got)\b(?! from us\b).{0,20}\b(?:on|from|via|off|list|database|online|google|web)\b[^,.;]*",
    r"\b(?:should|could|want to|would like to|plan to|will|going to|to be|need to|hope to|nobody) [^,.;]*",
    r"(?<!\w)(?:عميل|عميله|زبون|شريك|مورد) (?:محتمل|محتمله|متوقع|مستهدف|جديد(?! من)|مستقبلي|(?:عند|لدي|في) \w+)(?!\w)",
    r"(?<!\w)(?:لا|لم|لن|مش|مو|موب|مب|غير|بدون|ليس|ولا|محدش|ماحدش|لسه|لسا)(?!\w)(?: \w+)?",
    r"(?<!\w)(?:مفيش|مافيش|مافي|ماكو|لا يوجد|ما بين\w+|ما عمر\w+|عمر\w* ما|اول مره)(?!\w)[^,.;،]*",
    r"\bvisited (?:their|his|her|the) (?:web ?)?(?:site|page|profile)\b", r"\b(?:\w+ ){0,3}(?:exhibitors?|attendees?|visitors?|sponsors?|speakers?|delegates?|members?) list\b",
    r"\blist (?:bought|from|of)\b[^,.;]*", r"(?<!\w)(?:شريك|شريكه|الشريك|الشريكه) ?(?:ال)?موسس\w*", r"(?<!\w)و?ما ?(?:رد|جاوب)\w*",
    r"\b(?:needs?|only connected)\b[^,.;]*", r"\bex[- ]prospect\b", r"(?<!\w)صاحب\w* (?:القرار|الشركه|العمل|المحل|المصنع|المكتب)", r"(?<!\w)(?:عايز|عاوز|عايزين|ابغي|ودي|هحاول|ممكن|لازم|ناوي) \w+",
    r"(?<!\w)ما ?(?:ا|ن|ب|ت|ي)?(?:عرف|تواصل|تكلم|كلم|تقابل|قابل|سبق|رد|جاوب|شاف|شف)\w*", r"(?<!\w)م\w{2,}(?:وش|اش|تش|دش|هوش|ناش|يش)(?!\w)",
    r"(?<!\w)(?:لقي|جب|طلع|عرف|اشتر)\w* (?:\w+ ){0,3}?(?:من|علي|في) (?:ابولو|لينكد\w*|جوجل|قوقل|النت|الانترنت|قاعده|ليسته|apollo|linkedin|google|lusha)[^,.;،]*")
KNOWN_PERSON = (
    r"\b(?:met|meet|meeting|know|knows|knew|friends?|clients?|customers?|colleagues?|cousin|partner|supplier|vendor|neighbou?r|classmate|"
    r"alumni|referred|referral|introduced|introduction|intro|recommended|replied|answered|asked|requested|enquir\w+|inquir\w+|"
    r"inbound|visited|visitor|registered|signed up|subscribed|subscriber|attended|attendee|downloaded|booked|spoke|spoken|talked|chatted|"
    r"(?:called|messaged|contacted|wrote to|emailed|gave|told) (?:me|us)|worked|works with|bought|agreed|consent(?:ed)?|opt(?:ed)?[- ]in|"
    r"connected|conference|event|webinar|expo|exhibition|fair|booth|gitex|leap|existing|former|past)\b",
    r"(?<!\w)(?:و|ف)?(?:ا|ات|ت|ن|ي|بن|ب)?(?:قابل|تقابل|تعرف|تعارف|عارف|عرف|كلم|تكلم|طلب|رشح|زار|زرن|وافق|جرب|اشتر|اشتغل|تعامل|تواصل)\w*",
    r"(?<!\w)(?:سال(?:ني|نا|ت|تني|وا)|حضر(?:ت|وا|نا)?|سجل(?:ت|وا)|رد(?:ت|وا)?(?: علي\w*)?|جمعن(?:ي|ا)|(?:ا|ع)?(?:دا|دت|طا|عطا|عطت)ن(?:ي|ا)|استفسر\w*|حجز\w*|مقابله|معرفه)(?!\w)",
    r"(?<!\w)(?:ال)?(?:عميل|عميله|عميلنا|عميلتنا|زبون|زبونه|زبوننا|صديق\w*|صاحب(?:ي|تي|ه|نا)?|(?:ابن|بنت) (?:عم|خال)\w*|من طرف|زميل\w*|قريب(?:ي|تي|نا|ه)?|جار(?:ي|نا)?|شريك\w*|مورد\w*|معارف\w*|ترشيح\w*|"
    r"معرض|موتمر|ايفنت|فعاليه|ندوه|اجتماع|توصيه|موافقه|مشترك\w*)(?!\w)")
REFUSED_US = (
    r"\b(?:rejected|refused|declined|unsubscribed|said no|opted[- ]out|dnc|not interested|(?<!one )(?<!one-)(?<!non-)stop(?! (?:by|over)))\b", r"\b(?:do not|don't|dont|never) (?:contact|write|message)\b",
    r"\basked (?:us |me )?not\b", r"(?<!\w)(?:رفض\w*|(?:مش|غير|مو) (?:مهتم|عايز|عاوز)\w*|قال\w* لا|طلب\w* (?:عدم|ما|بلاش|نوقف)\w*)(?!\w)")
SAYS_NO = ("", "no", "false", "n", "0", "none", "null", "na", "n_a", "never", "not_yet", "unknown", "cold", "لا", "لا_يوجد", "مفيش",
           "لا_توجد", "stranger", "no_relationship", "no_contact")


# a refusal of the sender, said plainly. "Rejected our competitor" and "wants to stop using Excel" are not
PLAIN_REFUSAL = (
    r"\b(?:unsubscribed|opted[- ]out|dnc|said no)\b", r"(?<!never )(?<!not )\b(?:refused|declined|rejected)(?: (?:us|me|our offer|the (?:offer|meeting|call)))?\W*$",
    r"\b(?:do not|don't|dont|never) (?:contact|write|message|e-?mail)\b(?! (?:on|by|via|through|before|after|during|at|in)\b)", r"\bnot interested\b(?! in\b)",
    r"(?:^|\b(?:to|said|says|replied|wrote|answered|please|us|asked) )stop(?: (?:writing|messaging|e-?mailing|contacting|sending|it)\b|\W*$)", r"\basked (?:us |me )?not to (?:contact|write|message|e-?mail|call)\b",
    r"(?<!\w)رفض\w{0,3}(?: (?:العرض|التواصل|الفكره|الموضوع))?\W*$", r"(?<!\w)(?:مش|غير|مو) (?:مهتم|عايز|عاوز)\w*\W*$", r"(?<!\w)قال\w* لا(?!\w)(?! (?:مانع|باس|مشكله))", r"(?<!\w)طلب\w* (?:عدم|بلاش|نوقف)\w*")


def asked_to_be_left_alone(lead, override):
    """What the relationship column says, when it says they want no messages: that closes every channel."""
    text = recorded_relationship(lead, override)
    said = fold(text)
    for harmless in NOTE_HARMLESS:
        said = re.sub(harmless, " ; ", said)
    return text if search_any(LEAVE_ALONE + PLAIN_REFUSAL, said) else ""


def recorded_relationship(lead, override):
    return str(override.get("relationship") or lead.get("relationship") or "").strip()


def relationship_doubt(lead, override):
    """What the relationship column says, when it does not say how this person knows the sender."""
    text = recorded_relationship(lead, override)
    return "" if key_of(text) in SAYS_NO or relationship_of(lead, override) else text


def relationship_of(lead, override):
    """What the rep recorded, in words, when it says how the two know each other. "No", "FALSE", "Prospect"
    or "not contacted yet" is not a relationship."""
    text = recorded_relationship(lead, override)
    key = key_of(text)
    if key in SAYS_NO:
        return ""
    if as_bool(text) or key in ("warm", "x"):
        return "The lead list says you have been in contact before; it does not say how"
    said = fold(text)
    if search_any(LEAVE_ALONE + REFUSED_US, said):
        return ""
    for denied in DENIED:
        said = re.sub(denied, " ; ", said)
    return text if search_any(KNOWN_PERSON, said) else ""


def channel_plan(cfg, lead, override, flags, budget=None, used=None, asked=""):
    """Which channels this lead may be written to, in order, and why the others are closed.
    asked: the one channel this run is about, if any."""
    ch = cfg["channels"]
    allowed, blocked = [], []
    relationship = relationship_of(lead, override)
    for name in [c for c in as_list(ch.get("order")) if c in CHANNELS] + [c for c in CHANNELS
                                                                           if c not in as_list(ch.get("order"))]:
        conf = ch[name]
        if asked and name != asked:
            blocked.append({"channel": name, "reason": "not_asked_for"})
            continue
        if (name not in as_list(ch.get("order")) and name != asked) or not as_bool(conf.get("enabled", True)):
            blocked.append({"channel": name, "reason": "channel_off"})
            continue
        if name in (used or {}):
            blocked.append({"channel": name, "reason": used[name]})
            continue
        if name == "email":
            email = (lead.get("email") or "").strip()
            status = key_of(lead.get("email_status"))
            if not email:
                blocked.append({"channel": name, "reason": "no_email"})
            elif not EMAIL_RE.fullmatch(email):
                blocked.append({"channel": name, "reason": "email_not_valid"})
            elif any(bad in status for bad in BAD_EMAIL):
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
                if lead["country_code"] and lead["country_code"] in [c for c in codes_of(
                        cfg["compliance"].get("optout_required_countries"))]:
                    optout = "required"
                allowed.append({"channel": name, "to": email, "flags": item_flags, "limits": {
                    "min_words": as_int(conf.get("min_words"), 40), "max_words": as_int(conf.get("max_words"), 120),
                    "subject_max_chars": as_int(conf.get("subject_max_chars"), 50),
                    "max_links": as_int(conf.get("max_links"), 0), "optout": optout}})
        elif name == "linkedin":
            url = (lead.get("linkedin_url") or "").strip()
            if not is_profile(url):
                blocked.append({"channel": name, "reason": "no_linkedin"})
            else:
                mode = conf.get("mode", "connection_note")
                limit = {"connection_note": "note_max_chars", "message": "message_max_chars",
                         "inmail": "inmail_max_chars"}[mode]
                url = url if re.match(r"https?://", url, re.IGNORECASE) else "https://" + url
                allowed.append({"channel": name, "to": url, "flags": [], "limits": {
                    "mode": mode, "max_chars": as_int(conf.get(limit), 200),
                    "subject_max_chars": as_int(conf.get("inmail_subject_max_chars"), 60) if mode == "inmail" else 0}})
        else:
            phone = whatsapp_number(lead.get("phone"), lead.get("country_code", ""))
            policy = conf.get("policy", "warm_only")
            needs = ([] if relationship else ["consent_needed"]) + ([] if phone else ["phone_needed"])
            if policy == "hold" and needs:      # written ahead: the pack and the sheet give no way to send it
                allowed.append({"channel": name, "to": phone, "flags": ["whatsapp_on_hold"], "hold": needs,
                                "limits": {"max_chars": as_int(conf.get("max_chars"), 450),
                                           "max_emojis": as_int(conf.get("max_emojis"), 1)}})
            elif not re.search(r"\d", fold(lead.get("phone"))):
                blocked.append({"channel": name, "reason": "no_phone"})
            elif not phone:
                blocked.append({"channel": name, "reason": "phone_not_usable"})
            elif policy == "never":
                blocked.append({"channel": name, "reason": "whatsapp_off"})
            elif policy == "warm_only" and not relationship:
                blocked.append({"channel": name, "reason": "whatsapp_needs_relationship"})
            else:
                allowed.append({"channel": name, "to": phone, "flags": [] if relationship else ["whatsapp_cold"],
                                "limits": {"max_chars": as_int(conf.get("max_chars"), 450),
                                           "max_emojis": as_int(conf.get("max_emojis"), 1)}})
    for item in allowed:
        if item["channel"] == "whatsapp" and item["to"] and not is_mobile(item["to"]):
            item["flags"].append("number_not_mobile")
    allowed.sort(key=lambda a: "hold" in a)     # a message that cannot go yet never takes the place of one that can
    forced = asked or override.get("channel", "").strip().lower()
    if forced in CHANNELS:
        if any(a["channel"] == forced for a in allowed):
            allowed.sort(key=lambda a: a["channel"] != forced)
        elif not asked:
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
        source = clean_source(lead.get("source_url")) or (lead.get("source_url") or "").strip()
        sdate = parse_date(lead.get("signal_date"))
        unreadable = bool((lead.get("signal_date") or "").strip()) and not sdate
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
        elif not sdate and (unreadable or not (ldate and (run_date - ldate).days <= lead_age)):
            fact["note"] = (f"its date reads '{lead['signal_date']}', which is not a date this script knows"
                            if unreadable else "no date") + ": do not call it recent"
            flags.append("signal_undated")
        else:
            fact["recent"] = bool(sdate)
            if not sdate:
                fact["note"] = "no date on the signal itself: say what happened, not when"
                flags.append("signal_undated")
            signal_ok = bool(sdate)     # a fact with no date is worth saying, but it is not a reason to write now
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
        countries = codes_of(point.get("countries"))
        if industries and not any(x and (x in industry or industry in x) for x in industries if industry):
            continue
        if countries and code not in countries:
            continue
        facts.append({"id": str(point.get("id") or f"p{i + 1}"), "kind": "proof", "text": str(point["text"]).strip(),
                      "source": "outreach-config.json", "usable": True,
                      "client": str(point.get("client") or "").strip(),
                      "may_name_client": as_bool(point.get("may_name_client"))})
    if signal_ok:
        grade = "A"
    elif (lead.get("title") or "").strip() or (lead.get("industry") or "").strip():
        grade = "B"
    else:
        grade = "C"
    return facts, grade, flags


def person_keys(lead):
    keys = ["email:" + email_key(e) for e in lead.get("all_emails") or emails_in(lead.get("email"))]
    if is_profile(lead.get("linkedin_url")):
        keys.append("linkedin:" + linkedin_key(lead["linkedin_url"]))
    keys += ["phone:" + p for p in phones_in(lead.get("phone"), lead.get("country_code") or country_code(lead.get("country")))]
    if person_key(lead.get("contact_name"), lead.get("company")):
        keys.append("name:" + person_key(lead["contact_name"], lead["company"]))
    return keys


def log_history(log):
    """What has already happened with each lead: {lead_id: {"closed": reason, "channels": {channel: reason}}}.
    An answer or an opt-out closes the lead; a message that went out closes its channel. --redo does
    not reopen either."""
    out = {}
    for row in log:
        status = row.get("status")
        if status in NOT_WRITTEN:
            continue
        item = out.setdefault(row["lead_id"], {"closed": "", "channels": {}, "written": set()})
        item["written"].add(row.get("channel"))
        if status == "opted_out":
            item["closed"] = "opted_out"
        elif status in ("replied", "positive", "negative") or status not in STATUSES:   # a word only the rep knows
            item["closed"] = item["closed"] or "already_contacted"
        elif status in ("sent", "bounced"):
            item["channels"][row.get("channel")] = "already_sent" if status == "sent" else "bounced"
    return out


def wrong_contacts(log, lead):
    """{channel: reason} where the address on the list is one that turned out to be somebody else's. Once it is
    corrected the channel is open again: this lead never got the message."""
    def key(channel, value):
        return email_key(value) if channel == "email" else linkedin_key(value) if channel == "linkedin" \
            else whatsapp_number(value, lead.get("country_code", ""))

    now = {"email": lead.get("email"), "linkedin": lead.get("linkedin_url"), "whatsapp": lead.get("phone")}
    return {row["channel"]: "wrong_person" for row in log
            if row.get("status") == "wrong_person" and now.get(row.get("channel"))
            and key(row["channel"], row.get("to") or "") == key(row["channel"], now[row["channel"]])
            and (row.get("lead_id") == lead["lead_id"]      # a namesake or colleague that address really belongs to may be a lead
                 or same_person({**log_person(row), "email": "", "linkedin_url": "", "phone": ""}, lead))}


def build_briefs(ws, cfg, run_date, explicit=None, only=None, limit=None, redo=False, asked=""):
    leads, source_path = load_leads(ws, explicit)
    exclusions = read_exclusions(ws)
    overrides = read_overrides(ws)
    log = read_log(ws)
    history = log_history(log)
    tiers = [tier_name(t) for t in as_list(cfg["audience"].get("tiers"))]
    never = codes_of(cfg["compliance"].get("never_contact_countries"))
    max_run = limit if limit is not None else as_int(cfg["audience"].get("max_per_run"), 15)
    consent = codes_of(cfg["compliance"].get("consent_markets"))
    consent_skip = fold(cfg["compliance"].get("consent_markets_action")) == "skip"
    per_month = as_int(cfg["channels"]["linkedin"].get("notes_per_month"), 0)
    budget = {"notes_left": None}
    if per_month > 0:
        def counts(row):
            when = log_date(row.get("date"), run_date)
            again = redo and row.get("status") in ("drafted", "approved") and (not only or row["lead_id"] in only)
            return (row.get("channel") == "linkedin" and row.get("mode") == "connection_note" and not again
                    and row.get("status") not in ("replaced", "skipped")    # a note to the wrong person was still a note
                    and when and (when.year, when.month) == (run_date.year, run_date.month))
        budget["notes_left"] = max(per_month - sum(1 for r in log if counts(r)), 0)
    briefs, skipped, waiting = [], [], []
    order = {"hot": 0, "warm": 1}
    people = {}         # who a brief or an earlier draft already covers, under any lead_id
    earlier = past_identities(ws) if log else {}
    for row in log:
        if row.get("status") not in NOT_WRITTEN:
            mine = log_person(row)
            for person in [mine] + [p for p in earlier.get(row["lead_id"], []) if same_person(mine, p)]:
                for key in person_keys(person):
                    people.setdefault(key, (row["lead_id"], person))
    from_ai_sdr = os.path.basename(source_path) == "lead-sheet.csv"     # checked against the CRM; its notes are for the rep

    def override_of(lead):
        return overrides.get(fold(lead["lead_id"])) or overrides.get(fold(lead.get("listed_id")), {})

    def note_against(lead):
        mine = override_of(lead)
        if as_bool(mine.get("note_ok")):
            return ""
        return asked_to_be_left_alone(lead, mine) or ("" if from_ai_sdr else note_that_stops(lead))

    refused, notes = {}, {}     # someone who said no in one row of the list is not a new lead in another
    for lead in leads:
        kind = excluded_as(lead, exclusions)
        notes[lead["lead_id"]] = note_against(lead)
        reason = "excluded:unsubscribed" if refused_mail(lead) else "already_contacted" if not not_contacted(
            lead.get("outcome")) else "excluded:" + kind if kind else "note_says_stop" if notes[lead["lead_id"]] else ""
        if reason:
            for key in person_keys(lead):
                refused.setdefault(key, (reason, lead))

    def met(lead, table):
        """Whoever in the table is this person. A phone number alone is not proof: colleagues share one."""
        return next((table[k][0] for k in person_keys(lead) if k in table and table[k][0] != lead["lead_id"]
                     and not (k.startswith("phone:") and different_people(lead, table[k][1]))), "")

    def note_of(lead):
        return notes[lead["lead_id"]] or next((notes[refused[k][1]["lead_id"]] for k in person_keys(lead) if k in refused), "")

    def rank(lead):
        return (order.get(tier_name(lead.get("tier")), 2), -as_int(lead.get("score"), 0), lead.get("date") or "")

    for lead in sorted(leads, key=rank):
        lid = lead["lead_id"]
        if only and lid not in only and lead.get("listed_id") not in only:
            continue
        lead["country_code"] = country_code(lead.get("country"))

        def skip(reason):
            skipped.append({"lead_id": lid, "company": lead.get("company", ""), "contact_name": lead.get("contact_name", ""),
                            "reason": reason})
            if lead.get("listed_id"):
                skipped[-1]["listed_id"] = lead["listed_id"]

        tier = tier_name(lead.get("tier"))
        if re.fullmatch(r"[\d.,/ ]+", fold(lead.get("tier"))) and not any(t.isdigit() for t in tiers):
            tier = ""                           # a 4.5 star rating is not a tier: the lead is kept and flagged
        if not (lead.get("company") or "").strip() and not (lead.get("contact_name") or "").strip():
            skip("no_company_or_name")
            continue
        if any(re.search(r"\?{3,}|\ufffd", lead.get(field) or "") for field in ("company", "contact_name")):
            skip("text_damaged")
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
        if refused_mail(lead):
            skip("excluded:unsubscribed")
            continue
        if met(lead, refused):
            if not (met(lead, refused) == "note_says_stop" and as_bool(override_of(lead).get("note_ok"))):
                skip(met(lead, refused))
                if met(lead, refused) == "note_says_stop":
                    skipped[-1]["note"] = note_of(lead)
                continue
        past = history.get(lid, {})
        used = {**past.get("channels", {}), **wrong_contacts(log, lead)}
        if number_opted_out(lead, exclusions):
            used["whatsapp"] = "number_opted_out"
        if past.get("closed"):
            skip(past["closed"])
            continue
        if past and not redo and (not asked or asked in past["written"]):
            skip("already_drafted")
            continue
        twin = met(lead, people)
        if twin:
            skip("same_person_as:" + twin)
            continue
        flags = []
        override = override_of(lead)
        if notes[lid]:
            skip("note_says_stop")
            skipped[-1]["note"] = notes[lid]
            continue
        if not from_ai_sdr and lead.get("handoff_note") and not as_bool(override.get("note_ok")):
            flags.append("note_to_check")
        known = relationship_of(lead, override)
        doubt = relationship_doubt(lead, override)
        if doubt:
            flags.append("relationship_unclear")
        if lead["country_code"] in consent and not known:
            if consent_skip:
                skip("consent_market")
                if doubt:
                    skipped[-1]["relationship_unclear"] = doubt
                continue
            flags.append("consent_market")
        if len(briefs) >= max_run:
            probe, closed, _ = channel_plan(cfg, lead, override, [], used=used, asked=asked)
            if probe:
                waiting.append(lid)
            else:
                skip("no_route:" + ",".join(sorted({b["reason"] for b in closed})))
                if doubt:
                    skipped[-1]["relationship_unclear"] = doubt
            continue
        allowed, blocked, relationship = channel_plan(cfg, lead, override, flags, budget, used, asked)
        if not allowed:
            skip("no_route:" + ",".join(sorted({b["reason"] for b in blocked})))
            if doubt:                       # the answer to one question may open the only way in
                skipped[-1]["relationship_unclear"] = doubt
            continue
        for key in person_keys(lead):
            people[key] = (lid, lead)
        if lead.get("listed_id"):
            flags.append("lead_id_reused")
        if "already_sent" in past.get("channels", {}).values():
            flags.append("written_on_another_channel")
        if close_to_excluded(lead, exclusions):
            flags.append("similar_to_excluded")
        facts, grade, fact_flags = facts_for(cfg, lead, run_date)
        flags += fact_flags
        if relationship:
            facts.append({"id": "r1", "kind": "relationship", "text": relationship, "source": "rep", "usable": True})
        if not tier:
            flags.append("tier_unknown")
        if not lead["country_code"]:
            flags.append("country_unknown")
        honorific, first, _ = name_parts(lead.get("contact_name"), lead["country_code"])
        if not first:
            flags.append("no_contact_name")
        elif not honorific:
            flags.append("no_honorific")
        for item in allowed:
            item["tone"], item["tone_from"] = tone_for(cfg, lead["country_code"], item["channel"],
                                                       override.get("tone", "").strip())
            if first and script_of(first) and script_of(first) != ("latin" if item["tone"] == "en" else "arabic"):
                item["flags"].append("name_script_differs")
            if (item["channel"] == "email" and item["limits"].get("optout") != "off") or (
                    item["channel"] == "whatsapp" and not relationship):
                item["optout_line"] = optout_line(cfg, item["tone"])
        signal_usable = any(f["kind"] == "signal" and f["usable"] for f in facts)
        angle = angle_for(lead.get("why_now"), lead.get("signal_type")) if signal_usable else (
            "relationship" if relationship else "role_problem" if grade == "B" else "permission")
        briefs.append({
            "lead_id": lid, "listed_id": lead.get("listed_id", ""),
            "company": lead.get("company", ""), "contact_name": lead.get("contact_name", ""),
            "first_name": first, "honorific": honorific, "title": lead.get("title", ""),
            "dmu_role": lead.get("dmu_role", ""), "country": lead.get("country", ""),
            "country_code": lead["country_code"], "industry": lead.get("industry", ""),
            "tier": lead.get("tier", ""), "score": lead.get("score", ""), "owner": lead.get("owner", ""),
            "relationship": relationship, "grade": grade, "suggested_angle": angle,
            "channels": allowed, "blocked_channels": blocked, "facts": facts,
            "hints": {k: lead[k] for k in ("opener", "handoff_note") if (lead.get(k) or "").strip()},
            "identity": {"email": "; ".join(lead.get("all_emails") or []) or lead.get("email", ""),
                         "country": lead.get("country", ""), "linkedin_url": lead.get("linkedin_url", ""),
                         "phone": lead.get("phone", ""), "domain": lead.get("domain", ""),
                         "company": lead.get("company", ""), "contact_name": lead.get("contact_name", "")},
            "flags": flags})
    sender = cfg["sender"]
    return {
        "date": run_date.isoformat(), "version": VERSION, "lead_source": os.path.basename(source_path),
        "sender": {k: sender.get(k, "") for k in ("name", "first_name", "title", "company", "website", "signature")},
        "offer": cfg["offer"],
        "leads": briefs, "skipped": skipped, "waiting_for_next_run": waiting,
        "others_on_the_list": [{k: lead.get(k, "") for k in ("lead_id", "company", "contact_name")} for lead in leads],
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
        wrong = GULF_MARKERS - {"يعطيك", "يعطيكم", "طال", "اشوفك", "هالشي", "زين", "ودي"}
    elif tone == "ar-SA":
        wrong = (EG_MARKERS - HIJAZI_TOO) | KUWAITI_EMIRATI
    elif tone == "ar-GULF":
        wrong = EG_MARKERS
    elif tone == "ar-WHITE":
        wrong = STRONG_FOR_WHITE
    elif tone == "ar-MSA":
        wrong = (EG_MARKERS | GULF_MARKERS | SHARED_DIALECT) - MSA_TOO
    else:
        return []
    return sorted(tokens & wrong)


def optout_line(cfg, tone):
    """The sender's own line for this tone, else their line for the language if it is not in another
    register, else the one from references/tones.md."""
    own = cfg["sender"].get("email_optout_line") or {}
    if str(own.get(tone) or "").strip():
        return str(own[tone]).strip()
    line = str(own.get("en" if tone == "en" else "ar") or "").strip()
    gulf_only = "ما راح" in fold(line) and tone not in ("ar-SA", "ar-GULF")
    return line if line and not gulf_only and not dialect_hits(line, tone) else OPTOUT_LINES[tone]


# a sentence about what I will do, or about every quote and every client, is not about the signal
NOT_THE_SIGNAL = re.compile(
    r"\b(?:i|we|shall i|happy to)(?:'ll| can| could| will| may| would)\b|\b(?:shall i|happy to|want me to)\b"
    r"|\b(?:every|each|any|all) \w+|(?<!\w)(?:كل|اي|انهي) (?!عام)\w+|(?<!\w)(?:ممكن|اقدر|ودي|حابب|حابه|يسعدني|سارسل|هبعت|ابعت|ارسل)")
QUESTION_WORD = re.compile(r"\W*(?:is|are|was|do|does|did|would|could|can|will|shall|should|how|what|which|who|where|when|worth|want|any|"
                           r"هل|كيف|ازاي|ايه|وش|شنو|ما|من|متي|امتي|اي|انهي|فين|وين|ده|يناسبك|تحب)(?!\w)")


def statements_of(text, theme):
    """The parts of a message that state something about the reader. "Is this on your list this week?" asks,
    "I can send it this week" offers; but "Congrats on opening last week, how is it going?" states first."""
    out = []
    for sentence in re.findall(r"[^.!?\n]+[.!?\n]?", text):
        if sentence.rstrip().endswith("?"):
            before, comma, _ = sentence.rpartition(",")
            if not comma or QUESTION_WORD.match(before):
                continue
            sentence = before
        if NOT_THE_SIGNAL.search(sentence) and len(theme & set(words_of(sentence))) < 2:
            continue
        out.append(sentence)
    return " \n ".join(out)


def recency_claims(text, signal):
    """Words like "last week" or مؤخرا that are not true of the signal's date."""
    age = signal.get("age_days")
    statements = statements_of(text, {w for w in words_of(signal.get("text")) if len(w) > 3})
    for longest, words in RECENCY:
        if signal.get("recent") and (longest is None or age is None or age <= longest):
            continue
        said = search_any([r"(?<!\w)[وف]?(?:" + w + r")(?!\w)" for w in words], statements)
        if said:
            return said
    return ""


def banned_words(text, extra, allowed):
    text = banned_free(text, sorted(allowed, key=len, reverse=True))
    said = search_any(BANNED, text)
    if said:
        return said
    for phrase in extra:
        if phrase and (contains_phrase(text, phrase) if LATIN_LETTER_RE.search(phrase) else phrase in text):
            return phrase
    return ""


def banned_free(text, allowed):
    for phrase in allowed:
        text = text.replace(phrase, " ")
    return text


def greeted_name(body):
    """The words a message opens with, up to the first comma: where the reader's name is."""
    first = next((ln for ln in fold_lines(body).split("\n") if ln), "")
    return re.split(r"[,:!.]", first)[0][:40]


def fold_lines(text):
    return "\n".join(fold(line) for line in str(text or "").splitlines())


def check_drafts(cfg, briefs, drafts, closed=None):
    by_lead = {b["lead_id"]: b for b in briefs.get("leads", [])}
    # everyone else on the list, briefed or not, with what a message that names them would hold
    off_brief = [(x, core_company(x.get("company")) or "\n", " ".join(fold(w) for w in name_parts(x.get("contact_name"))[2]) or "\n")
                 for x in briefs.get("others_on_the_list", []) if x["lead_id"] not in by_lead]
    rules = cfg["language_rules"]
    closed = closed or {}
    extra_banned = [fold(p) for p in as_list(rules.get("extra_banned_phrases"))]
    allowed_phrases = [fold(p) for p in as_list(rules.get("allowed_phrases"))]
    acronyms = {str(a).upper() for a in as_list(rules.get("acronyms"))} | {
        "CRM", "ICP", "SDR", "B2B", "B2C", "CEO", "CFO", "CTO", "CMO", "COO", "KSA", "UAE", "SAAS", "ERP",
        "HR", "ROI", "KPI", "API", "AI", "IT", "PDPL", "GCC", "MENA", "VP", "USA", "LLC", "SEO", "POS"}
    sender = cfg["sender"]
    sender_names = [fold(x) for x in as_list(sender.get("names")) + [sender.get("first_name"), sender.get("name")]
                    + as_list(sender.get("company_names")) + [sender.get("company")] if str(x or "").strip()]
    offer = cfg["offer"]
    minutes = as_int((offer.get("cta") or {}).get("meeting_minutes"), 0)
    base_numbers = (numbers_in(offer.get("one_liner")) | numbers_in(" ; ".join(str(x) for x in as_list(
        offer.get("problems_solved")))) | numbers_in(" ".join(sender_names)) | {("1", ""), (str(minutes), "min")}
        | {(v, k) for n in as_list(rules.get("allowed_numbers")) for v, _ in numbers_in(str(n))
           for k in ("", "%", "x", "min")})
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
        if closed.get(lid) or closed.get((lid, channel)):
            err("no_longer_allowed", closed.get(lid) or closed[(lid, channel)])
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
        lined = fold_lines(text)
        limits = plan["limits"]
        for flag in plan.get("flags", []) + [f for f in brief.get("flags", []) if f == "consent_market"]:
            warn(flag, "your own list says: " + brief["hints"].get("handoff_note", "") if flag == "note_to_check" else FLAG_NOTES.get(flag, ""))

        hit = PLACEHOLDER_RE.search(visible(text))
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
            if re.match(r"\W*(?:(?:re|fw|fwd|aw|sv|tr|رد|الرد|اعاده توجيه|متابعه)\s*(?:\[\d*\]|\])?\s*(?:[:;]|-\s|\s-)"
                        r"|\[re\]|reply:|in reply to|ردا علي|بخصوص رسالت)", fold(subject)):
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
            said = recency_claims(lined, signal)
            if said:
                when = f"is dated {signal['date']}" if signal.get("date") else "has no date"
                err("stale_signal_called_recent", f"'{said}' but the signal {when}")
        if signal and not signal["usable"] and signal["id"] not in used:
            theirs = {w for w in words_of(signal["text"]) if len(w) > 3} - set(words_of(brief["company"]))
            shared = theirs & set(words_of(body))
            if len(shared) >= 4 and len(shared) >= len(theirs) / 2:
                warn("unusable_fact_stated", f"the message repeats {signal['id']}, which has {signal.get('why_not', '')}")
        grounded = set(base_numbers) | numbers_in(brief["company"]) | numbers_in(brief["contact_name"])
        counted = URL_RE.sub(" ", text)
        for fact in good:
            grounded |= numbers_in(fact["text"]) | spelled_numbers(fact["text"])
            when = parse_date(fact.get("date", ""))
            if when:
                counted = without_date(counted, when)
                grounded.add((str(when.year), ""))
        loose = sorted(v + {"%": "%", "x": "x"}.get(k, "") for v, k in numbers_in(counted)
                       if not grounded_in((v, k), grounded))
        if loose:
            err("ungrounded_number", "numbers that are in no fact you cited: " + ", ".join(loose))
        said = search_any(NUMBER_WORDS, folded)
        if said and said not in " ".join(fold(f["text"]) for f in good):
            warn("number_in_words", f"'{said}' is a figure too: is it in a fact you cited?")
        for fact in brief["facts"]:
            if fact["kind"] == "proof" and fact.get("client") and not fact.get("may_name_client"):
                for client in as_list(fact["client"]):
                    if names_company(folded, client):
                        err("client_named_without_permission", client)

        # honesty
        if not brief.get("relationship"):
            accepted = channel == "linkedin" and limits.get("mode") == "message"     # it goes after they accept
            said = search_any(PRIOR_CONTACT, re.sub(r"thanks for connecting with me", " ", lined) if accepted else lined)
            if said:
                err("claims_prior_contact", f"'{said}' but there is no recorded relationship")
        said = banned_words(folded, extra_banned, allowed_phrases)
        if said:
            err("banned_phrase", said)
        said = search_any(SELF_PRAISE, banned_free(folded, allowed_phrases))
        if said:
            warn("self_praise", f"'{said}': say what it does for them instead")
        said = search_any(PAY_ONLY, folded)
        if said and not any(search_any(PAY_ONLY, fold(f["text"])) for f in brief["facts"] if f["kind"] == "proof"):
            warn("payment_terms_unproven", f"'{said}': no proof point says this is the only thing the client pays for")
        own_words = set(words_of(brief["contact_name"])) | set(words_of(brief["company"])) | set(
            w for n in sender_names for w in words_of(n))
        opening = re.sub(r"(?:صباح|مساء) (?:الخير|النور|الورد)|السلام عليكم", " ", re.sub(r"^\W*(?:يا )?هلا(?: والله| وغلا)?(?!\w)", " ", greeted_name(body)))
        cited = " ; ".join(fold(f["text"]) for f in good)
        plain = folded.replace("vision 2030", " ")
        for other in briefs.get("leads", []) + [x for x, company, name in off_brief if company in plain or name in plain]:
            if other["lead_id"] == lid:
                continue
            mine, theirs = core_company(brief["company"]), core_company(other["company"])
            if len(theirs) >= 4 and theirs != mine and theirs not in mine and mine not in theirs:
                look_for = fold(other["company"]) if is_common_word(theirs) else theirs
                if names_company(cited, other["company"]):
                    continue                # the fact itself names them
                if contains_phrase(plain, look_for) or (look_for == theirs and names_company(folded, other["company"])):
                    # "Target" or "البداية" is also a word: for somebody not in today's batch, ask instead of stopping
                    if "grade" in other or len([w for w in words_of(other["company"]) if w not in ("the", "شركه", "مؤسسه", "موسسه", "مجموعه")]) > 1:
                        err("other_lead_mentioned", other["company"])
                    else:
                        warn("other_lead_maybe", other["company"])
            _, their_first, their_words = name_parts(other["contact_name"], other.get("country_code", ""))
            their_name = " ".join(fold(w) for w in their_words)
            if len(their_words) > 1 and not set(words_of(their_name)) <= own_words and contains_phrase(folded, their_name):
                err("other_lead_mentioned", other["contact_name"])
            if "grade" not in other:        # a long list holds every first name there is: only the full name counts
                continue
            unsure = script_of(their_first) != script_of(brief["first_name"])
            if len(their_first) >= 3 and not unsure and not set(words_of(their_first)) & own_words and contains_phrase(
                    opening, fold(their_first)) and fold(their_first) != "علي":
                err("other_lead_mentioned", f"the message greets {their_first}, who is another lead")

        # craft
        said = [c for c in CLICHES if fold(c) in folded]
        if said:
            warn("cliche_opener", said[0])
        opener = first_sentence_after_greeting(body)
        if channel == "email" and opener.startswith(SELF_FIRST) and not re.match(
                r"i(?:'m| am) (?:writing|reaching out|getting in touch)(?: to you)? (?:because|as|since) (?:you|your|" +
                re.escape(core_company(brief["company"]) or "you") + ")", opener):
            warn("self_first_opener", "the first sentence is about the sender, not the reader")
        questions = folded_body.count("?")
        if questions > (2 if channel == "email" else 1):
            warn("multiple_asks", f"{questions} questions; a first message asks for one thing")
        booking = str((offer.get("cta") or {}).get("booking_link") or "").strip()
        links = URL_RE.findall(text.replace(booking, " ") if booking and key_of(draft.get("cta")) == "meeting" else text)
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
                and not contains_phrase(folded, first) \
                and not ("no_honorific" in brief["flags"] and tone.startswith("ar-")):   # tones.md says to leave it out
            warn("name_missing", "the person's name is not in the message")
        if "no_honorific" in brief["flags"]:
            opening = fold(next((ln for ln in body.splitlines() if ln.strip()), "").strip()[:60])
            guessed = GENDERED_TITLE_RE.search(opening.replace(first, " ") if first else opening)
            if guessed:
                warn("title_guessed", f"'{guessed.group(0)}' says man or woman and the lead list has no title: "
                                      "confirm it, then add the title to the lead's name")
        company = core_company(brief["company"])
        if company and script_of(brief["company"]) == script_of(body) and brief["grade"] in ("A", "B") \
                and not contains_phrase(folded, company) and company.split(" ")[0] not in folded:
            warn("company_missing", "the company is not named")
        if channel == "whatsapp" and sender_names and not any(contains_phrase(folded, n) for n in sender_names):
            err("sender_not_identified", "a WhatsApp from an unknown number must say who is writing")
        if channel == "email" or (channel == "whatsapp" and not brief.get("relationship")):
            wanted = limits.get("optout", "required")
            lines = [fold(x) for x in as_list(sender.get("email_optout_lines"))
                     + list((sender.get("email_optout_line") or {}).values()) if str(x or "").strip()]
            has_optout = any(l in folded for l in lines) or bool(search_any(OPTOUT_MARKS, folded))
            if not has_optout and wanted == "required":
                err("optout_missing", "a first message to someone who does not know you needs an easy way to say no")
            elif not has_optout and wanted == "recommended":
                warn("optout_recommended", "add one plain line that makes it easy to say no")
        result["_text"] = strip_tokens(draft, [fold(brief["company"]), fold(brief["contact_name"]), first])

    # the same message sent to everyone
    for i, a in enumerate(results):
        match = difflib.SequenceMatcher(None, "", a.get("_text", ""))       # it keeps its index of the second text
        for b in results[i + 1:]:
            if "template_feel" in a["warnings"] and "template_feel" in b["warnings"]:
                continue
            if "_text" not in a or "_text" not in b or a["channel"] != b["channel"] or a["lead_id"] == b["lead_id"]:
                continue
            ta, tb = a["_text"], b["_text"]
            if len(ta) <= 60 or 2 * min(len(ta), len(tb)) < 0.85 * (len(ta) + len(tb)):
                continue
            match.set_seq1(tb)
            if match.quick_ratio() >= 0.85 and match.ratio() >= 0.85:
                for item, other in ((a, b), (b, a)):
                    if "template_feel" not in item["warnings"]:
                        item["warnings"].append("template_feel")
                        item["details"]["template_feel"] = "almost the same text as the message to " + other.get("company", other["lead_id"])
    for r in results:
        r.pop("_text", None)
    expected = {(b["lead_id"], c["channel"]) for b in briefs.get("leads", []) for c in b["channels"]
                if c["action"] == "write"}
    missing = sorted(expected - {(r["lead_id"], r["channel"]) for r in results})
    return {"results": results,
            "summary": {"drafts": len(results), "clean": sum(not r["errors"] and not set(r["warnings"]) - {"consent_market", "whatsapp_on_hold"} for r in results),
                        "with_errors": sum(bool(r["errors"]) for r in results),
                        "with_warnings_only": sum(
                            bool(set(r["warnings"]) - {"consent_market", "whatsapp_on_hold"}) and not r["errors"] for r in results),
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
    for draft in drafts:
        draft["lead_id"] = str(draft.get("lead_id") or "").strip()
    return drafts


def closed_since(ws, briefs, redo=False):
    """Leads that may no longer be written to: excluded, answered or opted out after the brief was made."""
    exclusions, history, out = read_exclusions(ws), log_history(read_log(ws)), {}
    outcomes = read_outcomes(ws)
    try:
        for lead in load_leads(ws)[0]:
            if not not_contacted(lead.get("outcome")) or refused_mail(lead):
                outcomes[fold(lead["lead_id"])] = lead.get("outcome") or lead["email_status"]
    except Fail:
        pass
    for brief in briefs.get("leads", []):
        lid = brief["lead_id"]
        identity = brief.get("identity") or {}
        kind = identity_blocked(identity, exclusions)
        outcome = next((outcomes[k] for k in [fold(lid)] + [fold(e) for e in emails_in(identity.get("email"))]
                        if not not_contacted(outcomes.get(k))), "")
        past = history.get(lid, {})
        if kind:
            out[lid] = f"on the exclusion list as '{kind}'"
        elif past.get("closed"):
            out[lid] = past["closed"]
        elif outcome:
            out[lid] = f"recorded as '{outcome}' since the brief"
        elif number_opted_out(identity, exclusions):
            out[(lid, "whatsapp")] = "somebody with this number asked not to be written to"
        if lid not in out and redo:
            for channel, reason in past.get("channels", {}).items():
                out[(lid, channel)] = reason
    return out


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
    names = ["outreach-config.json", "voice.md", "outreach-log.csv", "outreach-overrides.csv", "exclusions.csv"]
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
    cfg = read_config(path)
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
        elif re.search(r"^_template:\s*true", read_text(voice), re.M):
            warnings.append("voice.md is still the template: fill it in setup step 3")
        known = set()
        try:
            known = {fold(x) for a in load_leads(ws)[0] for x in (a["lead_id"], a.get("listed_id")) if x}
        except Fail as exc:
            warnings.append(str(exc))
        overrides = read_overrides(ws)
        for lid, row in overrides.items():
            if row.get("tone") and row["tone"] not in TONES:
                errors.append(f"outreach-overrides.csv: the tone '{row['tone']}' for {lid} is not one of " + ", ".join(TONES))
            if row.get("channel") and row["channel"] not in CHANNELS:
                errors.append(f"outreach-overrides.csv: the channel '{row['channel']}' for {lid} is not email, linkedin or whatsapp")
        if known:
            lost = sorted(set(overrides) - known)
            if lost:
                warnings.append("outreach-overrides.csv has lead ids that are not in the lead list: " + ", ".join(lost[:5]))
        tones = {str(v) for v in tones_by_country(cfg).values()} | set((cfg["tone"].get("by_channel") or {}).values())
        if not re.search(r"[\u0621-\u064a]", " ".join(str(x) for x in as_list(sender.get("names")) + as_list(
                sender.get("company_names")) + [sender.get("name"), sender.get("company")])) and "arabic" in {
                "latin" if t == "en" else "arabic" for t in tones | {cfg["tone"]["default"]} | set(DEFAULT_TONE_BY_COUNTRY.values())}:
            warnings.append("sender.names has no Arabic spelling: add one (sender.names, sender.company_names) if you will write "
                            "WhatsApp messages in Arabic, or they are held back as if nobody signed them")
        if not os.path.exists(os.path.join(ws, "exclusions.csv")) or not read_csv(os.path.join(ws, "exclusions.csv")):
            warnings.append("exclusions.csv is empty: list your clients, open deals and anyone who asked not to be contacted, "
                            "or they will get a first message like a stranger")
        read_exclusions(ws)
        rows = read_csv(os.path.join(ws, "exclusions.csv"), lead_columns=True)
        idle = [str(i) for i, row in enumerate(rows, 2) if protects_nobody(row)]
        if idle:
            warnings.append("exclusions.csv rows that match nobody (no email, profile, phone, domain, company, or full "
                            "name with a company): line " + ", ".join(idle))
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def cmd_brief(args):
    ws = args.workspace
    cfg = load_config(ws)
    run_date = parse_date(args.date) if args.date else dt.date.today()
    if not run_date:
        raise Fail("--date must look like 2026-03-10")
    only = set(as_list(args.lead)) or None
    asked = channel_name(args.channel)
    if asked and asked not in CHANNELS:
        raise Fail("--channel must be email, linkedin or whatsapp")
    briefs = build_briefs(ws, cfg, run_date, args.infile, only, args.limit, args.redo, asked)
    if only:
        found = {b["lead_id"] for b in briefs["leads"]} | {s["lead_id"] for s in briefs["skipped"]} | {
            x.get("listed_id", "") for x in briefs["leads"] + briefs["skipped"]}
        briefs["summary"]["lead_not_found"] = sorted(only - found)
    stored = dict(briefs)
    if os.path.exists(briefs_path(ws, run_date)):       # a second run on one day must not forget who was written to
        logged, before = {r["lead_id"] for r in read_log(ws)}, load_briefs(ws, run_date)
        stored["written_to_earlier"] = []
        for b in before.get("leads", []) + before.get("written_to_earlier", []):
            person = {"lead_id": b["lead_id"], "identity": b.get("identity") or {}}
            if b["lead_id"] in logged and person not in stored["written_to_earlier"]:
                stored["written_to_earlier"].append(person)
    if (only or asked) and os.path.exists(briefs_path(ws, run_date)):   # asking about one lead or one channel
        fresh = {b["lead_id"] for b in briefs["leads"]} | {     # keeps the day's other briefs
            s["lead_id"] for s in briefs["skipped"] if not (asked and s["reason"].startswith(("no_route:", "already_drafted")))}
        earlier = load_briefs(ws, run_date)
        if asked:
            before = {b["lead_id"]: b for b in earlier.get("leads", [])}
            for i, brief in enumerate(briefs["leads"]):
                others = [dict(c, action="available") for c in before.get(brief["lead_id"], {}).get("channels", [])
                          if c["channel"] != asked]
                kept = {c["channel"] for c in others}
                briefs["leads"][i] = dict(brief, channels=brief["channels"] + others, blocked_channels=[
                    b for b in brief["blocked_channels"] if b["channel"] not in kept])
        stored["leads"] = [b for b in earlier.get("leads", []) if b["lead_id"] not in fresh] + briefs["leads"]
        stored["skipped"] = [s for s in earlier.get("skipped", []) if s["lead_id"] not in fresh] + briefs["skipped"]
    write_file(briefs_path(ws, run_date), json.dumps(stored, ensure_ascii=False, indent=2) + "\n")
    out = {k: v for k, v in briefs.items() if k != "others_on_the_list"}       # for the check, not for the reader
    unread = unread_columns(lead_source_path(ws, args.infile))
    if unread:                              # said out loud: a column nobody reads may hold the news, or a no
        out["columns_not_read"] = unread
    source = lead_source_path(ws, args.infile)
    with open(source, "rb") as fh:
        tabs = xlsx_list(source)[1] if fh.read(4) == b"PK\x03\x04" else {}
    if tabs:                                # the second tab may be the people who must not be written to
        out["sheets_not_read"] = tabs
    other = os.path.join(ws, "leads.xlsx")
    if not args.infile and source != other and os.path.exists(other):
        out["also_found"] = f"leads.xlsx is there too and was not read: {os.path.basename(source)} comes first. For the Excel file, pass --in"
    out["briefs_file"] = briefs_path(ws, run_date)
    return out


def cmd_check(args):
    ws = args.workspace
    cfg = load_config(ws)
    run_date = parse_date(args.date) if args.date else dt.date.today()
    if not run_date:
        raise Fail("--date must look like 2026-03-10")
    briefs = load_briefs(ws, run_date)
    report = check_drafts(cfg, briefs, load_drafts(args.infile), closed_since(ws, briefs))
    report["ok"] = report["summary"]["with_errors"] == 0
    return report


MAX_LINK = 2000         # some mail programs cut a longer link, and an Arabic letter takes six characters in one


def mail_link(to, subject, body=""):
    fields = {"subject": subject, "body": body} if body else {"subject": subject}
    return "mailto:" + urllib.parse.quote(to, safe="@") + "?" + urllib.parse.urlencode(fields, quote_via=urllib.parse.quote)


def send_link(channel, to, subject, body):
    if channel == "email":
        full, short = mail_link(to, subject, body), mail_link(to, subject)
        return full if len(full) <= MAX_LINK else short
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
    by_lead = {b["lead_id"]: b for b in briefs["leads"]}
    log = read_log(ws)
    filed, held, repeated, moved = [], [], [], {}
    live = {(r["lead_id"], r["channel"]) for r in log if r.get("status") not in NOT_WRITTEN}
    done = [d for d in drafts if isinstance(d, dict) and d.get("lead_id") not in by_lead
            and (d.get("lead_id"), channel_name(d.get("channel"))) in live]         # brief ran again after they were filed
    repeated += [{"lead_id": d["lead_id"], "channel": channel_name(d.get("channel"))} for d in done]
    drafts = [d for d in drafts if not any(d is x for x in done)]
    report = check_drafts(cfg, briefs, drafts, closed_since(ws, briefs, args.redo))
    pack_path, sheet_path = (os.path.join(ws, "outreach", run_date.isoformat() + ext) for ext in (".md", ".csv"))
    must_be_writable(os.path.join(ws, "outreach-log.csv"), pack_path, sheet_path)
    signature = str(cfg["sender"].get("signature") or "").strip()
    existing = {(r["lead_id"], r["channel"]) for r in log if r.get("status") not in NOT_WRITTEN}
    for draft, result in zip(drafts, report["results"]):
        lid, channel = result["lead_id"], result["channel"]
        if result["errors"]:
            held.append({"lead_id": lid, "channel": channel, "company": result.get("company", ""),
                         "errors": result["errors"], "details": {e: result["details"].get(e, "") for e in result["errors"]}})
            continue
        if (lid, channel) in existing:
            if not args.redo:
                repeated.append({"lead_id": lid, "channel": channel})
                continue
            for row in log:
                if row["lead_id"] == lid and row["channel"] == channel and row.get("status") in ("drafted", "approved"):
                    row["status"] = "replaced"
                    if log_date(row.get("date"), run_date) not in (None, run_date):
                        moved.setdefault(log_date(row["date"], run_date).isoformat(), []).append({"row": row})
        brief = by_lead[lid]
        plan = next(c for c in brief["channels"] if c["channel"] == channel)
        body = str(draft.get("body") or "").strip()
        ending = [fold(line) for line in body.splitlines() if line.strip()][-4:]
        if channel == "email" and signature and fold(signature.splitlines()[0]) not in ending:
            body = body + "\n\n" + signature
        subject = str(draft.get("subject") or "").strip()
        row = {"date": run_date.isoformat(), "lead_id": lid, "company": brief["company"],
               "contact_name": brief["contact_name"], "channel": channel, "tone": result["tone"],
               "angle": key_of(draft.get("angle")) or brief["suggested_angle"], "grade": brief["grade"],
               "status": "drafted", "subject": subject, "chars": len(body), "words": len(body.split()),
               "facts_used": " ".join(str(x) for x in as_list(draft.get("facts_used"))),
               "warnings": " ".join(result["warnings"]), "owner": brief.get("owner", ""),
               "sent_date": "", "reply_date": "", "mode": plan["limits"].get("mode", ""), "note": "", "to": plan["to"],
               "cta": key_of(draft.get("cta")), "variant": str(draft.get("variant") or "").strip()}
        log.append(row)
        existing.add((lid, channel))
        filed.append({"row": row, "brief": brief, "plan": plan, "body": body, "result": result,
                      "why": str(draft.get("why") or draft.get("notes") or "").strip()})
    # the pack and the sheet first, the log last: a run that stops half way can simply be run again
    if filed or held:
        lang = rep_language(ws, cfg)
        previous = []
        if os.path.exists(sheet_path):
            previous = [r for r in read_csv(sheet_path)
                        if (r.get("lead_id"), r.get("channel")) not in {(f["row"]["lead_id"], f["row"]["channel"]) for f in filed}]
        sheet_rows = previous + [{
            "lead_id": f["row"]["lead_id"], "company": f["row"]["company"], "contact_name": f["row"]["contact_name"],
            "title": f["brief"]["title"], "owner": f["row"]["owner"], "channel": f["row"]["channel"],
            "tone": f["row"]["tone"], "to": f["plan"]["to"], "subject": f["row"]["subject"], "message": f["body"],
            "send_link": "" if f["plan"].get("hold") else send_link(
                f["row"]["channel"], f["plan"]["to"], f["row"]["subject"], f["body"]),
            "read_before_sending": " ".join(f["result"]["warnings"]),
            "status": "on_hold" if f["plan"].get("hold") else "drafted"} for f in filed]
        header = ["lead_id", "company", "contact_name", "title", "owner", "channel", "tone", "to", "subject", "message",
                  "send_link", "read_before_sending", "status"]
        write_csv(sheet_path, header + [c for c in (previous[0] if previous else {}) if c not in header], sheet_rows, bom=True)
        pack = render_pack(LABELS[lang], run_date, filed, held, briefs, os.path.exists(pack_path) and read_text(pack_path))
        write_file(pack_path, pack)
        page_file, earlier = page_path(ws, run_date.isoformat()), {}
        if previous:
            earlier = read_page(page_file)
        messages = [earlier.get((r.get("lead_id"), r.get("channel"))) or page_from_sheet(r, LABELS[lang]) for r in previous]
        messages += [page_message(f, LABELS[lang]) for f in filed]
        messages.sort(key=lambda m: bool(m["hold"]))        # what can go today comes first
        write_file(page_file, render_page(lang, run_date.isoformat(), messages, page_id(page_file)))
    else:
        pack_path = sheet_path = page_file = ""
    if filed or any(r.get("status") == "replaced" for r in log):
        write_log(ws, log)
    for day, gone in moved.items():         # one live draft per message: take the old one out of its own day's files
        take_out(ws, cfg, day, [g["row"] for g in gone])
    return {"ok": not held, "date": run_date.isoformat(),
            "filed": [{"lead_id": f["row"]["lead_id"], "channel": f["row"]["channel"], "company": f["row"]["company"],
                       "warnings": f["result"]["warnings"]} for f in filed],
            "held_back": held, "already_filed": repeated,
            "summary": {"filed": len(filed), "on_hold": sum(bool(f["plan"].get("hold")) for f in filed),
                        "held_back": len(held), "already_filed": len(repeated),
                        "not_written_yet": report["summary"]["not_written_yet"]},
            "page": page_file, "pack": pack_path, "sheet": sheet_path, "sent": 0,
            "note": "Nothing was sent. The page, the pack and the sheet hold drafts for a person to send."}


def take_out(ws, cfg, day, rows):
    """Remove these messages from one day's page, pack and sheet, so that nobody sends them from there. Returns the
    ones that were still there. The page first: it is the one with the send buttons, and Excel never locks it."""
    gone = {(r["lead_id"], r["channel"]) for r in rows}
    pack, sheet, page = (os.path.join(ws, "outreach", day + ext) for ext in (".md", ".csv", ".html"))
    messages = read_page(page)
    found = messages.keys() & gone
    if found:
        write_file(page, render_page(rep_language(ws, cfg), day, [m for k, m in messages.items() if k not in gone], page_id(page)))
    if os.path.exists(pack):
        before = read_text(pack)
        after = drop_sections(before, [{"row": r} for r in rows], keep_held=True) + "\n"
        if after.strip() != before.strip():
            write_file(pack, after)
    held = read_csv(sheet)
    kept = [r for r in held if (r.get("lead_id"), r.get("channel")) not in gone]
    if len(kept) != len(held):
        found |= {(r.get("lead_id"), r.get("channel")) for r in held} & gone
        write_csv(sheet, list(held[0]), kept, bom=True)
    return sorted(found)


def drop_sections(text, filed, keep_held=False):
    """The pack without the sections of messages that are being filed again, and without the old
    "held back" list, which this run writes anew."""
    sections, fence = [[]], ""
    for line in text.splitlines():
        ticks = re.match(r"`{3,}", line)
        if fence:                           # a message may hold ``` of its own: only the fence that opened it closes it
            fence = "" if line.rstrip() == fence else fence
        elif ticks:
            fence = ticks.group(0)
        if line.startswith("## ") and not fence:
            sections.append([])
        sections[-1].append(line)
    again = {(f["row"]["lead_id"], f["row"]["channel"]) for f in filed}
    held_titles = {"## " + label["held"] for label in LABELS.values()}
    kept = []
    for section in sections:
        ids = {(lead, channel) for lead in re.findall(r"^- \*\*[^*]+\*\* `([^`]+)`", "\n".join(section[:6]), re.M)
               for channel in re.findall(r"^- \*\*[^*]+\*\* (email|linkedin|whatsapp) ", "\n".join(section[:6]), re.M)}
        if ids & again or (not keep_held and section and section[0] in held_titles):
            continue
        kept.append(re.sub(r"\s*(?:---)?\s*$", "", "\n".join(section)))
    return "\n\n".join(k for k in kept if k)


def warning_text(code, detail, L):
    """What the rep reads: the reason in their language, with the exact words the check stopped at."""
    if L is not LABELS["ar"]:
        return detail or code.replace("_", " ")
    said = WARNINGS_AR.get(code, "")
    quoted = re.search(r"'([^']+)'|^([^A-Za-z]+)$|: (.+)$", detail or "") if code not in FLAG_NOTES else None
    words = next((g for g in quoted.groups() if g), "").strip() if quoted else ""
    return (said or detail or code) + (f" «{words}»" if said and words else "")


def render_pack(L, run_date, filed, held, briefs, previous_text):
    lines = []
    if previous_text and previous_text.strip():
        lines += [drop_sections(previous_text, filed), "", "---", ""]
    else:
        lines += [f"# {L['title']}: {run_date.isoformat()}", "", f"> {L['nothing']}", ""]
    consent = sorted({f["row"]["company"] for f in filed if "consent_market" in f["result"]["warnings"]})
    if consent:
        lines += ["> " + L["consent"].format("، ".join(consent) if L is LABELS["ar"] else ", ".join(consent)), ""]
    for f in filed:
        row, brief, plan = f["row"], f["brief"], f["plan"]
        who = " · ".join(x for x in (brief["contact_name"], brief["title"]) if x)
        lines += [f"## {brief['company']}" + (f": {who}" if who else ""), "",
                  f"- **{L['lead']}:** `{row['lead_id']}` · {brief.get('tier') or '-'} · {brief.get('score') or '-'}",
                  f"- **{L['channel']}:** {row['channel']} · **{L['tone']}:** {row['tone']} · "
                  f"**{L['angle']}:** {row['angle']} · **{L['grade']}:** {row['grade']}",
                  f"- **{L['to']}:** {plan['to'] or '-'}"]
        if plan.get("hold"):
            lines.append(f"- **{L['hold']}:** " + " + ".join(L[need] for need in plan["hold"]))
        if row["subject"]:
            lines += ["", f"**{L['subject']}:** {row['subject']}"]
        fence = "`" * max([3] + [len(run) + 1 for run in re.findall(r"`{3,}", f["body"])])
        lines += ["", f"**{L['message']}:**", "", fence + "text", f["body"], fence, ""]
        if not plan.get("hold") and row["channel"] in ("email", "whatsapp"):
            link = send_link(row["channel"], plan["to"], row["subject"], f["body"])
            paste = row["channel"] == "email" and "&body=" not in link
            lines += [f"[{L['open_' + row['channel']]}]({link})" + (f" ({L['paste']})" if paste else ""), ""]
        if f["why"]:
            lines += [f"**{L['why']}:** {f['why']}", ""]
        used = [x for x in brief["facts"] if x["id"] in row["facts_used"].split()]
        if used:
            lines.append(f"**{L['facts']}:**")
            lines += [f"- `{x['id']}` {fact_shown(x, L)[0]}" + (f" ({fact_shown(x, L)[1]}"
                      + (f", {x['date']}" if x.get("date") else "") + ")" if x.get("source") else "") for x in used]
            lines.append("")
        notes = [w for w in f["result"]["warnings"] if w not in ("consent_market", "whatsapp_on_hold")]    # said already
        if notes:
            lines.append(f"**{L['read']}:**")
            lines += [f"- {warning_text(w, f['result']['details'].get(w), L)} (`{w}`)" for w in notes]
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


def page_path(ws, day):
    return os.path.join(ws, "outreach", day + ".html")


def read_page(path):
    """The messages an earlier commit put on the day's page, by (lead, channel)."""
    if not os.path.exists(path):
        return {}
    held = re.search(r'<script type="application/json" id="messages"[^>]*>(.*?)</script>', read_text(path), re.S)
    try:
        return {(m["lead_id"], m["channel"]): m for m in json.loads(held.group(1))} if held else {}
    except (ValueError, KeyError, TypeError):
        return {}


FACT_LABELS_AR = {"Company": "الشركة", "Industry": "المجال", "Country": "البلد", "Job title": "المنصب",
                  "Role in the purchase": "دوره في قرار الشراء"}
SOURCES_AR = {"lead list": "من ملفك", "outreach-config.json": "منك", "rep": "منك"}


def fact_shown(fact, L):
    """(text, source) of a fact as the rep reads it. The brief itself stays in one language for the writer."""
    text, source = fact["text"], fact.get("source") or ""
    if L is not LABELS["ar"]:
        return text, {"outreach-config.json": "you", "rep": "you"}.get(source, source)
    label, _, rest = text.partition(": ")
    if fact.get("source") == "lead list" and label in FACT_LABELS_AR:
        text = f"{FACT_LABELS_AR[label]}: {rest}"
    return text, SOURCES_AR.get(source, source)


def page_message(f, L):
    """What the page shows for one filed draft."""
    brief, row, plan = f["brief"], f["row"], f["plan"]
    used = [x for x in brief["facts"] if x["id"] in row["facts_used"].split()]
    return {"lead_id": row["lead_id"], "company": brief["company"], "contact_name": brief["contact_name"],
            "title": brief["title"], "channel": row["channel"], "to": plan["to"] or "", "subject": row["subject"],
            "message": f["body"], "hold": [L[need] for need in plan.get("hold") or []],
            "link": "" if plan.get("hold") else send_link(row["channel"], plan["to"], row["subject"], f["body"]),
            "why": f["why"], "facts": [[*fact_shown(x, L), x.get("date") or ""] for x in used],
            "notes": [warning_text(w, f["result"]["details"].get(w), L) for w in f["result"]["warnings"]
                      if w not in ("consent_market", "whatsapp_on_hold")],
            "consent": "consent_market" in f["result"]["warnings"]}


def page_from_sheet(row, L):
    """The same, for a row filed before the page existed."""
    return {"lead_id": row.get("lead_id", ""), "company": row.get("company", ""), "contact_name": row.get("contact_name", ""),
            "title": row.get("title", ""), "channel": row.get("channel", ""), "to": row.get("to", ""),
            "subject": row.get("subject", ""), "message": row.get("message", ""),
            "hold": [L["consent_needed"]] if row.get("status") == "on_hold" else [], "link": row.get("send_link", ""),
            "why": "", "facts": [], "notes": [], "consent": "consent_market" in row.get("read_before_sending", "")}


def page_id(path):
    """What keeps one page's ticks apart from another's in the same browser: two senders on one laptop can
    hold the same lead on the same day. It is made once and stays with the page."""
    hit = re.search(r'id="messages" data-page="(\w+)"', read_text(path)) if os.path.exists(path) else None
    return hit.group(1) if hit else secrets.token_hex(6)


def render_page(lang, day, messages, ident):
    """One file the rep opens on a phone: read, copy, open, and tick what happened. It has no network
    calls; everything from the lead list is escaped, because a company name is somebody else's text."""
    L, W, esc = LABELS[lang], PAGE_WORDS[lang], html.escape

    def button(label, attributes, kind=""):
        return f'<button type="button"{f" class={kind}" if kind else ""} {attributes}>{esc(label)}</button>'

    def card(m):
        who = " · ".join(x for x in (m["contact_name"], m["title"]) if x)
        out = [f'<article data-lead="{esc(m["lead_id"])}" data-channel="{esc(m["channel"])}">',
               f'<h2 dir="auto">{esc(m["company"] or who)}</h2>',
               f'<p class="soft"><bdi>{esc(who)}</bdi> · {esc(W.get(m["channel"], m["channel"]))}'
               + (f' · <bdi>{esc(m["to"])}</bdi>' if m["to"] and m["channel"] != "linkedin" else "") + "</p>"]
        if m["hold"]:
            out.append(f'<p class="note">{esc(L["hold"])}: {esc(" + ".join(m["hold"]))}</p>')
        if m["subject"]:
            out.append(f'<p class="subject" dir="auto"><b>{esc(L["subject"])}:</b> <span class="line">{esc(m["subject"])}</span></p>')
        out.append(f'<div class="body" dir="auto">{esc(m["message"])}</div>')
        if not m["hold"]:
            paste = m["channel"] == "linkedin" or (m["channel"] == "email" and "body=" not in m["link"])
            label = W["open_email_paste" if m["channel"] == "email" and paste else "open_" + m["channel"]]
            out.append('<div class="row">')
            if re.match(r"(https?://|mailto:)", m["link"]):
                out.append(f'<a class="open" href="{esc(m["link"])}" target="_blank" rel="noopener noreferrer"'
                           + (' data-paste="1"' if paste else "")
                           + (f' data-full="{esc(mail_link(m["to"], m["subject"], m["message"]))}"' if paste and m["channel"] == "email" else "")
                           + f'>{esc(label)}</a>')
            out.append('<span class="row needs-js" style="margin:0">' + button(W["copy"], 'data-copy=".body"')
                       + (button(W["copy_subject"], 'data-copy=".line"') if m["subject"] else "") + "</span></div>")
        if m["why"] or m["facts"] or m["notes"]:
            out.append(f'<details><summary>{esc(W["more"])}</summary>')
            if m["why"]:
                out.append(f'<p dir="auto">{esc(m["why"])}</p>')
            for title, lines in ((L["read"], [esc(n) for n in m["notes"]]), (L["facts"], [
                    f"<bdi>{esc(text)}</bdi>" + (f' (<bdi>{esc(source)}{", " + esc(date) if date else ""}</bdi>)' if source else "")
                    for text, source, date in m["facts"]])):
                if lines:
                    out.append(f"<p><b>{esc(title)}</b></p><ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>")
            out.append("</details>")
        choices = [x for x in PAGE_STATUSES if x != "bounced" or m["channel"] == "email"]
        out.append(f'<div class="track needs-js" style="display:block" role="group" aria-label="{esc(W["track"])}">'
                   f'<span class="soft">{esc(W["track"])}</span><div class="row needs-js">'
                   + "".join(button(W[x], f'data-status="{x}" aria-pressed="false"') for x in choices) + "</div></div></article>")
        return "\n".join(out)

    on_hold = sum(bool(m["hold"]) for m in messages)
    consent = sorted({m["company"] for m in messages if m["consent"] and m["company"]})
    channels = [c for c in CHANNELS if any(m["channel"] == c for m in messages)]
    filters = [("all", W["all"], len(messages))] + [(c, W[c], sum(m["channel"] == c for m in messages)) for c in channels]
    fill = {
        "page_id": ident, "lang": lang, "dir": "rtl" if lang == "ar" else "ltr", "date": day, "title": esc(f"{W['title']}: \u200e{day}"),
        "counts": esc(W["counts"].format(ready=len(messages) - on_hold, hold=on_hold)), "nothing": esc(L["nothing"]),
        "consent": f'<p class="note">{esc(L["consent"].format(("، " if lang == "ar" else ", ").join(consent)))}</p>' if consent else "",
        "filter": esc(W["filter"]),
        "filters": "".join(button(f"{label} ({n})", f'data-show="{name}" aria-pressed="{"true" if name == "all" else "false"}"')
                           for name, label, n in filters),
        "cards": "\n".join(card(m) for m in messages), "results": esc(W["results"]), "results_hint": esc(W["results_hint"]),
        "data": json.dumps(messages, ensure_ascii=False).replace("<", "\\u003c"),
        "words": json.dumps({k: W[k] for k in ("copied", "copy_failed", "paste_now", "paste_now_linkedin", "open_email", "marked", "results_hint", "results_title")}, ensure_ascii=False)}
    # one pass, so that a message that happens to contain a marker is left as it was written
    return re.sub(r"@@(\w+)@@", lambda m: fill[m.group(1)], read_text(os.path.join(templates_dir(), "messages-page.html")))


def apply_mark(log, lead, channel, status, when, note, target=None):
    """(outcome, the log row it changed or None). target: the very message, when the results say who it went to."""
    status = key_of(status)
    if status not in STATUSES or status in ("drafted", "replaced"):
        return "unknown_status", None
    rows = [r for r in log if r.get("lead_id") == lead and r.get("status") != "replaced"]
    # an opt-out is about the person, so it needs no channel and no draft on that channel
    chosen = [r for r in rows if not channel or r.get("channel") == channel]
    if status == "opted_out" and rows:
        chosen = chosen or rows
        open_rows = [r for r in chosen if r.get("status") in COUNTS_AS_SENT]
        chosen = (open_rows or chosen)[-1:]
    if target:
        chosen = [target]
    if not chosen:
        return "no_draft_found", None
    if not channel and not target and len({r["channel"] for r in chosen}) > 1:
        return "say_which_channel", None
    row = chosen[-1]
    current = row.get("status", "drafted")
    if status == "sent" and current != "sent" and current in (*COUNTS_AS_SENT, "wrong_person") and row.get("sent_date") == when:
        return "as_recorded", None          # the same results pasted twice: the answer that came later stands
    if status == "opted_out" and any(r.get("status") == "opted_out" for r in rows):
        return ("ok" if row.get("status") == "opted_out" else "already_opted_out"), row
    if status != "opted_out":
        # "I won't send it" can change: what really happened afterwards is recorded
        if current in TERMINAL and status != current and not (current == "skipped" and status != "approved"):
            return "already_" + current, None
        if status in STATUS_RANK and current in STATUS_RANK and STATUS_RANK[status] < STATUS_RANK[current]:
            return "already_" + current, None
        if (status == "skipped" and current in COUNTS_AS_SENT) or (status == "bounced" and current in COUNTS_AS_REPLY):
            return "already_" + current, None
    row["status"] = status
    never_sent = status == "opted_out" and current in ("drafted", "approved")     # they asked before it went
    if status in (*COUNTS_AS_SENT, "wrong_person") and not row.get("sent_date") and not never_sent:
        row["sent_date"] = when
    if status in COUNTS_AS_REPLY and not row.get("reply_date") and not never_sent:
        row["reply_date"] = when
    if note and note not in row.get("note", ""):
        row["note"] = (row.get("note", "") + " " + note).strip()
    if status in STAYS_AWAY:                # the answer is the person's, whatever the channel
        for other in rows:
            if other is not row and other.get("status") in ("drafted", "approved"):
                other["status"] = "skipped"
                other["note"] = (other.get("note", "") + f" not to be sent: {STAYS_AWAY[status]}").strip()
    return "ok", row


def past_identities(ws):
    """{lead_id: everyone a past run's briefs knew by that id, newest first}, since a lead list is often
    replaced by the next one, and the next one may number its rows from 1 again."""
    out = {}
    folder = os.path.join(ws, "outreach")
    for name in sorted(os.listdir(folder), reverse=True) if os.path.isdir(folder) else []:
        if re.fullmatch(r"briefs-\d{4}-\d\d-\d\d\.json", name):
            try:
                stored = json.loads(read_text(os.path.join(folder, name)))
                for brief in stored.get("leads", []) + stored.get("written_to_earlier", []):
                    if brief.get("identity"):
                        out.setdefault(brief["lead_id"], []).append(brief["identity"])
            except (ValueError, KeyError, AttributeError):
                continue
    return out


def same_person(a, b):
    if set(person_keys(a)) & set(person_keys(b)):
        return True
    return not person_keys(a) and account_key(a.get("company")) == account_key(b.get("company")) \
        and fold(a.get("contact_name")) in ("", fold(b.get("contact_name")))


def do_not_contact(ws, opted):
    """Add each (lead_id, date, channel, log row, what they said) to exclusions.csv and the shared list. Returns (added, lead_ids with
    nothing to add: no address, profile or number is known for them)."""
    path, shared = os.path.join(ws, "exclusions.csv"), shared_exclusions(ws)
    records = past_identities(ws)
    try:
        for lead in load_leads(ws)[0]:
            records.setdefault(lead["lead_id"], []).insert(0, dict(lead, email="; ".join(lead["all_emails"]) or lead["email"]))
    except Fail:
        pass
    must_be_writable(path, shared)
    wanted, unknown = [], []
    for lead_id, when, channel, row, said in opted:
        mine = records.get(lead_id, [])
        # who the message went to decides who opted out; what else is known of that person is added
        person = {k: v for k, v in (log_person(row) if row else dict(mine[0]) if mine else {}).items() if v}
        for other in mine:
            if same_person(person, other):
                for field in ("email", "linkedin_url", "phone", "company", "contact_name", "country"):
                    if other.get(field) and not person.get(field):
                        person[field] = other[field]
                extra = [e for e in emails_in(other.get("email")) if e not in emails_in(person.get("email"))]
                person["email"] = "; ".join(emails_in(person.get("email")) + extra)
        emails, name, company = emails_in(person.get("email")), person.get("contact_name", ""), person.get("company", "")
        url = person.get("linkedin_url", "") if is_profile(person.get("linkedin_url")) else ""
        phones = phones_in(person.get("phone"), country_code(person.get("country")))
        whole = person_key(name, company)
        if not (emails or url or phones or whole):
            unknown.append(lead_id)
            continue
        number = clean_phone(person.get("phone"), country_code(person.get("country"))) or (phones[0] if phones else "")
        # a dnc row with a company and no person in it would close the whole company
        wanted.append({"type": "dnc", "company": company if emails or url or name else "", "domain": "",
                       "email": "; ".join(emails), "contact_name": name, "linkedin_url": url,
                       "note": f"{said} {when} ({channel or 'no channel given'})" + (f" phone:{number}" if number else "")})
    added = []
    if shared:                              # first, and on its own: colleagues depend on it, and one list is no proof of the other
        if not os.path.exists(shared):
            raise Fail(f"the shared do-not-contact list was not found: {shared} (compliance.shared_exclusions)")
        mine = [{"type": "dnc", "company": r.get("company", ""), "domain": "", "email": r.get("email", ""),
                 "contact_name": r.get("contact_name", ""), "linkedin_url": r.get("linkedin_url", ""),
                 "note": r.get("handoff_note", "") + "".join(f" phone:{p}" for p in phones_in(r.get("phone")))}
                for r in exclusion_rows(path) if key_of(r.get("type")) in PERSON_KINDS and not protects_nobody(r)]
        added = add_missing(shared, mine + wanted)
    here = add_missing(path, wanted)
    return len({json.dumps(r, sort_keys=True) for r in here + [r for r in added if r in wanted]}), unknown


def add_missing(path, wanted):
    """Append the people who are not on this list yet. Read and written under one lock."""
    with locked(path):
        known, new_rows = exclusion_index(exclusion_rows(path)), []
        for row in wanted:
            emails, url, phones = emails_in(row["email"]), row["linkedin_url"], row_phones(dict(row, handoff_note=row["note"]))
            whole = person_key(row["contact_name"], row["company"])
            listed = ([email_key(e) in known["email"] for e in emails]
                      + ([linkedin_key(url) in known["linkedin"]] if url else [])
                      + [any(same_phone(p, q) for q, _, _ in known["phone"]) for p in phones])
            if all(listed) if listed else whole in known["person"]:
                continue
            new_rows.append(row)
            known["email"].update({email_key(e): "dnc" for e in emails})
            if url:
                known["linkedin"][linkedin_key(url)] = "dnc"
            known["phone"] += [(p, "dnc", row) for p in phones]
            if whole:
                known["person"][whole] = "dnc"
        if new_rows:
            append_csv(path, EXCLUSION_HEADER, new_rows)
        return new_rows


def read_results(path):
    """What "Copy my results" copied, saved as it is, or a day's sheet, or a list typed by hand. The page's
    title line, a code fence or a sentence around the table is passed over; a table that is not there is an
    error, because one of its lines may be a person asking not to be written to again."""
    text = csv_text(path)
    lines = text.split("\n")
    for at, line in enumerate(lines[:30]):
        names = {key_of(c) for c in line.split(csv_delimiter(line))}
        if "status" in names and names & {"lead_id", "id"}:
            body = "\n".join(lines[at:])
            delimiter = csv_delimiter(body)
            table = [r for r in csv.reader(io.StringIO(body), delimiter=delimiter) if any(c.strip() for c in r)]
            header = ["lead_id" if key_of(h) == "id" else key_of(h) for h in table[0]]
            table = [r for r in table[1:] if not r[0].strip().startswith("```") and not set("".join(r)) <= set("-:| ")]
            rows = [{h: unsafe_cell(row[i].strip()) if i < len(row) else "" for i, h in enumerate(header)} for row in table]
            # whatever is not a result is handed back to be read: it may say that somebody asked to stop
            titles = {fold(w["results_title"]) for w in PAGE_WORDS.values()}
            unread = [x.strip() for x in lines[:at] if len(x.split()) > 1 and fold(x) not in titles and not x.startswith("```")]
            for row, result in zip(table, rows):
                if any(c.strip() for c in row[len(header):]) or not result.get("status") and sum(bool(c.strip()) for c in row) < 2:
                    unread.append(" ".join(c.strip() for c in row if c.strip()))
            if not rows:
                raise Fail(f"{os.path.basename(path)} has the column names and no results under them. Nothing was recorded")
            return rows, unread
    raise Fail(f"{os.path.basename(path)} has no line with the column names lead_id and status "
               "(lead_id,channel,status,date). Nothing was recorded")


def from_another_chat(log, lead, channel, status, when, said):
    """The results carry who each message went to. When this workspace has no record of that message (a new chat,
    a lost folder), or holds somebody else under the same id, it is written into the log first, so that a no is
    never lost. Returns (the lead_id to record it under, the message it is about)."""
    person, to = log_person({**said, "channel": channel}), said.get("to", "")
    if channel not in CHANNELS or status not in STATUSES or status in ("drafted", "replaced") or not when or not person_keys(person):
        return lead, None

    def went_there(row):
        address = {k: v for k, v in log_person(row).items() if k not in ("company", "contact_name")}
        return row.get("channel") == channel and bool(set(person_keys(address)) & set(person_keys(person)))

    def same_name(row):                     # their address was corrected since: still the same lead
        return bool(fold(person["contact_name"])) and (fold(person["contact_name"]), account_key(person["company"])) == (
            fold(row.get("contact_name")), account_key(row.get("company")))

    def rows_of(lead_id):
        return [r for r in log if r.get("lead_id") == lead_id and r.get("status") != "replaced"]

    if not lead or any(another_lead(person, log_person(r)) or (
            to and r.get("to") and r.get("channel") == channel and not same_person(person, log_person(r)) and not same_name(r)
            and not any(went_there(x) for x in rows_of(lead))) for r in rows_of(lead)):
        lead = lead_id_for({**person, "company": said.get("company", "")})
    mine = [r for r in rows_of(lead) if r.get("channel") == channel]
    target = next((r for r in reversed(mine) if went_there(r)), None) if to else mine[-1] if mine else None
    if not target and not any(not r.get("to") for r in mine):       # a draft on hold had no address yet
        target = {**dict.fromkeys(LOG_HEADER, ""), "date": when, "lead_id": lead, "company": person["company"],
                  "contact_name": person["contact_name"], "channel": channel, "status": "drafted", "to": to,
                  "note": "added from pasted results"}
        log.append(target)
    return lead, target


def cmd_mark(args):
    ws = args.workspace
    cfg = load_config(ws)
    log = read_log(ws)
    if not log and key_of(args.status) != "opted_out" and not args.infile:
        raise Fail("outreach-log.csv is empty: nothing has been drafted yet")
    if args.date and not parse_date(args.date):
        raise Fail("--date must look like 2026-03-10")
    today = (parse_date(args.date) if args.date else dt.date.today()).isoformat()
    updates, unchanged, unread = [], 0, []
    if args.infile and not os.path.exists(args.infile):
        raise Fail(f"file not found: {args.infile}")
    if args.infile:
        rows, unread = read_results(args.infile)
        logged = {r.get("lead_id") for r in log}
        for row in rows:
            if key_of(row.get("status")) in ("", "drafted", "on_hold"):     # the day's sheet, row not touched
                if row.get("lead_id") not in logged and not any(row.get("lead_id", "") in x for x in unread):
                    unread.append(" ".join(v for v in row.values() if v))
                unchanged += 1
                continue
            when = (row.get("date") or "").strip()
            updates.append((row.get("lead_id", ""), channel_name(row.get("channel")), row.get("status", ""),
                            log_date(when, max(dt.date.today(), parse_date(today))).isoformat() if parse_date(when) else "" if when else today,
                            row.get("note") or "", row))
    elif args.lead and args.status:
        updates.append((args.lead, channel_name(args.channel), args.status, today, args.note or "", {}))
    else:
        raise Fail("give --lead, --status (and --channel), or --in updates.csv")
    applied, refused, opted, unproven = [], [], [], []
    known_leads = None
    for lead, channel, status, when, note, said in updates:
        status = STATUS_NAMES.get(key_of(status), key_of(status))
        lead, target = from_another_chat(log, lead, channel, status, when or (today if status == "opted_out" else ""), said)
        if not when and status != "opted_out":
            refused.append({"lead_id": lead, "channel": channel, "status": status, "result": "date_not_readable"})
            continue
        when = when or today
        outcome, row = apply_mark(log, lead, channel, status, when, note, target)
        if outcome == "as_recorded":
            unchanged += 1
            continue
        if key_of(status) == "opted_out" and outcome == "no_draft_found":
            # they asked before anything was drafted: still a person who must never be written to
            if known_leads is None:
                known_leads = set(past_identities(ws))
                try:
                    known_leads |= {x for a in load_leads(ws)[0] for x in (a["lead_id"], a.get("listed_id"))}
                except Fail:
                    pass
            outcome = "ok" if lead in known_leads else outcome
        if key_of(status) == "opted_out" and outcome in ("ok", "already_opted_out"):
            opted.append((lead, when, channel or (row or {}).get("channel", ""), row, "opted out"))
        elif key_of(status) == "negative" and row and outcome in ("ok", "already_negative"):
            opted.append((lead, when, row.get("channel", ""), row, "said no"))
        (applied if outcome == "ok" else refused).append(
            {"lead_id": lead, "channel": channel, "status": key_of(status), "result": outcome})
        if outcome == "ok" and row and "whatsapp_on_hold" in (row.get("warnings") or "").split() \
                and row.get("status") in COUNTS_AS_SENT and not row.get("note"):
            unproven.append(lead)
    # the do-not-contact list first: if anything stops the run, that is the part that must not be lost
    added, unknown = do_not_contact(ws, opted) if opted else (0, [])
    if applied:
        write_log(ws, log)
    withdrawn = {}
    # judged by the log as it stands, not by what this run changed: a run that a locked file stopped half way is finished by the next
    live = {(r.get("date"), r.get("lead_id"), r.get("channel")) for r in log if r.get("status") not in ("skipped", "replaced", *STAYS_AWAY)}
    for r in log:
        if (r.get("status") in STAYS_AWAY or (r.get("status") == "skipped" and "not to be sent" in r.get("note", ""))) \
                and parse_date(r.get("date")) and (r.get("date"), r.get("lead_id"), r.get("channel")) not in live:
            day = parse_date(r["date"])
            # Excel may have turned 10 March into 3/10/2026: look at the page of both days
            both = {day, dt.date(day.year, day.day, day.month)} if day.day <= 12 and not re.match(r"\d{4}-", r["date"]) else {day}
            for one in both:
                withdrawn.setdefault(one.isoformat(), []).append(r)
    withdrawn = {day: gone for day, gone in ((d, take_out(ws, cfg, d, rows)) for d, rows in withdrawn.items()) if gone}
    result = {"ok": not refused and not unknown and not unread, "applied": applied, "not_applied": refused,
              "added_to_do_not_contact": added}
    if withdrawn:
        result["taken_off_the_page"] = [{"lead_id": lead, "channel": channel} for gone in withdrawn.values() for lead, channel in gone]
    if unread:          # everything else was recorded; these lines are for a person to read
        result["not_read"] = unread
    if unchanged:
        result["rows_without_a_new_status"] = unchanged
    if unknown:
        result["add_to_exclusions_by_hand"] = unknown
    if unproven:        # it went out while on hold: the log says so, and what is missing is how they agreed
        result["record_how_they_agreed"] = unproven
    return result


def cmd_stats(args):
    ws = args.workspace
    load_config(ws)
    log = [r for r in read_log(ws) if r.get("status") != "replaced"]

    def block(rows):
        sent = [r for r in rows if r.get("status") in COUNTS_AS_SENT
                and (r.get("status") != "opted_out" or r.get("sent_date"))]
        arrived = [r for r in sent if r.get("status") != "bounced"]
        replies = [r for r in arrived if r.get("status") in COUNTS_AS_REPLY]
        positive = [r for r in sent if r.get("status") == "positive"]
        return {"drafted": len(rows), "sent": len(sent), "delivered": len(arrived), "replies": len(replies), "positive": len(positive),
                "bounced": sum(r.get("status") == "bounced" for r in sent),
                "opted_out": sum(r.get("status") == "opted_out" for r in rows),
                "reply_rate": round(len(replies) / len(arrived), 3) if arrived else None,
                "positive_rate": round(len(positive) / len(arrived), 3) if arrived else None,
                "small_sample": len(arrived) < 30}

    def split(field):
        return {value: block([r for r in log if (r.get(field) or "-") == value])
                for value in sorted({r.get(field) or "-" for r in log})}

    waiting = [r for r in log if r.get("status") in ("drafted", "approved")]
    return {"ok": True, "total": block(log), "by_channel": split("channel"), "by_tone": split("tone"),
            "by_grade": split("grade"), "by_angle": split("angle"),
            "by_ask": split("cta"), "by_variant": split("variant"),
            "drafts_not_sent_yet": len(waiting),
            "on_hold": sum("whatsapp_on_hold" in (r.get("warnings") or "").split() for r in waiting),
            "note": "Rates are of delivered messages. small_sample true means fewer than 30 of them: read nothing into it. "
                    "Above 30 it is still a hint: telling a 5% reply rate from 10% takes about 430 messages each."}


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
    p.add_argument("--channel", default="")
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
        if args.command in ("mark", "commit") and os.path.exists(os.path.join(args.workspace, "outreach-config.json")):
            with locked(os.path.join(args.workspace, "outreach-log.csv")):      # two at once: the second waits, nothing is lost
                result = args.func(args)
        else:
            result = args.func(args)
    except Fail as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    except Exception as exc:        # one readable line, whatever went wrong
        print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
