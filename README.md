# RStack

A collection of skills for AI assistants. The first is **Yearbook**, an illustrated annual review of your AI conversations.

> **Check your history first.** [Claude Code keeps local CLI transcripts for 30 days by default](https://code.claude.com/docs/en/data-usage). For future reviews, you can set [`"cleanupPeriodDays": 400`](https://code.claude.com/docs/en/settings-reference#cleanupperioddays) in `~/.claude/settings.json`. This keeps sensitive plaintext on disk longer and cannot restore deleted sessions. A [ChatGPT or Claude export ZIP](#add-an-export) can add coverage from those services. It cannot recover deleted CLI transcripts.

![Fictional Yearbook cover with a sunset over a forest lake and the title The year you made a field guide](docs/yearbook.jpg)

Yearbook follows questions across assistants and months. You can see when an interest first appeared, how you approached it later and what you reported finishing. The report opens as a standalone HTML book with a Markdown edition beside it.

## Try a book first

From the repository root, run this with Python 3.10 or newer.

```sh
python3 skills/yearbook/scripts/yearbook.py demo
```

Open the printed file URL to follow a fictional illustrator making a pocket guide. The demo uses no personal histories, model or network. It writes HTML and Markdown to a temporary folder. Add `--out PATH` to keep the book in an empty folder of your choice.

## Inside the book

The full review can span five chapters and up to 20 pages. The chapters follow your activity, recurring interests, work you reported finishing, patterns you may have missed and decisions for the year ahead. A lesson or an open project earns a page only when the history supports it.

For a local review without model analysis, use the [counts-only commands](#use-the-command-line). For a personal narrative, check [privacy](#privacy) and [reader coverage](#reader-coverage) first.

## Install Yearbook

The latest release is v1.0. The default branch contains the upcoming v1.1 fixes for Lessons page contrast, filenames in stories and Gemini CLI hook filtering.

Extract the [v1.0 ZIP](https://github.com/RahulGoyalCo/rstack/releases/download/v1.0/rstack-v1.0.zip) and open the folder containing this README, or clone the repository using GitHub CLI.

```sh
gh repo clone RahulGoyalCo/rstack
cd rstack
```

Use Python 3.10 or newer. Copy the whole `skills/yearbook` directory into your assistant's skills folder. From the repository root, choose one command for a new installation.

```sh
# Codex
mkdir -p ~/.agents/skills && test ! -e ~/.agents/skills/yearbook && cp -R skills/yearbook ~/.agents/skills/

# Claude Code
mkdir -p ~/.claude/skills && test ! -e ~/.claude/skills/yearbook && cp -R skills/yearbook ~/.claude/skills/
```

Start a fresh session. Ask Codex to use `$yearbook` or enter `/yearbook` in Claude Code. Add a year if you like. January defaults to last year. Other months use the current year. Dates use the collecting machine’s local time, including seasonal clock changes.

The assistant shows what it found before analysis. Choose your sources and whether to include personal reflections. Use the arrow keys, swipe or open Chapters. Home and End jump to the first and last pages. The chapter menu contains source coverage. Print creates a landscape edition.

Each page opens with a takeaway. Select **More context** for the supporting details, or read the Markdown edition. The artwork varies across editions and stays consistent within a book. To reuse a design with the same page order, pass the same `--art-seed` from 0 to 999999 to each render.

## Optional activity pages

For a private comparison with project work, pass `--activity activity.json` to the render command. Use only counts and sources you have checked. This optional input stays on your machine. Yearbook never connects to GitHub. The local renderer accepts these fields.

- `year` matches the selected year.
- `commits` maps repository names to commit counts. Include `scope` describing the branches, authors and period counted.
- `merges` contains twelve nonnegative monthly counts from January to December. Omit it when the full series is unknown.
- `open` maps repositories to open pull requests at the time of review.
- `pages` can supply a wins, lessons or carry page. Each page needs a takeaway as its title and up to four items containing a label, a line and a source. Keep the source private and short. Avoid duplicating topics from the story.

Commit totals can include documentation and automated work. A merged change does not establish deployment. Open work needs a decision before assuming it belongs on next year's list.

## Privacy

The Python readers run locally. They do not sign in to accounts, install anything, use analytics or crawl the network. An existing assistant can use its normal model provider. You can also choose a compatible server yourself or keep the review entirely numerical.

For reflections, the collector looks for reported events, changes and repeated terms. It selects up to 12 excerpts per month, each up to 240 characters long. English-language cues work best. Dates, source labels, anonymous thread numbers, counts and possible connections accompany the excerpts. Pattern masking can miss people, places and confidential information. Open `review.txt` privately. It lists every selected excerpt by ID, date, source and thread. Before approval, [drop any excerpts](#remove-excerpts) you want to keep private. Editing the list alone does not change what the model receives. The skill must wait for your approval. Never commit the output directory.

The HTML, Markdown and print editions are private. The review list, evidence and story files remain in the same directory until you remove them. Share card creates a separate 1080 × 1350 PNG. The default contains a question or count, the topic, year and edition. If a suggested personal caption is available, you can opt in for that preview. Check it for sensitive details. Nothing posts automatically.

## Use the command line

Run from `skills/yearbook`. The first command lists sources without reading the messages. The second checks dates and totals without saving excerpts. The last two build a four-page numerical review.

```sh
python3 scripts/yearbook.py discover
python3 scripts/yearbook.py audit --source codex --source claude
out=$(mktemp -d)
python3 scripts/yearbook.py collect --counts-only --out "$out"
python3 scripts/yearbook.py render --out "$out"
echo "$out/yearbook.html"
```

Repeat `--source NAME` to limit inputs. Use `--exclude NAME` to skip a source. A custom location can be an individual history file or its expected root. An explicit source list replaces the defaults. Use a fresh private output folder each time. On Windows, use a folder under your private user profile.

## Add an export

- In [ChatGPT on the web](https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data), open your profile, choose **Settings → Data controls → Export data**, then confirm the request.
- In [Claude on the web or desktop](https://support.claude.com/en/articles/9450526-export-your-claude-data), choose **Settings → Privacy → Export data**.

Follow the email instructions to download your archive. Keep it private. Give the assistant the ZIP path or run this from `skills/yearbook`. Substitute your filenames and omit any unavailable source.

```sh
out=$(mktemp -d)
python3 scripts/yearbook.py collect --source "chatgpt=$HOME/Downloads/chatgpt.zip" --source "claude-export=$HOME/Downloads/claude.zip" --out "$out"
echo "$out/review.txt"
```

Collection and audit report how many months contain prompts. Add another source in a fresh collection for broader coverage, or continue with the months you have. Include all desired sources in the new command.

Yearbook reads only recognised conversation JSON files inside the ZIP. It extracts nothing to disk. The ZIP reader skips entries over 256 MiB and limits total uncompressed conversation data to 1 GiB per archive. If you see `ExportSizeLimit`, supply the unpacked JSON directly. An archive with only HTML is unsupported.

## Remove excerpts

Read `review.txt` locally before approving a story. To remove entries, use the numbers beside them. For example, if you selected IDs 12 and 40, run the following from the skill folder.

```sh
python3 scripts/yearbook.py drop 12 40 --out "$out"
```

Check the refreshed list before approval. This removes the selected text and its linked references from the evidence. Remaining IDs and activity counts stay the same. Original chats are untouched. Run this before analysis or rendering. It cannot recall data already sent to a model.

## A model on your machine or network

Any host that can follow [the skill instructions](skills/yearbook/SKILL.md) and run Python can drive the workflow. To use an existing OpenAI-compatible chat completions server directly, choose its model identifier and base URL. No separate model account is required by Yearbook. Run collection first and inspect the evidence before the network step.

```sh
out=$(mktemp -d)
python3 scripts/yearbook.py collect --source codex --source claude --out "$out"
echo "$out/review.txt"
```

After checking the excerpts and final evidence yourself, use `--reviewed` to confirm permission for this transfer and substitute your model ID below. The server receives the selected evidence and aggregates. The response is untrusted. Inspect the generated story and check its dated claims before rendering.

```sh
python3 scripts/yearbook.py analyze --reviewed --out "$out" --endpoint http://127.0.0.1:11434/v1 --model MODEL_ID
python3 scripts/yearbook.py render --out "$out" --story "$out/story.json"
```

The adapter accepts localhost, loopback, private IP addresses and addresses in the shared 100.64.0.0/10 range. Use HTTPS with a trusted certificate for network servers. The explicit `--allow-lan-http` flag permits unencrypted traffic, including any optional `YEARBOOK_MODEL_KEY` bearer token. The selected server may log or forward requests. There is no automatic server discovery, redirect or cloud fallback.

You can read a mounted history or unpacked export using `--source "chatgpt=/Volumes/Archive/Export"`. For remote SQLite histories, supply a consistent local snapshot made by the source app. Avoid opening live databases over a network file system.

## Reader coverage

| Source name | Format | Validation |
| --- | --- | --- |
| codex | Active and archived JSONL, including Zstandard | Local history and fixtures |
| claude | Claude Code project JSONL | Local history and fixtures |
| hermes | state.db with sessions and messages | Local history and fixtures |
| opencode | opencode.db with message and part tables | Local history and fixtures |
| antigravity | Brain transcript JSONL with user request markers | Partial local history and fixtures |
| gemini | CLI session JSON and JSONL with rewind handling | Fixtures |
| pi | Session JSONL | Fixtures |
| copilot | CLI session event JSONL | Fixtures |
| chatgpt | ZIP or unpacked conversations.json or numbered JSON files | Fixtures |
| claude-export | ZIP or unpacked conversations.json with chat_messages | Fixtures |
| gemini-export | English MyActivity.json entries beginning with Prompted | Fixtures |
| messages | Explicit JSON or JSONL with user role, content and timestamp | Fixtures |

To check ZIP or unpacked exports without creating excerpts, run this from `skills/yearbook` with your own paths. Omit any source you do not have.

```sh
python3 scripts/yearbook.py audit --source "chatgpt=/path/to/chatgpt" --source "claude-export=/path/to/claude"
```

Check the date range, errors and undated records. A malformed message can leave a partial result. The export readers have only been tested on synthetic data.

Exports and messages require explicit paths. Discovery can flag Cursor, Windsurf, Cowork and Aider locations without reading them. Supply a compatible export for those tools. Python 3.14 and newer include Zstandard. Earlier versions need the optional `zstandard` package for compressed sessions.

Codex skill discovery and Claude Code command expansion were checked in isolated installations. The local server adapter was tested with a simulated response. Model quality and support for other host versions vary.

## Interpreting the results

A conversation is a source thread with an included prompt. Where an export has no conversation ID, records may share a file-level identifier. The collector skips known automated sessions, assistant replies and tool wrappers. Identical prompts at the same time from the same source count once. Changed timestamps can defeat this check. Missing dates, truncated histories and unsupported versions reduce coverage.

The sample can miss events. A repeated phrase does not prove that two conversations are related. A plan does not establish completion. Review the dates and descriptions before relying on a conclusion.

## Updates and troubleshooting

The install commands leave an existing installation alone. To upgrade, move the old Yearbook folder outside the skills directory, install a fresh copy and restart the assistant. To uninstall, remove only the installed Yearbook folder. Manage your reports separately.

Private story pages can mention family or health details. The renderer warns you to review them. It rejects likely credentials, links and contact details, and skips risky optional share captions. These checks can miss sensitive information.

To correct a story, edit `story.json` and rerun the render command. This replaces the HTML and Markdown in that directory. Use a new directory for a new collection.

If a source looks incomplete, check the year, the source path and the audit totals before generating a story. For compressed Codex sessions, check that the Python interpreter running Yearbook can read Zstandard. If the assistant cannot find the skill, look for `yearbook/SKILL.md` directly under the skills directory.

For bug reports, include the Yearbook version, Python version, host, source format and steps using invented data. Keep transcripts, exports, evidence, reports and credentials out of issues and pull requests. For suspected data exposure, [report a vulnerability privately on GitHub](https://github.com/RahulGoyalCo/rstack/security/advisories/new). Use invented examples and leave out personal data.

## Roadmap

Yearbook is the first skill in RStack v1.0. Each new skill starts a new major version. Updates to existing skills increment the second number. Future ideas include Echoes for recurring habits, Flashback for forgotten decisions and Dear Me for letters to your future self.

[MIT licence](LICENSE)
