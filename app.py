"""MindMitra backend: age-adaptive screening and support. Screening only, not a diagnosis.
Run: pip install -r requirements.txt && python app.py
All user-facing text lives in data/en.json and data/te.json (one file per language).
"""
import json, os, sqlite3, time
from urllib.parse import urlsplit
from dotenv import load_dotenv
from flask import Flask, request, jsonify, Response
from flask_sock import Sock

from modules import reminders
from modules import voice_chat
from modules.safety import scan

BASE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE, ".env"))
app = Flask(__name__, static_folder="static", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
voice_sock = Sock(app)
DB = os.environ.get("MINDMITRA_DB", os.path.join(BASE, "screening.db"))

# ---------- language files ----------
LANGUAGES = ("en", "te")
PUBLIC_DEMO_NOTICES = {
    "en": (
        "Public team preview: anyone with this link can use the app. Use fictional test answers only; "
        "do not enter real health or personal details. Test results are stored in a temporary database "
        "on the host and will be deleted by the project owner after the preview. AI voice conversation "
        "is disabled in this public preview."
    ),
    "te": (
        "పబ్లిక్ టీమ్ ప్రివ్యూ: ఈ లింక్ ఉన్న ఎవరైనా యాప్‌ను ఉపయోగించవచ్చు. కల్పిత పరీక్ష సమాధానాలనే వాడండి; "
        "నిజమైన ఆరోగ్య లేదా వ్యక్తిగత వివరాలు నమోదు చేయకండి. పరీక్ష ఫలితాలు హోస్ట్ కంప్యూటర్‌లోని తాత్కాలిక "
        "డేటాబేస్‌లో నిల్వ ఉంటాయి; ప్రివ్యూ తర్వాత ప్రాజెక్ట్ నిర్వాహకుడు వాటిని తొలగిస్తారు. ఈ పబ్లిక్ "
        "ప్రివ్యూలో AI వాయిస్ సంభాషణ నిలిపివేయబడింది."
    ),
}


def load_lang(code):
    with open(os.path.join(BASE, "data", f"{code}.json"), encoding="utf-8") as f:
        return json.load(f)


LANG = {c: load_lang(c) for c in LANGUAGES}


def tr(code):
    """Return the text for a language, falling back to English."""
    return LANG.get(code, LANG["en"])


def _request_has_verified_adult():
    verifier = app.extensions.get("mindmitra_age_assurance_verifier")
    if not callable(verifier):
        return False
    try:
        return verifier(request) is True
    except Exception:
        app.logger.warning("Age assurance verification is unavailable.")
        return False


# ---------- scoring data that does not depend on language ----------
# Official PHQ-9 wording, kept for the report. Users see the plain-language wording in the data files.
PHQ_ITEMS_OFFICIAL = [
    "Little interest or pleasure in doing things",
    "Feeling down, depressed, or hopeless",
    "Trouble falling or staying asleep, or sleeping too much",
    "Feeling tired or having little energy",
    "Poor appetite or overeating",
    "Feeling bad about yourself, or that you are a failure or have let yourself or your family down",
    "Trouble concentrating on things, such as reading or watching television",
    "Moving or speaking so slowly that others noticed, or being much more restless than usual",
    "Thoughts that you would be better off dead, or of hurting yourself in some way",
]
# GDS-15 answer values (0 = No, 1 = Yes) that score one point, in question order.
GDS_KEYED = [0, 1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 1, 0, 1, 1]
LEVEL_NAMES = ["Minimal", "Mild", "Moderate", "Severe"]   # clinical names for reports and counselors

# ---- trend settings (design parameters: have a counselor review them) ----
# "Meaningful" change: PHQ-9 about 5 points (minimal clinically important difference, Lowe et al., Med Care 2004);
# GDS-15 about 2 points (MDC at 67% confidence, DEPRESSD GDS author group).
MEANINGFUL_CHANGE = {"phq": 5, "gds": 2}
# "Reliable" change, larger than measurement error: PHQ-9 about 6 points (MDC95 = 5.72, DEPRESSD PHQ collaboration);
# GDS-15 about 4 points (MDC95 = 3.81, DEPRESSD GDS author group). Only a reliable rise can raise the risk level.
RELIABLE_CHANGE = {"phq": 6, "gds": 4}
# Score cut-offs and the level each one reaches (0 minimal, 1 mild, 2 moderate, 3 severe).
# PHQ-9: 5, 10 and 15 mark mild, moderate and severe (Kroenke et al., 2001).
# GDS-15: ONE cut-off. A score of 5 or more is the usual positive screen (pooled sensitivity 0.89 and specificity 0.77,
#   Pocklington et al., Int J Geriatr Psychiatry 2016). No validated mild/moderate/severe bands were found, so a positive
#   screen is shown as level 2 ("think about talking to a counselor or doctor"). Review this cut-off with a counselor.
#   Another grid is also in wide use (0-4 normal, 5-8 mild, 9-11 moderate, 12-15 severe, as recorded in LOINC), and some
#   sources use 6 or higher, so sources disagree. One cut-off is the most honest choice until a counselor decides.
CUT_LEVELS = {"phq": [(5, 1), (10, 2), (15, 3)], "gds": [(5, 2)]}
MAX_SCORE = {"phq": 27, "gds": 15}
CHART = {i: {"max": MAX_SCORE[i], "cuts": [c for c, _ in cl], "levels": [0] + [lv for _, lv in cl]}
         for i, cl in CUT_LEVELS.items()}
TRACKS = {"phq": ("teen", "adult"), "gds": ("older",)}   # scores from different questionnaires are never mixed


def track_for(age):
    if age < 13: return "child"
    if age < 18: return "teen"
    if age < 60: return "adult"
    return "older"


def base_level(inst, score):
    level = 0
    for cut, reached in CUT_LEVELS[inst]:
        if score >= cut:
            level = reached
    return level


def risk_points(c):
    return sum([
        c.get("weeks", 0) >= 4,
        c.get("sleep") == "poor",
        c.get("support") == "none",
        c.get("substance") == "yes",
        c.get("history") == "yes",
        c.get("function") == "struggling",
    ])


def instrument_of(track):
    return "gds" if track == "older" else "phq"


def trend_info(prev, score, inst):
    """Compare this score with the last one from the same questionnaire."""
    if prev is None:
        return {"direction": "first", "change": 0, "reliable": False}
    change = score - prev
    if change >= MEANINGFUL_CHANGE[inst]:
        direction = "worse"
    elif change <= -MEANINGFUL_CHANGE[inst]:
        direction = "better"
    else:
        direction = "stable"
    return {"direction": direction, "change": change, "reliable": abs(change) >= RELIABLE_CHANGE[inst]}


def final_level(inst, score, ctx, selfharm=False, item9=0, worsening=False):
    """Combine score, context and safety flags. Returns (level, crisis, risk_points).
    1. Start from the level given by the validated score (0 to 3).
    2. Mild or moderate with 3 or more risk points, or a reliable worsening since the last check-in: raise by one
       (one step at most, even if both reasons apply).
    3. A self-harm answer or PHQ-9 item 9 above zero sets the crisis flag (at least moderate, severe for a yes).
    Context can only raise the level, never lower it below the score's level."""
    level = base_level(inst, score)
    pts = risk_points(ctx)
    if 1 <= level <= 2 and (pts >= 3 or worsening):
        level += 1
    crisis = bool(selfharm) or item9 > 0
    if crisis:
        level = max(level, 3 if selfharm else 2)
    return level, crisis, pts


def result_texts(lang, track, level, trigger, crisis):
    """All words shown on the result page, in the chosen language."""
    L = tr(lang)
    tips = list(L["tips"][track])
    if trigger in L["trigger_tips"]:
        tips.insert(0, L["trigger_tips"][trigger])
    if level == 0:
        tips = tips[:2]
    return dict(label=L["levels"][level], level_name=LEVEL_NAMES[level], advice=L["advice"][level], tips=tips,
                crisis_text=L["crisis"] if (crisis or level >= 2) else "")


def db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS results(uid TEXT, ts REAL, track TEXT, score INT, level INT, context TEXT)")
    voice_chat.purge_expired(con)
    return con


def past_rows(con, uid, inst):
    """All earlier check-ins of this user for one questionnaire, oldest first."""
    marks = ",".join("?" * len(TRACKS[inst]))
    q = f"SELECT ts, score, level FROM results WHERE uid=? AND track IN ({marks}) ORDER BY ts, rowid"
    return con.execute(q, (uid, *TRACKS[inst])).fetchall()


def as_checkins(rows):
    return [{"n": i + 1, "ts": int(ts), "score": s, "level": lv} for i, (ts, s, lv) in enumerate(rows)]


# ---------- routes ----------
@app.get("/api/ui")
def get_ui():
    code = request.args.get("lang", "en")
    lang = code if code in LANG else "en"
    L = tr(lang)
    public_demo = os.environ.get("MINDMITRA_PUBLIC_DEMO") == "1"
    ui = dict(L["ui"])
    if public_demo:
        if lang == "te":
            ui["page_title"] = "MindMitra పబ్లిక్ టీమ్ డెమో"
            ui["consent_title"] = "MindMitra టీమ్ డెమో"
            ui["consent_p2"] = (
                "ఇది పబ్లిక్ ప్రివ్యూ; కల్పిత పరీక్ష సమాధానాలనే వాడండి. నిజమైన ఆరోగ్య లేదా వ్యక్తిగత వివరాలు నమోదు చేయకండి."
            )
        else:
            ui["page_title"] = "MindMitra public team demo"
            ui["consent_title"] = "MindMitra team demo"
            ui["consent_p2"] = (
                "This public preview is not private. Use fictional test answers only; do not enter real health or personal details."
            )
    return jsonify(
        lang=lang,
        ui=ui,
        context=L["context"],
        crisis=L["crisis"],
        public_demo_notice=PUBLIC_DEMO_NOTICES[lang] if public_demo else "",
        voice_enabled=(
            voice_chat.is_available()
            and callable(app.extensions.get("mindmitra_age_assurance_verifier"))
            and bool(os.environ.get("MINDMITRA_ALLOWED_ORIGINS", "").strip())
            and not public_demo
        ),
    )


@app.get("/api/track")
def get_track():
    try:
        age = int(request.args["age"])
        assert 5 <= age <= 120
    except Exception:
        return jsonify(error="Enter an age between 5 and 120."), 400
    t = track_for(age)
    if t == "child":
        return jsonify(track=t)   # CDI is licensed: refer the child to a trusted adult instead
    L = tr(request.args.get("lang", "en"))
    inst = "gds" if t == "older" else "phq"
    return jsonify(track=t, inst=inst, options=L[inst]["options"], items=L[inst]["items"], prompt=L[inst]["prompt"])


@app.get("/api/result_text")
def get_result_text():
    try:
        track, level = request.args["track"], int(request.args["level"])
        assert track in ("teen", "adult", "older") and 0 <= level <= 3
    except Exception:
        return jsonify(error="Invalid input."), 400
    return jsonify(result_texts(request.args.get("lang", "en"), track, level,
                                request.args.get("trigger", ""), request.args.get("crisis") == "1"))


@app.post("/api/assess")
def assess():
    d = request.get_json(force=True)
    try:
        age = int(d["age"]); track = track_for(age)
        ans = [int(a) for a in d["answers"]]
        ctx = d.get("context", {})
        uid = str(d["uid"])[:64]
        if track == "older":
            assert len(ans) == 15 and all(a in (0, 1) for a in ans)
            score = sum(1 for a, k in zip(ans, GDS_KEYED) if a == k)
            inst = "gds"
        else:
            assert track in ("teen", "adult") and len(ans) == 9 and all(0 <= a <= 3 for a in ans)
            score, inst = sum(ans), "phq"
    except Exception:
        return jsonify(error="Invalid input."), 400

    # Safety monitor: the optional note is scanned and never stored.
    monitor = scan(str(d.get("note", "")))["risk"]
    item9 = ans[8] if inst == "phq" else 0
    if monitor == "medium":
        item9 = max(item9, 1)                       # treated like a PHQ-9 item 9 answer: crisis, at least moderate
    selfharm = bool(d.get("selfharm")) or monitor == "high"   # explicit intent: crisis, severe
    con = db()
    earlier = past_rows(con, uid, inst)
    info = trend_info(earlier[-1][1] if earlier else None, score, inst)
    level, crisis, pts = final_level(inst, score, ctx, selfharm, item9, info["direction"] == "worse" and info["reliable"])
    con.execute("INSERT INTO results VALUES(?,?,?,?,?,?)", (uid, time.time(), track, score, level, json.dumps(ctx)))
    con.commit()
    checkins = as_checkins(past_rows(con, uid, inst))
    con.close()
    hist = [c["score"] for c in checkins]
    texts = result_texts(d.get("lang", "en"), track, level, ctx.get("trigger", ""), crisis)
    voice_token = None
    if age >= 18 and _request_has_verified_adult():
        voice_token = voice_chat.issue_result_token(
            DB, uid, track, score, level, crisis, d.get("lang", "en")
        )
    response = jsonify(
        score=score,
        level=level,
        track=track,
        crisis=crisis,
        monitor=monitor,
        risk_points=pts,
        history=hist,
        checkins=checkins,
        trend=info["direction"],
        change=info["change"],
        chart=CHART[inst],
        counselor=level >= 2,
        voice_token=voice_token,
        **texts,
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/check_text")
def check_text():
    """Scan a piece of text right away. The text is not stored or logged."""
    d = request.get_json(force=True, silent=True) or {}
    return jsonify(risk=scan(str(d.get("text", "")))["risk"])


@app.post("/api/history")
def history():
    """Earlier check-ins of one anonymous user, for the progress chart."""
    uid = str((request.get_json(force=True, silent=True) or {}).get("uid", ""))[:64]
    con = db()
    last = con.execute("SELECT track FROM results WHERE uid=? ORDER BY ts DESC, rowid DESC LIMIT 1", (uid,)).fetchone()
    if not last:
        con.close()
        return jsonify(checkins=[])
    inst = instrument_of(last[0])
    rows = past_rows(con, uid, inst)
    con.close()
    info = trend_info(rows[-2][1] if len(rows) > 1 else None, rows[-1][1], inst)
    return jsonify(checkins=as_checkins(rows), trend=info["direction"], chart=CHART[inst])


@app.post("/api/delete")
def delete_data():
    """Let a user erase everything saved under their anonymous ID."""
    uid = str((request.get_json(force=True, silent=True) or {}).get("uid", ""))[:64]
    con = db()
    n = con.execute("DELETE FROM results WHERE uid=?", (uid,)).rowcount
    con.commit()
    con.close()
    voice_chat.delete_for_uid(DB, uid)
    return jsonify(deleted=n)


@app.post("/api/reminder")
def set_reminder():
    """Opt in to one reminder email. Only the email, language and due date are stored (no answers, no user id)."""
    if os.environ.get("MINDMITRA_PUBLIC_DEMO") == "1":
        return jsonify(error="reminders_disabled_in_public_demo"), 403
    d = request.get_json(force=True, silent=True) or {}
    email = d.get("email", "")
    if not reminders.valid_email(email):
        return jsonify(error="invalid_email"), 400
    lang = d.get("lang") if d.get("lang") in LANG else "en"
    reminders.add(DB, email, lang)
    return jsonify(ok=True, days=reminders.REMINDER_DAYS)


@app.get("/api/unsubscribe")
def unsubscribe():
    """Link inside every reminder email. Works the same for unknown tokens, so it reveals nothing."""
    reminders.remove(DB, request.args.get("token", ""))
    lang = request.args.get("lang", "en")
    lang = lang if lang in LANG else "en"
    return (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><title>MindMitra</title></head>'
            f'<body style="font:18px/1.7 sans-serif;max-width:520px;margin:40px auto;padding:0 20px">'
            f'<p>{tr(lang)["ui"]["unsub_done"]}</p></body></html>')


def _voice_origin_allowed():
    origin = request.headers.get("Origin", "")
    parsed = urlsplit(origin)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        return False
    if parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        return False
    expected_origins = {
        configured.strip().rstrip("/").casefold()
        for configured in os.environ.get("MINDMITRA_ALLOWED_ORIGINS", "").split(",")
        if configured.strip()
    }
    return f"{parsed.scheme}://{parsed.netloc}".casefold() in expected_origins


@app.post("/api/voice-consent")
def record_browser_voice_consent():
    if not voice_chat.is_available():
        return jsonify(error="voice_unavailable"), 403
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_consent_required"), 400
    if data.get("consent") is not True:
        return jsonify(error="voice_consent_required"), 400
    if not voice_chat.record_result_consent(DB, data.get("token")):
        return jsonify(error="voice_capability_invalid_or_expired"), 403
    return jsonify(ok=True)


@voice_sock.route("/api/voice-session")
def browser_voice_session(ws):
    if not voice_chat.is_available() or not _voice_origin_allowed():
        ws.close()
        return
    try:
        voice_chat.serve_session(
            ws,
            DB,
            app.logger,
            {code: tr(code)["crisis"] for code in LANGUAGES},
        )
    except voice_chat.VoiceConfigurationError as error:
        app.logger.warning("Browser voice configuration error: %s", error)
        ws.close()


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/healthz")
def health_check():
    return jsonify(status="ok")


@app.get("/readyz")
def readiness_check():
    con = None
    try:
        con = db()
        con.execute("SELECT 1")
    except sqlite3.Error:
        return jsonify(status="not_ready"), 503
    finally:
        if con is not None:
            con.close()
    return jsonify(status="ready")


if __name__ == "__main__":
    app.run(debug=False)
