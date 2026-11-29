"""Transcript -> tasks: splitter, categories, people, durations, tone, priority."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from . import lexicon as L
from . import timeparse as tp
from .models import T, ISO_FMT
from .stress import score_stress

_VERB_ALT = "|".join(sorted(L.VERBS, key=len, reverse=True))

_ABBR = [
    (re.compile(r"\b([ap])\.m\.?", re.I), r"\1m"),
    (re.compile(r"\b(dr|mr|mrs|ms|prof|st)\.\s*", re.I), r"\1 "),
    (re.compile(r"\be\.g\.", re.I), "eg"),
    (re.compile(r"\bi\.e\.", re.I), "ie"),
]
_SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+|\s*\n+\s*")
_CLAUSE_SPLITS = [
    re.compile(r",?\s+and then\s+", re.I),
    re.compile(r",\s*then\s+|\s+then\s+|\s+after that\s+", re.I),
    re.compile(r"\s+also\s+|,?\s+plus\s+", re.I),
    re.compile(rf"\s+and\s+(?=(?:{_VERB_ALT})\b)", re.I),
    re.compile(rf",\s*(?:and\s+)?(?=(?:{_VERB_ALT})\b)", re.I),
    re.compile(r",\s+(?=i(?:['’](?:m|ll|ve|d))?\s)", re.I),
    re.compile(r",?\s+and\s+(?=i(?:['’](?:m|ll|ve|d))?\s+(?:need|have|want|must|should|got|gotta|gonna|will|'ll|'m|am)\b)", re.I),
    re.compile(r",\s+(?=(?:dentist|doctor|gp|meeting|appointment|standup|lecture|interview|wait\s+actually|actually)\b)", re.I),
]
_LEAD = re.compile(
    r"^(?:(?:okay|ok|right|so|well|um+|uh+|oh|and|also|then|actually|plus|firstly|first|finally|"
    r"next|lastly|anyway|please|just|quickly|yeah|alright)\b[,\s]*)+", re.I)
_ADV = r"(?:(?:still|also|really|just|definitely|probably|actually)\s+)*"
_INTENT = re.compile(
    rf"^(?:(?:i|we|you)(?:'ll|'d|'ve|'m|’ll|’d|’ve|’m| will| would| have| am)?\s+{_ADV}"
    rf"(?:need to|have to|has to|got to|gotta|must|should|want to|wanna|ought to|going to|"
    rf"gonna|planning to|supposed to)|(?:i|we)(?:'ll|’ll| will)|don'?t forget to|remember to|"
    rf"need to|gotta|gonna|let me|let's)\s+", re.I)
_TAIL = re.compile(
    r"[\s,;-]*(?:\(?\b(?:urgent(?:ly)?|asap|immediately|right now|please|too)\b\)?[\s,!.;]*)+$",
    re.I)
_DEADLINE_WORDS = re.compile(r"\b(due|deadline)\b", re.I)


def normalise(transcript: str) -> str:
    t = transcript.replace("\r", "\n")
    for rx, rep in _ABBR:
        t = rx.sub(rep, t)
    return t.strip()


def _split_clauses(sentence: str) -> List[str]:
    parts = [sentence]
    for rx in _CLAUSE_SPLITS:
        nxt: List[str] = []
        for p in parts:
            nxt.extend(x for x in rx.split(p) if x and x.strip())
        parts = nxt
    return parts


def _clean(clause: str) -> Tuple[str, bool]:
    """Strip fillers and intent phrases; return (text, had_intent)."""
    c = clause.strip()
    intent = False
    for _ in range(4):
        c2 = _LEAD.sub("", c).strip()
        m = _INTENT.match(c2)
        if m:
            c2 = c2[m.end():].strip()
            intent = True
        if c2 == c:
            break
        c = c2
    return c, intent


_NOISE_PHRASES = re.compile(
    r"^(?:"
    r"thank(?:s|\s+you)(?:\s+(?:so\s+much|very\s+much|a\s+lot|for\s+.*))?|"
    r"(?:hi|hey|hello)(?:\s+there)?|"
    r"(?:all\s+right|alright|okay|ok)?[\s,]*(?:let'?s\s+go|here\s+we\s+go)|"
    r"(?:have\s+a\s+look|check\s+this(?:\s+out)?|look\s+at\s+(?:this|that)|see\s+basically.*)|"
    r"(?:you(?:'re|\s+are)\s+joking|i\s+can'?t\s+lie|something\s+like\s+that|never\s+mind)|"
    r"(?:wait|hang\s+on|hold\s+on)[\s,.!?]*|"
    r"see\s+you\s+in\s+the\s+next\s+video.*"
    r")$",
    re.I,
)
_DANGLING_END = re.compile(r"\b(?:to|and|or|but|so|because|the|a|an|my|your|our|for|with|that|which|i|we)\s*$", re.I)


def _is_task(text: str, intent: bool) -> bool:
    if not text or not re.search(r"[A-Za-z]", text):
        return False
    stripped = text.strip(" .!?,;:-")
    if _NOISE_PHRASES.match(stripped):
        return False
    words = re.findall(r"[a-z']+", stripped.lower())
    if not words:
        return False
    # Reject 1-word non-action stubs or dangling cut-off fragments when there's no event/deadline
    if len(words) == 1 and not L.EVENT_NOUNS.search(text):
        return False
    if intent and len(words) >= 2:
        return True
    if any(w in L.VERBS for w in words[:5]):
        return True
    if L.EVENT_NOUNS.search(text) or _DEADLINE_WORDS.search(text):
        return True
    return False


def _tidy(text: str) -> str:
    t = _TAIL.sub("", text.strip())
    t = re.sub(r"\s+", " ", t).strip(" ,;.!?-")
    # Strip trailing cut-off prepositions/articles from interrupted speech (only if >=4 words)
    if len(t.split()) >= 4:
        t = _DANGLING_END.sub("", t).strip(" ,;.!?-")
    if not t:
        t = text.strip(" ,;.!?-")
    t = t[:1].upper() + t[1:]
    return t[:200]


def extract_who(text: str) -> Optional[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z'’.-]*", text)
    names: List[str] = []
    for i, tok in enumerate(tokens):
        low = tok.lower().strip(".")
        if low in L.TITLES and i + 1 < len(tokens) and tokens[i + 1][:1].isupper():
            nm = f"{tok.strip('.').capitalize()} {tokens[i + 1]}"
            if nm not in names:
                names.append(nm)
            continue
        if i == 0 or not tok[:1].isupper() or low in L.NOT_NAMES or low in L.TITLES:
            continue
        if i >= 1 and tokens[i - 1].lower().strip(".") in L.TITLES:
            continue
        prev = tokens[i - 1].lower()
        prev2 = tokens[i - 2].lower() if i >= 2 else ""
        # Capitalised word right after a person trigger, or in "Sarah and Maya".
        if prev in L.NAME_TRIGGERS or (prev in ("and", "&") and prev2 and tokens[i - 2][:1].isupper()
                                       and tokens[i - 2].lower() not in L.NOT_NAMES):
            if low in tp.WD or low in tp.MONTHS:
                continue
            if tok not in names:
                names.append(tok)
    if names:
        return " and ".join(names[:3])
    for tok in tokens:
        if tok.lower() in L.ROLES:
            return tok.capitalize()
    return None


def categorise(text: str) -> str:
    for cat, rx in L.CATEGORY_RULES:
        if rx.search(text):
            return cat
    return "personal"


def tone_of(raw: str) -> str:
    if L.TONE_PANIC.search(raw):
        return "panicked"
    if L.TONE_URGENT.search(raw):
        return "urgent"
    if L.TONE_OVERWHELMED.search(raw):
        return "overwhelmed"
    return "calm"


def default_duration(text: str) -> int:
    explicit = tp.parse_duration(text)
    if explicit:
        return explicit
    return 60 if L.MEETING_NOUNS.search(text) else 30


def first_verb(text: str) -> Optional[str]:
    for w in re.findall(r"[a-z']+", text.lower())[:6]:
        if w in L.VERBS:
            return w
    return None


def parse_tasks(transcript: str, anchor: datetime) -> Tuple[List[T], dict]:
    """Deterministically turn a transcript into tasks. Ids are 1-based positions."""
    text = normalise(transcript)
    stress = score_stress(text)
    tasks: List[T] = []
    for sentence in _SENT_SPLIT.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        for clause in _split_clauses(sentence):
            body, intent = _clean(clause)
            if not _is_task(body, intent):
                continue
            tidy = _tidy(body)
            hit = tp.parse_when(body, anchor)
            cat = categorise(body)
            tone = tone_of(clause)
            pos = len(tasks) + 1
            t = T(
                id=pos, pos=pos, text=tidy, category=cat, who=extract_who(tidy),
                when_iso=hit.dt.strftime(ISO_FMT) if hit else None,
                when_label=hit.label if hit else None,
                timed=bool(hit and hit.timed),
                duration_min=default_duration(body), tone=tone,
            )
            prio = 2
            if cat == "idea" or L.LOW_PRIORITY.search(body):
                prio = 3
            elif tone in ("urgent", "panicked") or L.HIGH_PRIORITY.search(body):
                prio = 1
            elif hit and hit.dt <= anchor + timedelta(days=1, hours=23):
                prio = 1
            t.priority = prio
            tasks.append(t)
    # Stress >= elevated promotes priority and sets tone.
    level = stress["level"]
    if level != "calm":
        floor = "overwhelmed" if level == "overwhelmed" else "urgent"
        for t in tasks:
            if t.category == "idea":
                continue
            own = t.tone
            if own == "calm":
                t.tone = floor
            if t.priority > 1 and (t.when_iso or own in ("urgent", "panicked")):
                t.priority -= 1
    return tasks, stress
