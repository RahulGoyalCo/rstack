"""Read only named conversation formats. Never run transcript content."""

import json
import os
import re
import sqlite3
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

HOME = Path.home()
ROOTS = {
    "codex": Path(os.getenv("CODEX_HOME") or HOME / ".codex"),
    "claude": Path(os.getenv("CLAUDE_CONFIG_DIR") or HOME / ".claude"),
    "gemini": Path(os.getenv("GEMINI_CLI_HOME") or HOME) / ".gemini",
    "pi": Path(os.getenv("PI_CODING_AGENT_DIR") or HOME / ".pi/agent"),
    "copilot": HOME / ".copilot",
    "hermes": Path(os.getenv("HERMES_HOME") or HOME / ".hermes"),
    "opencode": Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share") / "opencode",
    "antigravity": HOME / ".gemini/antigravity",
    "cursor": HOME / ".cursor",
    "windsurf": HOME / ".codeium/windsurf",
    "cowork": HOME / "Library/Application Support/Claude/local-agent-mode-sessions",
    "aider": HOME / ".aider.chat.history.md",
}
PATTERNS = {
    "hermes": ["state.db"],
    "opencode": ["opencode.db"],
    "antigravity": ["brain/*/.system_generated/logs/transcript*.jsonl"],
    "messages": ["messages.json", "messages.jsonl"],
    "gemini-export": ["MyActivity.json"],
    "codex": ["sessions/**/*.jsonl*", "archived_sessions/**/*.jsonl*"],
    "claude": ["projects/*/*.jsonl"],
    "pi": ["sessions/**/*.jsonl"],
    "gemini": ["tmp/*/chats/session-*.json", "tmp/*/chats/session-*.jsonl"],
    "copilot": ["session-state/*/events.jsonl"],
    "chatgpt": ["conversations.json", "conversations-*.json"],
    "claude-export": ["conversations.json"],
}


def discover(specs):
    entries = []
    for spec in specs or ROOTS:
        name, sep, path = spec.partition("=")
        if name not in ROOTS and name not in PATTERNS:
            raise SystemExit("Unknown source: " + name)
        if not sep and name not in ROOTS:
            raise SystemExit("Export needs a path")
        root = Path(path).expanduser() if sep else ROOTS[name]
        if not sep and not specs and not root.exists():
            continue
        files = []
        if name in PATTERNS:
            if sep and root.is_file():
                files = [root]
            elif root.is_dir():
                for pattern in PATTERNS[name]:
                    for p in root.glob(pattern):
                        if (
                            p.is_file()
                            and p.name.endswith(
                                (".jsonl", ".jsonl.zst", ".json", ".db")
                            )
                            and p.resolve().is_relative_to(root.resolve())
                        ):
                            if name == "antigravity":
                                if p.name not in (
                                    "transcript.jsonl",
                                    "transcript_full.jsonl",
                                ):
                                    continue
                                full = p.with_name("transcript_full.jsonl")
                                if p != full and full.is_file() and full.stat().st_size:
                                    continue
                            files.append(p)
        status = (
            "unsupported"
            if name not in PATTERNS
            else "available"
            if files
            else "skipped"
        )
        entries.append(
            ({"source": name, "status": status, "files": len(files)}, sorted(files))
        )
    return entries


def timestamp(value):
    if isinstance(value, (float, int)):
        dt = datetime.fromtimestamp(
            value / 1000 if value > 100000000000 else value, timezone.utc
        )
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("ambiguous date")
    return dt.astimezone().isoformat(timespec="microseconds")


def extract(value):
    if isinstance(value, str):
        return value
    return " ".join(
        v if isinstance(v, str) else v.get("text", "")
        for v in value or []
        if isinstance(v, str)
        or isinstance(v, dict)
        and v.get("type") in ("text", "input_text", None)
    )


def export_documents(path, report):
    """Read only conversation JSON from an explicitly selected export, never extract."""
    if path.suffix.lower() != ".zip":
        yield from documents(path, report)
        return
    pattern = (
        r"conversations(?:-\d+)?\.json"
        if report["source"] == "chatgpt"
        else r"conversations\.json"
    )
    with zipfile.ZipFile(path) as archive:
        matches = 0
        budget = 1024**3
        for entry in archive.infolist():
            parts = entry.filename.split("/")
            if not re.fullmatch(pattern, parts[-1]):
                continue
            if "__MACOSX" in parts:
                continue
            if (
                any(part in ("", ".", "..") for part in parts)
                or "\\" in entry.filename
                or ":" in entry.filename
            ):
                report["errors"] += 1
                continue
            matches += 1
            if entry.file_size > min(budget, 256 * 1024**2):
                report["errors"] += 1
                report["last_error"] = "ExportSizeLimit"
                continue
            budget -= entry.file_size
            try:
                with archive.open(entry) as stream:
                    chats = json.load(stream)
                if not isinstance(chats, list):
                    raise TypeError
            except (
                TypeError,
                ValueError,
                RuntimeError,
                zipfile.BadZipFile,
                OSError,
                EOFError,
                RecursionError,
            ) as exc:
                report["errors"] += 1
                report["last_error"] = type(exc).__name__
                continue
            yield chats
            del chats
        if not matches:
            report["errors"] += 1
            report["last_error"] = "MissingConversationsJSON"


def documents(path, report):
    if path.name.endswith(".zst"):
        try:
            from compression import zstd

            stream = zstd.open(path, "rt", encoding="utf8")
        except ImportError:
            import zstandard

            stream = zstandard.open(path, "rt", encoding="utf8")
    else:
        stream = path.open(encoding="utf8")
    with stream:
        if path.suffix == ".json":
            yield json.load(stream)
        else:
            for line in stream:
                if line.strip():
                    try:
                        yield json.loads(line)
                    except ValueError:
                        report["errors"] += 1


def database_rows(name, path, report):
    # Read live WAL snapshots only when SQLite can use existing sidecars.
    wal = Path(str(path) + "-wal")
    if wal.exists() and not Path(str(path) + "-shm").exists():
        raise ValueError("Incomplete SQLite snapshot")
    uri = path.resolve().as_uri() + "?mode=ro"
    if not wal.exists():
        uri += "&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        if name == "hermes":
            for sid, ts, body, origin in db.execute("""
                SELECT m.session_id,m.timestamp,m.content,s.source
                FROM messages m JOIN sessions s ON s.id=m.session_id
                WHERE m.role='user' AND s.parent_session_id IS NULL
            """):
                if str(origin).lower() in (
                    "cron",
                    "subagent",
                    "automation",
                    "delegate",
                ):
                    report["excluded"] += 1
                    continue
                if isinstance(body, str) and body.startswith("[{"):
                    try:
                        body = extract(json.loads(body))
                    except ValueError:
                        pass
                yield sid, ts, body or ""
        else:
            current = None
            parts = []
            for mid, sid, ts, raw in db.execute("""
                SELECT m.id,m.session_id,m.time_created,p.data
                FROM message m JOIN part p ON p.message_id=m.id
                JOIN session s ON s.id=m.session_id
                WHERE s.parent_id IS NULL AND json_extract(m.data,'$.role')='user'
                ORDER BY m.id,p.id
            """):
                if current and mid != current[0]:
                    if parts:
                        yield current[1], current[2], " ".join(parts)
                    parts = []
                current = (mid, sid, ts)
                part = json.loads(raw)
                if (
                    part.get("type") == "text"
                    and not part.get("synthetic")
                    and not part.get("ignored")
                ):
                    parts.append(part["text"])
            if parts:
                yield current[1], current[2], " ".join(parts)


def export_rows(name, chat, report):
    if name == "chatgpt":
        sid = chat.get("id") or chat["conversation_id"]
        mapping = chat["mapping"]
        nodes = mapping.values()
        cursor = chat.get("current_node")
        if cursor:
            nodes, seen = [], set()
            while cursor:
                if (
                    not isinstance(cursor, str)
                    or cursor in seen
                    or not isinstance(mapping.get(cursor), dict)
                ):
                    report["errors"] += 1
                    break
                seen.add(cursor)
                node = mapping[cursor]
                nodes.append(node)
                cursor = node.get("parent")
    else:
        sid, nodes = chat["uuid"], chat["chat_messages"]
    for node in nodes:
        try:
            if name == "chatgpt":
                m = node["message"]
                if (
                    m is None
                    or m["author"]["role"] != "user"
                    or (m.get("metadata") or {}).get(
                        "is_visually_hidden_from_conversation"
                    )
                ):
                    continue
                parts = m["content"]["parts"]
                if not isinstance(parts, list):
                    raise TypeError
                body, stamp = extract(parts), m.get("create_time")
            else:
                if node["sender"] != "human":
                    continue
                body = node.get("text") or extract(node.get("content"))
                stamp = node.get("created_at")
            if not isinstance(body, str):
                raise TypeError
            body.encode("utf8")
            yield sid, stamp, body
        except (KeyError, TypeError, AttributeError, UnicodeError):
            report["errors"] += 1


def codex_text(body):
    return re.sub(
        r"</?image(?:\s+[^>]*)?>|<<ImageDisplayed>>|<image_placeholder>",
        "",
        body,
        flags=re.IGNORECASE,
    ).strip()


GEMINI_HOOK = re.compile(r"^<hook_context(?:\s|/?>)", re.IGNORECASE)


def gemini_rows(path, report):
    """Replay the journal before counting. Non-user IDs can be rewind targets."""
    sid = str(path)
    active = {}
    for record in documents(path, report):
        if not isinstance(record, dict):
            report["errors"] += 1
            continue
        sid = record.get("sessionId") or sid
        if record.get("kind") == "subagent":
            report["automated"] += 1
            return
        if "$rewindTo" in record:
            target = record["$rewindTo"]
            # Gemini discards the target too and clears unknown checkpoints.
            if not isinstance(target, str) or target not in active:
                if target:
                    report["errors"] += 1
                active.clear()
            else:
                while active.popitem()[0] != target:
                    pass
            continue
        patch = record.get("$patch")
        if isinstance(patch, dict):
            if any(
                not isinstance(patch.get(field, []), list)
                for field in ("removeIds", "orderIds")
            ):
                report["errors"] += 1
                continue
            for key in patch.get("removeIds", []):
                if isinstance(key, str):
                    active.pop(key, None)
            for key in patch.get("orderIds", []):
                if isinstance(key, str) and key in active:
                    active[key] = active.pop(key)
            continue
        messages = record.get("messages", [record])
        if not isinstance(messages, list):
            report["errors"] += 1
            continue
        for m in messages:
            if not isinstance(m, dict) or not m.get("type"):
                continue
            key = m.get("id")
            if not isinstance(key, str) or not key:
                key = object()
            active[key] = None
            if m["type"] != "user":
                continue
            try:
                raw = extract(m.get("content")).strip()
                body = extract(m.get("displayContent")).strip() or raw
            except (TypeError, AttributeError):
                report["errors"] += 1
                continue
            if (
                m.get("isSynthetic")
                or m.get("isSystem")
                or m.get("isCommand")
                or m.get("isSlashCommand")
                or GEMINI_HOOK.match(raw)
                or GEMINI_HOOK.match(body)
                or body.startswith(
                    (
                        "<session_context>",
                        "This is the Gemini CLI. We are setting up the context",
                    )
                )
                or re.match(r"^/[\w:.-]+(?:\s|$)", body)
            ):
                report["excluded"] += 1
                continue
            active[key] = (sid, m.get("timestamp"), body)
    yield from (row for row in active.values() if row is not None)


def rows(name, path, report):
    if name in ("chatgpt", "claude-export"):
        for chats in export_documents(path, report):
            for chat in chats:
                try:
                    yield from export_rows(name, chat, report)
                except (KeyError, TypeError, AttributeError):
                    report["errors"] += 1
        return
    if name == "gemini":
        yield from gemini_rows(path, report)
        return
    if name in ("hermes", "opencode"):
        yield from database_rows(name, path, report)
        return
    sid = str(path)
    fallback = []
    primary = set()
    for item in documents(path, report):
        if name == "antigravity":
            if item.get("type") == "USER_INPUT":
                query = re.search(
                    r"<USER_REQUEST>(.*?)</USER_REQUEST>", item["content"], re.DOTALL
                )
                if query:
                    yield str(path.parent), item.get("created_at"), query[1]
                else:
                    report["errors"] += 1
        elif name == "messages":
            for chat in item if isinstance(item, list) else [item]:
                for m in chat.get("messages", [chat]):
                    if m.get("role") == "user":
                        yield (
                            chat.get("conversation_id") or m.get("session_id") or sid,
                            m.get("timestamp") or m.get("created_at"),
                            extract(m.get("content")),
                        )
        elif name == "gemini-export":
            for m in item:
                if m.get("header") in ("Gemini Apps", "Gemini", "Bard") and m.get(
                    "title", ""
                ).startswith("Prompted "):
                    yield m.get("titleUrl") or sid, m.get("time"), m["title"][9:]
        elif name == "codex":
            p = item.get("payload") or {}
            kind = item.get("type")
            if kind == "session_meta":
                if (
                    isinstance(p.get("source"), dict)
                    and "subagent" in p["source"]
                    or p.get("source") in ("exec", "subagent", "automation")
                ):
                    report["automated"] += 1
                    return
                sid = p.get("id") or sid
            elif (
                kind == "response_item"
                and p.get("type") == "message"
                and p.get("role") == "user"
            ):
                body = codex_text(extract(p.get("content")))
                primary.add(" ".join(body.split()))
                yield sid, item.get("timestamp"), body
            elif kind == "event_msg" and p.get("type") == "user_message":
                fallback.append(
                    (sid, item.get("timestamp"), codex_text(p.get("message", "")))
                )
        elif name == "copilot" and item.get("type") == "user.message":
            yield (
                str(path.parent),
                item.get("timestamp"),
                extract(item["data"]["content"]),
            )
        elif name in ("claude", "pi"):
            if item.get("type") == "session":
                sid = item.get("id") or sid
            m = item.get("message") or {}
            if (
                item.get("type") in ("user", "message")
                and m.get("role") == "user"
                and not any(
                    item.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary")
                )
            ):
                yield (
                    item.get("sessionId") or sid,
                    item.get("timestamp"),
                    extract(m.get("content")),
                )
    yield from (r for r in fallback if " ".join(r[2].split()) not in primary)


def collect(entries, year):
    records, seen = [], set()
    for report, files in entries:
        if not files:
            continue
        name = report["source"]
        report.update(
            errors=0, automated=0, undated=0, duplicates=0, prompts=0, excluded=0
        )
        for path in files:
            try:
                for sid, raw, body in rows(name, path, report):
                    body = body.strip()
                    if not sid:
                        report["errors"] += 1
                        continue
                    if name == "claude" and body.startswith(
                        (
                            "[Request interrupted by user",
                            "<bash-stdout",
                            "<bash-stderr",
                            "<bash-input",
                            "<shell-output",
                            "<shell-stdout",
                            "<shell-stderr",
                        )
                    ):
                        report["excluded"] += 1
                        continue
                    if not body or body.startswith(
                        (
                            "# AGENTS.md instructions",
                            "<environment_context>",
                            "<system-reminder>",
                            "<task-notification>",
                            "<command-name>",
                            "<local-command",
                            "<codex_delegation>",
                            "<turn_aborted>",
                            "Automation:",
                            "<command-message>",
                            "<local-command-stdout>",
                            "<ide_opened_file>",
                            "<subagent_notification>",
                            "This session is being continued",
                        )
                    ):
                        report["excluded"] += 1
                        continue
                    try:
                        when = timestamp(raw)
                    except (ValueError, OverflowError, OSError):
                        report["undated"] += 1
                        continue
                    if int(when[:4]) != year:
                        continue
                    key = (name, when, sha256(body.encode()).digest())
                    if key in seen:
                        report["duplicates"] += 1
                        continue
                    seen.add(key)
                    records.append((when, name, str(sid), body))
                    report["prompts"] += 1
            except Exception as exc:  # noqa: BLE001 - isolate provider and optional decoder failures
                report["errors"] += 1
                report["last_error"] = type(exc).__name__
        dates = (
            [r[0][:10] for r in records[-report["prompts"] :]]
            if report["prompts"]
            else []
        )
        if dates:
            report.update(first=min(dates), last=max(dates))
        issues = report["errors"] + report["undated"]
        report["status"] = (
            ("partial" if issues else "read")
            if report["prompts"]
            else ("failed" if issues else "skipped")
        )
    return sorted(records)
