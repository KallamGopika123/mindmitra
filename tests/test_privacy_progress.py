"""Tests for the two privacy and progress buttons: see my earlier scores, and delete my saved scores."""
import sqlite3
import pytest
import app as m
from modules import reminders


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "DB", str(tmp_path / "t.db"))
    return m.app.test_client()


def phq(n):
    a = [0] * 9
    for i in range(n):
        a[i % 8] += 1
    return a


def check(client, n, uid="u1", age=21):
    return client.post("/api/assess", json={"uid": uid, "age": age, "answers": phq(n), "lang": "en",
                                            "context": {"weeks": 1, "sleep": "ok", "support": "yes"}}).get_json()


def history(client, uid="u1"):
    return client.post("/api/history", json={"uid": uid}).get_json()


def test_history_is_empty_for_a_new_or_missing_user(client):
    assert history(client, "nobody") == {"checkins": []}
    assert client.post("/api/history", json={}).get_json() == {"checkins": []}


def test_history_returns_the_saved_scores_trend_and_chart_settings(client):
    check(client, 2); check(client, 12)
    d = history(client)
    assert [c["score"] for c in d["checkins"]] == [2, 12] and [c["n"] for c in d["checkins"]] == [1, 2]
    assert d["trend"] == "worse" and d["chart"]["max"] == 27 and d["chart"]["cuts"] == [5, 10, 15]


def test_history_single_checkin_has_trend_first(client):
    check(client, 4)
    assert history(client)["trend"] == "first"


def test_history_follows_the_latest_questionnaire(client):
    check(client, 10)                                                    # PHQ-9 adult
    older = {"uid": "u1", "age": 70, "answers": [0] * 15, "context": {}, "lang": "en"}
    client.post("/api/assess", json=older)
    d = history(client)
    assert d["chart"]["max"] == 15 and len(d["checkins"]) == 1           # GDS-15 history only


def test_delete_removes_only_that_users_scores(client):
    check(client, 4, "a"); check(client, 6, "a"); check(client, 5, "b")
    assert client.post("/api/delete", json={"uid": "a"}).get_json() == {"deleted": 2}
    assert history(client, "a") == {"checkins": []}
    assert len(history(client, "b")["checkins"]) == 1


def test_delete_without_an_id_deletes_nothing(client):
    check(client, 4, "a")
    assert client.post("/api/delete", json={}).get_json() == {"deleted": 0}
    assert len(history(client, "a")["checkins"]) == 1


def test_a_new_checkin_after_delete_starts_a_fresh_history(client):
    check(client, 9); client.post("/api/delete", json={"uid": "u1"})
    r = check(client, 3)
    assert r["trend"] == "first" and r["history"] == [3]


def test_delete_leaves_reminders_alone_because_they_are_not_linked(client):
    client.post("/api/reminder", json={"email": "a@b.com"})
    check(client, 4)
    client.post("/api/delete", json={"uid": "u1"})
    assert len(reminders.due(m.DB, now=9e12)) == 1                       # unsubscribe link is the way to stop it
    tables = {t[0] for t in sqlite3.connect(m.DB).execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == {"results", "reminders", "web_voice_capabilities"}
