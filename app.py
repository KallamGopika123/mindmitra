"""MindMitra backend: age-adaptive screening and support. Screening only, not a diagnosis.
Run: pip install -r requirements.txt && python app.py
All user-facing text lives in data/en.json and data/te.json (one file per language).
"""
import json, os, sqlite3, time
from urllib.parse import urlsplit
from dotenv import load_dotenv
from flask import Flask, request, jsonify

from modules import age_assurance
from modules import auth
from modules import observability
from modules import reminders
from modules import voice_chat
from modules.safety import scan

BASE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE, ".env"))
app = Flask(__name__, static_folder="static", static_url_path="")
observability.configure_structured_logging(app.logger)
voice_chat.reload_shared_backends()
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("MINDMITRA_ENV", "").strip().lower() == "production"
    or os.environ.get("MINDMITRA_FORCE_HTTPS") == "1"
)
_env_age_verifier = age_assurance.build_age_assurance_verifier_from_env()
if _env_age_verifier is not None:
    app.extensions["mindmitra_age_assurance_verifier"] = _env_age_verifier
DB = os.environ.get("MINDMITRA_DB", os.path.join(BASE, "screening.db"))


@app.after_request
def _security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), geolocation=(), payment=(), microphone=(self)",
    )
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' https://api.openai.com; media-src 'self' blob: mediastream:; "
        "img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'",
    )
    if request.is_secure or os.environ.get("MINDMITRA_FORCE_HTTPS") == "1":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
    if request.path.startswith("/api/voice") or request.path == "/api/assess":
        response.headers["Cache-Control"] = "no-store"
    return response


def validate_production_config():
    """Return a list of production configuration warnings/errors without exposing secrets."""
    issues = []
    if app.debug:
        issues.append("Flask debug mode must be disabled in production.")
    if os.environ.get("MINDMITRA_WEB_VOICE_ENABLED") == "1":
        origins = [o.strip() for o in os.environ.get("MINDMITRA_ALLOWED_ORIGINS", "").split(",") if o.strip()]
        if not origins:
            issues.append("MINDMITRA_ALLOWED_ORIGINS must be set when voice is enabled.")
        for origin in origins:
            parsed = urlsplit(origin)
            if parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
                issues.append("Non-localhost MINDMITRA_ALLOWED_ORIGINS entries must use https://.")
        if not callable(app.extensions.get("mindmitra_age_assurance_verifier")):
            issues.append("No server-side age-assurance verifier is configured.")
    return issues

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
    if not isinstance(c, dict):
        return 0
    try:
        weeks = int(c.get("weeks", 0))
    except (TypeError, ValueError):
        weeks = 0
    return sum([
        weeks >= 4,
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
    status = voice_chat.voice_status(
        age_verifier_installed=callable(app.extensions.get("mindmitra_age_assurance_verifier")),
        origins_configured=bool(os.environ.get("MINDMITRA_ALLOWED_ORIGINS", "").strip()),
    )
    return jsonify(
        lang=lang,
        ui=ui,
        context=L["context"],
        crisis=L["crisis"],
        public_demo_notice=PUBLIC_DEMO_NOTICES[lang] if public_demo else "",
        voice_enabled=(status["live_available"] and not public_demo),
        voice_preview_available=status["preview_enabled"],
        voice_mode=("mock_preview" if public_demo and status["preview_enabled"] else status["mode"]),
        voice_provider=status["provider"],
        voice_model=status["model"],
        voice_reason=status["reason"],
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


def _resolve_owner_uid(body_uid):
    """Bind history/delete/assess to authenticated user when logged in or auth is required.

    Returns (uid, error_response_or_none). Never allows an authenticated user to act on
    another user's ``uid``.
    """
    session_token = request.cookies.get(auth.SESSION_COOKIE_NAME, "")
    authed_uid = auth.get_session_user(DB, session_token) if session_token else None
    if authed_uid:
        return authed_uid, None
    if auth.auth_required():
        return None, (jsonify(error="authentication_required"), 401)
    return str(body_uid or "")[:64], None


@app.post("/api/auth/register")
def auth_register():
    if not voice_chat.rate_limiter.allow(f"auth:{request.remote_addr or 'unknown'}", 10):
        return jsonify(error="rate_limited"), 429
    d = request.get_json(silent=True) or {}
    if not isinstance(d, dict):
        return jsonify(error="invalid_input"), 400
    user_id, err = auth.register_user(DB, d.get("email", ""), d.get("password", ""))
    if err:
        code = 409 if err == "account_exists" else 400
        return jsonify(error=err), code
    token, expires_at = auth.create_session(DB, user_id)
    resp = jsonify(ok=True, user_id=user_id, expires_at=int(expires_at))
    resp.set_cookie(
        auth.SESSION_COOKIE_NAME,
        token,
        httponly=True,
        samesite="Lax",
        secure=bool(app.config["SESSION_COOKIE_SECURE"]),
        max_age=auth.session_ttl_seconds(),
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp, 201


@app.post("/api/auth/login")
def auth_login():
    if not voice_chat.rate_limiter.allow(f"auth:{request.remote_addr or 'unknown'}", 10):
        return jsonify(error="rate_limited"), 429
    d = request.get_json(silent=True) or {}
    if not isinstance(d, dict):
        return jsonify(error="invalid_input"), 400
    user_id = auth.authenticate_user(DB, d.get("email", ""), d.get("password", ""))
    if not user_id:
        return jsonify(error="invalid_credentials"), 401
    token, expires_at = auth.create_session(DB, user_id)
    resp = jsonify(ok=True, user_id=user_id, expires_at=int(expires_at))
    resp.set_cookie(
        auth.SESSION_COOKIE_NAME,
        token,
        httponly=True,
        samesite="Lax",
        secure=bool(app.config["SESSION_COOKIE_SECURE"]),
        max_age=auth.session_ttl_seconds(),
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/auth/logout")
def auth_logout():
    token = request.cookies.get(auth.SESSION_COOKIE_NAME, "")
    if token:
        auth.destroy_session(DB, token)
    resp = jsonify(ok=True)
    resp.delete_cookie(auth.SESSION_COOKIE_NAME)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/api/auth/me")
def auth_me():
    token = request.cookies.get(auth.SESSION_COOKIE_NAME, "")
    user_id = auth.get_session_user(DB, token) if token else None
    if not user_id:
        return jsonify(authenticated=False), 401
    resp = jsonify(authenticated=True, user_id=user_id)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/assess")
def assess():
    d = request.get_json(force=True, silent=True)
    if not isinstance(d, dict):
        return jsonify(error="Invalid input."), 400
    try:
        raw_age = d["age"]
        assert not isinstance(raw_age, bool)
        age = int(raw_age)
        assert 5 <= age <= 120
        track = track_for(age)
        raw_ans = d["answers"]
        assert isinstance(raw_ans, list) and all(not isinstance(a, bool) for a in raw_ans)
        ans = [int(a) for a in raw_ans]
        ctx = d.get("context", {})
        assert isinstance(ctx, dict)
        uid, auth_err = _resolve_owner_uid(d.get("uid", ""))
        if auth_err is not None:
            return auth_err
        if not uid:
            raise ValueError("Missing uid")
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
    """Earlier check-ins of one user, bound to session when authenticated or auth is required."""
    raw_uid = (request.get_json(force=True, silent=True) or {}).get("uid", "")
    uid, auth_err = _resolve_owner_uid(raw_uid)
    if auth_err is not None:
        return auth_err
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
    """Let a user erase everything saved under their own ID (enforces session ownership)."""
    raw_uid = (request.get_json(force=True, silent=True) or {}).get("uid", "")
    uid, auth_err = _resolve_owner_uid(raw_uid)
    if auth_err is not None:
        return auth_err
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


@app.get("/api/voice/status")
def voice_service_status():
    """Return non-sensitive voice engine status without exposing secrets."""
    status = voice_chat.voice_status(
        age_verifier_installed=callable(app.extensions.get("mindmitra_age_assurance_verifier")),
        origins_configured=bool(os.environ.get("MINDMITRA_ALLOWED_ORIGINS", "").strip()),
    )
    return jsonify(status)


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


@app.post("/api/voice-consent/revoke")
def revoke_browser_voice_consent():
    """Revoke explicit voice consent and immediately invalidate any unused capability token."""
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_session_invalid"), 400
    revoked = voice_chat.revoke_result_consent(DB, data.get("token"))
    return jsonify(ok=True, revoked=revoked)


@app.post("/api/voice/realtime-token")
def issue_realtime_client_secret():
    """Mint a short-lived OpenAI Realtime ephemeral credential for browser WebRTC."""
    if not voice_chat.is_available():
        return jsonify(error="voice_unavailable"), 403
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="voice_consent_required"), 400
    if data.get("consent") is not True:
        return jsonify(error="voice_consent_required"), 400
    client_ip = request.remote_addr or "unknown"
    safety_texts = {code: tr(code)["crisis"] for code in LANGUAGES}
    payload, status_code = voice_chat.create_realtime_credentials(
        DB, data.get("token"), client_ip, safety_texts
    )
    return jsonify(payload), status_code


@app.post("/api/voice/monitor/start")
def start_realtime_monitoring():
    """Attach server-side sideband monitoring to an active WebRTC call_id (fail-closed)."""
    if not voice_chat.is_available():
        return jsonify(error="voice_unavailable", action="stop"), 403
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin", action="stop"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_session_invalid", action="stop"), 400
    payload, status_code = voice_chat.start_session_monitoring(
        data.get("session_id"), data.get("monitor_nonce"), data.get("call_id")
    )
    return jsonify(payload), status_code


@app.post("/api/voice/monitor/status")
def realtime_monitoring_status():
    """Return current safety-monitoring state for an active session (no transcripts)."""
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_session_invalid"), 400
    payload, status_code = voice_chat.get_monitor_status(
        data.get("session_id"), data.get("monitor_nonce")
    )
    return jsonify(payload), status_code


@app.post("/api/voice/monitor/check")
def realtime_monitoring_check():
    """Defense-in-depth safety scan of a transient transcript snippet (never stored)."""
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_session_invalid"), 400
    payload, status_code = voice_chat.check_transcript_safety(
        data.get("session_id"),
        data.get("monitor_nonce"),
        data.get("text", ""),
        data.get("role", "user"),
    )
    return jsonify(payload), status_code


@app.post("/api/voice/monitor/stop")
def stop_realtime_monitoring():
    """Gracefully terminate server-side monitoring for a voice session."""
    if not _voice_origin_allowed():
        return jsonify(error="invalid_origin"), 403
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="voice_session_invalid"), 400
    payload, status_code = voice_chat.stop_session_monitoring(
        data.get("session_id"), data.get("monitor_nonce")
    )
    return jsonify(payload), status_code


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
        observability.emit_alert("db_readiness_failed", severity="error")
        return jsonify(status="not_ready"), 503
    finally:
        if con is not None:
            con.close()
    rl_ok = voice_chat.rate_limiter.ping()
    mon_ok = voice_chat.monitor_registry._store.ping() if voice_chat.monitor_registry._store else True
    if not (rl_ok and mon_ok):
        observability.emit_alert("shared_state_readiness_failed", severity="error")
        return jsonify(status="not_ready", shared_state="unavailable"), 503
    return jsonify(
        status="ready",
        uptime_seconds=observability.uptime_seconds(),
        rate_limiter=voice_chat.rate_limiter.backend_name,
    )


if __name__ == "__main__":
    host = os.environ.get("MINDMITRA_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        port = int(os.environ.get("MINDMITRA_PORT", "5000"))
    except ValueError:
        port = 5000
    app.run(host=host, port=port, debug=False)
