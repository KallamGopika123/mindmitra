"""Age-adaptive depression screening and support chatbot (backend).
Screening and support only, not a diagnosis. Run: pip install flask && python app.py
"""
import json, sqlite3, time
from flask import Flask, request, jsonify

app = Flask(__name__, static_folder="static", static_url_path="")
DB = "screening.db"

PHQ_OPTS = ["Not at all", "A few days", "More than half the days", "Almost every day"]
# Official PHQ-9 wording, kept for the report. Users see the plain-language version (PHQ_ITEMS).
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
PHQ_ITEMS = [
    "Not enjoying or not being interested in things you usually like",
    "Feeling sad, low or hopeless",
    "Trouble sleeping, or sleeping too much",
    "Feeling tired or having no energy",
    "Not wanting to eat, or eating too much",
    "Feeling bad about yourself, like a failure, or feeling you let your family down",
    "Trouble focusing, for example when reading or watching TV",
    "Moving or talking very slowly, or feeling so restless that you cannot sit still",
    "Thinking you would be better off dead, or thinking about hurting yourself",
]
PHQ_PROMPT = "In the last 2 weeks, how often did this bother you?"
# GDS-15: (plain question, answer that scores 1)
GDS_ITEMS = [
    ("Are you mostly satisfied with your life?", "No"),
    ("Have you stopped doing many of the things you used to do or enjoy?", "Yes"),
    ("Do you feel that your life is empty?", "Yes"),
    ("Do you often get bored?", "Yes"),
    ("Are you in a good mood most of the time?", "No"),
    ("Are you afraid that something bad will happen to you?", "Yes"),
    ("Do you feel happy most of the time?", "No"),
    ("Do you often feel helpless?", "Yes"),
    ("Do you prefer to stay at home instead of going out and trying new things?", "Yes"),
    ("Do you feel that you forget things more than most people?", "Yes"),
    ("Do you think it is wonderful to be alive now?", "No"),
    ("Do you feel worthless the way you are now?", "Yes"),
    ("Do you feel full of energy?", "No"),
    ("Do you feel that your situation is hopeless?", "Yes"),
    ("Do you think that most people are better off than you?", "Yes"),
]
GDS_PROMPT = "Think about how you have felt in the past week."

LEVEL_NAMES = ["Minimal", "Mild", "Moderate", "Severe"]   # clinical names, for reports and counselors
LEVELS = ["Few signs of low mood", "Some signs of low mood", "Many signs of low mood", "Strong signs of low mood"]
ADVICE = [
    "Keep doing the things that help you feel well.",
    "Try the steps below, and check in again after 2 weeks.",
    "Try the steps below, and think about talking to a counselor or doctor.",
    "Please talk to a doctor or counselor soon. Tell someone you trust how you feel.",
]
TRACK_TIPS = {
    "teen": ["Go to bed and wake up at the same time every day.", "Talk to a parent, teacher or friend you trust.", "Move your body for 20 minutes a day, like walking or playing."],
    "adult": ["Do one small thing you enjoy each day.", "Eat and sleep at regular times.", "Go for a 10-minute walk every day."],
    "older": ["Call or meet a friend or family member this week.", "Keep a daily routine with some light activity.", "Tell your doctor about any aches or memory worries."],
}
TRIGGER_TIPS = {
    "study": "Study for 25 minutes, then take a short break.",
    "work": "Choose a time to stop work each day, and keep one evening free each week.",
    "money": "Write down your main costs, and ask someone you trust to go over them with you.",
    "relationship": "Choose one person you trust and tell them how you feel.",
    "family": "Pick a calm time to share your worries with a family member.",
    "loss": "Grief takes time. Think about joining a support group or talking to a counselor.",
    "health": "Tell your doctor how you feel, not only about your body.",
}
# Verify the helpline numbers again before every demo.
CRISIS = ("If you are thinking about hurting yourself, please get help now. "
          "In India, call Tele-MANAS on 14416 (or 1800-89-14416). "
          "If you are in danger right now, call 112 or go to the nearest hospital.")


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
                       items=[q for q, _ in GDS_ITEMS], prompt=GDS_PROMPT)
    return jsonify(track=t, inst="phq", options=PHQ_OPTS, items=PHQ_ITEMS,
                   prompt=PHQ_PROMPT)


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
    return jsonify(score=score, level=level, label=LEVELS[level], level_name=LEVEL_NAMES[level], advice=ADVICE[level],
                   tips=tips, crisis=crisis, crisis_text=CRISIS if (crisis or level >= 2) else "",
                   risk_points=pts, history=hist, counselor=level >= 2)


@app.get("/")
def index():
    return app.send_static_file("index.html")


if __name__ == "__main__":
    app.run(debug=True)
