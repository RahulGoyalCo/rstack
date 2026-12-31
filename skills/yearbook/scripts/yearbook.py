"""Annual history inventory, evidence sampler and private report builder."""

import argparse
import calendar
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

from insights import redact, select
from readers import collect, discover

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TODAY = datetime.now(timezone.utc).date()


def summarize(records, year, reports, counts_only=False):
    daily = Counter()
    months = [Counter() for _ in range(12)]
    conversations = set()
    hours, weekdays = Counter(), Counter()
    for when, name, sid, body in records:
        month = int(when[5:7]) - 1
        daily[when[:10]] += 1
        months[month][name] += 1
        conversations.add((name, sid))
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
        "stats": stats,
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
    "milestone": (3, "Milestones", "What did I finish this year?"),
    "learning": (3, "Learning", "What got easier with practice?"),
    "open": (3, "Open questions", "Which idea still deserves a try?"),
    "return": (3, "Comebacks", "What did I come back to?"),
    "contrast": (4, "Then and now", "What changed my mind?"),
    "pattern": (4, "A recurring pattern", "What did I do more than once?"),
    "tension": (4, "A closer look", "Where did my plans meet reality?"),
    "blindspot": (4, "A second look", "What did I overlook this year?"),
    "award": (4, "A small distinction", "What small win deserves a prize?"),
    "priorities": (5, "Stop, start, continue", "What will I make room for?"),
    "delegate": (5, "Delegation", "What could I hand off next year?"),
    "letter": (5, "Dear me", "What do I hope I remember?"),
}


def render(data, story, out):
    year, stats = data["year"], data["stats"]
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
    coverage = (
        "Partial year" if partial else "Observed activity"
    ) + f" · {days[0]} to {days[-1]} UTC"
    edition = "Fictional edition" if story.get("fictional") else "Private edition"

    def clean(text, limit):
        if (
            not isinstance(text, str)
            or not text
            or redact(text, limit, names=False) != text
            or any(c in text for c in "<>`[]\\")
        ):
            raise SystemExit("Review length, sensitive details or markup in story")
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
        references(cover)
        subtitle = clean(cover["line"], 68)
    rhythm = data.get("rhythm", {})
    peaks = []
    for key, detail in rhythm.items():
        i = detail["index"]
        value = {
            "weekday": lambda i=i: calendar.day_name[i] + "s",
            "hour": lambda i=i: f"{i:02}:00 UTC",
            "month": lambda i=i: calendar.month_name[i],
        }[key]()
        peaks.append(f"{value} ({detail['prompts']:,})")
    rhythm_line = "Peak prompts by period · " + " · ".join(peaks) if peaks else ""
    md = [f"# Yearbook {year}", edition, subtitle, coverage, "## 01 · " + CHAPTERS[0]]
    pages, public = [], []
    if rhythm_line:
        md.append(rhythm_line)

    def page(chapter, topic, content, caption, style, alternative=None):
        number = len(pages) + 1
        if alternative:
            if (
                not isinstance(alternative, str)
                or redact(alternative, 86) != alternative
                or any(c.isdigit() for c in alternative)
            ):
                raise SystemExit(
                    "Remove identifying details or numbers from share caption"
                )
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
        f"<h2>Your year in numbers</h2><dl>{numbers}</dl><p>{coverage}</p>",
        f"{stats['conversations']:,} conversations",
        "numbers",
    )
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
                f'<i class="level{min(count, 4) if d else "X"}" title="{title}"></i>'
            )
        grids.append(
            f'<div><b>{calendar.month_abbr[month]}</b><div class="grid">{"".join(cells)}</div></div>'
        )
    page(
        1,
        "Active days",
        f'<h2>{stats["days"]:,} days in conversation</h2><div class="calendar">{"".join(grids)}</div><p>Monday first · Darker squares mean more prompts. Pale squares have no recorded activity.<br>{escape(rhythm_line)}</p>',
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
    page(
        1,
        "Monthly rhythm",
        f'<h2>Prompts by assistant</h2><div class="bars">{"".join(bars)}</div><div class="legend">{legend}</div>',
        f"{stats['prompts']:,} human prompts",
        "rhythm",
    )
    cards = story.get("cards", [])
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
    for card in cards:
        label = card["kind"]
        key = card.get("topic", defaults.get(label))
        if label not in defaults or key not in TOPICS:
            raise SystemExit("Unknown reflection type or topic")
        if key in seen_topics:
            raise SystemExit("Duplicate topic")
        seen_topics.add(key)
        ordered.append((key, card))
    last = 1
    for key, card in sorted(ordered, key=lambda pair: list(TOPICS).index(pair[0])):
        ch, topic, caption = TOPICS[key]
        if last != ch:
            md.append(f"## {ch:02} · {CHAPTERS[ch - 1]}")
            last = ch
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
        label, title, body = card["kind"], card["title"], card["body"]
        clean(title, 82)
        clean(body, 480)
        if any(
            len(body) > 40 and body.casefold() in e["text"].casefold()
            for e in data["evidence"]
        ):
            raise SystemExit("Paraphrase the excerpt instead of copying it")
        md.extend([f"### {title}", label + " · " + ", ".join(dates), body])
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
            for n in range(1, 13):
                entry = highlights.get(n)
                if entry:
                    md.append(f"- {calendar.month_name[n]} · {entry}")
                tiles.append(
                    f"<div><small>{calendar.month_abbr[n]}</small><p>{escape(entry or 'No highlight')}</p></div>"
                )
            content = f'<small>02 · {topic}</small><h2>{escape(title)}</h2><div class="tiles">{"".join(tiles)}</div><p>{escape(body)}</p>'
            page(ch, topic, content, caption, "annual", card.get("share"))
            continue
        page(
            ch,
            topic,
            f'<canvas aria-hidden="true"></canvas><div class="copy"><div class="chapter">{ch:02} &nbsp; {CHAPTERS[ch - 1]}</div><small>{topic}</small><h2>{escape(title)}</h2><p>{escape(body)}</p><aside>{label} &nbsp; / &nbsp; {escape(cite)}</aside></div>',
            caption,
            "story " + key,
            card.get("share"),
        )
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
    disclaimer = "Gaps can reflect missing history. Counts cover observed human prompts in UTC. A conversation is a source thread with at least one included prompt."
    md.append(disclaimer)
    vals = {
        "year": year,
        "seed": sum((n + 1) * sum(m.values()) for n, m in enumerate(data["months"]))
        % 100003,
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
    for file, content in [("yearbook.html", result), ("yearbook.md", "\n\n".join(md))]:
        with (out / file).open("x", encoding="utf8") as f:
            f.write(content)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command", choices=["discover", "collect", "render", "analyze", "audit"]
    )
    parser.add_argument("--year", type=int, default=TODAY.year - (TODAY.month == 1))
    parser.add_argument(
        "--source",
        action="append",
        help="NAME or NAME=ROOT. Repeating limits collection to these sources.",
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument("--story", type=Path)
    parser.add_argument("--counts-only", action="store_true")
    parser.add_argument("--endpoint")
    parser.add_argument("--model")
    parser.add_argument("--allow-lan-http", action="store_true")
    parser.add_argument("--exclude", action="append", default=[])
    args = parser.parse_args()
    if args.command not in ("discover", "audit", "collect") and (
        args.source or args.exclude or args.counts_only
    ):
        parser.error("Choose sources and counts-only mode during collection")
    if args.command != "analyze" and (
        args.endpoint or args.model or args.allow_lan_http
    ):
        parser.error("Model options apply only to analyze")
    if not 1970 <= args.year <= TODAY.year:
        parser.error("Choose a year from 1970 through the current UTC year")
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
        print(json.dumps({"stats": data["stats"], "sources": reports}))
        return
    out = args.out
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
        with path.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(json.dumps({"stats": data["stats"], "sources": reports}))
    elif args.command == "analyze":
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
        )


if __name__ == "__main__":
    main()
