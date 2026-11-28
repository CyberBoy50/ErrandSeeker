# ErrandSeeker

A personal task / errand agent CLI — **local, offline, Python stdlib only**.
It prepares your work for you and never acts without you.

> **Approval gate — read this first:** ErrandSeeker **never sends, posts,
> cancels or pays anything**. It only drafts and proposes. Every email,
> reminder and plan it produces is a file for *you* to review and send.
> There is no Gmail / Calendar / web access, no API key and no account.

## What it does

| Command | What it does |
|---|---|
| `brief` | Generate a one-page call/meeting brief (attendees, agenda, background, talking points) from a **local** notes or calendar-export file (`.txt`, `.md`, `.ics`, `.json`) |
| `invoice` | Track invoices from a **local** CSV/JSON file; list overdue ones and print a chasing list with draft reminder text |
| `draft` | Draft a reply email from a brief + tone (`formal` / `friendly` / `firm` / `concise`) and save it as a file — **never sends it** |
| `tasks` | Errand/task list with due dates, priorities and reminders, stored in local JSON |
| `review` | Daily digest: what is due / overdue (tasks + invoices) |

## Credit — the original that inspired this

ErrandSeeker is **original code, written from the concept** — no code was
copied from the original. The concept (a personal agent that chases
invoices, preps your calls and asks before it acts) comes from:

- **nod** — *Open source personal agent with its own computer*,
  by the **n8n team** — <https://github.com/n8n-io/nod>
- License of the original: **Apache License 2.0**

Where nod works live on real websites with Gmail/Calendar and a browser,
ErrandSeeker is the deliberately small, offline, local-data version: it
works only on files you give it, and it drafts instead of acting.

## Install

Requires Python 3.10+ and nothing else (stdlib only — no `pip install`).

```bash
git clone https://github.com/CyberBoy50/ErrandSeeker.git
cd ErrandSeeker
python3 -m errandseeker --help
```

Optional: make it callable as `errandseeker` by adding the project folder
to `PYTHONPATH`, or run `python3 -m errandseeker ...` from the project root.

All state lives in `~/.errandseeker/` (override with `--data-dir DIR`).
Use `--data-dir` to keep a separate store per project.

## Usage

### 1. Call brief

```bash
python3 -m errandseeker brief --input examples/meeting-notes.txt --output brief.md
```

Input is a plain notes file — a title line, `Attendees:` / `Date:` /
`Agenda:` labels and bullet points are picked up automatically.
`.ics` exports (`SUMMARY`, `DTSTART`, `ATTENDEE`, `DESCRIPTION`) and
JSON (`title`, `when`, `attendees`, `agenda`, `background`) work too.

### 2. Invoices

```bash
python3 -m errandseeker invoice --file examples/invoices.csv
python3 -m errandseeker invoice --file examples/invoices.csv --overdue
python3 -m errandseeker invoice --file examples/invoices.csv --chase --tone friendly --output chase.md
python3 -m errandseeker invoice --file examples/invoices.csv --chase --tone firm --as-of 2026-11-28
```

CSV columns: `id, client, email, amount, currency, due_date, status, description`.
JSON: a list of objects with the same keys. `--as-of YYYY-MM-DD` pins the
reference date (useful for testing and for "what was overdue on Friday?").

### 3. Draft a reply (never sends)

```bash
python3 -m errandseeker draft --to bilal@example.com --subject "Re: Website redesign" \
  --context "The budget is approved and we can start on Monday." \
  --tone friendly --output drafts/reply-001.txt

# Or draft from a brief you just generated:
python3 -m errandseeker draft --to bilal@example.com --subject "Re: Kickoff call" \
  --brief brief.md --tone formal --output drafts/reply-002.txt
```

Open the saved file, edit it, and send it yourself from your own mail app.

### 4. Tasks / errands

```bash
python3 -m errandseeker tasks add "Call Acme about invoice INV-001" --due 2026-11-29 --priority high
python3 -m errandseeker tasks add "Buy printer paper" --priority low --category shopping
python3 -m errandseeker tasks list
python3 -m errandseeker tasks list --status open --priority high
python3 -m errandseeker tasks remind
python3 -m errandseeker tasks remind --days 7 --as-of 2026-11-28
python3 -m errandseeker tasks done 1
python3 -m errandseeker tasks remove 2
```

Tasks are sorted by priority (high first), then due date.

### 5. Daily digest

```bash
python3 -m errandseeker review
python3 -m errandseeker review --invoices examples/invoices.csv --output digest.md
python3 -m errandseeker review --as-of 2026-11-28
```

## Example output

```
# Daily Digest — 2026-11-28

## At a glance
- Open tasks: 2 (1 overdue, 1 due soon)
- Invoices: 4 (1 overdue, 1 due soon)

## Overdue invoices — chase
- INV-001 — Acme Studio — USD 450.00 — due 2026-11-20 (8d overdue)
```

## Project layout

```
errandseeker/
├── errandseeker/        # the package (stdlib only)
│   ├── cli.py           # argparse CLI — all five commands
│   ├── brief.py         # brief parsing (.txt/.md/.ics/.json) + rendering
│   ├── invoices.py      # CSV/JSON loading, overdue logic, draft reminders
│   ├── drafts.py        # email drafting by tone (files only, never sends)
│   ├── tasks.py         # task store (local JSON), reminders
│   ├── review.py        # daily digest
│   └── common.py        # dates, JSON store, validation
├── tests/               # pytest / unittest suite (stdlib unittest)
├── examples/            # meeting-notes.txt, invoices.csv, invoices.json
├── LICENSE              # Apache License 2.0
└── README.md
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Limitations (honest)

- Local data only — no live Gmail, Calendar, Slack or web access, so a
  brief is only as good as the notes file you give it.
- Invoice "overdue" is computed from the due date in your file; it cannot
  know a payment was made unless you update the file / status.
- Drafts are templates with your words in them — always read before sending.
- Dates use the local calendar; `--as-of` exists so digests are reproducible.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
Copyright 2026 CyberBoy50.
