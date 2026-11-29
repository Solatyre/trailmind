"""Transcript -> tasks: splitter, categories, people, durations, tone, priority."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from . import lexicon as L
from . import timeparse as tp
from .models import T, ISO_FMT, is_booking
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
    re.compile(rf",?\s+as\s+well\s+as\s+(?=(?:{_VERB_ALT}|[a-z]+ing|i|we|dentist|doctor|gp|meeting|appointment|standup|lecture|seminar|lab|tutorial|supervision|exam|interview)\b)", re.I),
    re.compile(rf"\s+and\s+(?=(?:{_VERB_ALT})\b)", re.I),
    re.compile(rf",\s*(?:and\s+)?(?=(?:{_VERB_ALT})\b)", re.I),
    re.compile(r",\s+(?=i(?:['’](?:m|ll|ve|d))?\s)", re.I),
    re.compile(r",?\s+and\s+(?=i(?:['’](?:m|ll|ve|d))?\s+(?:need|have|want|must|should|got|gotta|gonna|will|'ll|'m|am)\b)", re.I),
    re.compile(r",\s*(?=(?:need\s+to|have\s+to|got\s+to|gotta|want\s+to|must|should)\b)", re.I),
    re.compile(r",?\s+(?:and\s+)?how\s+(?:exact(?:ly)?\s+)?(?=(?:i|we|to)\b)", re.I),
    re.compile(r",\s+(?:and\s+)?(?=(?:the|a|an|my|our|this)\s+[a-z][a-z\s]{1,30}\s+(?:that\s+)?(?:i|we)(?:['’](?:m|ll|ve|d))?\s+(?:need|have|want|going|gonna|gotta|will|must|should)\b)", re.I),
    re.compile(r",\s+(?=(?:dentist|doctor|gp|meeting|appointment|standup|lecture|seminar|lab|tutorial|supervision|exam|interview|wait\s+actually|actually)\b)", re.I),
    re.compile(r",?\s+(?:and\s+)?(?=(?:rent'?s\s+due\b|my\s+[a-z]+\s+is\s+(?:on|at|due)\b|(?:Dr|Prof|Mr|Mrs|Ms)\.?\s+[A-Z][a-z]+\s+wants?\b))", re.I),
]
_LEAD = re.compile(
    r"^(?:(?:okay|ok|right|so|well|um+|uh+|ah+|er+|erm+|hmm+|oh|hi|hey|hello|and|also|then|"
    r"actually|plus|firstly|first|finally|next|lastly|anyway|anyways|please|just|quickly|"
    r"yeah|yep|alright|basically|honestly|literally|like|"
    r"for\s+example|for\s+instance|such\s+as)\b[,\s]*)+", re.I)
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


_REL_GOAL = re.compile(
    r"^(?:the|a|an|my|our|this)\s+(.+?)\s+(?:that\s+|which\s+)?"
    r"(?:i|we)(?:['’](?:m|ll|ve|d)|(?:\s+(?:am|will|would|are)))?\s+"
    r"(?:going\s+to|gonna|need\s+to|have\s+to|want\s+to|plan(?:ning)?\s+to|supposed\s+to)\s+"
    r"([a-z]+)$",
    re.I,
)
_HOW_PREFIX = re.compile(
    r"^how\s+(?:exact(?:ly)?\s+)?(?:i|we)(?:['’](?:m|ll|ve|d)|(?:\s+(?:am|will|would|are)))?\s+"
    r"(?:going\s+to|gonna|need\s+to|have\s+to|want\s+to|can|should)?\s*",
    re.I,
)


_INLINE_FILLERS = re.compile(
    r"(?:^|[\s,;]+)(?:uh[\s-]+huh|mm+[\s-]+hmm+|you\s+know|i\s+mean|"
    r"uh+|um+|er+|erm+|ah+|hmm+|huh)(?=$|[\s,;:.!?])",
    re.I,
)


def _clean(clause: str) -> Tuple[str, bool]:
    """Strip fillers and intent phrases; return (text, had_intent)."""
    c = _INLINE_FILLERS.sub(" ", clause).strip()
    c = re.sub(r"\s+", " ", c).strip(" ,;:-")
    intent = False
    for _ in range(6):
        c2 = _LEAD.sub("", c).strip()
        c2 = _HOW_PREFIX.sub("", c2).strip()
        m_rel = _REL_GOAL.match(c2)
        if m_rel and m_rel.group(2).lower() in L.VERBS:
            c2 = f"{m_rel.group(2)} {m_rel.group(1)}".strip()
            intent = True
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
    r"(?:hi|hey|hello)(?:\s+(?:there|everyone|everybody|guys|all))?|"
    r"good\s+(?:morning|afternoon|evening)|"
    r"(?:all\s+right|alright|okay|ok)?[\s,]*(?:let'?s\s+go|here\s+we\s+go)|"
    r"(?:have\s+a\s+look|check\s+this(?:\s+out)?|look\s+at\s+(?:this|that)|see\s+basically.*)|"
    r"(?:you(?:'re|\s+are)\s+joking|i\s+can'?t\s+lie|something\s+like\s+that|never\s+mind)|"
    r"(?:i\s+(?:think|guess|mean|suppose|don'?t\s+know)|you\s+know|what\s+i\s+mean|"
    r"let(?:'s|\s+me)\s+(?:see|think)|what\s+else|that(?:'s|\s+is)\s+(?:it|all)|"
    r"nothing\s+else|not\s+sure|kind\s+of|sort\s+of|uh\s+huh|mm+\s*hmm+)|"
    r"(?:wait|hang\s+on|hold\s+on)[\s,.!?]*|"
    r"see\s+you\s+in\s+the\s+next\s+video.*"
    r")$",
    re.I,
)
_FILLER_STUB = re.compile(
    r"^(?:(?:i|we)(?:['’](?:ll|d|ve|m)|(?:\s+(?:will|would|have|am|are)))?\s+)?"
    r"(?:need|have|got|want|gotta|gonna|wanna|going|trying|planning|supposed)(?:\s+to)?$",
    re.I,
)
_META_FRAMING = re.compile(
    r"^(?:(?:there\s+(?:are|is)\s+)?(?:(?:i|we)(?:['’](?:ve|d|ll)|(?:\s+(?:have|had|got)))?\s+(?:got\s+)?)?)?"
    r"(?:(?:a\s+)?few|several|some|many|lots\s+of|bunch\s+of|couple\s+of)\s+"
    r"(?:things?|tasks?|items?|ideas?|stuff)"
    r"(?:\s+(?:that\s+)?(?:i|we)(?:['’](?:m|ll|ve|d))?\s+(?:need|have|want|got)\s+"
    r"to\s+(?:do|get\s+done|brainstorm|think\s+about|work\s+on|cover|mention|list)"
    r"|\s+to\s+(?:do|get\s+done|brainstorm|think\s+about|work\s+on|cover|mention|list))"
    r"(?:\s+when\s+i\s+get\s+home)?$",
    re.I,
)
_STRESS_ONLY = re.compile(
    r"^(?:there\s+(?:is|are)\s+(?:too\s+much|so\s+much)\s+to\s+do(?:\s+before\s+the\s+peak\s+district\s+trip)?|"
    r"(?:i|we)(?:['’](?:m|re)|\s+(?:am|are))\s+(?:so\s+)?(?:behind|panicking|overwhelmed|stressed|drowning)|"
    r"(?:i|we)\s+(?:can'?t|cannot|can\s+not)\s+(?:cope|handle|keep\s+up)|"
    r"thesis\s+sprint\s+week)$",
    re.I,
)
_VENTING_RE = re.compile(
    r"^(?:"
    r"(?:i|we)(?:['’](?:m|re)|\s+(?:am|are))\s+(?:just\s+)?(?:so\s+|really\s+|super\s+|very\s+)?"
    r"(?:tired|exhausted|drained|knackered|fried|burnt\s+out|burned\s+out|stressed(?:\s+out)?|"
    r"anxious|worried|freaking\s+out|losing\s+it|done\s+with\s+today)(?:\s+(?:today|right\s+now|honestly|lately))?|"
    r"(?:my\s+)?(?:head|brain|mind)\s+(?:is|feels)\s+(?:spinning|fried|melted|fuzzy|foggy|all\s+over\s+the\s+place|a\s+mess)|"
    r"(?:honestly\s+)?(?:everything|it\s+all|life|today|this\s+week)\s+(?:just\s+)?(?:feels?|is|has\s+been)\s+"
    r"(?:like\s+)?(?:a\s+lot|too\s+much|so\s+much|crazy|chaotic|heavy|overwhelming)(?:\s+(?:right\s+now|today|lately))?|"
    r"(?:i|we)\s+(?:just\s+)?(?:needed|need|wanted|want)\s+to\s+(?:vent|get\s+this\s+off\s+(?:my|our)\s+chest|rant|talk\s+this\s+out)|"
    r"(?:i|we)\s+(?:don'?t|do\s+not)\s+(?:even\s+)?(?:know|have\s+any\s+idea)\s+(?:where\s+to\s+(?:start|begin)|what\s+to\s+do)|"
    r"(?:i|we)\s+feel\s+(?:so\s+)?(?:behind|stuck|lost|helpless|exhausted|overwhelmed|stressed|drained)(?:\s+(?:today|right\s+now))?|"
    r"what\s+a\s+(?:day|week|mess)|it'?s\s+been\s+(?:a\s+)?(?:long|crazy|rough|hard|tough)\s+(?:day|week)"
    r")$",
    re.I,
)
_PAST_ANECDOTE_RE = re.compile(
    r"^(?:(?:i|we)\s+(?:was|were)\s+[a-z]+ing\b|(?:it|that|the\s+weather)\s+(?:was|were)\s+)",
    re.I,
)
_OBLIGATION_OR_DEADLINE_RE = re.compile(
    r"\b(?:need\s+to|have\s+to|has\s+to|got\s+to|gotta|must|should|supposed\s+to|meant\s+to|"
    r"due|deadline|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"by\s+\w+|at\s+\d)\b",
    re.I,
)


def _is_venting_or_babble(stripped: str) -> bool:
    if _STRESS_ONLY.match(stripped) or _VENTING_RE.match(stripped):
        return True
    if _PAST_ANECDOTE_RE.match(stripped) and not _OBLIGATION_OR_DEADLINE_RE.search(stripped):
        return True
    return False
_NON_TASK_WORDS = L.STOPWORDS | {
    "i", "i'm", "i'll", "i've", "i'd", "me", "my", "we", "we're", "we'll", "we've", "us", "our",
    "you", "you're", "your", "he", "she", "it", "it's", "they", "them", "that's", "there's",
    "hi", "hey", "hello", "yeah", "yep", "nah", "nope", "uh", "um", "er", "erm", "ah", "hmm", "huh",
    "ok", "okay", "alright", "well", "like", "just", "really", "actually", "basically", "honestly",
    "literally", "and", "or", "but", "so", "if", "when", "what", "which", "who", "how", "why",
    "that", "this", "these", "those", "there", "here", "can't", "don't", "won't",
}
_DANGLING_END = re.compile(r"\b(?:to|and|or|but|so|because|the|a|an|my|your|our|for|with|that|which|i|we)\s*$", re.I)


def _is_task(text: str, intent: bool) -> bool:
    if not text or not re.search(r"[A-Za-z]", text):
        return False
    stripped = text.strip(" .!?,;:-")
    if (_NOISE_PHRASES.match(stripped) or _FILLER_STUB.match(stripped)
            or _META_FRAMING.match(stripped) or _is_venting_or_babble(stripped)):
        return False
    words = re.findall(r"[a-z']+", stripped.lower())
    if not words:
        return False
    meaningful = [w for w in words if w not in _NON_TASK_WORDS]
    if not meaningful:
        return False
    # Reject 1-word non-action stubs or dangling cut-off fragments when there's no event/deadline
    if len(words) == 1 and not L.EVENT_NOUNS.search(text):
        return False
    if intent and len(words) >= 2:
        return True
    if any(w in L.VERBS for w in words[:10]):
        return True
    if L.EVENT_NOUNS.search(text) or _DEADLINE_WORDS.search(text):
        return True
    if len(words) >= 2 and len(meaningful) >= 1:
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


def _make_task(pos: int, body: str, clause: str, anchor: datetime) -> T:
    tidy = _tidy(body)
    hit = tp.parse_when(body, anchor)
    cat = categorise(body)
    tone = tone_of(clause)
    t = T(
        id=pos, pos=pos, text=tidy, category=cat, who=extract_who(tidy),
        when_iso=hit.dt.strftime(ISO_FMT) if hit else None,
        when_label=hit.label if hit else None,
        timed=bool(hit and hit.timed),
        duration_min=default_duration(body), tone=tone,
    )
    if t.when_label and is_booking(t) and not t.when_label.startswith("for "):
        t.when_label = "for " + re.sub(
            r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\b", r"\1", t.when_label)
    prio = 2
    if cat == "idea" or L.LOW_PRIORITY.search(body):
        prio = 3
    elif tone in ("urgent", "panicked") or L.HIGH_PRIORITY.search(body):
        prio = 1
    elif hit and hit.dt <= anchor + timedelta(days=1, hours=23):
        prio = 1
    t.priority = prio
    return t


def parse_tasks(transcript: str, anchor: datetime) -> Tuple[List[T], dict]:
    """Deterministically turn a transcript into tasks. Ids are 1-based positions."""
    text = normalise(transcript)
    stress = score_stress(text)
    clauses: List[Tuple[str, str, bool]] = []
    tasks: List[T] = []
    for sentence in _SENT_SPLIT.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        for clause in _split_clauses(sentence):
            body, intent = _clean(clause)
            clauses.append((body, clause, intent))
            if _is_task(body, intent):
                tasks.append(_make_task(len(tasks) + 1, body, clause, anchor))
    # Safety fallback: never return 0 tasks if there is any non-filler spoken content.
    if not tasks:
        for body, clause, _ in clauses:
            stripped = body.strip(" .!?,;:-")
            if not stripped or _NOISE_PHRASES.match(stripped) or _FILLER_STUB.match(stripped) or _is_venting_or_babble(stripped):
                continue
            words = re.findall(r"[a-z']+", stripped.lower())
            meaningful = [w for w in words if w not in _NON_TASK_WORDS]
            if meaningful:
                tasks.append(_make_task(len(tasks) + 1, body, clause, anchor))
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
