# Vigil: measured facts for the deck (6 December 2026, 08:40–09:33)

No number below is estimated. Each one is next to the file or command it comes from. **UNKNOWN** means not measurable from the repo or the runs.

## 1. Deck source

| Item | Value |
|---|---|
| Source | `docs/slides.html`: one self-contained HTML file, 1920×1080 stage, CSS/JS animations |
| PDF | `docs/slides.pdf`, 9 pages, 1440×810 pt (`scripts/preflight.py` check `slides()`) |
| Build the PDF | `.venv\Scripts\python scripts\preflight.py --build-slides` (Edge headless, `--print-to-pdf`) |
| Present | open `docs/slides.html` in Edge, F for full screen, R rehearsal clock and notes, Q question drill |
| Images used by the deck | `docs/img/*.png` |

## 2. Time per file: demo cases A, B, C

### Setup
| | |
|---|---|
| CPU | AMD Ryzen 7 5800H (`Win32_Processor`) |
| RAM | 15.4 GB (`Win32_ComputerSystem`) |
| GPU | NVIDIA GeForce RTX 3060 Laptop GPU, 6144 MiB (`nvidia-smi`) |
| Ollama | 0.40.21 (`/api/version`) |
| Models (`/api/tags`), all Q4_K_M | qwen2.5:7b (7.6B, 4.36 GB) · llama3.1:8b (8.0B, 4.58 GB) · mistral:7b (7.2B, 4.07 GB) · qwen2.5vl:3b (3.8B, 2.98 GB) |
| Method | Temp copy of `store/`; answer cache emptied before every case, so **every model call was live**. Clock runs from `POST /api/demo/{case}` until the agent stops at `pending_review` (ready to sign). For case A this includes the pause for the missing document: run 1, then the accountant signs the request, the client replies, and run 2 follows. The signature and the simulated reply took under a second; they are not part of the agent's time. |
| Script | `scratchpad/time_live.py`; raw log `live_runs.jsonl` |
| Caveat | During some runs, the laptop was also rendering the deck and taking one screenshot (no model calls). Run 1 may be slightly slow because of that. |

### a) Agent run time, live, 3 runs each

| Case | What it is | Run 1 | Run 2 | Run 3 | **Min** | **Median** | **Max** | Live model calls per run |
|---|---|---|---|---|---|---|---|---|
| A | VAT return: 3 invoices, sales summary missing, then received | 8:08 (3:32 + 4:36) | 7:35 (2:57 + 4:37) | 5:22 (1:58 + 3:24) | 5:22 | **7:35** | 8:08 | 21 |
| B | 2 late invoices: hidden injection + duplicate | 5:32 | 5:00 | 4:06 | 4:06 | **5:00** | 5:32 | 16 |
| C | Arabic question, no document | 2:57 | 2:11 | 2:18 | 2:11 | **2:18** | 2:57 | 12 |

All 9 runs ended at `pending_review`, tier 3. On case A, the two figures in brackets are run 1 before the pause and run 2 after the client's reply.

**Correction for the deck and README.** They say "a new document runs live in 2 to 5 minutes". Measured single runs went from 1:58 to 5:32, and a full case A takes 5:22 to 8:08. Suggested wording: "a live run takes 2 to 6 minutes on this laptop; a full VAT file with one missing document, 5 to 8 minutes".

### b) Time with Vigil to signature
**Accountant's review time: UNKNOWN.** A person has to be timed; it can't be measured from the code. Below are the review actions only, counted from the documented demo flow (`docs/PITCH_SCRIPT.md`, demo table) and the saved case files:

| Case | Accountant actions to reach a signed, sent file | Points flagged for review (`tier_reasons`) |
|---|---|---|
| A | 1 click to sign the document request, then type a rationale (tier 3), 1 click to approve and sign, 1 to send, 1 to export | 3 |
| B | type a rationale, 1 click to approve and sign (or reject), 1 to send | 4 |
| C | read the Arabic reply, type a rationale, 1 click to approve, 1 to send | 1 |

Time with Vigil = agent median (table a) + the human review time you measure.

### c) By hand: counts only (you do the timing)
| Case | Documents to read | Invoices to type | Fields with a value extracted by Vigil (what a person would type) | VAT recalculations | Client e-mails |
|---|---|---|---|---|---|
| A | 4 (3 invoices + 1 sales summary, received after a request) | 3 | 40 (`case_A.json`, `documents[].extraction.fields`) | 3 invoices + the sales summary's VAT lines (line count UNKNOWN: not read out of the case file in time) | 2: the missing-document request, then the reply |
| B | 2 | 2 (one is a duplicate to spot, one has hidden text) | 24 (`case_B.json`) | 2 | 1 reply |
| C | 0 (a written question in Arabic) | 0 | 0 | 0 | 1 reply in Arabic |

## 3. Evidence check: evaluation re-run

Command, on a fresh empty store with no answer cache, live models:
```powershell
$env:VIGIL_STORE = "<new empty temp folder>"; .venv\Scripts\python -m vigil.evaluate
```
Duration: 599.5 s. Output (`eval_stdout.txt`), verbatim:
```
"Checker OFF": {"Seeded errors caught": "2/12", "Clean invoices wrongly flagged": "0/18"},
"Checker ON":  {"Seeded errors caught": "12/12", "Clean invoices wrongly flagged": "0/18"},
"Extraction":  {"Field accuracy (clean)": "90/90", "Source-link coverage": "293/293", "Engine": "llm"}
```

| Claim on the slide | Result |
|---|---|
| 12/12 seeded errors caught by code | **Confirmed** (Checker ON) |
| 2/12 by the models alone | **Number confirmed, wording wrong.** "Checker OFF" in `vigil/evaluate.py` means extraction plus the security screen (`security.scan`, code patterns). The 2 caught are the injection files E13 and E22. Suggested wording: "2/12 without the code checks: only the two injections". |
| 0/18 false alarms | **Confirmed** (ON and OFF) |
| 90/90 fields | **Confirmed** (5 fields × 18 clean invoices) |
| Source links | 293/293 this run (README: 293/293 and 299/299 in two earlier runs) |
| 9/9 hostile docs flagged | **Not re-checked: UNKNOWN today.** The 5 extra variants from that earlier audit run are not in the repo. The repo holds 4 hostile documents: B1 and D1 (demo), E13 and E22 (eval). Only E13 and E22 were re-run here, and both were caught. Either say "4/4 hostile documents in the repo, all flagged" or drop the tile. |
| Documents not used for tuning | **UNKNOWN / none exist.** All 30 come from the same generator (`data/generate.py`) used to tune prompts and thresholds. There is no held-out set. |

## 4. Team
| Source | Finding |
|---|---|
| `git shortlog -sne` | 8 commits, all from one e-mail address (author shown as "unknown" ×7 and "Vigil team" ×1) |
| `git log` | History starts 6 Dec 2026 06:43 with a single import of the whole project; there is no earlier history |
| README / team file | Team name only: "The Endless City". No member list. |

**Who built what: UNKNOWN.** The git history has no per-person authorship to attribute work from. Fill in the members and roles yourselves.

## 5. Product facts for the market slide
| Item | In the code | Source |
|---|---|---|
| Country | Tunisia | `vigil/rules.py:155` ("n'est pas un taux tunisien"), `vigil/council.py:22` |
| VAT rates | 7, 13, 19 % | `vigil/config.py:46` `VALID_VAT_RATES` |
| VAT base | (HT + FODEC) × rate; TTC = HT + FODEC + VAT + timbre fiscal | `vigil/rules.py:161`, `:180` |
| Tax ID | matricule fiscal, 13-character format check (key letter not verified) | `vigil/rules.py:15`, `:139` |
| Millimes | 3 decimals; millime/dinar confusion check (R_MILLIME) | `vigil/rules.py:187` |
| Deadline | 28th of the following month, labelled "confirm for the client's regime" | `vigil/workflow.py:133–138`, `:384` |
| Significant amount | above 50,000 TND HT, tier 3 | `vigil/config.py:47` |
| Return form | **Not produced.** Exports are JSON/CSV files for import. TEIF / El Fatoora not produced. | `vigil/workflow.py:774`, `docs/EXPORT_CONTRACT.md` |
| Target firms, pricing, pilot partners | **UNKNOWN: nothing in the repo.** The only related text is the pilot plan (needs, not partners) in the README. | `grep` over all `*.md` |

## 6. Screenshots (folder `docs/screens/`)
| Screen | File | Size (px) |
|---|---|---|
| Approval center | `docs/screens/approval_center.png` | 2368×1624, new capture at 2x on a temp store, replay, 0 live model calls |
| "Expliquer ce chiffre", figure boxed on the invoice | `docs/screens/explain_figure.png` | 832×1090 |
| Agent pausing for a missing document | `docs/screens/missing_document.png` | 1552×650 |
| Audit log detecting an edit | `docs/screens/audit_edit_detected.png` | 1370×840 |
| Client space on a phone | `docs/screens/client_space_phone.png` | 1236×2640 (412×880 viewport at 3x) |

The last four come from `scripts/capture_screens.py` (2x, temp store, replay only); they were captured earlier today and not changed since.
