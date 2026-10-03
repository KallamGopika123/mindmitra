"""Age-adaptive depression screening and support chatbot (backend).
Screening and support only, not a diagnosis. Run: pip install flask && python app.py
"""
import json, sqlite3, time
from flask import Flask, request, jsonify

app = Flask(__name__, static_folder="static", static_url_path="")
DB = "screening.db"

PHQ_OPTS = ["Not at all", "Several days", "More than half the days", "Nearly every day"]
PHQ_ITEMS = [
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
# GDS-15: (question, answer that scores 1)
GDS_ITEMS = [
    ("Are you basically satisfied with your life?", "No"),
    ("Have you dropped many of your activities and interests?", "Yes"),
    ("Do you feel that your life is empty?", "Yes"),
    ("Do you often get bored?", "Yes"),
    ("Are you in good spirits most of the time?", "No"),
    ("Are you afraid that something bad is going to happen to you?", "Yes"),
    ("Do you feel happy most of the time?", "No"),
    ("Do you often feel helpless?", "Yes"),
    ("Do you prefer to stay at home rather than going out and doing new things?", "Yes"),
    ("Do you feel you have more problems with memory than most?", "Yes"),
    ("Do you think it is wonderful to be alive now?", "No"),
    ("Do you feel pretty worthless the way you are now?", "Yes"),
    ("Do you feel full of energy?", "No"),
    ("Do you feel that your situation is hopeless?", "Yes"),
    ("Do you think that most people are better off than you are?", "Yes"),
]

LEVELS = ["Minimal", "Mild", "Moderate", "Severe"]
ADVICE = [
    "Your answers show few symptoms. Keep up the routines that help you.",
    "Your answers suggest mild symptoms. Try the steps below and check in again in 2 weeks.",
    "Your answers suggest moderate symptoms. Follow the plan below and consider talking to a counselor or doctor.",
    "Your answers suggest severe symptoms. Please contact a doctor or mental health professional soon and tell someone you trust.",
]
TRACK_TIPS = {
    "teen": ["Keep a fixed sleep and wake time.", "Talk to a parent, teacher or friend you trust.", "Get 20 minutes of movement or play every day."],
    "adult": ["Plan one small enjoyable activity each day.", "Keep regular sleep and meal times.", "Take a 10-minute walk daily."],
    "older": ["Call or meet a friend or family member this week.", "Keep a daily routine with light activity.", "Share any aches or memory worries with your doctor."],
}
TRIGGER_TIPS = {
    "study": "Split study into 25-minute blocks with short breaks.",
    "work": "Set a firm stop time for work and protect one evening a week.",
    "money": "Write down your main expenses and ask a trusted person to review them with you.",
    "relationship": "Pick one person you trust and tell them how you have been feeling.",
    "family": "Choose one calm moment to share your worries with a family member.",
    "loss": "Grief takes time. Consider a support group or a counselor.",
    "health": "Tell your doctor about your mood along with your physical symptoms.",
}
CRISIS = "In India, call Tele-MANAS 14416 (verify the current number). If you are in immediate danger, call 112 or go to the nearest hospital."


def track_for(age):
    if age < 13: return "child"
    if age < 18: return "teen"
    if age < 60: return "adult"
    return "older"


def base_level(inst, score):
    cuts = (5, 10, 15) if inst == "phq" else (5, 9, 12)
    return sum(score >= c for c in cuts)


def risk_points(c):
    return sum([
        c.get("weeks", 0) >= 4,
        c.get("sleep") == "poor",
        c.get("support") == "none",
        c.get("substance") == "yes",
        c.get("history") == "yes",
        c.get("function") == "struggling",
    ])


def final_level(inst, score, ctx, selfharm=False, item9=0):
    """Combine score, context and safety flags. Returns (level, crisis, risk_points).

    Rules:
    1. Start from the level given by the validated score (0 to 3).
    2. If the level is mild or moderate and there are 3 or more risk points, raise it by one.
    3. A self-harm answer or PHQ-9 item 9 above zero sets the crisis flag.
       Crisis makes the level at least moderate, or severe if the user answered yes to the safety question.
    Context can only raise the level, never lower it below the score's level.
    """
    level = base_level(inst, score)
    pts = risk_points(ctx)
    if 1 <= level <= 2 and pts >= 3:
        level += 1
    crisis = bool(selfharm) or item9 > 0
    if crisis:
        level = max(level, 3 if selfharm else 2)
    return level, crisis, pts


def db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS results(uid TEXT, ts REAL, track TEXT, score INT, level INT, context TEXT)")
    return con


@app.get("/api/track")
def get_track():
    try:
        age = int(request.args["age"])
        assert 5 <= age <= 120
    except Exception:
        return jsonify(error="Enter an age between 5 and 120."), 400
    t = track_for(age)
    if t == "child":
        # CDI is a licensed instrument: use it only with permission and a guardian.
        return jsonify(track=t)
    if t == "older":
        return jsonify(track=t, inst="gds", options=["No", "Yes"],
                       items=[q for q, _ in GDS_ITEMS], prompt="Think about how you have felt over the past week.")
    return jsonify(track=t, inst="phq", options=PHQ_OPTS, items=PHQ_ITEMS,
                   prompt="Over the last 2 weeks, how often have you been bothered by:")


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
            score = sum(1 for a, (_, k) in zip(ans, GDS_ITEMS) if a == (1 if k == "Yes" else 0))
            inst = "gds"
        else:
            assert track in ("teen", "adult") and len(ans) == 9 and all(0 <= a <= 3 for a in ans)
            score, inst = sum(ans), "phq"
    except Exception:
        return jsonify(error="Invalid input."), 400

    item9 = ans[8] if inst == "phq" else 0
    level, crisis, pts = final_level(inst, score, ctx, d.get("selfharm"), item9)

    tips = list(TRACK_TIPS[track])
    if ctx.get("trigger") in TRIGGER_TIPS:
        tips.insert(0, TRIGGER_TIPS[ctx["trigger"]])
    if level == 0:
        tips = tips[:2]

    con = db()
    con.execute("INSERT INTO results VALUES(?,?,?,?,?,?)", (uid, time.time(), track, score, level, json.dumps(ctx)))
    con.commit()
    hist = [r[0] for r in con.execute("SELECT score FROM results WHERE uid=? ORDER BY ts", (uid,))]
    con.close()
    return jsonify(score=score, level=level, label=LEVELS[level], advice=ADVICE[level],
                   tips=tips, crisis=crisis, crisis_text=CRISIS if (crisis or level >= 2) else "",
                   risk_points=pts, history=hist, counselor=level >= 2)


@app.get("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    app.run(debug=True)
