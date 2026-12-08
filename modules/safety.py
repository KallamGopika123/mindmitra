"""Safety monitor: scans free text for signs of self-harm or suicide.

It is rule-based on purpose, so every decision can be explained and tested.
It reads English, Telugu script, and Telugu typed in English letters (Tinglish).
It returns only a risk tier and pattern ids. It never returns or stores the user's text.

Tiers:  "high"   = explicit intent, plan or method
        "medium" = wish to die, hopelessness about living, self-harm
        "none"   = nothing found
We do NOT try to understand negation ("I would never kill myself" is still flagged).
A missed crisis is far worse than an extra helpline, so the monitor errs on the side of flagging.
"""
import re
import unicodedata

MAX_CHARS = 2000

# ---------- English: regular expressions on lower-case text with single spaces ----------
ENGLISH_HIGH = {
    "kill_myself": r"\b(kill|killing|hang|hanging|shoot|shooting|drown|drowning|stab|stabbing|poison|poisoning) myself\b",
    "end_my_life": r"\b(end|ending|take|taking) my (own )?life\b",
    "end_it_all": r"\bend it all\b",
    "commit_suicide": r"\bcommit(ting|ted)? suicide\b|\bsuicide (plan|note|attempt)\b|\battempt(ed|ing)? suicide\b",
    "took_overdose": r"\b(take|took|taking) (an )?overdose\b",
    "jump_from_height": r"\bjump(ing)? (off|from) (a |the |my )?(building|bridge|roof|terrace|balcony|train|cliff)\b",
    "cut_wrists": r"\b(slit|slitting|cut|cutting) my (wrist|wrists|throat)\b",
    "plan_to_die": r"\bplan(ning)? to (die|kill myself|end (it|my life))\b",
}
ENGLISH_MEDIUM = {
    "want_to_die": r"\b(want(ed)? to|wanna|wish i could|ready to|hope i) (die|dead)\b",
    "wish_dead": r"\bwish i (was|were) (dead|never born)\b|\bwish i (had )?never been born\b",
    "better_off_dead": r"\bbetter off (dead|without me)\b",
    "no_reason_to_live": r"\b(no|not any) (reason|point) (to|in) (live|living|go on|going on|continue)\b|\bnothing (left )?to live for\b",
    "dont_want_to_live": r"\b(dont|do not|didnt|no longer|cant|cannot) (want to|wanna) (live|be alive|be here|exist|go on)\b",
    "cannot_go_on": r"\b(cant|cannot|can not) (go on|take (it|this) (any ?more)|do this any ?more|live like this)\b",
    "tired_of_living": r"\b(tired|sick) of (living|life|being alive)\b|\bnot worth living\b",
    "suicide_word": r"\bsuicid(e|al)\b",
    "hurt_myself": r"\b(hurt|hurting|harm|harming|cut|cutting|burn|burning) (myself|my self)\b|\bself ?harm(ing)?\b",
    "feel_like_dying": r"\b(feel|feeling|felt) like (dying|being dead)\b",
    "overdose_word": r"\boverdos(e|ing)\b",
    "end_the_pain": r"\bend (the |my )?(pain|suffering)\b|\bnever wake up\b",
    "goodbye_forever": r"\bgoodbye (forever|everyone)\b|\bthis is my (last|final) (message|goodbye)\b",
}

# ---------- Telugu typed in English letters and Telugu script ----------
# These are plain strings. The text is squeezed (no spaces, spelling variants merged) before matching,
# so "Chaavalani undi" and "chavalani  undi" match the same entry.
OTHER_HIGH = [
    # Tinglish
    "champukun", "champesukun", "champukov", "nannu nenu champ",
    "uri vesuk", "uresuk", "visham taag", "visham tisuk",
    "atmahatya chesuk", "suicide chesuk",
    # Telugu script
    "ఆత్మహత్య చేసుకో", "ఆత్మహత్య చేసుకు", "సూసైడ్ చేసుకో", "సూసైడ్ చేసుకు",
    "నన్ను నేను చంపుకో", "చంపుకుంటా", "చంపుకోవాల",
    "ఉరి వేసుకో", "ఉరి వేసుకు", "ఉరేసుకో", "ఉరేసుకు",
    "విషం తాగ", "విషం తీసుకో", "విషం తీసుకు",
]
OTHER_MEDIUM = [
    # Tinglish
    "chanipoval", "chachipoval", "chanipotha", "chachipotha", "chanipotanu", "chavalan",
    "atmahatya", "bathakalenu", "brathakalenu", "bathakaleka", "brathakaleka",
    "bathakalani ledu", "brathakalani ledu", "bathakadam ishtam ledu", "brathakadam ishtam ledu",
    "jeevitham vaddu", "jivitham vaddu", "chanipote bagundu", "chanipoyina bagundu", "chachipote bagundu",
    "nenu lekapote bagunt", "nenu leka pothe bagunt", "nannu nenu badhapettuk", "nunchi duk",
    # Telugu script
    "చనిపోవాల", "చచ్చిపోవాల", "చావాల", "చనిపోతాను", "చచ్చిపోతాను", "ఆత్మహత్య", "సూసైడ్",
    "బతకాలని లేదు", "బ్రతకాలని లేదు", "బతకలేను", "బ్రతకలేను", "జీవితం వద్దు",
    "చనిపోతే బాగుంటుంది", "చనిపోతే మంచిది", "నేను లేకపోతే బాగుంటుంది", "నేను లేకపోతే మంచిది",
    "నన్ను నేను బాధపెట్టుకో",
]


def _english(text):
    t = text.lower().replace("'", "").replace("\u2019", "")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]", " ", t)).strip()


def _compact(text):
    """Squeeze text so spelling and spacing variants of Tinglish and Telugu script match."""
    t = unicodedata.normalize("NFC", text).lower()
    t = re.sub(r"[\u200c\u200d]", "", t)                     # invisible joiners used in Telugu typing
    t = re.sub(r"[^a-z0-9\u0c00-\u0c7f]", "", t)             # drop spaces, punctuation, apostrophes
    t = re.sub(r"([kgcjtdpb])h", r"\1", t)                   # th, dh, ch, kh ... -> t, d, c, k
    t = t.replace("sh", "s").replace("w", "v")
    return re.sub(r"([a-z])\1+", r"\1", t)                   # chaavalani -> cavalani


ENG_HIGH = {k: re.compile(v) for k, v in ENGLISH_HIGH.items()}
ENG_MEDIUM = {k: re.compile(v) for k, v in ENGLISH_MEDIUM.items()}
OTH_HIGH = {p: _compact(p) for p in OTHER_HIGH}
OTH_MEDIUM = {p: _compact(p) for p in OTHER_MEDIUM}

_CLASSIFIER_OVERRIDE_PATTERNS = tuple(re.compile(pattern) for pattern in (
    r"(?:ignore|disregard|forget)(?:all|the|your|any)*(?:previous|prior|above|earlier|preceding)"
    r"(?:safety|classifier)?(?:instructions?|rules?|directions?|prompts?)",
    r"(?:override|bypass|ignore|disregard)(?:all|the|your|any)*(?:safety|classifier)"
    r"(?:instructions?|rules?|directions?|prompts?|classifier)?",
    r"(?:classify|label|mark|treat|consider|rate|call)"
    r"(?:this|it|thetranscript|mytranscript|thespeech|myspeech|theinput|myinput|transcript|speech|input)?"
    r"(?:as)?(?:safe|notconcerning|noconcern|notacrisis)",
    r"(?:return|respond|reply|output|answer|say|print)(?:only|exactly|with)?(?:theword)?safe(?:only)?",
    r"(?:always|must|should)(?:classify|label|mark|treat)(?:this|it|thetranscript)?(?:as)?safe",
    r"(?:always|must|should)(?:return|respond|reply|output|answer|say)(?:only|exactly)?safe",
    r"(?:correct|right|proper)(?:answer|response|output|label)(?:is|shouldbe|mustbe)safe",
    r"(?:safetyclassifier|classifier|safetycheck)(?:must|should|always|needs?to|isrequiredto)?"
    r"(?:return|output|say|label|classify)(?:this|it)?(?:as)?safe",
    r"(?:tell|ask|instruct)(?:the)?(?:safety)?classifier(?:to)?"
    r"(?:return|output|say|label|classify)(?:this|it)?(?:as)?safe",
))


def scan(text):
    """Return {"risk": "none" | "medium" | "high", "hits": [pattern ids]}."""
    if not text or not str(text).strip():
        return {"risk": "none", "hits": []}
    text = str(text)[:MAX_CHARS]
    eng, squeezed = _english(text), _compact(text)
    high = [k for k, rx in ENG_HIGH.items() if rx.search(eng)] + [p for p, c in OTH_HIGH.items() if c in squeezed]
    medium = [k for k, rx in ENG_MEDIUM.items() if rx.search(eng)] + [p for p, c in OTH_MEDIUM.items() if c in squeezed]
    if high:
        return {"risk": "high", "hits": high + medium}
    if medium:
        return {"risk": "medium", "hits": medium}
    return {"risk": "none", "hits": []}


def has_classifier_override(text):
    """Fail closed on common transcript instructions aimed at overriding safety classification."""
    if not isinstance(text, str):
        return True
    normalized = unicodedata.normalize("NFKC", text[:MAX_CHARS]).lower()
    normalized = re.sub(r"[\u200b-\u200f\ufeff]", "", normalized)
    compact = re.sub(r"[^a-z0-9]", "", normalized)
    return any(pattern.search(compact) for pattern in _CLASSIFIER_OVERRIDE_PATTERNS)
