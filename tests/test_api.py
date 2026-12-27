import pytest
import app as m


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "DB", str(tmp_path / "test.db"))   # use a temporary database
    return m.app.test_client()


def test_child_age_gets_referral_track(client):
    assert client.get("/api/track?age=10").get_json()["track"] == "child"


def test_invalid_age_is_rejected(client):
    assert client.get("/api/track?age=abc").status_code == 400


def test_adult_assessment_returns_level_and_saves_history(client):
    body = {"uid": "t1", "age": 21, "answers": [1] * 8 + [0], "selfharm": False,
            "context": {"weeks": 1, "sleep": "ok", "support": "yes", "trigger": "study"}}
    r = client.post("/api/assess", json=body).get_json()
    assert r["score"] == 8 and r["level_name"] == "Mild"
    assert r["label"] == "Some signs of low mood" and r["crisis"] is False
    assert client.post("/api/assess", json=body).get_json()["history"] == [8, 8]


def test_bad_answers_are_rejected(client):
    body = {"uid": "t1", "age": 21, "answers": [1, 2], "context": {}}
    assert client.post("/api/assess", json=body).status_code == 400


def test_malformed_context_and_edge_inputs_return_400(client):
    assert client.post("/api/assess", data="{bad", content_type="application/json").status_code == 400
    assert client.post("/api/assess", json=[]).status_code == 400
    assert client.post("/api/assess", json={"uid": "t1", "age": 21, "answers": [0] * 9, "context": "bad"}).status_code == 400
    assert client.post("/api/assess", json={"uid": "t1", "age": True, "answers": [0] * 9, "context": {}}).status_code == 400
    assert client.post("/api/assess", json={"uid": "t1", "age": 200, "answers": [0] * 9, "context": {}}).status_code == 400
    assert client.post("/api/assess", json={"uid": "t1", "age": 21, "answers": [0] * 9, "context": {"weeks": "not-a-num"}}).status_code == 200
