"""Guards the plain-language rule for the English text: short sentences, everyday words, low reading grade."""
import re
import textstat
import app as m

JARGON = ["symptom", "screening", "diagnos", "tailor", "cope", "stratif", "pediatric", "bothered"]
L = m.tr("en")


def user_text():
    t = list(L["phq"]["items"]) + list(L["gds"]["items"]) + list(L["levels"]) + list(L["advice"])
    t += [L["crisis"], L["phq"]["prompt"], L["gds"]["prompt"]] + list(L["trigger_tips"].values())
    t += [v for k, v in L["ui"].items() if "{" not in v]
    for tips in L["tips"].values():
        t += tips
    return t


def sentences():
    return [s.strip() for t in user_text() for s in re.split(r"(?<=[.?!])\s+", t) if s.strip()]


def test_sentences_are_short():
    assert max(len(s.split()) for s in sentences()) <= 20


def test_no_jargon_words():
    text = " ".join(user_text()).lower()
    assert [w for w in JARGON if w in text] == []


def test_average_reading_grade_is_low():
    text = " ".join(s if s.endswith((".", "?", "!")) else s + "." for s in sentences())
    assert textstat.flesch_kincaid_grade(text) <= 6


def test_official_and_plain_phq_lists_match():
    assert len(L["phq"]["items"]) == len(m.PHQ_ITEMS_OFFICIAL) == 9
