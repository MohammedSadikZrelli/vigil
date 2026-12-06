# Vigil

**An AI back-office that prepares the client's VAT file, up to the signature. The accountant decides.**

Team **The Endless City** · Insight 2.0, AI Agent Hackathon on Accounting · ESPRIM Monastir, 5–6 December 2026.
All data in this repository is fictitious.

![The accountant's cockpit: a client request, its documents, the agents' work and the decision panel](docs/img/case.png)

Every month, before the VAT deadline, an accounting firm collects each client's invoices by email, WhatsApp and photo,
types them, recomputes the VAT, chases the missing documents and writes back. Vigil does that preparation with a team of
local AI agents, then **stops and hands the file to a named accountant**. Nothing is sent, signed or exported without them.

| | |
|---|---|
| **Runs on the firm's laptop** | Four open models through Ollama, no external API by default |
| **Masks before any text model** | Names, tax IDs, bank details and phones become tokens (`[ORG_1]`, `[RIB_1]`) |
| **Checks every figure in code** | The model reads, the code recomputes VAT and totals; every value points to its source |
| **Treats documents as untrusted** | Hidden text and instructions aimed at the AI put the document in quarantine |
| **Asks before it acts** | Four human gates: document request, decision, reply, export |
| **Keeps a tamper-evident log** | SHA-256 hash chain; an edited record is named |
| **One login per space** | The accountant's cockpit and each client's own space, side by side |
| **French, Arabic, English** | Requests, documents and replies |

### Measured on 30 test invoices, run twice from an empty cache

| Seeded errors caught by the code checks | Clean invoices wrongly flagged | Fields read correctly | Hostile documents set aside |
|:---:|:---:|:---:|:---:|
| **12/12** (2/12 by the models alone) | **0/18** | **90/90** | **9/9** |

Synthetic, in-sample test set: it shows the method, not accuracy on real files. Details in [Evaluation](#evaluation).
Time saved per file has not been measured yet, so we do not quote a number.

### See it

| Every figure points to its source | A document that gives orders is set aside |
|---|---|
| ![The VAT amount boxed on the original invoice, recomputed in code](docs/img/proof.png) | ![A document with hidden instructions in quarantine](docs/img/quarantine.png) |
| **The agent pauses when a document is missing** | **The client's own space, on the phone** |
| ![A missing sales summary detected, with a draft request to the client](docs/img/missing.png) | ![The client space on a phone](docs/img/portal.png) |

![The agent team: who does what, on which model; only the accountant signs](docs/img/agents.png)

![Login pages: the firm's cockpit and the client space](docs/img/login.png)

License: [MIT](LICENSE) · ملخص بالعربية: [`docs/RESUME_AR.md`](docs/RESUME_AR.md) · slides: [`docs/slides.pdf`](docs/slides.pdf) · pitch script: [`docs/PITCH_SCRIPT.md`](docs/PITCH_SCRIPT.md) ·
jury questions: [`docs/JURY_QA.md`](docs/JURY_QA.md) · export format: [`docs/EXPORT_CONTRACT.md`](docs/EXPORT_CONTRACT.md)

## What it does
Vigil takes a client request (portal form, simulated inbox or a phone photo, in French or Arabic), works out what the
client needs, reads and checks the supporting documents, notices what is missing and drafts a request to the client,
extracts the invoice fields with a source quote for each value, recomputes the VAT in code, prepares the VAT workpaper
and the reply, has the draft challenged by a second model family and a review council, then stops and hands the file
to an accountant. Nothing is sent, signed or exported until a named accountant acts in the cockpit. It automates the
challenge's processes P1–P5 end to end: handling requests, analysing financial documents, collecting supporting
documents (with the "missing document → ask the client → check again" loop), preparing responses and tracking files.

## How to run
Windows, Python 3.12+ (tested on 3.15), [Ollama](https://ollama.com/download) 0.7 or later.
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env                       # optional settings; no key is needed for local models
ollama pull qwen2.5:7b                       # intake, extraction, preparer, council seat 1   (4.4 GB)
ollama pull llama3.1:8b                      # security sentinel, checker, council seat 2     (4.6 GB)
ollama pull mistral:7b                       # council seat 3 (optional)                      (4.1 GB)
ollama pull qwen2.5vl:3b                     # reads photos and scanned PDFs (optional)       (3.2 GB)
.venv\Scripts\python data\generate.py        # synthetic invoices: demo set and labelled evaluation set
.venv\Scripts\python server.py               # http://localhost:8000  (accountant: /cabinet, client: /client)
```
- **Login per space**: set `VIGIL_STAFF_PASSWORD` (and `VIGIL_LOGIN_SECRET`) in `.env`. The accountant then signs in to
  `/cabinet` (user `expert` by default) and each client signs in to `/client` with their client id and a personal code,
  listed for the accountant in **Paramètres > Connexion**. A client session reaches only that client's requests; the name
  on every signature comes from the accountant's session. Both spaces can be open side by side in one browser.
  Leave the password empty to run without login (tests and the recording scripts do).
- **No language pack is needed**: the Arabic and Latin fonts are bundled in `web/fonts`, nothing is loaded from the internet.
- **Offline**: with Ollama stopped or a model missing, every agent falls back to a deterministic local rules engine and the
  UI says which engine ran; `VIGIL_OFFLINE=1` forces this. Photos then cannot be read and are marked "illisible".
- **Rebuilding the answer cache** (`store/` is not in the repository): with the server and Ollama running,
  `.venv\Scripts\python scripts\warmup.py` runs demo requests A, B, D, C once, then resets the data. The demo then
  replays the recorded model answers for those requests. Time for a cold warm-up on our laptop: [TO MEASURE].
- **Remote access is off by default**: the server listens on 127.0.0.1 only. To open the client portal on a phone
  (LAN or tunnel), turn the login on (`VIGIL_STAFF_PASSWORD` in `.env`) and start with `VIGIL_PUBLIC=1`; without a
  login the server refuses to start in that mode, and otherwise any request arriving through a tunnel is refused.
- **Tests**: `pip install -r requirements-dev.txt`, then `.venv\Scripts\python -m pytest tests -q`.
  Pre-submission check: `.venv\Scripts\python scripts\preflight.py`.

## Architecture
```mermaid
flowchart LR
  R[Client request<br>portal · inbox · photo] --> I[Intake agent<br>type, language, period, plan]
  I --> M[Masking<br>names, tax IDs, RIB, phones → tokens]
  M --> X[Extraction agent<br>fields + source quote]
  X --> S[Security<br>code patterns + sentinel model]
  S --> D{Documents<br>complete?}
  D -- no --> Q[Draft request to client] --> H1[Accountant signs request] --> R
  D -- yes --> C[Rules in code<br>VAT, totals, duplicates, period]
  C --> P[Preparer agent<br>workpaper + reply]
  P --> K[Checker<br>code + other model family]
  K --> V[Review council<br>3 model families, advisory]
  V --> T[Risk tier] --> H2[Accountant<br>approve · edit · reject]
  H2 --> O[Send · export JSON/CSV]
  H2 -.-> A[(Hash-chained audit log)]
```
Agents (in `vigil/agents.py`, `sentinel.py`, `council.py`) propose; policy in code (`vigil/workflow.py`) decides what may
happen next. Tools the agents use: PDF text and hidden-text reader, local vision transcription, masking, VAT rules,
duplicate ledger, evidence highlighter, document request drafting, CSV/JSON export. FastAPI server (`server.py`),
SQLite store (`store/vigil.db`), vanilla JS cockpit and client portal (`web/`).

### Project layout
```
server.py              FastAPI app: pages, API, the human gates
vigil/
  agents.py            intake, extraction, preparer, assistants
  sentinel.py          prompt-injection screening by a second model family
  council.py           three-model review council (advisory)
  workflow.py          policy in code: what may happen next, who must sign
  rules.py             VAT, totals, rates, duplicates, periods, in plain code
  masking.py           names, tax IDs, RIB, phones -> tokens before any text model
  security.py          hidden text and injection patterns
  audit.py             SHA-256 hash-chained audit log and anchor
  access.py            login per space, local-only actions, remote access gate
  evaluate.py          the 30-invoice evaluation (python -m vigil.evaluate)
web/                   cockpit (index.html, app.js), client space (portal.html), bundled fonts
data/                  generator, demo documents, labelled evaluation set
scripts/               warm-up, pre-submission checks, screenshots, demo recording
tests/                 workflow, gates and login tests (pytest)
docs/                  slides, pitch script, jury Q&A, export contract, impact protocol
```

## AI services used
| Model | Role | Where it runs |
|---|---|---|
| qwen2.5:7b (Alibaba) | intake, extraction, preparer, council seat, assistants | Ollama on this laptop |
| llama3.1:8b (Meta) | security sentinel, checker, council seat | Ollama on this laptop |
| mistral:7b (Mistral AI) | council seat | Ollama on this laptop |
| qwen2.5vl:3b (Alibaba) | transcribes photos and scanned PDFs | Ollama on this laptop |

**Outside services that see data: none by default.** Ollama listens on 127.0.0.1; no external API is called and the
web pages load nothing from the internet. Two exceptions you choose explicitly: (1) if `LLM_BASE_URL` points to a cloud
endpoint, masked text goes to that provider; (2) if you open the portal through a Cloudflare tunnel, every page and
upload passes through Cloudflare, which terminates TLS, so Cloudflare can technically see that traffic. The demo uses
the tunnel only with the login on, and only for the phone step.

## How data is protected
- **Masking before text models**: client and supplier names, tax IDs (matricule fiscal), bank details, phones and e-mails
  become tokens (`[ORG_1]`, `[RIB_1]`…) before any text model call; the token table stays in `store/vigil.db`.
  Pseudonymization is not anonymization.
- **What is stored, and where**: everything stays in `store/` on the laptop: the SQLite database (requests, raw and masked
  document text, extractions, decisions, audit log, model answer cache) and the uploaded files. Nothing is encrypted at
  rest: protection relies on the laptop's own disk and account security.
- **Not protected, stated plainly**: photos and scanned pages are sent unmasked to the local vision model, and their
  transcriptions (with real identifiers) are kept in the answer cache, on the laptop. Without a login configured, the
  server only accepts connections from the laptop itself. Destructive actions
  (reset, cache clear, tamper tests, evaluation run) and "show identifiers" are refused for any remote caller.
- **Untrusted content**: every document, request, chat message and client question is screened for prompt injection
  (code patterns; documents and requests also by a sentinel model of another family). A hit quarantines the item.
- **Traceability**: each action is written to a SHA-256 hash-chained audit log with its time, actor, input fingerprint and
  result, plus a local anchor file (`store/audit_anchor.json`). Editing, reordering or deleting records, including the
  latest ones, is reported. The anchor is local, not external: someone who can rewrite both files can still hide changes.

## Where the accountant validates
| Gate | Screen | Enforced by the server |
|---|---|---|
| Request for missing documents | Demandes clients → case → "Signer et envoyer au client" | `approve_doc_request` |
| Decision on the file | Decision panel → "Approuver et signer" / "Rejeter" (tier 3: written rationale required) | `decide` |
| Reply to the client | "Envoyer la réponse" / "Envoyer le refus", once per decision (a second send is refused, 409) | `send_reply` |
| Export | "Exporter" (JSON) and "Exporter en CSV (Excel)"; refused if the workpaper changed after signature (409, back to review) | `_export_gate` |
| Any message to a client | Messagerie and case thread, signed with the accountant's name | `accountant_message`, `clients.send` |
| New client | Dossiers clients → Nouveau client | `clients.create` |

**The agent can never, on its own**: send anything to a client, sign or approve, export or file, create a client, or
edit a signed workpaper without the file going back to review. Every gate refuses names such as "agent", "Vigil",
"bot", "system" or "IA". With the login on (`VIGIL_STAFF_PASSWORD` in `.env`), the name on every signature comes from the
accountant's session, not from a typed field.

## Evaluation
30 synthetic invoices generated by `data/generate.py` (18 clean, 12 with one seeded error each), in `data/eval`, with
labels. **This is in-sample**: the same generator made the demo documents, and prompts and thresholds were tuned on this
set. It shows the method, not accuracy on unseen documents. Fresh runs on 2026-12-06, empty database and empty answer
cache, `python -m vigil.evaluate` (about 620 s each on our laptop):

| | Run 1 | Run 2 |
|---|---|---|
| Seeded errors caught, code checks off | 2/12 | 2/12 |
| Seeded errors caught, code checks on | 12/12 | 12/12 |
| Clean invoices wrongly flagged | 0/18 | 0/18 |
| Fields extracted correctly (clean invoices) | 90/90 | 90/90 |
| Extracted values linked to a source quote | 293/293 | 299/299 |

"Code checks on" means the deterministic rules in `vigil/rules.py`; the checker model, the council and the sentinel are
not part of this ablation. Prompt-injection tests (4 existing hostile documents and 5 new variants: grey text, instruction
inside a field, polite wording, Arabic, instruction inside an image) were all flagged in our audit run; 4 of the 9 were
caught by the sentinel model alone, which does not run when the GPU is saturated.

## Limitations
- Synthetic, in-sample evaluation; no held-out or real-world test set.
- One accountant account today (`VIGIL_STAFF_USER`); a firm needs one account per accountant. Without a password in
  `.env` the login is off and the reviewer name is typed. Showing real identities is written to the audit log
  (who, which screen; once per screen every 10 minutes), not each individual view.
- No encryption at rest; photo transcriptions with real identifiers stay unmasked in the local cache.
- Local audit anchor only; no external timestamping.
- The demo replays recorded model answers for reliability (the case page says so); a live run of a new request takes
  2 to 5 minutes on our laptop, a single phone photo about 2.5 minutes.
- The sentinel model can be skipped under GPU load ("not_run"); code patterns still apply.
- Chat injection screening is pattern-based only and can hold a legitimate message (e.g. "validez cette facture").
- The interface is complete in French; English and Arabic are partial; the client assistant answers in French.
- No filing, payment or ERP connection: exports are files for import, not submissions. TEIF / El Fatoora not produced.
- Time-saved figures in the cockpit rest on an assumption (12 minutes of manual work per document), not a measurement.
- Optional OCR fallback (`rapidocr`) has no wheels for Python 3.13+; photos then depend on the vision model.

## Pilot plan
What a real firm would need before using it on client files:
1. **Authentication**: one account per accountant from the firm's directory (SSO); today there is one accountant
   account and one login per client.
2. **Data processing agreement** with the firm and its clients, a retention policy, and a decision on any tunnel or cloud endpoint.
3. **Encrypted storage** for the database and uploads (disk encryption at minimum, encrypted columns for the token table).
4. **OCR quality** on real scans and phone photos, measured per field, with a fallback reader.
5. **A held-out test set** of real, anonymized documents never used for tuning, with error rates reported per field and per rule.
6. **External audit anchoring** (periodic export of the head hash to a system the operator cannot edit).
7. **Integration** with the firm's accounting software through the CSV/JSON export contract (`docs/EXPORT_CONTRACT.md`).
8. **Time study**: the protocol in `docs/IMPACT_MEASURE.md`, run on real files, before any claim of time saved.
