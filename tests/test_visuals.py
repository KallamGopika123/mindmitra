"""The result-page meter is drawn from the chart settings the server sends. These tests keep the two in step."""
import pytest
import app as m


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "DB", str(tmp_path / "t.db"))
    return m.app.test_client()


def post(client, age, answers):
    return client.post("/api/assess", json={"uid": "v", "age": age, "answers": answers, "lang": "en", "context": {}}).get_json()


def test_meter_settings_for_phq_and_gds(client):
    p = post(client, 21, [0] * 9)["chart"]
    g = post(client, 70, [0] * 15)["chart"]
    assert (p["max"], p["cuts"], p["levels"]) == (27, [5, 10, 15], [0, 1, 2, 3])
    assert (g["max"], g["cuts"], g["levels"]) == (15, [5], [0, 2])


@pytest.mark.parametrize("age", [21, 70])
def test_one_more_band_than_cutoffs_and_scores_stay_in_range(client, age):
    n = 9 if age < 60 else 15
    c = post(client, age, [0] * n)["chart"]
    assert len(c["levels"]) == len(c["cuts"]) + 1 and c["levels"] == sorted(c["levels"])
    assert all(0 < x <= c["max"] for x in c["cuts"])


def test_every_band_has_a_label_in_both_languages():
    for code in m.LANGUAGES:
        ui = m.tr(code)["ui"]
        for lv in range(4):
            assert ui[f"band_{lv}"].strip()


def test_context_answers_used_by_the_factor_panel_exist_in_both_languages():
    risky = {"weeks": "6", "sleep": "poor", "support": "none", "function": "struggling", "substance": "yes", "history": "yes"}
    for code in m.LANGUAGES:
        fields = {f["id"]: [o["v"] for o in f["options"]] for f in m.tr(code)["context"]}
        for fid, value in risky.items():
            assert value in fields[fid], (code, fid)
