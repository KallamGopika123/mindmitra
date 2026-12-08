"""Tests for opt-in email reminders: storage, privacy, sending, unsubscribe, and the API."""
import re
import sqlite3
import pytest
import app as m
import send_reminders
from modules import reminders as r

DAY = 86400
TELUGU = re.compile(r"[\u0C00-\u0C7F]")


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "t.db")


# ---------- email check ----------
@pytest.mark.parametrize("email,ok", [
    ("a@b.com", True), ("first.last@college.edu.in", True), (" a@b.co ", True),
    ("", False), ("abc", False), ("a@b", False), ("a b@c.com", False), ("@b.com", False), (None, False), (123, False),
    ("x" * 250 + "@b.com", False)])
def test_valid_email(email, ok):
    assert r.valid_email(email) is ok


# ---------- storage ----------
def test_reminder_is_not_due_until_14_days_later(path):
    r.add(path, "a@b.com", "en", now=1000)
    assert r.due(path, now=1000 + 13 * DAY) == []
    assert [x[1] for x in r.due(path, now=1000 + 14 * DAY)] == ["a@b.com"]


def test_same_email_twice_keeps_one_reminder_and_replaces_the_token(path):
    t1 = r.add(path, "a@b.com", "en", now=0)
    t2 = r.add(path, "A@B.com ", "te", now=5 * DAY)           # different capitals and spaces: same address
    rows = r.due(path, now=100 * DAY)
    assert len(rows) == 1 and rows[0][2] == "te" and t1 != t2
    assert r.remove(path, t1) is False and r.remove(path, t2) is True


def test_remove_unknown_token_is_harmless(path):
    assert r.remove(path, "nope") is False


def test_table_holds_no_user_id_and_no_answers(path):
    r.add(path, "a@b.com", "en")
    cols = [c[1] for c in sqlite3.connect(path).execute("PRAGMA table_info(reminders)")]
    assert cols == ["token", "email", "lang", "due_ts"]


# ---------- message ----------
def test_english_message_has_link_unsubscribe_and_helpline():
    msg = r.build_message(m.tr("en"), "a@b.com", "TOK", "en", "http://x.test/", "MindMitra <n@x.test>")
    body = msg.get_content()
    assert msg["To"] == "a@b.com" and "check-in" in msg["Subject"]
    assert "http://x.test" in body and "/api/unsubscribe?token=TOK&lang=en" in body and "14416" in body and "112" in body
    assert "{" not in body


def test_telugu_message_is_in_telugu():
    msg = r.build_message(m.tr("te"), "a@b.com", "TOK", "te", "http://x.test", "n@x.test")
    assert TELUGU.search(msg["Subject"]) and TELUGU.search(msg.get_content()) and "14416" in msg.get_content()


def test_message_contains_no_answers_or_scores():
    body = r.build_message(m.tr("en"), "a@b.com", "TOK", "en", "http://x.test", "n@x.test").get_content().lower()
    assert "score" not in body and "depress" not in body


# ---------- sending ----------
def test_send_due_sends_then_deletes(path):
    r.add(path, "a@b.com", "en", now=0)
    r.add(path, "c@d.com", "te", now=0)
    r.add(path, "late@d.com", "en", now=50 * DAY)             # not due yet
    sent = []
    res = r.send_due(path, sent.append, m.tr, "http://x.test", "n@x.test", now=20 * DAY)
    assert res == {"sent": 2, "failed": 0} and sorted(x["To"] for x in sent) == ["a@b.com", "c@d.com"]
    assert r.due(path, now=20 * DAY) == []                                # deleted after sending
    assert r.due(path, now=60 * DAY) == []                                # added on day 50, so not due before day 64
    assert [x[1] for x in r.due(path, now=70 * DAY)] == ["late@d.com"]    # the later one is still waiting


def test_failed_send_is_kept_for_the_next_run_and_others_still_go(path):
    r.add(path, "bad@b.com", "en", now=0)
    r.add(path, "ok@b.com", "en", now=0)

    def flaky(msg):
        if msg["To"] == "bad@b.com":
            raise OSError("mail server down")
    res = r.send_due(path, flaky, m.tr, "http://x.test", "n@x.test", now=20 * DAY)
    assert res == {"sent": 1, "failed": 1}
    assert [x[1] for x in r.due(path, now=20 * DAY)] == ["bad@b.com"]


def test_console_sender_writes_a_text_file(tmp_path):
    send = r.console_sender(str(tmp_path / "outbox"))
    send(r.build_message(m.tr("en"), "a@b.com", "TOK", "en", "http://x.test", "n@x.test"))
    files = list((tmp_path / "outbox").iterdir())
    assert len(files) == 1 and "To: a@b.com" in files[0].read_text(encoding="utf-8")


def test_smtp_sender_needs_settings_and_uses_them(monkeypatch):
    with pytest.raises(RuntimeError):
        r.smtp_sender({})
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout): calls.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): calls.append(("tls",))
        def login(self, u, p): calls.append(("login", u))
        def send_message(self, msg): calls.append(("send", msg["To"]))
    monkeypatch.setattr(r.smtplib, "SMTP", FakeSMTP)
    send = r.smtp_sender({"SMTP_HOST": "smtp.test", "SMTP_PORT": "2525", "SMTP_USER": "u", "SMTP_PASSWORD": "p"})
    send(r.build_message(m.tr("en"), "a@b.com", "TOK", "en", "http://x.test", "n@x.test"))
    assert calls == [("connect", "smtp.test", 2525), ("tls",), ("login", "u"), ("send", "a@b.com")]


# ---------- API and the daily script ----------
@pytest.fixture
def client(path, monkeypatch):
    monkeypatch.setattr(m, "DB", path)
    return m.app.test_client()


def test_reminder_api_saves_and_rejects(client, path):
    ok = client.post("/api/reminder", json={"email": "a@b.com", "lang": "te"})
    assert ok.status_code == 200 and ok.get_json() == {"ok": True, "days": 14}
    assert client.post("/api/reminder", json={"email": "not-an-email"}).status_code == 400
    assert client.post("/api/reminder", json={}).status_code == 400
    assert [x[2] for x in r.due(path, now=9e12)] == ["te"]


def test_reminders_are_disabled_in_public_demo(client, monkeypatch, path):
    monkeypatch.setenv("MINDMITRA_PUBLIC_DEMO", "1")
    response = client.post("/api/reminder", json={"email": "a@b.com"})
    assert response.status_code == 403
    assert response.get_json() == {"error": "reminders_disabled_in_public_demo"}
    assert r.due(path, now=9e12) == []


def test_unknown_language_falls_back_to_english(client, path):
    client.post("/api/reminder", json={"email": "a@b.com", "lang": "xx"})
    assert r.due(path, now=9e12)[0][2] == "en"


def test_unsubscribe_link_removes_the_reminder(client, path):
    client.post("/api/reminder", json={"email": "a@b.com"})
    token = r.due(path, now=9e12)[0][0]
    page = client.get(f"/api/unsubscribe?token={token}&lang=te")
    assert page.status_code == 200 and TELUGU.search(page.get_data(as_text=True))
    assert r.due(path, now=9e12) == []


def test_unsubscribe_with_unknown_token_does_not_fail(client):
    assert client.get("/api/unsubscribe?token=nope&lang=zz").status_code == 200


def test_saving_a_reminder_does_not_touch_results(client, path):
    client.post("/api/reminder", json={"email": "a@b.com"})
    tables = [t[0] for t in sqlite3.connect(path).execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert tables == ["reminders"]


def test_daily_script_in_console_mode_writes_the_email(client, path, tmp_path, monkeypatch):
    client.post("/api/reminder", json={"email": "a@b.com", "lang": "en"})
    monkeypatch.setenv("MINDMITRA_MAIL_MODE", "console")
    monkeypatch.setenv("MINDMITRA_OUTBOX", str(tmp_path / "out"))
    assert send_reminders.main([]) == {"sent": 0, "failed": 0}                       # nothing is due today
    assert send_reminders.main(["--pretend-days", "14"]) == {"sent": 1, "failed": 0}  # due after 14 days
    assert len(list((tmp_path / "out").iterdir())) == 1
    assert send_reminders.main(["--pretend-days", "30"]) == {"sent": 0, "failed": 0}  # sent once only
