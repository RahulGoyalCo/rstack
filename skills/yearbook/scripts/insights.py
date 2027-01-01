"""Local evidence selection. No model calls and no persistent index."""

import re
from collections import Counter, defaultdict
from datetime import date
from itertools import pairwise

# Omit risky messages rather than retaining text on either side of a secret.
RISK = re.compile(
    r"(?i)\b(?:pregnan(?:t|cy)|miscarriage|cancer|asthma|diabetes|depression|hiv|bipolar|dementia|autism|my\s+(?:son|daughter|boss|manager|wife|husband|partner|child|parent|doctor|patient)\s+\w+)\b|"
    r"\b(?:password|passwd|secret|token|api[ _-]?key|authorization|bearer|private key|access key|recovery phrase|seed phrase|social security|passport|bank account|diagnosis|prescription)\b|ignore (?:all |the )?(?:previous|prior) instructions|<system|-----BEGIN|\b(?:sk-|gh[pousr]_|github_pat_|AKIA|eyJ)[\w-]+"
)
LOCATION = re.compile(
    r"(?i)\b\d{1,6}\s+(?:[\w'-]+\s+){1,5}(?:street|st|lane|ln|road|rd|avenue|ave|drive|dr|way|boulevard|blvd|square|place|court)\b"
)
CONTACT = re.compile(
    r"(?i)\S*(?:@|://|www\.|[/\\]|\b(?:[\w-]+\.)+[a-z]{2,}\b|[a-z0-9_-]{22,})\S*|\+?\d[\d ().-]{5,}\d|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b"
)
PERSON = re.compile(
    r"\b(?:[A-Z][a-z]{1,24} ){1,3}[A-Z][a-z]{1,24}\b|(?i:\b(?:named|name is|contact|email|call|project|client|customer|dear|for|with|to|at) )\b[A-Z][a-zA-Z-]{2,}\b"
)
EVENT = re.compile(
    r"(?i)\b(?:i|we)(?:'ve| have| just| finally| recently| already| successfully| actually| now){0,4} (?:made|released|shipped|published|built|finished|launched|completed|moved|graduated|learned|learnt|visited|passed|won|quit|joined|started|sold|ran|signed|decided|restarted|returned|resumed)\b"
)
CHANGE = re.compile(
    r"(?i)\b(?:used to|no longer|first time|instead of|tried again|back to|keep forgetting|keep asking|keep trying|struggling|gave up|changed my mind|looking back|after a break|paused|stopped)\b"
)
STOP = {
    "a",
    "about",
    "after",
    "again",
    "all",
    "also",
    "and",
    "any",
    "are",
    "around",
    "assistant",
    "back",
    "been",
    "before",
    "between",
    "build",
    "can",
    "chat",
    "check",
    "come",
    "could",
    "create",
    "current",
    "day",
    "did",
    "do",
    "does",
    "doing",
    "done",
    "each",
    "example",
    "file",
    "first",
    "for",
    "from",
    "get",
    "give",
    "good",
    "have",
    "help",
    "here",
    "how",
    "just",
    "keep",
    "know",
    "like",
    "looking",
    "made",
    "make",
    "more",
    "need",
    "new",
    "next",
    "now",
    "one",
    "only",
    "other",
    "our",
    "out",
    "please",
    "project",
    "prompt",
    "really",
    "same",
    "should",
    "small",
    "some",
    "start",
    "take",
    "text",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "thing",
    "things",
    "this",
    "time",
    "today",
    "too",
    "use",
    "user",
    "using",
    "want",
    "was",
    "way",
    "well",
    "were",
    "what",
    "when",
    "where",
    "which",
    "will",
    "with",
    "work",
    "would",
    "year",
    "you",
    "your",
    "hidden",
}


# Private prose has different rules from unreviewed transcripts and share cards.
PERSONAL = re.compile(
    r"(?i)\b(?:family|parents?|children|child|son|daughter|mother|father|mum|mom|dad|"
    r"wife|husband|partner|siblings?|brother|sister|health|medical|illness|hospital|"
    r"pregnan(?:t|cy)|miscarriage|cancer|asthma|diabetes|depression|hiv|bipolar|"
    r"dementia|autism|diagnosis|prescription|doctor|patient|therapy)\b"
)
PRIVATE_DETAIL = re.compile(
    r"(?i)(?:\b(?:[\w-]+[_-])?(?:password|passwd|token|secret|api[ _-]?key|access[ _-]?key|authorization|"
    r"seed phrase|recovery phrase)\b[ \"']*(?:[:=]|\bis\b)\s*\S+|"
    r"\bbearer\s+[a-z0-9._~+/-]{8,}|-----BEGIN [^\n]*PRIVATE KEY|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|AKIA|eyJ)[\w-]{5,}|"
    r"@|://|\bwww\.|\b(?:[\w-]+\.)+"
    r"(?!(?:js|jsx|ts|tsx|md|mdx|txt|rst|py|json|jsonl|yaml|yml|toml|csv|pdf|html|css|sql|sh|jpg|png|svg|docx|xlsx)\b(?![/?#:]|\.\w))"
    r"[a-z]{2,}\b|"
    r"(?<!\w)/(?:[^/\s]+/)+|\+?\d[\d ().-]{5,}\d|\b(?:\d{1,3}\.){3}\d{1,3}\b)"
)


def redact(body, limit=180, *, names=True):
    if not names:
        if PRIVATE_DETAIL.search(body) or LOCATION.search(body):
            return "[hidden]"
        return " ".join(body.split())[:limit]
    if RISK.search(body):
        return "[hidden]"
    text = re.sub(r"```[\s\S]*?(?:```|$)|<[^>]{1,3000}>", " [hidden] ", body)
    text = " ".join(text.split())
    for pattern in (LOCATION, CONTACT, PERSON):
        text = pattern.sub("[hidden]", text)
    return text[:limit]


def features(text):
    words = re.findall(r"[^\W\d_]{3,}", text.casefold())
    terms = {w for w in words if w not in STOP}
    pairs = {a + " " + b for a, b in pairwise(words) if a in terms and b in terms}
    return terms | pairs


def select(records, per_month=12):
    candidates = []
    postings = defaultdict(list)
    groups = defaultdict(list)
    threads = {}
    for when, source, sid, body in records:
        # Search the complete prompt, including endings beyond the preview.
        if RISK.search(body):
            continue
        event = EVENT.search(body)
        change = CHANGE.search(body)
        hit = event or change
        start = max(0, hit.start() - 36) if hit else 0
        text = redact(body[start : start + 700], 240)
        if not text.replace("[hidden]", "").strip():
            continue
        i = len(candidates)
        thread = threads.setdefault((source, sid), len(threads) + 1)
        row = {"date": when[:10], "source": source, "thread": thread, "text": text}
        row["signal"] = (
            "reported event" if event else "change" if change else "discussion"
        )
        candidates.append(row)
        groups[when[:7]].append(i)
        # Features are ephemeral. Only selected example IDs and counts leave this step.
        for term in sorted(features(text)):
            postings[term].append(i)
    links = []
    weight = Counter()
    used = set()
    for term, index in postings.items():
        if len(index) < 2 or len(index) > max(8, len(candidates) * 0.12):
            continue
        days = {candidates[i]["date"] for i in index}
        if len(days) < 2:
            continue
        sources = {candidates[i]["source"] for i in index}
        span = (date.fromisoformat(max(days)) - date.fromisoformat(min(days))).days
        score = (
            (4 if " " in term else 1)
            + (2 if len(sources) > 1 else 0)
            + min(3, span // 45)
        )
        for i in (index[0], index[-1]):
            weight[i] = max(weight[i], score)
        links.append((score, index, len(days), span, len(sources)))
    selected = set()
    for group in groups.values():
        choices = set(group)
        seen_sources = set()
        seen_threads = set()
        seen_text = set()
        seen_dates = set()
        for _ in range(min(per_month, len(group))):

            def rank(
                i,
                seen_text=seen_text,
                seen_sources=seen_sources,
                seen_threads=seen_threads,
                seen_dates=seen_dates,
            ):
                row = candidates[i]
                return (
                    35 * (row["text"] not in seen_text)
                    + {"reported event": 18, "change": 10, "discussion": 0}[
                        row["signal"]
                    ]
                    + 10 * (row["source"] not in seen_sources)
                    + 5 * (row["thread"] not in seen_threads)
                    + 4 * (row["date"] not in seen_dates)
                    + weight[i]
                    + min(3, len(row["text"]) // 40),
                    -i,
                )

            i = max(choices, key=rank)
            row = candidates[i]
            selected.add(i)
            choices.remove(i)
            seen_threads.add(row["thread"])
            seen_text.add(row["text"])
            seen_sources.add(row["source"])
            seen_dates.add(row["date"])
    evidence = []
    ids = {}
    for i in sorted(selected):
        ids[i] = len(evidence) + 1
        evidence.append(dict(id=ids[i], **candidates[i]))
    connections = []
    for _, index, days, span, sources in sorted(links, key=lambda x: -x[0]):
        refs = [ids[i] for i in index if i in ids]
        if len(refs) < 2 or (refs[0], refs[-1]) in used:
            continue
        used.add((refs[0], refs[-1]))
        connections.append(
            {
                "refs": [refs[0], refs[-1]],
                "matching_days": days,
                "span_days": span,
                "source_count": sources,
            }
        )
        if len(connections) == 24:
            break
    return evidence, connections
