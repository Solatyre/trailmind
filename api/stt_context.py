"""Context-aware speech-to-text helpers (SPEC v1.3). Pure stdlib: no numpy, no faster-whisper.

vocabulary(conn)             -> names/words TrailMind already knows (people, titles, task words, learned words)
build_prompt(context, vocab) -> Whisper initial_prompt (<= 800 chars, most recent context last)
correct(text, vocab, context)-> deterministic post-correction (vocab / time / homophone)
"""
from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Dict, Iterable, List, Tuple

DOMAIN_LINE = "Voice note with tasks, reminders, lectures, emails, and calendar times."
MAX_VOCAB = 60
MAX_PROMPT = 800
MAX_CONTEXT_TAIL = 600
_NAMES_BUDGET = 260
_THRESHOLD = 0.85

# Ordinary words that must never be "corrected" (and never become vocabulary).
_COMMON_TEXT = """
a about above across action actually add after afternoon again against ago agree ahead all also always am an and
another any anyone anything appointment are around as ask at away back bad bag bake bank be because bed been before
began behind being believe best better between big bike birthday bit black blue book boss both bring brother
budget build buy by cake call calendar can cancel car card care carry catch change check chase class clean clear close
coffee cold come company confirm cook cool could couple course cover dad dance date day days deadline deal dear decide
deep demo desk dinner do doctor doing done door down draft drink drive drop due during each early eat either email
else email end enough especially evening even ever every everyone everything exam excuse fall family far fast father
feel feed few file final finally find fine finish first fix flight follow food for forget forgot form forward free
friday friend friends from front full fun funny future game gas get gift give glad go going gone good got great green
group guess gym had half hand happen happy hard has have he hear help her here hers high him his hold home hope hot
hour hours house how however hundred i idea if important in inbox include instead into invite invoice is it its job
join just keep kid kids kind know last late later launch learn leave left let letter life light like list little
live long look lot love lunch mail make man many march may maybe me mean meat meet meeting message might mind
mine minute minutes mom monday money month months more morning most mother move much mum must my near need never
new next night no noon not note nothing now number of off office often oh ok okay old on once one only open or order
other our out over own pack paper park part party pay people phone pick pitch plan plans plant play please plus pm
am point post pour prep prepare present presentation price print project proposal pull put question quick quite
rain read ready real really reason receipt reminder remind remember rent reply report rest review right room run
sad same sat saturday say school schedule see send set several shall she shop short should show sick since sit
sleep slide slides small so some someone something soon sorry speak spend spoke start stay step still stop store
study stuff submit sun sunday sure take talk task tasks team tell tent text than thank thanks that the their them
then there these they thing things think this those though thought three through thursday ticket tickets time times
tired to today together tomorrow tonight too top trail trip tuesday turn two under until up upload us use very
visit wait walk want was wash water way we wear wednesday week weekend weeks well went were what when where which
while who why will with without wonder work worry would write wrong year years yes yesterday yet you your
january february april june july august september october november december
bye buy male mail right wright write meet mat meal tone town tool tune tune
academic analysis appendix assessment assignment bibliography campus chapter citation citations coursework
degree department dissertation essay ethics extension faculty feedback flashcards homework lab labs lecture
lectures lecturer library methodology module modules practical professor proofread quiz reading reference
references research revise revision semester seminar seminars student students supervision supervisor
syllabus term thesis timetable transcript tutorial tutorials university viva
hi hey hello yeah yep nah nope um uh ah er erm hmm mhm alright basically honestly literally
everybody everyone somebody someone anybody anyone nothing everything always never sometimes usually
stuff guys trying planning supposed gonna gotta wanna mindmap bullet points tea laptop charger
""".split()
COMMON_WORDS = frozenset(w.lower() for w in _COMMON_TEXT)

_TITLES = {"doctor": "dr", "dr": "dr", "mister": "mr", "mr": "mr", "missus": "mrs", "mrs": "mrs",
           "miss": "ms", "ms": "ms", "professor": "prof", "prof": "prof"}

_WORD_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z'’]*(?![A-Za-z0-9])")
_CAP_RE = re.compile(r"\b[A-Z][a-zA-Z'’]{2,}\b")


# ---------- phonetic key ----------

def phonetic_key(word: str) -> str:
    """Small Metaphone/Soundex-style key: first sound plus the consonant skeleton."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return ""
    for a, b in (("kn", "n"), ("gn", "n"), ("pn", "n"), ("wr", "r"), ("wh", "w"), ("ps", "s")):
        if w.startswith(a):
            w = b + w[len(a):]
            break
    if w.startswith("x"):
        w = "s" + w[1:]
    for a, b in (("tch", "ch"), ("dge", "j"), ("sch", "sk"), ("ph", "f"), ("ck", "k"), ("sh", "x"),
                 ("ch", "x"), ("th", "0"), ("gh", ""), ("ce", "se"), ("ci", "si"), ("cy", "sy")):
        w = w.replace(a, b)
    w = w.replace("q", "k").replace("c", "k").replace("z", "s").replace("v", "f")
    if not w:
        return ""
    first = "a" if w[0] in "aeiouy" else w[0]
    out = [first]
    for ch in w[1:]:
        if ch in "aeiouyhw":
            continue
        if ch != out[-1]:
            out.append(ch)
    return "".join(out)


def _norm(s: str) -> str:
    parts = [(_TITLES.get(p, p)) for p in re.sub(r"[^a-z' ]", "", s.lower()).split()]
    return " ".join(parts)


def _similar(token: str, entry: str, token_is_cap: bool) -> bool:
    a, b = _norm(token), _norm(entry)
    if not a or not b or a == b:
        return a == b and bool(a)
    ratio = SequenceMatcher(None, a, b).ratio()
    pa, pb = phonetic_key(a.replace(" ", "")), phonetic_key(b.replace(" ", ""))
    phon = bool(pa) and pa == pb and ratio >= 0.6
    if token_is_cap:
        return ratio >= _THRESHOLD or phon
    return phon and ratio >= 0.85  # lowercase tokens require both high similarity and phonetic match


# ---------- vocabulary ----------

def _cap_words(text: str, skip_first: bool) -> List[str]:
    out = []
    for i, m in enumerate(_CAP_RE.finditer(text or "")):
        if skip_first and m.start() == 0:
            continue
        if m.group(0).lower() not in COMMON_WORDS:
            out.append(m.group(0))
    return out


def _split_names(who: str) -> List[str]:
    return [p.strip() for p in re.split(r"\s*(?:,|&|/|\band\b)\s*", who or "") if p.strip()]


def _rank(counts: Counter, display: Dict[str, str]) -> List[str]:
    keys = sorted(counts, key=lambda k: (-counts[k], display[k].lower()))
    return [display[k] for k in keys][:MAX_VOCAB]


def _add(counts: Counter, display: Dict[str, str], word: str, n: int = 1) -> None:
    word = word.strip()
    if len(word) < 2 or word.lower() in COMMON_WORDS:
        return
    k = word.lower()
    counts[k] += n
    display.setdefault(k, word)


def vocabulary(conn) -> List[str]:
    """Distinct people, title/task proper nouns (latest 50 dumps) and learned words; max 60."""
    counts: Counter = Counter()
    display: Dict[str, str] = {}
    ids = [r[0] for r in conn.execute("SELECT id FROM dumps ORDER BY id DESC LIMIT 50").fetchall()]
    if ids:
        marks = ",".join("?" * len(ids))
        for r in conn.execute(f"SELECT title FROM dumps WHERE id IN ({marks})", ids).fetchall():
            for w in _cap_words(r[0], skip_first=False):
                _add(counts, display, w)
        for r in conn.execute(f"SELECT who, text FROM tasks WHERE dump_id IN ({marks})", ids).fetchall():
            for name in _split_names(r[0] or ""):
                _add(counts, display, name)
            for w in _cap_words(r[1], skip_first=True):
                _add(counts, display, w)
    for r in conn.execute("SELECT word, weight FROM vocab").fetchall():
        _add(counts, display, r[0], max(1, int(r[1])) + 1)
    return _rank(counts, display)


def dump_vocabulary(conn, dump_id: int) -> List[str]:
    """People and proper nouns of one dump (most relevant to a clip recorded inside it)."""
    counts: Counter = Counter()
    display: Dict[str, str] = {}
    for r in conn.execute("SELECT who, text FROM tasks WHERE dump_id = ?", (dump_id,)).fetchall():
        for name in _split_names(r[0] or ""):
            _add(counts, display, name, 2)
        for w in _cap_words(r[1], skip_first=True):
            _add(counts, display, w)
    return _rank(counts, display)


def merge_vocab(*lists: Iterable[str]) -> List[str]:
    """Merge lists in priority order, case-insensitive dedupe, capped at MAX_VOCAB."""
    seen, out = set(), []
    for lst in lists:
        for w in lst:
            if w.lower() not in seen:
                seen.add(w.lower())
                out.append(w)
    return out[:MAX_VOCAB]


_LEARN_STOP = frozenset({
    "studying", "building", "working", "talking", "emailing", "supervisors", "lecturers",
    "teammates", "projects", "names", "words", "tricky", "called", "named", "mainly",
    "mostly", "currently", "using", "doing", "making", "trying", "learning", "teaching",
    "i'm", "i'll", "i've", "i'd", "we're", "we'll", "we've", "it's", "that's", "there's",
    "don't", "can't", "won't", "i’m", "i’ll", "i’ve", "i’d", "don’t", "can’t",
})
_TITLE_TERM_RE = re.compile(r"\b(Dr|Doctor|Prof|Professor|Mr|Mrs|Ms)\.?\s+([A-Z][a-zA-Z'’-]{1,})\b")
_CODE_TERM_RE = re.compile(r"\b([A-Za-z]{2,6}\d{2,5}[A-Za-z]?)\b")


def extract_context_terms(text: str, kind: str | None = None) -> List[str]:
    """Deterministically extract personal context terms (titled names, module codes, proper/rare terms)."""
    raw = (text or "").strip()
    if not raw:
        return []
    out: List[str] = []
    seen: set[str] = set()
    used_spans: List[Tuple[int, int]] = []

    def push(term: str) -> None:
        t = term.strip(" ,.;:!?\"'()[]{}")
        if len(t) < 2:
            return
        k = t.lower()
        if k in seen or k in COMMON_WORDS or k in _LEARN_STOP or k in _TITLES:
            return
        seen.add(k)
        out.append(t)

    for m in _TITLE_TERM_RE.finditer(raw):
        title = _TITLES.get(m.group(1).lower(), m.group(1).lower()).capitalize()
        push(f"{title} {m.group(2)}")
        used_spans.append(m.span())

    def in_used(pos: int) -> bool:
        return any(s <= pos < e for s, e in used_spans)

    for m in _CODE_TERM_RE.finditer(raw):
        if not in_used(m.start()):
            push(m.group(1).upper())
            used_spans.append(m.span())

    for m in _CAP_RE.finditer(raw):
        if not in_used(m.start()):
            push(m.group(0))

    for m in re.finditer(r"\b[A-Za-z][A-Za-z0-9'’-]{2,}\b", raw):
        if in_used(m.start()):
            continue
        tok = m.group(0)
        if tok[0].isupper() or len(tok) >= 4:
            push(tok)

    return out[:20]


def learned_words(old: str, new: str) -> List[str]:
    """Words in `new` that differ from `old` and are worth learning (capitalised or len >= 4, not common)."""
    old_set = {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'’]*", old or "")}
    out, seen = [], set()
    for w in re.findall(r"[A-Za-z][A-Za-z'’]*", new or ""):
        lw = w.lower()
        if lw in old_set or lw in seen or lw in COMMON_WORDS:
            continue
        if w[0].isupper() or len(w) >= 4:
            seen.add(lw)
            out.append(w)
    return out


# ---------- prompt ----------

def build_prompt(context: str, vocab: List[str]) -> str:
    names = ""
    if vocab:
        picked, size = [], 0
        for w in vocab:
            if size + len(w) + 2 > _NAMES_BUDGET:
                break
            picked.append(re.sub(r"^Dr\.?(?=\s)", "Doctor", w))
            size += len(w) + 2
        if picked:
            names = " Names: " + ", ".join(picked) + "."
    head = DOMAIN_LINE + names
    ctx = re.sub(r"\s+", " ", context or "").strip()[-MAX_CONTEXT_TAIL:]
    avail = MAX_PROMPT - len(head) - 1
    if avail < 20 or not ctx:
        return head[:MAX_PROMPT]
    if len(ctx) > avail:
        cut = ctx[-avail:]
        if not ctx[-avail - 1].isspace():  # cut landed mid-word: drop the partial word
            sp = cut.find(" ")
            cut = cut[sp + 1:] if sp >= 0 else ""
        ctx = cut
    elif len(ctx) == MAX_CONTEXT_TAIL and len(context.strip()) > MAX_CONTEXT_TAIL:
        sp = ctx.find(" ")
        ctx = ctx[sp + 1:] if sp >= 0 else ctx
    return (head + " " + ctx).strip()[:MAX_PROMPT]


# ---------- correction ----------

def _case_like(src: str, dst: str) -> str:
    return dst[:1].upper() + dst[1:] if src[:1].isupper() and dst[:1].isalpha() else dst


_DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday|tomorrow|tonight|noon|midnight"

_TIME_RULES: List[Tuple[re.Pattern, object]] = [
    # '2 p.m.', '10 a.m.', '10:30 a.m.', '2 p m', '2 P.M.' -> '2pm', '10am', '10:30am' (needs a number)
    (re.compile(r"\b(\d{1,2}(?::\d{2})?)\s*([ap])(?:\.\s?m|\s?m)\b(?:\.(?!\s+(?-i:[A-Z])))?", re.I),
     lambda m: f"{m.group(1)}{m.group(2).lower()}m"),
    (re.compile(r"\b(?:to|too)\s*(am|pm)\b", re.I), r"2\1"),
    (re.compile(r"\bfor\s*(am|pm)\b", re.I), r"4\1"),
    (re.compile(r"\b(at)\s+(?:to|too)(?=\s+(?:am|pm|o'?clock)\b)", re.I), r"\1 2"),
    (re.compile(r"\bhalf\s+passed\b", re.I), "half past"),
    (re.compile(r"\bquarter\s+too\b", re.I), "quarter to"),
]


def _apply_rule(text: str, pat: re.Pattern, repl: str, reason: str, log: List[dict],
                keep_case: bool = False) -> str:
    def sub(m: re.Match) -> str:
        new = repl(m) if callable(repl) else m.expand(repl)
        if keep_case:
            new = _case_like(m.group(0), new)
        if new != m.group(0):
            log.append({"from": m.group(0), "to": new, "reason": reason})
        return new
    return pat.sub(sub, text)


def _correct_vocab(text: str, vocab: List[str], log: List[dict]) -> str:
    entries = [v for v in vocab if v and v.lower() not in COMMON_WORDS and len(v) >= 3]
    if not entries:
        return text
    toks = list(_WORD_RE.finditer(text))
    pieces: List[Tuple[int, int, str]] = []
    i = 0
    while i < len(toks):
        m = toks[i]
        done = False
        # bigram first (e.g. "doctor patel" -> "Dr Patel")
        if i + 1 < len(toks) and text[m.end():toks[i + 1].start()] == " ":
            big = text[m.start():toks[i + 1].end()]
            parts = big.split(" ")
            if not all(p.lower() in COMMON_WORDS for p in parts) or parts[0].lower() in _TITLES:
                for e in entries:
                    if " " in e and big != e and _similar(big, e, any(p[:1].isupper() for p in parts)) \
                            and parts[-1].lower() not in COMMON_WORDS:
                        pieces.append((m.start(), toks[i + 1].end(), e))
                        log.append({"from": big, "to": e, "reason": "vocab"})
                        i += 2
                        done = True
                        break
        if done:
            continue
        tok = m.group(0)
        low = tok.lower()
        if len(tok) >= 3 and low not in COMMON_WORDS and tok not in entries:
            is_cap = tok[:1].isupper()
            for e in entries:
                if " " in e:
                    continue
                if low == e.lower() or _similar(tok, e, is_cap):
                    if tok != e:
                        pieces.append((m.start(), m.end(), e))
                        log.append({"from": tok, "to": e, "reason": "vocab"})
                    break
        i += 1
    for s, e_, rep in reversed(pieces):
        text = text[:s] + rep + text[e_:]
    return text


_TITLED_RE = re.compile(r"^(dr|doctor|prof|professor|mr|mrs|ms)\.?\s+([A-Za-z][A-Za-z'’]+)$", re.I)
_TITLE_SPOKEN = {"dr": r"doc\s*to|doc\s*tor|doctor|doc|dr\.?",
                 "prof": r"professor|prof\.?",
                 "mr": r"mister|mr\.?", "mrs": r"missus|mrs\.?", "ms": r"miss|ms\.?"}


def _correct_titles(text: str, vocab: List[str], log: List[dict]) -> str:
    """Spoken title variants before a vocab surname ('doc to Patel') -> the vocab form ('Dr Patel')."""
    for v in vocab:
        m = _TITLED_RE.match((v or "").strip())
        if not m:
            continue
        key = _TITLES.get(m.group(1).lower(), m.group(1).lower())
        pat = re.compile(r"\b(?:" + _TITLE_SPOKEN[key] + r")\s+" + re.escape(m.group(2)) + r"\b", re.I)
        text = _apply_rule(text, pat, v.strip(), "vocab", log)
    return text


def correct(text: str, vocab: List[str], context: str = "") -> Tuple[str, List[dict]]:
    """Deterministic post-correction. Returns (new_text, corrections[{from,to,reason}])."""
    log: List[dict] = []
    if not text or not text.strip():
        return text, log
    out = text
    for pat, repl in _TIME_RULES:
        out = _apply_rule(out, pat, repl, "time", log)
    out = _correct_titles(out, vocab or [], log)
    out = _correct_vocab(out, vocab or [], log)
    # homophones: only when the trigger word is adjacent to its cue
    out = _apply_rule(out, re.compile(r"\bmeat\s+(with|up)\b", re.I), r"meet \1", "homophone", log, True)
    out = _apply_rule(out, re.compile(rf"\b(?:buy|bye)(?=\s+(?:{_DAYS})\b)", re.I), "by","homophone", log, True)
    first_names = {v.split()[0].lower() for v in (vocab or []) if v}
    if first_names:
        alt = "|".join(re.escape(n) for n in sorted(first_names))
        out = _apply_rule(out, re.compile(rf"\bright\s+to(?=\s+(?:{alt})\b)", re.I), "write to",
                          "homophone", log, True)
    return out, log
