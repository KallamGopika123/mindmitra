"""Checks that English and Telugu files match, and that the API answers in the chosen language."""
import re
import pytest
import app as m

TELUGU = re.compile(r"[\u0C00-\u0C7F]")
SKIP_KEYS = {"id", "v"}            # codes that are not shown to users


def leaves(obj, path=""):
    """Yield (path, text) for every user-visible string."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k not in SKIP_KEYS:
                yield from leaves(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, obj


EN, TE = dict(leaves(m.tr("en"))), dict(leaves(m.tr("te")))


def test_same_keys_in_both_languages():
    assert sorted(EN) == sorted(TE)


def test_no_empty_text():
    assert [p for p, t in {**EN, **TE}.items() if not str(t).strip()] == []


def test_telugu_text_is_in_telugu_script():
    missing = [p for p, t in TE.items() if not TELUGU.search(t) and p != ".ui.page_title"]
    assert missing == []


def test_placeholders_match():
    for p in EN:
        assert set(re.findall(r"\{(\w+)\}", EN[p])) == set(re.findall(r"\{(\w+)\}", TE[p])), p


def test_context_codes_match():
    en, te = m.tr("en")["context"], m.tr("te")["context"]
    assert [(f["id"], [o["v"] for o in f["options"]]) for f in en] == [(f["id"], [o["v"] for o in f["options"]]) for f in te]


def test_question_counts_and_options():
    for code in m.LANGUAGES:
        L = m.tr(code)
        assert len(L["phq"]["items"]) == 9 and len(L["phq"]["options"]) == 4
        assert len(L["gds"]["items"]) == 15 and len(L["gds"]["options"]) == 2
        assert len(L["levels"]) == len(L["advice"]) == 4


def test_helplines_in_every_language():
    for code in m.LANGUAGES:
        assert "14416" in m.tr(code)["crisis"] and "112" in m.tr(code)["crisis"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "DB", str(tmp_path / "t.db"))
    return m.app.test_client()


def test_track_returns_telugu_items(client):
    d = client.get("/api/track?age=21&lang=te").get_json()
    assert TELUGU.search(d["items"][0]) and len(d["items"]) == 9


def test_unknown_language_falls_back_to_english(client):
    d = client.get("/api/track?age=21&lang=xx").get_json()
    assert d["items"][0] == m.tr("en")["phq"]["items"][0]


def test_ui_endpoint_returns_language(client):
    assert client.get("/api/ui?lang=te").get_json()["lang"] == "te"
    assert client.get("/api/ui?lang=zz").get_json()["lang"] == "en"


def test_public_preview_ui_shows_temporary_data_warning(client, monkeypatch):
    monkeypatch.setenv("MINDMITRA_PUBLIC_DEMO", "1")
    monkeypatch.setattr(m.voice_chat, "is_available", lambda: True)
    monkeypatch.setitem(m.app.extensions, "mindmitra_age_assurance_verifier", lambda *_: True)
    monkeypatch.setenv("MINDMITRA_ALLOWED_ORIGINS", "http://127.0.0.1:5083")
    response = client.get("/api/ui?lang=en")
    data = response.get_json()
    assert "Public team preview" in data["public_demo_notice"]
    assert "AI voice conversation is disabled" in data["public_demo_notice"]
    assert data["voice_enabled"] is False
    assert "not private" in data["ui"]["consent_p2"]
    assert "private" not in data["ui"]["page_title"]


def test_public_preview_ai_voice_notice_is_available_in_telugu(client, monkeypatch):
    monkeypatch.setenv("MINDMITRA_PUBLIC_DEMO", "1")
    data = client.get("/api/ui?lang=te").get_json()
    assert "AI వాయిస్ సంభాషణ నిలిపివేయబడింది" in data["public_demo_notice"]


def test_public_preview_warning_is_off_by_default(client, monkeypatch):
    monkeypatch.delenv("MINDMITRA_PUBLIC_DEMO", raising=False)
    response = client.get("/api/ui?lang=en")
    assert response.get_json()["public_demo_notice"] == ""


def test_score_and_level_do_not_depend_on_language(client):
    base = {"uid": "u", "age": 21, "answers": [2] * 8 + [0], "selfharm": False,
            "context": {"weeks": 6, "sleep": "poor", "support": "none", "trigger": "study"}}
    en = client.post("/api/assess", json={**base, "lang": "en"}).get_json()
    te = client.post("/api/assess", json={**base, "lang": "te"}).get_json()
    assert (en["score"], en["level"], en["crisis"]) == (te["score"], te["level"], te["crisis"])
    assert en["label"] != te["label"] and TELUGU.search(te["label"])


def test_older_track_scoring_works_in_telugu(client):
    body = {"uid": "o", "age": 70, "answers": [0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1], "context": {}, "lang": "te"}
    d = client.post("/api/assess", json=body).get_json()
    assert d["score"] == 15 and d["level"] == 2 and TELUGU.search(d["advice"])


def test_result_text_endpoint(client):
    d = client.get("/api/result_text?lang=te&track=adult&level=2&trigger=study&crisis=0").get_json()
    assert TELUGU.search(d["label"]) and d["crisis_text"] != "" and len(d["tips"]) == 4
    assert client.get("/api/result_text?lang=en&track=adult&level=9").status_code == 400
