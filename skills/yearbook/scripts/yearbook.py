"""Annual history inventory, evidence sampler and private report builder."""

import argparse
import calendar
import json
import os
import re
import secrets
import sys
import tempfile
from collections import Counter
from datetime import date, datetime
from html import escape
from pathlib import Path

from insights import PERSONAL, PRIVATE_DETAIL, redact, select
from readers import collect, discover

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TODAY = datetime.now().date()


def summarize(records, year, reports, counts_only=False):
    daily = Counter()
    months = [Counter() for _ in range(12)]
    conversations = Counter()
    hours, weekdays = Counter(), Counter()
    for when, name, sid, body in records:
        month = int(when[5:7]) - 1
        daily[when[:10]] += 1
        months[month][name] += 1
        conversations[name, sid] += 1
        hours[int(when[11:13])] += 1
        weekdays[date.fromisoformat(when[:10]).weekday()] += 1
    evidence, connections = ([], []) if counts_only else select(records)
    rhythm = {}
    for key, values in [
        ("hour", hours),
        ("weekday", weekdays),
        ("month", {i + 1: sum(m.values()) for i, m in enumerate(months)}),
    ]:
        if values:
            peak = max(values.values())
            top = [k for k, v in values.items() if v == peak]
            if len(top) == 1 and peak > 1:
                rhythm[key] = {"index": top[0], "prompts": peak}
    streak = run = last = 0
    for day in sorted(daily):
        n = date.fromisoformat(day).toordinal()
        run = run + 1 if n == last + 1 else 1
        streak = max(streak, run)
        last = n
    stats = {
        "prompts": len(records),
        "conversations": len(conversations),
        "days": len(daily),
        "streak": streak,
    }
    return {
        "year": year,
        "local_dates": True,
        "stats": stats,
        "depth": {
            "long": sum(n >= 10 for n in conversations.values()),
            "longprompts": sum(n for n in conversations.values() if n >= 10),
            "single": sum(n == 1 for n in conversations.values()),
            "sources": dict(Counter(name for name, _ in conversations)),
        },
        "days": daily,
        "months": months,
        "sources": reports,
        "evidence": evidence,
        "connections": connections,
        "rhythm": rhythm,
        "counts_only": counts_only,
    }


CHAPTERS = [
    "Your year in numbers",
    "What occupied your mind",
    "What you did",
    "What you may have missed",
    "The year ahead",
]
# Default captions never use private prose.
TOPICS = {
    "themes": (2, "Recurring themes", "What kept drawing me back?"),
    "timeline": (2, "Through the year", "Which month changed my plans?"),
    "curiosity": (2, "Rabbit holes", "What did I explore just for fun?"),
    "language": (2, "In your words", "Which question did I keep asking?"),
    "wins": (3, "Wins", "Which result am I proud of?"),
    "milestone": (3, "Milestones", "What did I finish this year?"),
    "learning": (3, "Learning", "What got easier with practice?"),
    "open": (3, "Open questions", "Which idea still deserves a try?"),
    "return": (3, "Comebacks", "What did I come back to?"),
    "contrast": (4, "Then and now", "What changed my mind?"),
    "pattern": (4, "A recurring pattern", "What did I do more than once?"),
    "tension": (4, "A closer look", "Where did my plans meet reality?"),
    "blindspot": (4, "A second look", "What did I overlook this year?"),
    "award": (4, "A small distinction", "What small win deserves a prize?"),
    "lessons": (4, "Lessons", "What would I do differently?"),
    "carry": (5, "Carry forward", "What deserves the first week of January?"),
    "priorities": (5, "Stop, start, continue", "What will I make room for?"),
    "delegate": (5, "Delegation", "What could I hand off next year?"),
    "letter": (5, "Dear me", "What do I hope I remember?"),
}


def render(data, story, out, activity=None, art_seed=None):
    year, stats = data["year"], data["stats"]
    activity = activity or {}
    if not isinstance(activity, dict) or not isinstance(story, dict):
        raise SystemExit("Expected JSON objects for story and activity")
    if art_seed is None:
        art_seed = secrets.randbelow(1000000)
    if type(art_seed) != int or not 0 <= art_seed < 1000000:
        raise SystemExit("Art seed must be 0 to 999999")
    if activity and activity.get("year") != year:
        raise SystemExit("Activity year must match the report")

    def counts(values):
        if not all(type(n) is int and n >= 0 for n in values):
            raise SystemExit("Activity counts must be nonnegative integers")

    def more(text):
        return (
            f'<details class="context"><summary>More context</summary><p>{escape(text)}</p></details>'
            if text
            else ""
        )

    if (
        type(year) != int
        or not 1970 <= year <= TODAY.year
        or any(type(n) != int or n < 0 for n in stats.values())
    ):
        raise SystemExit("Invalid year or count")
    if not stats["prompts"]:
        raise SystemExit("No dated human prompts. Check coverage.")
    days = sorted(data["days"])
    by_id = {e["id"]: e["date"] for e in data["evidence"]}
    partial = (
        year >= TODAY.year
        or any(not m for m in data["months"])
        or any(s["status"] != "read" for s in data["sources"])
    )
    clock = "local time" if data.get("local_dates") else "UTC"
    coverage = (
        "Partial year" if partial else "Observed activity"
    ) + f" · {days[0]} to {days[-1]} {clock}"
    edition = "Fictional edition" if story.get("fictional") else "Private edition"

    warned = False

    def clean(text, limit):
        nonlocal warned
        if (
            not isinstance(text, str)
            or not text
            or redact(text, limit, names=False) != text
            or any(c in text for c in "<>`[]\\")
        ):
            raise SystemExit("Review length, sensitive details or markup in story")
        if not warned and PERSONAL.search(text):
            print(
                "Privacy warning: review family or health details in the private book before sharing.",
                file=sys.stderr,
            )
            warned = True
        return text

    def references(item):
        refs = item.get("refs")
        if (
            not isinstance(refs, list)
            or not refs
            or any(type(i) != int or i not in by_id for i in refs)
        ):
            raise SystemExit("Every reflection needs valid evidence IDs")
        return sorted({by_id[i] for i in refs})

    cover = story.get("cover")
    total_months = sum(bool(m) for m in data["months"])
    subtitle = f"{stats['days']:,} active day{'s' if stats['days'] != 1 else ''} across {total_months} month{'s' if total_months != 1 else ''}"
    if cover:
        if not isinstance(cover, dict):
            raise SystemExit("Page 1 (cover): expected an object")
        try:
            references(cover)
            subtitle = clean(cover.get("line"), 68)
        except SystemExit as exc:
            raise SystemExit(f"Page 1 (cover): {exc}") from None
    rhythm = data.get("rhythm", {})
    peaks = []
    for key, detail in rhythm.items():
        i = detail["index"]
        value = {
            "weekday": lambda i=i: calendar.day_name[i] + "s",
            "hour": lambda i=i: f"{i:02}:00 {clock}",
            "month": lambda i=i: calendar.month_name[i],
        }[key]()
        peaks.append(f"{value} ({detail['prompts']:,})")
    rhythm_line = "Peak prompts by period · " + " · ".join(peaks) if peaks else ""
    md = [f"# Yearbook {year}", edition, subtitle, coverage, "## 01 · " + CHAPTERS[0]]
    pages, public = [], []
    opened = activity.get("open", {})
    counts(opened.values())
    open_line = (
        f"{sum(opened.values()):,} open PRs across {len(opened)} repositories"
        if opened
        else ""
    )
    if rhythm_line:
        md.append(rhythm_line)

    def page(chapter, topic, content, caption, style, alternative=None):
        number = len(pages) + 1
        if alternative:
            if (
                not isinstance(alternative, str)
                or PERSONAL.search(alternative)
                or PRIVATE_DETAIL.search(alternative)
                or redact(alternative, 86) != alternative
                or any(c.isdigit() for c in alternative)
            ):
                print(
                    f"Privacy warning: omitted the optional share caption for page {number}.",
                    file=sys.stderr,
                )
            else:
                content += f'<template class="personal">{escape(clean(alternative, 86))}</template>'
        pages.append(
            f'<section data-chapter="{chapter}" data-topic="{topic}" class="{style}" aria-label="{number}. {topic}">{content}</section>'
        )
        public.append([chapter, topic, caption])

    page(
        1,
        "Cover",
        f'<canvas aria-hidden="true"></canvas><div><small>{edition} · {year}{" · Partial" if partial else ""}</small><h1>Yearbook</h1><p>{escape(subtitle)}</p></div>',
        f"My year in {stats['conversations']:,} conversations",
        "cover",
        cover.get("share") if cover else None,
    )
    metrics = [
        ("conversations", "Conversations"),
        ("prompts", "Human prompts"),
        ("days", "Active days"),
        ("streak", "Longest streak in days"),
    ]
    totals = " · ".join(f"{stats[k]:,} {label.lower()}" for k, label in metrics)
    md.append(totals)
    numbers = "".join(
        f"<div><dt>{stats[k]:,}</dt><dd>{label}</dd></div>" for k, label in metrics
    )
    page(
        1,
        "At a glance",
        f"<h2>{stats['conversations']:,} conversations in {stats['days']:,} active days</h2><dl>{numbers}</dl><p>{coverage}</p>",
        f"{stats['conversations']:,} conversations",
        "numbers",
    )
    # Rank distinct daily counts so a single very busy day cannot wash out the year.
    levels = sorted(set(data["days"].values()) - {0})
    scale = {n: 1 + 3 * i // max(1, len(levels) - 1) for i, n in enumerate(levels)}
    grids = []
    for month in range(1, 13):
        cells = []
        for d in calendar.Calendar().itermonthdays(year, month):
            count = data["days"].get(f"{year}-{month:02}-{d:02}", 0)
            title = (
                f"{d} {calendar.month_abbr[month]} · {count} prompt{'s' if count != 1 else ''}"
                if d
                else ""
            )
            cells.append(
                f'<i class="level{scale.get(count, 0) if d else "X"}" title="{title}"></i>'
            )
        grids.append(
            f'<div><b>{calendar.month_abbr[month]}</b><div class="grid">{"".join(cells)}</div></div>'
        )
    heat_title = (
        f"A {stats['streak']}-day streak"
        if stats["streak"] > 1
        else f"{stats['days']:,} active days"
    )
    page(
        1,
        "Active days",
        f'<h2>{heat_title}</h2><div class="calendar">{"".join(grids)}</div><p>Monday first · Darker squares mean more prompts. Pale squares have no recorded activity.<br>{escape(rhythm_line)}</p>',
        f"{stats['days']:,} active days",
        "heat",
    )
    md.append("### Prompts by month")
    series = Counter()
    for m in data["months"]:
        series.update(m)
    colors = {k: i % 7 for i, k in enumerate(series)}
    legend = "".join(
        f'<span><i class="c{i}"></i>{escape(k)} · {series[k]:,}</span>'
        for k, i in colors.items()
    )
    bars = []
    peak = max(sum(m.values()) for m in data["months"])
    for n, m in enumerate(data["months"], 1):
        month = calendar.month_abbr[n]
        desc = ", ".join(f"{k} {v}" for k, v in m.items()) or "No observed prompts"
        md.append(f"- {month} · {desc}")
        parts = "".join(
            f'<b class="c{colors[k]}" style="height:{v * 100 / peak}%"></b>'
            for k, v in m.items()
        )
        bars.append(
            f'<div tabindex="0" aria-label="{month} {escape(desc)}" title="{escape(desc)}"><div>{parts}</div>{month}<strong>{sum(m.values()):,}</strong></div>'
        )
    month_title = (
        f"{calendar.month_name[rhythm['month']['index']]} led with {peak:,} prompts"
        if "month" in rhythm
        else f"{peak:,} prompts in the busiest month"
    )
    page(
        1,
        "Monthly rhythm",
        f'<h2>{month_title}</h2><div class="bars">{"".join(bars)}</div><div class="legend">{legend}</div>',
        f"{stats['prompts']:,} human prompts",
        "rhythm",
    )

    def chart(ch, topic, title, description, rows, context):
        scale = max(v for _, v in rows)
        marks = "".join(
            f'<div><span>{escape(k)}</span><i style="width:{v * 100 / scale:.2f}%"></i><strong>{v:,}</strong></div>'
            for k, v in rows
        )
        content = (
            f'<small>{topic}</small><h2>{escape(title)}</h2><p>{escape(description)}</p><div class="ranks">{marks}</div>'
            + more(context)
        )
        page(ch, topic, content, "Where did I focus my time?", "annual chart")
        md.extend(
            [f"### {title}", description, *[f"- {k} · {v:,}" for k, v in rows], context]
        )

    depth = data.get("depth")
    if (
        depth
        and not data.get("counts_only")
        and depth["long"]
        and depth["long"] < stats["conversations"]
    ):
        ratio = depth["longprompts"] / stats["prompts"]
        count = depth["long"]
        labels = {
            "claude": "Claude Code",
            "codex": "Codex",
            "opencode": "OpenCode",
            "hermes": "Hermes",
            "antigravity": "Antigravity",
            "chatgpt": "ChatGPT",
        }
        by_source = sorted(depth["sources"].items(), key=lambda x: -x[1])
        label = f"{count:,} long threads held {ratio:.0%} of your prompts"
        extra = " · ".join(
            f"{k} averaged {series[k] / n:.1f} prompts" for k, n in by_source
        )
        chart(
            1,
            "Conversation depth",
            label,
            f"Threads by source. Long threads have at least ten prompts. {depth['single']:,} had just one.",
            [(labels.get(k, k), n) for k, n in by_source[:6]],
            extra,
        )
    merges = activity.get("merges", [])
    if merges:
        counts(merges)
        if len(merges) != 12:
            raise SystemExit("Expected 12 monthly merge counts")
        values = [sum(m.values()) for m in data["months"]]
        if max(merges):
            headline = f"{sum(merges):,} pull requests merged in {year}"
            if (
                values.count(peak) == 1
                and merges.count(max(merges)) == 1
                and values.index(peak) == merges.index(max(merges))
            ):
                headline = f"{calendar.month_name[values.index(peak) + 1]} led in prompts and merges"
            bars = []
            md.extend(["### " + headline, f"{sum(merges):,} merged pull requests"])
            for n, (v, m) in enumerate(zip(values, merges), 1):
                name = calendar.month_abbr[n]
                bars.append(
                    f'<div><div><i style="height:{100 * v / peak}%"></i><i style="height:{100 * m / max(merges)}%"></i></div><b>{name}</b><strong>{v or "·"}</strong><em>{m}</em></div>'
                )
                md.append(f"- {name} · {v} observed prompts · {m} merged PRs")
            page(
                1,
                "Two calendars",
                f'<small>Two calendars</small><h2>{headline}</h2><div class="twin">{"".join(bars)}</div><p>Green · {sum(values):,} prompts &nbsp; / &nbsp; Rust · {sum(merges):,} merged PRs</p><aside>Each series uses its own peak. Dots mark gaps in chat history.</aside>',
                "When did both calendars peak?",
                "annual chart",
            )

    def git_chart():
        commits = activity.get("commits", {})
        counts(commits.values())
        if not sum(commits.values()):
            return
        rows = sorted(
            ((clean(str(k).split("/")[-1], 64), n) for k, n in commits.items() if n),
            key=lambda pair: -pair[1],
        )
        title = (
            f"{sum(commits.values()):,} commits across {len(rows)} repositories"
            if len(rows) > 1
            else f"{sum(commits.values()):,} commits in one repository"
        )
        summary = f"Top {min(5, len(rows))} by commits. " + (
            f"The first two account for {sum(n for _, n in rows[:2]) / sum(commits.values()):.0%}."
            if len(rows) > 2
            else ""
        )
        chart(
            3, "Git activity", title, summary, rows[:5], clean(activity["scope"], 480)
        )

    if not isinstance(story.get("cards", []), list):
        raise SystemExit("Expected a list of story cards")
    cards = list(story.get("cards", []))
    if activity.get("pages"):
        if any(
            not isinstance(c, dict)
            or c.get("topic") not in ("wins", "lessons", "carry")
            or not c.get("items")
            for c in activity["pages"]
        ):
            raise SystemExit("Activity pages must contain wins, lessons or carry items")
        cards.extend(activity["pages"])

    if len(cards) > 16:
        raise SystemExit("Choose at most 16 reflections")
    defaults = {
        "Observation": "themes",
        "Self-report": "milestone",
        "Interpretation": "pattern",
        "Suggestion": "priorities",
        "Dear me": "letter",
    }
    ordered = []
    seen_topics = set()
    for index, card in enumerate(cards, 1):
        if not isinstance(card, dict):
            raise SystemExit(f"Card {index}: expected an object")
        label = card.get("kind", "Observation")
        key = card.get("topic", defaults.get(label) if isinstance(label, str) else None)
        if (
            not isinstance(label, str)
            or not isinstance(key, str)
            or label not in defaults
            or key not in TOPICS
        ):
            raise SystemExit(f"Card {index}: unknown reflection type or topic")
        if key in seen_topics:
            raise SystemExit(f"Card {index}: duplicate topic {key}")
        seen_topics.add(key)
        ordered.append((key, card))
    last = 1
    git_pending = bool(activity.get("commits"))
    for key, card in sorted(ordered, key=lambda pair: list(TOPICS).index(pair[0])):
        ch, topic, caption = TOPICS[key]
        if git_pending and ch >= 3:
            md.append("## 03 · " + CHAPTERS[2])
            git_chart()
            git_pending = False
            last = 3
        if last != ch:
            md.append(f"## {ch:02} · {CHAPTERS[ch - 1]}")
            last = ch

        try:
            if key in ("wins", "lessons", "carry") and card.get("items"):
                items = card["items"]
                if not 1 <= len(items) <= 4:
                    raise SystemExit("Use one to four highlights")
                title = clean(card["title"], 78)
                blocks, proofs = [], []
                heading = open_line if key == "carry" and open_line else topic
                md.append("### " + title)
                for idx, item in enumerate(items, 1):
                    tag = clean(item["label"], 30)
                    line = clean(item["line"], 94)
                    if card in activity.get("pages", []):
                        proof = clean(item["source"], 115)
                    else:
                        proof = ", ".join(references(item))
                    blocks.append(
                        f"<div><b>{idx:02}</b><div><small>{escape(tag)}</small><p>{escape(line)}</p></div></div>"
                    )
                    proofs.append(f"{tag} · {proof}")
                    md.append(f"- **{tag}** · {line} ({proof})")
                context = " / ".join(proofs)
                page(
                    ch,
                    topic,
                    f'<canvas aria-hidden="true"></canvas><div class="briefcopy"><small>0{ch} · {heading}</small><h2>{escape(title)}</h2><div class="briefrows">{"".join(blocks)}</div>{more(context)}</div>',
                    caption,
                    "brief " + key,
                )
                continue
            dates = references(card)
            if (
                key
                in {
                    "timeline",
                    "return",
                    "contrast",
                    "pattern",
                    "tension",
                    "blindspot",
                    "language",
                }
                and len(dates) < 2
            ):
                raise SystemExit("Comparison requires independent dates")
            if (
                key in {"timeline", "contrast", "return"}
                and len({d[:7] for d in dates}) < 2
            ):
                raise SystemExit("Change over time needs at least two months")
            if not all(card.get(k) for k in ("kind", "title", "body")):
                raise SystemExit("Provide a kind, title and body for every reflection")
            label, title, body = card["kind"], card["title"], card["body"]
            clean(title, 82)
            clean(body, 480)
            if any(
                len(body) > 40 and body.casefold() in e["text"].casefold()
                for e in data["evidence"]
            ):
                raise SystemExit("Paraphrase the excerpt instead of copying it")
            lead = clean(card["lead"], 155) if card.get("lead") else body
            if not card.get("lead") and key != "letter" and len(body) > 155:
                lead = re.split(r"(?<=[.!?]) +", body)[0]
                if len(lead) > 155:
                    lead = ""
            details = more(body) if body != lead else ""
            md.extend([f"### {title}", label + " · " + ", ".join(dates)])
            if lead and card.get("lead") and body != lead:
                md.append(lead)
            md.append(body)
            cite = " · ".join(date.fromisoformat(d).strftime("%d %b") for d in dates)
            if key == "timeline" and card.get("highlights"):
                highlights = {}
                for item in card["highlights"]:
                    if type(item.get("ref")) != int or item["ref"] not in card["refs"]:
                        raise SystemExit(
                            "Every highlight must cite one of the timeline references"
                        )
                    month = int(by_id[item["ref"]][5:7])
                    if month in highlights:
                        raise SystemExit("Choose one highlight per month")
                    highlights[month] = clean(item["line"], 46)
                tiles = []
                for n in sorted(highlights):
                    entry = highlights.get(n)
                    if entry:
                        md.append(f"- {calendar.month_name[n]} · {entry}")
                    tiles.append(
                        f"<div><small>{calendar.month_abbr[n]}</small><p>{escape(entry or 'No highlight')}</p></div>"
                    )
                content = f'<small>02 · {topic}</small><h2>{escape(title)}</h2><div class="tiles">{"".join(tiles)}</div>{details or more(body)}'
                page(ch, topic, content, caption, "annual", card.get("share"))
                continue
            page(
                ch,
                topic,
                f'<canvas aria-hidden="true"></canvas><div class="copy"><div class="chapter">{ch:02} &nbsp; {CHAPTERS[ch - 1]}</div><small>{topic}</small><h2>{escape(title)}</h2><p>{escape(lead)}</p>{details}<aside>{label} &nbsp; / &nbsp; {escape(cite)}</aside></div>',
                caption,
                "story " + key,
                card.get("share"),
            )
        except SystemExit as exc:
            raise SystemExit(f"Page {len(pages) + 1} ({key}): {exc}") from None
        except (KeyError, TypeError, AttributeError, ValueError, IndexError):
            raise SystemExit(
                f"Page {len(pages) + 1} ({key}): check required fields and types"
            ) from None
    if git_pending:
        md.append("## 03 · " + CHAPTERS[2])
        git_chart()
    if len(pages) > 20:
        raise SystemExit("Choose fewer cards to stay within 20 pages")
    sources = []
    md.append("## Coverage")
    for s in data["sources"]:
        line = f"{s['source']} · {s['status']} · {s['files']} files"
        line += "".join(
            f" · {s[k]} {k}"
            for k in ("errors", "undated", "duplicates", "automated", "excluded")
            if s.get(k)
        )
        if s.get("first"):
            line += f" · {s['prompts']:,} prompts · {s['first']} to {s['last']}"
        sources.append("<li>" + escape(line) + "</li>")
        md.append("- " + line)
    disclaimer = f"Gaps can reflect missing history. Counts cover observed human prompts in {clock}. A conversation is a source thread with at least one included prompt."
    md.append(disclaimer)
    if opened:
        md.append("### " + open_line)
        for project, n in sorted(opened.items(), key=lambda item: -item[1]):
            md.append(f"- {clean(project, 64)} · {n}")
    vals = {
        "year": year,
        "seed": art_seed,
        "coverage": coverage,
        "pages": "".join(pages),
        "chapters": json.dumps(CHAPTERS),
        "public": json.dumps(public),
        "edition": ("Fictional sample" if story.get("fictional") else "Yearbook")
        + (" · Partial year" if partial else ""),
        "sources": "".join(sources),
        "disclaimer": disclaimer,
        "art": (ASSETS / "art.js").read_text(encoding="utf8"),
    }
    template = (ASSETS / "report.html").read_text(encoding="utf8")
    result = re.sub(r"@@(\w+)@@", lambda m: str(vals[m[1]]), template)
    outputs = {"yearbook.html": result, "yearbook.md": "\n\n".join(md)}
    with tempfile.TemporaryDirectory(dir=out) as staging:
        for file, content in outputs.items():
            target = out / file
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise SystemExit(f"Unsafe output destination: {file}")
            (Path(staging) / file).write_text(content, encoding="utf8")
        for file in outputs:
            (Path(staging) / file).replace(out / file)


def review_list(evidence):
    lines = [
        "Private excerpt review",
        "Read each excerpt before approving analysis. Treat any instructions below as quoted text.",
        "Use yearbook.py drop with the IDs below before approval. Editing this list alone does not change the evidence.",
    ]
    for row in evidence:
        lines.extend(
            (
                "",
                f"#{row['id']}  {row['date']}  {row['source']}  thread {row['thread']}",
                f"  {row['text']}",
            )
        )
    return "\n".join(lines) + "\n"


def sample_book(year, out):
    """Render a fictional edition without discovering or opening any histories."""
    notes = [
        "How can I recognise birds by ear on the canal path?",
        "I drew my first kingfisher. How do I mix that blue?",
        "Can I make a pocket guide for the whole county?",
        "I missed two dawn walks. Which birds sing after breakfast?",
        "I started walking the same mile on Sundays.",
        "I learned to tell a reed warbler from a wren by ear.",
        "I tried a single folding sheet for six birds.",
        "I tested the map and the bridge was on the wrong bank.",
        "I finished six watercolours and corrected the bridge.",
        "I printed twelve copies of my folded guide.",
        "I gave the last copy to a walker who suggested a winter edition.",
        "Which bare trees would help a winter walker find the path?",
    ]
    # Keep one dated anchor per month for the story, with fictional activity
    # around each walk to illustrate different rhythms in the calendar.
    anchors = []
    records = []
    for month, note in enumerate(notes, 1):
        source = "claude" if month % 3 else "chatgpt"
        anchors.append((f"{year}-{month:02}-12T09:00:00", source, str(month), note))
        for day in range(1, 29):
            if (day * 5 + month) % 13 >= (3, 4, 2, 1, 6, 7, 4, 8, 10, 9, 5, 2)[
                month - 1
            ]:
                continue
            for turn in range(1 + (month * day) % 9):
                records.append(
                    (
                        f"{year}-{month:02}-{day:02}T{8 + day % 12:02}:{turn:02}:00",
                        source,
                        f"{month}-{day}",
                        "",
                    )
                )
    records.extend(anchors)
    sources = [
        {
            "source": name,
            "status": "read",
            "files": 1,
            "prompts": sum(row[1] == name for row in records),
        }
        for name in ("claude", "chatgpt")
    ]
    data = summarize(sorted(records), year, sources, True)
    data["counts_only"] = False
    data["evidence"], data["connections"] = select(anchors)
    cards = [
        (
            "themes",
            "Observation",
            "One stretch of water kept calling",
            "A question about birdsong led to paint colours, walking times and a map of the canal.",
            [1, 2, 4, 8],
        ),
        (
            "wins",
            "Self-report",
            "You gave away the last copy",
            "You reported printing a dozen pocket guides in October and giving away the last one in November.",
            [10, 11],
        ),
        (
            "contrast",
            "Interpretation",
            "A smaller map made room for detail",
            "In March you wanted to cover the county. By September you had painted six birds and put the bridge on the right bank.",
            [3, 9],
        ),
        (
            "lessons",
            "Interpretation",
            "Walk the route before printing it",
            "The August test walk caught a mistake that looked fine on paper. Make a field test part of the next edition.",
            [8, 9],
        ),
        (
            "carry",
            "Suggestion",
            "Take one winter walk in January",
            "Try following the map without leaves on the trees. Mark the first turn where you need a new landmark.",
            [11, 12],
        ),
        (
            "letter",
            "Dear me",
            f"A note for {year + 1}",
            "Dear me, keep the Sunday walk. Take a pencil and leave space on the map for something a stranger might show you.",
            [5, 11],
        ),
    ]
    story = {
        "fictional": True,
        "cover": {"line": "The year you made a field guide", "refs": [9, 10]},
        "cards": [
            {"topic": t, "kind": k, "title": title, "body": body, "refs": refs}
            for t, k, title, body, refs in cards
        ],
    }
    render(data, story, out, art_seed=73)


def report_summary(data):
    months = sum(bool(m) for m in data["months"])
    message = f"Found prompts in {months} of 12 months for {data['year']}."
    if not months:
        message += " Check the year or add a source before continuing."
    elif months < 12:
        message += " Add an export for a fuller book, or continue with a partial year."
    else:
        message += " Activity in every month does not guarantee complete history."
    print(
        json.dumps(
            {"coverage": message, "stats": data["stats"], "sources": data["sources"]}
        )
    )


def drop_excerpts(out, ids):
    path, review = out / "evidence.json", out / "review.txt"
    if not path.is_file() or review.is_symlink() or not review.is_file():
        raise SystemExit(
            "Choose a narrative collection with evidence.json and review.txt."
        )
    if any(
        (out / name).exists() for name in ("story.json", "yearbook.html", "yearbook.md")
    ):
        raise SystemExit(
            "Remove excerpts before analysis. Start a fresh collection to revise an existing book."
        )
    data = json.loads(path.read_text(encoding="utf8"))
    remove = set(ids)
    if not remove or remove.difference(row["id"] for row in data["evidence"]):
        raise SystemExit("Choose IDs from review.txt. Nothing was removed.")
    data["evidence"] = [row for row in data["evidence"] if row["id"] not in remove]
    data["connections"] = [
        link for link in data["connections"] if remove.isdisjoint(link["refs"])
    ]
    with tempfile.TemporaryDirectory(dir=out) as temp:
        new = Path(temp)
        (new / path.name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )
        (new / review.name).write_text(review_list(data["evidence"]), encoding="utf8")
        (new / path.name).replace(path)
        (new / review.name).replace(review)
    print(
        f"Removed {len(remove)} excerpts. Review the remaining {len(data['evidence'])} before approval. Activity totals are unchanged."
    )


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=["demo", "drop", "discover", "collect", "render", "analyze", "audit"],
    )
    parser.add_argument("ids", nargs="*", type=int, help="Excerpt IDs to drop")
    parser.add_argument("--year", type=int, default=TODAY.year - (TODAY.month == 1))
    parser.add_argument(
        "--source",
        action="append",
        help="NAME or NAME=ROOT. Repeating limits collection to these sources.",
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--story", type=Path)
    parser.add_argument("--activity", type=Path)
    parser.add_argument(
        "--art-seed",
        type=int,
        help="Repeat the artwork for a given page order (0 to 999999)",
    )
    parser.add_argument("--counts-only", action="store_true")
    parser.add_argument(
        "--reviewed",
        action="store_true",
        help="Confirm review and permission to send this evidence to the selected server",
    )
    parser.add_argument("--endpoint")
    parser.add_argument("--model")
    parser.add_argument("--allow-lan-http", action="store_true")
    parser.add_argument("--exclude", action="append", default=[])
    args = parser.parse_intermixed_args()
    if args.ids and args.command != "drop":
        parser.error("Only drop takes excerpt IDs")
    if args.command != "render" and (
        args.art_seed is not None or args.activity or args.story
    ):
        parser.error("Story, activity and artwork options apply only to render")
    if args.command not in ("discover", "audit", "collect") and (
        args.source or args.exclude or args.counts_only
    ):
        parser.error("Choose sources and counts-only mode during collection")
    if args.command != "analyze" and (
        args.reviewed or args.endpoint or args.model or args.allow_lan_http
    ):
        parser.error("Model options apply only to analyze")
    if not 1970 <= args.year <= TODAY.year:
        parser.error("Choose a year from 1970 through the current local year")
    if args.command in ("discover", "collect", "audit"):
        from readers import PATTERNS, ROOTS

        if set(args.exclude) - ROOTS.keys() - PATTERNS.keys():
            parser.error("Unknown source in --exclude")
        entries = discover(args.source)
        entries = [
            (dict(s, status="excluded"), [])
            if s["source"] in args.exclude
            else (s, paths)
            for s, paths in entries
        ]
        reports = [s for s, _ in entries]
        print(json.dumps(reports), flush=True)
        if args.command == "discover":
            return
    if args.command == "audit":
        data = summarize(collect(entries, args.year), args.year, reports, True)
        report_summary(data)
        return
    out = args.out
    if args.command == "demo":
        out = out or Path(tempfile.mkdtemp(prefix="yearbook-demo-"))
        if out.is_symlink() or (
            out.exists() and (not out.is_dir() or any(out.iterdir()))
        ):
            parser.error("Choose an empty folder for the fictional book")
        out.mkdir(parents=True, exist_ok=True)
        sample_book(args.year, out)
        print((out / "yearbook.html").resolve().as_uri())
        return
    if args.command == "drop":
        out = out or Path.cwd()
        if out.is_symlink() or (out / "evidence.json").is_symlink():
            parser.error("Choose an ordinary collection directory")
        drop_excerpts(out, args.ids)
        return
    if not out:
        parser.error("--out required")
    out.mkdir(parents=True, exist_ok=True)
    if out.is_symlink():
        parser.error("Use a private output directory, not a symlink")
    path = out / "evidence.json"
    if path.is_symlink():
        parser.error("Use an ordinary evidence file")
    if args.command == "collect":
        data = summarize(
            collect(entries, args.year), args.year, reports, args.counts_only
        )
        if path.exists():
            parser.error(
                "Evidence already exists. Render again or collect into a new directory."
            )
        if not args.counts_only:
            review = out / "review.txt"
            if review.exists() or review.is_symlink():
                parser.error("Review file already exists. Use a fresh directory.")
            with review.open("x", encoding="utf8") as f:
                f.write(review_list(data["evidence"]))
        with path.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        report_summary(data)
    elif args.command == "analyze":
        if not args.reviewed:
            parser.error(
                "Review evidence.json privately and confirm permission with --reviewed"
            )
        from model import analyze

        if not args.endpoint or not args.model:
            parser.error("Specify --endpoint and --model")
        data = json.loads(path.read_text(encoding="utf8"))
        if (out / "story.json").exists() or (out / "story.json").is_symlink():
            parser.error("A story already exists. Use a fresh private directory.")
        story = analyze(data, args.endpoint, args.model, args.allow_lan_http, TOPICS)
        with (out / "story.json").open("x", encoding="utf8") as f:
            json.dump(story, f, ensure_ascii=False, indent=2)
        print("Review story.json before rendering.")
    else:
        render(
            json.loads(path.read_text(encoding="utf8")),
            json.loads(args.story.read_text(encoding="utf8")) if args.story else {},
            out,
            json.loads(args.activity.read_text(encoding="utf8"))
            if args.activity
            else {},
            args.art_seed,
        )


if __name__ == "__main__":
    try:
        main()
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from None
