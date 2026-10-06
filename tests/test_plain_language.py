"""Guards the plain-language rule: short sentences, everyday words, low reading grade."""
import re
import textstat
import app as m

JARGON = ["symptom", "screening", "diagnos", "tailor", "cope", "stratif", "pediatric", "bothered"]


def user_text():
    t = list(m.PHQ_ITEMS) + [q for q, _ in m.GDS_ITEMS] + list(m.LEVELS) + list(m.ADVICE)
    t += [m.CRISIS, m.PHQ_PROMPT, m.GDS_PROMPT] + list(m.TRIGGER_TIPS.values())
    for tips in m.TRACK_TIPS.values():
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
    assert len(m.PHQ_ITEMS) == len(m.PHQ_ITEMS_OFFICIAL) == 9
