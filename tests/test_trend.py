"""Tests for progress tracking: trend direction, the worsening rule, history, and chart settings."""
import pytest
import app as m


# ---------- trend_info ----------
def test_first_checkin_has_no_trend():
    assert m.trend_info(None, 7, "phq") == {"direction": "first", "change": 0, "reliable": False}


@pytest.mark.parametrize("prev,now,direction,reliable", [
    (10, 14, "stable", False), (10, 15, "worse", False), (10, 16, "worse", True),
    (10, 6, "stable", False), (10, 5, "better", False), (10, 4, "better", True), (8, 8, "stable", False)])
def test_phq_trend_steps(prev, now, direction, reliable):
    r = m.trend_info(prev, now, "phq")
    assert (r["direction"], r["reliable"], r["change"]) == (direction, reliable, now - prev)


@pytest.mark.parametrize("prev,now,direction,reliable", [
    (5, 6, "stable", False), (5, 7, "worse", False), (5, 9, "worse", True), (9, 7, "better", False), (9, 5, "better", True)])
def test_gds_trend_steps(prev, now, direction, reliable):
    r = m.trend_info(prev, now, "gds")
    assert (r["direction"], r["reliable"]) == (direction, reliable)


# ---------- the worsening rule in final_level ----------
CTX0 = {"weeks": 1, "sleep": "ok", "support": "yes"}                         # 0 risk points
CTX3 = {"weeks": 6, "sleep": "poor", "support": "none"}                      # 3 risk points


def test_worsening_raises_mild_and_moderate_by_one():
    assert m.final_level("phq", 7, CTX0, worsening=True)[0] == 2
    assert m.final_level("phq", 12, CTX0, worsening=True)[0] == 3


def test_worsening_does_not_raise_minimal_or_severe():
    assert m.final_level("phq", 2, CTX0, worsening=True)[0] == 0
    assert m.final_level("phq", 20, CTX0, worsening=True)[0] == 3


def test_two_reasons_still_raise_only_one_step():
    assert m.final_level("phq", 7, CTX3, worsening=True)[0] == 2


def test_worsening_never_lowers_any_level():
    for inst, top in (("phq", 27), ("gds", 15)):
        for s in range(top + 1):
            for w in (False, True):
                assert m.final_level(inst, s, CTX0, worsening=w)[0] >= m.base_level(inst, s)


# ---------- settings stay in sync ----------
def test_chart_bands_match_scoring_cutoffs():
    for inst, info in m.CHART.items():
        assert info["max"] == {"phq": 27, "gds": 15}[inst]
        edges = [0] + info["cuts"]
        for k, lv in enumerate(info["levels"]):              # every band starts at the level it is coloured for
            assert m.base_level(inst, edges[k]) == lv
        for c in info["cuts"]:                               # and the cut-off itself is where the level changes
            assert m.base_level(inst, c) != m.base_level(inst, c - 1)
        assert len(info["levels"]) == len(info["cuts"]) + 1


def test_instrument_of_and_tracks():
    assert [m.instrument_of(t) for t in ("teen", "adult", "older")] == ["phq", "phq", "gds"]
    assert set(m.TRACKS["phq"]) == {"teen", "adult"} and m.TRACKS["gds"] == ("older",)


# ---------- through the API ----------
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "DB", str(tmp_path / "t.db"))
    return m.app.test_client()


def phq(n):
    """Nine answers that add up to n (item 9 stays 0 so no crisis is triggered)."""
    ans = [0] * 9
    for i in range(n):
        ans[i % 8] += 1
    return ans


def check(client, n, uid="u1", age=21):
    body = {"uid": uid, "age": age, "answers": phq(n), "selfharm": False, "lang": "en",
            "context": {"weeks": 1, "sleep": "ok", "support": "yes", "trigger": "study"}}
    return client.post("/api/assess", json=body).get_json()


def test_first_checkin_response(client):
    r = check(client, 4)
    assert r["trend"] == "first" and r["history"] == [4] and len(r["checkins"]) == 1
    assert r["chart"] == {"max": 27, "cuts": [5, 10, 15], "levels": [0, 1, 2, 3]} and r["checkins"][0]["n"] == 1


def test_reliable_rise_raises_the_level_and_is_saved_in_history(client):
    check(client, 0)
    r = check(client, 8)                      # +8 points: reliable, base level is mild (1)
    assert r["trend"] == "worse" and r["level"] == 2
    assert [c["score"] for c in r["checkins"]] == [0, 8] and r["history"] == [0, 8]


def test_meaningful_but_not_reliable_rise_does_not_raise_the_level(client):
    check(client, 3)
    r = check(client, 8)                      # +5: worse, but not reliable
    assert r["trend"] == "worse" and r["level"] == 1


def test_small_change_is_stable(client):
    check(client, 6)
    r = check(client, 9)
    assert r["trend"] == "stable" and r["level"] == 1


def test_improvement_is_reported(client):
    check(client, 12)
    r = check(client, 4)
    assert r["trend"] == "better" and r["level"] == 0


def test_different_users_have_separate_histories(client):
    check(client, 4, uid="a")
    r = check(client, 4, uid="b")
    assert r["trend"] == "first" and len(r["checkins"]) == 1


def test_older_track_history_is_kept_apart_from_phq(client):
    check(client, 10)                         # adult PHQ-9 history for this user
    keyed = m.GDS_KEYED
    answers = lambda n: [k if i < n else 1 - k for i, k in enumerate(keyed)]
    body = {"uid": "u1", "age": 70, "answers": answers(0), "context": {}, "lang": "en"}
    first = client.post("/api/assess", json=body).get_json()
    assert first["trend"] == "first" and first["chart"] == {"max": 15, "cuts": [5], "levels": [0, 2]}
    second = client.post("/api/assess", json={**body, "answers": answers(5)}).get_json()
    assert second["score"] == 5 and second["trend"] == "worse" and second["level"] == 3   # positive screen (2), raised one step by a reliable +5
    assert [c["score"] for c in second["checkins"]] == [0, 5]
