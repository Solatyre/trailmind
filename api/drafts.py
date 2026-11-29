"""Natural email and SMS drafts (friendly / concise / formal) with mailto: and sms: URIs."""
from __future__ import annotations

import re
from urllib.parse import quote

from .nlp import lexicon as L
from .nlp.models import T
from .nlp.parser import first_verb

_WORDNUM = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_CLOCK = r"(?:\d{1,2}:\d{2}\s?(?:am|pm)?|\d{1,2}\s?(?:am|pm)|noon|midday|midnight|\d{1,2}|" + _WORDNUM + r")"
_DAY = (r"(?:(?:next\s+|this\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
        r"|today|tonight|tomorrow(?:\s+(?:morning|afternoon|evening|night))?"
        r"|this\s+(?:morning|afternoon|evening))")
_TIME_CORE = (r"(?:(?:half|quarter)\s+(?:past|to)\s+" + _CLOCK + r"|" + _DAY + r"|" + _CLOCK + r")")
_TIME_PHRASE = re.compile(
    r"\b(?:(?:at|by|on|for|before|until|around)\s+)?(?:(?:half|quarter)\s+(?:past|to)\s+" + _CLOCK
    + r"|" + _DAY + r"|\d{1,2}:\d{2}\s?(?:am|pm)?|\d{1,2}\s?(?:am|pm)|noon|midday)\b"
    r"(?:\s+(?:at|by)\s+(?:\d{1,2}(?::\d{2})?\s?(?:am|pm)?|noon|midday))?", re.I)
# "at ten" / "by five" (word or bare number after at/by) is only a time after those prepositions
_AT_NUM = re.compile(r"\b(?:at|by)\s+(?:" + _WORDNUM + r"|\d{1,2})(?!\s*(?:items|things|tasks))", re.I)
_LEAD_CHANNEL = re.compile(
    r"^(?:(?:email|e-mail|text|message|call|ring|phone|reply to|write to|ping|dm)\s+)", re.I)
_DUE = re.compile(r",?\s*(?:and\s+)?(?:it'?s|which is|that is|this is|is|are)?\s*due.*$", re.I)
_ABOUT = re.compile(r"\b(?:about|regarding|concerning|re)\s+(.+)$", re.I)
_FILLER_LEAD = re.compile(r"^(?:i have an?|i've got an?|i got an?|i've an?|i have|there'?s an?)\s+", re.I)
_EXPLICIT_COMM_RE = re.compile(
    r"\b(?:email|e-mail|text|sms|message|msg|write\s+to|reply\s+to|dm)\b",
    re.I,
)


def has_comm_intent(text: str) -> bool:
    """True only when the task explicitly mentions sending an email, text, message, or reply."""
    return bool(_EXPLICIT_COMM_RE.search(text or ""))


def _label(t: T) -> str:
    lab = t.when_label or ""
    return re.sub(r"^(.*?) (\d{2}:\d{2})$", r"\1 at \2", lab)


def _strip_who(text: str, who: str) -> str:
    for name in re.split(r"\s+(?:and|&)\s+", who or ""):
        if name:
            text = re.sub(rf"with\s+(?:(?:my|the|our)\s+)?{re.escape(name)}", "", text, flags=re.I)
            text = re.sub(rf"(?:(?:my|the|our)\s+)?{re.escape(name)}", "", text, flags=re.I)
    return text


def _tidy_topic(topic: str) -> str:
    topic = _AT_NUM.sub("", _TIME_PHRASE.sub("", topic))
    topic = re.sub(r"\s+", " ", topic).strip(" ,.;-")
    topic = re.sub(r"(?:with|about|to|for|by|at|on)$", "", topic, flags=re.I).strip(" ,.;-")
    return re.sub(r"^(?:to|with|about|for)\s+", "", topic, flags=re.I)


def topic_of(t: T) -> str:
    text = _DUE.sub("", t.text.strip())
    text = _FILLER_LEAD.sub("", text)
    text = _AT_NUM.sub("", _TIME_PHRASE.sub("", text))
    if _is_event(t):
        topic = _tidy_topic(_strip_who(text, t.who or ""))
        topic = re.sub(r"^(?:a|an|the)\s+", "", topic, flags=re.I)
    else:
        text = _LEAD_CHANNEL.sub("", text.strip())
        m = _ABOUT.search(text)
        if m:
            topic = m.group(1)
        else:
            topic = text
            verb = first_verb(topic)
            if verb:
                topic = re.sub(rf"^{re.escape(verb)}\b\s*(?:up|to|with)?\s*", "", topic, count=1, flags=re.I)
            topic = _strip_who(topic, t.who or "")
        topic = _tidy_topic(topic)
    return topic or "this"


def _is_event(t: T) -> bool:
    return bool(L.MEETING_NOUNS.search(t.text))


def _greeting_name(t: T) -> str:
    return t.who or ""


def _compose(t: T, tone: str):
    topic = topic_of(t)
    name = _greeting_name(t)
    label = _label(t)
    event = _is_event(t)
    cap = topic[:1].upper() + topic[1:]
    if event:
        phrase = ("" if re.match(r"(?:the|my|our|a|an)", topic, re.I) else "the ") + topic[:1].lower() + topic[1:]
        subj = cap
    else:
        phrase = topic
        subj = f"Quick note about {topic}"
    topic = phrase
    if tone == "friendly":
        subject = subj
        hi = f"Hi {name}," if name else "Hi there,"
        when = (f"I'm aiming for {label}." if label else "")
        ask = ("Does that still work for you?" if (event and label)
               else ("Does that work for you?" if label else "When would suit you?"))
        body = f"{hi}\n\nI'm getting in touch about {topic}. {when} {ask}\n\nThanks,"
        sms = f"Hi {name}, " if name else "Hi, "
        sms += f"quick note about {topic}. {when} {ask}"
    elif tone == "concise":
        subject = f"Re: {cap}"
        hi = f"Hi {name}," if name else "Hello,"
        when = (f"Planning {label}." if label else "")
        ask = "Still good?" if label else "What time suits?"
        body = f"{hi}\n\n{cap}. {when} {ask}\n\nThanks."
        sms = f"{name + ': ' if name else ''}{cap}. {when} {ask}"
    else:
        subject = f"Regarding: {cap}"
        hi = f"Dear {name}," if name else "Hello,"
        when = (f"I would propose {label}." if label else "")
        ask = ("Please let me know whether this remains convenient." if label
               else "Please let me know a convenient time.")
        body = (f"{hi}\n\nI am writing regarding {topic}. {when} {ask}\n\n"
                f"Thank you for your time.\n\nKind regards")
        sms = f"Hello{' ' + name if name else ''}, I am contacting you regarding {topic}. {when} {ask}"
    clean = lambda s: re.sub(r"[ \t]+", " ", s).replace(" \n", "\n").replace(". .", ".").strip()
    body = re.sub(r"\n{3,}", "\n\n", clean(body))
    return subject[:120], body, clean(sms)[:320]


def build_draft(t: T, tone: str) -> dict:
    subject, body, sms = _compose(t, tone)
    crlf_body = body.replace("\n", "\r\n")
    return {
        "email": {"to_hint": t.who or "", "subject": subject, "body": body},
        "sms": {"body": sms},
        "mailto": f"mailto:?subject={quote(subject, safe='')}&body={quote(crlf_body, safe='')}",
        "sms_uri": f"sms:?&body={quote(sms, safe='')}",
    }
