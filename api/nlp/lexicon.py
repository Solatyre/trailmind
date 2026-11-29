"""Static word lists for the rule-based NLP engine."""
from __future__ import annotations

import re

VERBS = {
    "email", "call", "text", "message", "ping", "phone", "ring", "reply", "respond", "write",
    "finish", "complete", "submit", "send", "book", "buy", "order", "pick", "pack", "charge",
    "fix", "review", "prepare", "plan", "schedule", "organise", "organize", "clean", "tidy",
    "cook", "make", "check", "update", "upload", "download", "print", "sign", "pay", "renew",
    "cancel", "confirm", "ask", "tell", "remind", "meet", "visit", "go", "get", "take", "bring",
    "return", "drop", "collect", "fill", "file", "research", "read", "study", "revise", "draft",
    "edit", "proofread", "practise", "practice", "run", "walk", "exercise", "stretch", "meditate",
    "water", "feed", "wash", "iron", "fold", "vacuum", "replace", "install", "deploy", "ship",
    "test", "debug", "refactor", "merge", "push", "commit", "record", "post", "publish", "share",
    "set", "arrange", "sort", "find", "look", "speak", "talk", "discuss", "negotiate", "apply",
    "register", "enrol", "enroll", "rsvp", "follow", "chase", "invoice", "backup", "sync",
    "analyse", "analyze", "summarise", "summarize", "rehearse", "present", "create", "build",
    "design", "launch", "invite", "thank", "wrap", "grab", "stock", "defrost", "unpack", "load",
    "sharpen", "restock", "refill", "recharge", "clear", "start", "begin", "fetch", "walk",
    "rewrite", "redo", "revisit", "polish", "tweak", "improve", "double-check", "reschedule",
    "proof", "assemble", "outline", "compile", "send", "chase", "swap", "move", "change", "add",
    "remove", "delete", "cut", "trim", "label", "mark", "log", "lodge", "reserve", "hire", "rent",
    "request", "attend", "cite", "annotate", "transcribe", "memorise", "memorize", "implement",
    "watch",
}
COMM_VERBS = {"email", "text", "message", "call", "phone", "ping", "reply", "respond", "ask",
              "tell", "remind", "meet", "ring", "chase", "invite", "thank", "dm"}
EVENT_NOUNS = re.compile(
    r"\b(call|meeting|appointment|dentist|doctor|standup|stand-up|interview|lecture|seminar|"
    r"tutorial|lab|practical|supervision|viva|office\s+hours|"
    r"class|session|demo|lunch|dinner|coffee|breakfast|brunch|sync|catch-up|catchup|check-in|"
    r"webinar|workshop|exam)\b", re.I)
MEETING_NOUNS = re.compile(
    r"\b(call|meeting|appointment|standup|stand-up|interview|lecture|seminar|tutorial|lab|"
    r"practical|supervision|viva|office\s+hours|class|session|"
    r"workshop|sync|exam|dentist|doctor)\b", re.I)
ORG_WORDS = {"dentist", "doctor", "gp", "pharmacy", "bank", "council", "vet", "garage", "school",
             "office", "hospital", "clinic", "library", "registry", "department", "faculty",
             "university", "accessibility", "disability", "helpdesk", "admissions", "accommodation"}
ROLES = {
    "landlord", "boss", "manager", "supervisor", "mum", "mom", "dad", "mother", "father",
    "sister", "brother", "partner", "wife", "husband", "girlfriend", "boyfriend", "tutor",
    "professor", "lecturer", "investor", "investors", "client", "clients", "customer",
    "customers", "advisor", "adviser", "team", "landlady", "roommate", "flatmate",
    "librarian", "mentor", "classmate", "coursemate", "convenor", "convener", "examiner",
}
NOT_NAMES = {
    "i", "i'm", "i'll", "i've", "the", "my", "a", "an", "this", "that", "it", "we", "he", "she",
    "they", "tomorrow", "today", "tonight", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday", "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december", "some", "all", "our",
    "your", "his", "her", "their", "next", "then", "and", "or", "but", "so", "if", "when",
    "after", "before", "also", "please", "asap", "ok", "okay",
}
NAME_TRIGGERS = {"with", "to", "for", "from", "ask", "tell", "text", "email", "call", "message",
                 "ping", "remind", "meet", "reply", "thank", "see", "cc", "phone", "ring",
                 "invite", "chase", "dm"}
TITLES = {"dr", "mr", "mrs", "ms", "prof", "professor"}

CATEGORY_RULES = [
    ("idea", re.compile(r"^(?:idea\b|what if\b|maybe\b|could we\b|wouldn'?t it be\b|brainstorm\b|"
                        r"thought:)|\bidea for\b", re.I)),
    ("health", re.compile(r"\b(dentist|doctor|gp|pharmacy|prescription|gym|workout|exercise|"
                          r"therapy|therapist|medication|meds|sleep|meditat\w*|physio|"
                          r"vaccin\w*|checkup|check-up|stretch|yoga|jog|swim)\b", re.I)),
    ("admin", re.compile(r"\b(landlord|rent|tax|taxes|deposit|bill|bills|insurance|form|visa|"
                         r"passport|bank|invoice|council|renew|ethics|contract|licen[cs]e|"
                         r"paperwork|registration|mortgage|payslip|expenses?|extension|"
                         r"mitigating|extenuating|enrol(?:ment)?|enroll(?:ment)?|tuition|"
                         r"bursary|scholarship|accommodation|timetable|transcript|deferral|"
                         r"disability|accessibility)\b", re.I)),
    ("work", re.compile(r"\b(thesis|chapter|literature|review|report|deck|slides?|supervisor|"
                        r"standup|stand-up|investors?|client|clients|meeting|bug|deploy\w*|code|"
                        r"presentation|survey|analysis|lecture|essay|paper|assignment|"
                        r"dissertation|onboarding|sprint|roadmap|proposal|references|"
                        r"citations?|library|study|seminar|tutorial|lab|practical|supervision|"
                        r"viva|coursework|module|exams?|revision|revise|homework|reading|"
                        r"bibliography|abstract|methodology|appendix|draft|proofread|notes|"
                        r"flashcards|quiz|midterm|assessment|lecturer|professor|tutor|"
                        r"research|academic|campus|university|pitch|launch|backlog|ticket|"
                        r"dataset|experiment|manager|boss|colleagues?|team|"
                        r"business\s+plan|hackathon|capture\s+the\s+flag)\b", re.I)),
    ("social", re.compile(r"\b(text|message|dm|dinner|party|friends?|birthday|coffee|drinks|"
                          r"lunch|brunch|wedding|catch up|hang out|call)\b", re.I)),
]

# Stress lexicon: (regex, cue label, weight)
STRESS_CUES = [
    (re.compile(r"\bpanic(?:king|ked|s)?\b", re.I), "panicking", 22),
    (re.compile(r"\boverwhelm(?:ed|ing)\b", re.I), "overwhelmed", 22),
    (re.compile(r"\b(?:can'?t|cannot|can not) (?:cope|handle|keep up)\b", re.I), "can't cope", 25),
    (re.compile(r"\b(?:too much|too many|so much (?:to do|on))\b", re.I), "too much", 18),
    (re.compile(r"\b(?:behind|running late|running out of time)\b", re.I), "behind", 14),
    (re.compile(r"\ba\.?s\.?a\.?p\b", re.I), "ASAP", 14),
    (re.compile(r"\burgent(?:ly)?\b", re.I), "urgent", 12),
    (re.compile(r"\bstress(?:ed|ful|ing)?\b", re.I), "stressed", 12),
    (re.compile(r"\b(?:anxious|anxiety|worried|worry|worrying)\b", re.I), "anxious", 10),
    (re.compile(r"\b(?:freaking out|freak out|losing it|drowning)\b", re.I), "freaking out", 20),
    (re.compile(r"\b(?:nightmare|disaster)\b", re.I), "nightmare", 10),
    (re.compile(r"\b(?:exhausted|burn(?:ed|t)? out|burnout)\b", re.I), "exhausted", 8),
    (re.compile(r"\b(?:hurry|rushed|rushing)\b", re.I), "rushed", 8),
    (re.compile(r"\bdeadline\b", re.I), "deadline", 6),
    (re.compile(r"\b(?:forgot|forgotten)\b", re.I), "forgot", 5),
    (re.compile(r"\b(?:head|brain|mind)\s+(?:is|feels)\s+(?:spinning|fried|melted|a\s+mess)\b", re.I), "head spinning", 14),
    (re.compile(r"\b(?:feels?|is|has\s+been)\s+(?:like\s+)?a\s+lot\b", re.I), "feels like a lot", 14),
    (re.compile(r"\b(?:don'?t|do\s+not)\s+(?:even\s+)?know\s+where\s+to\s+(?:start|begin)\b", re.I), "unsure where to start", 12),
    (re.compile(r"\b(?:so\s+tired|knackered|drained)\b", re.I), "drained", 8),
    (re.compile(r"\bget\s+this\s+off\s+(?:my|our)\s+chest\b", re.I), "venting", 8),
]

TONE_PANIC = re.compile(r"\bpanic\w*|\bcan'?t cope\b|\bfreak\w*|\blosing it\b", re.I)
TONE_URGENT = re.compile(r"\basap\b|\burgent(?:ly)?\b|\bimmediately\b|\bright now\b|"
                         r"\bcritical\b|\bemergency\b", re.I)
TONE_OVERWHELMED = re.compile(r"\btoo much\b|\boverwhelm\w*|\bbehind\b|\bdrowning\b|\bso much\b",
                              re.I)
LOW_PRIORITY = re.compile(r"\b(someday|eventually|no rush|low priority|maybe|"
                          r"when i (?:get|have) (?:a )?(?:chance|time))\b", re.I)
HIGH_PRIORITY = re.compile(r"\b(important|critical|must|asap|urgent(?:ly)?|immediately)\b", re.I)

BIG_VERBS = {"write", "prepare", "plan", "research", "review", "analyse", "analyze", "finish",
             "build", "design", "draft", "revise", "complete", "create", "study", "present",
             "launch", "organise", "organize", "summarise", "summarize", "run", "refactor",
             "outline", "compile", "proofread", "memorise", "memorize"}
BIG_NOUNS = re.compile(r"\b(chapter|report|analysis|presentation|slides?|proposal|plan|thesis|"
                       r"essay|dissertation|deck|strategy|roadmap|project|review|coursework|"
                       r"assignment|paper|methodology|bibliography|revision|experiment|"
                       r"assessment)\b", re.I)
WHY_WORDS = re.compile(r"\b(because|so that|so i can|in order to|to (?:get|make|help|show|"
                       r"hit|meet|finish|submit|be|avoid|prove)|for the|for my|since)\b", re.I)
HOW_WORDS = re.compile(r"\b(using|with|via|through|from|by (?:hand|email|phone)|"
                       r"step by step)\b", re.I)

STOPWORDS = {
    "the", "a", "an", "to", "of", "on", "in", "at", "by", "for", "with", "and", "or", "is", "it",
    "its", "be", "my", "our", "your", "their", "this", "that", "these", "those", "about", "due",
    "deadline", "before", "until", "till", "from", "as", "up", "out", "i", "we", "you", "need",
    "have", "has", "are", "was", "will", "should", "must", "also", "then", "actually", "just",
    "so", "too", "asap", "urgent", "today", "tomorrow", "tonight", "morning", "afternoon",
    "evening", "night", "next", "this", "all", "some", "any", "no", "not", "pm", "am", "noon",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "mon", "tue",
    "wed", "thu", "fri", "sat", "sun", "get", "got", "done", "do", "please", "now", "still",
}

EVENT_WORDS = {"call", "meeting", "appointment", "dentist", "doctor", "standup", "interview",
               "lecture", "seminar", "tutorial", "lab", "practical", "supervision", "viva",
               "class", "session", "demo", "lunch", "dinner", "coffee",
               "breakfast", "brunch", "sync", "webinar", "workshop", "exam"}
