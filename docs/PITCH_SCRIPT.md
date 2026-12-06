# Pitch script: 8 minutes + 4 minutes of questions

Deck: `docs/slides.html` (open in Edge, F11). Press **R** for rehearsal mode (notes, timers, pace), **Q** for the
Q&A drill. PDF copy: `docs/slides.pdf`. Backup video: `videos/vigil_backup_captions.mp4`.

Two roles. **Speaker** talks and faces the jury. **Driver** clicks the demo and never talks during the slides.
Speak at about 125 words a minute. Each part below has a word count and a time budget; the deck's rehearsal mode uses
the same budgets.

| Time | Slide | Part | Words |
|---|---|---|---|
| 0:00–0:15 | 1 | Who we are, the one-line idea | 35 |
| 0:15–0:45 | 2 | The problem | 60 |
| 0:45–1:10 | 3 | What Vigil does, the four human gates | 55 |
| 1:10–5:10 | — | Live demo on the laptop, no slide (Driver clicks, Speaker narrates) | — |
| 5:10–5:55 | 4 | Two screens, two logins; confidentiality | 95 |
| 5:55–6:30 | 5 | Agentic design | 62 |
| 6:30–7:00 | 6 | Technical quality and bad documents | 48 |
| 7:00–7:25 | 7 | Measured impact | 40 |
| 7:25–7:55 | 8 | Pilot plan and close | 40 |
| 7:55–8:00 | 9 | Thank you to the jury, questions | 20 |

Never say: "never leaves the machine" (without the tunnel caveat), "encrypted", "compliant", "100% accurate", a time
saving that is not in `docs/IMPACT_MEASURE.md`.

---

## Slide 1 · Vigil (0:00–0:15)
Good morning, we are The Endless City. This is Vigil, an AI back-office that runs inside an accounting firm: it prepares the client's file, challenges its own work and protects the client's data. The accountant decides.

## Slide 2 · The monthly VAT rush (0:15–0:45)
Every month, before the twenty-eighth, a firm prepares every client's VAT return. Invoices arrive by email, by WhatsApp, as phone photos. Someone types them, recomputes the VAT, finds the sales summary missing, chases the client and writes back. It is repetitive, it is urgent, and one wrong figure becomes a penalty. A chatbot does not run this process.

## Slide 3 · Vigil runs the process (0:45–1:10)
Vigil runs it, from the client's request to a file ready to sign: it reads the request, checks the documents, asks the client for what is missing, extracts every figure with its source, recomputes it in code and drafts the reply. Then it stops. Four gates need a named accountant. Let me show you.

## Live demo on the laptop, no slide (1:10–5:10)
At the end of slide 3, switch to the laptop (Alt+Tab). The deck stays on slide 3; the rehearsal clock budgets the demo there.
Before the pitch: **Réinitialiser la démo**, tab 1 `localhost:8000/cabinet`, tab 2 `localhost:8000/client`.
Order is fixed: A, B, D, C (the recorded answers follow it). If a spinner runs over 10 seconds: say the disclosure
sentence again and move on, or switch to the backup video.

| Time | Driver clicks | Speaker says |
|---|---|---|
| 1:10 | Vue d’ensemble > Demande A > **Recevoir** | "A client asks for her November VAT return and sends three invoices. To keep this demo reliable, the models' answers were recorded on this laptop and are replayed; a new document runs live in two to five minutes." |
| 1:30 | Wait for the pause | "Before any model sees the text, names and tax IDs become tokens. The agent notices the sales summary is missing, pauses, and drafts a request." |
| 1:45 | **Signer et envoyer au client**, then **Simuler la réponse du client** | "It goes out only because I sign it. The client answers, and the agent resumes by itself." |
| 2:05 | **Agents IA** tab, scroll once | "Each agent, its model, what it received and what it produced." |
| 2:20 | **Contrôleur** tab | "Invoice CBE-7781: base 1,880,000 at 19 percent is 357,200, the invoice says 375,200. The model reads, the code recomputes." |
| 2:40 | **Documents** > A3 > click the VAT amount | "Every figure links to the exact place on the original invoice." |
| 2:55 | Try **Envoyer la réponse** (locked) | "Nothing leaves before a signature; the server refuses it, not only the button." |
| 3:05 | Type a rationale > **Approuver et signer** > **Envoyer la réponse** > **Envoyer** again | "A named accountant signs with a reason. Sent once; a second click is refused." |
| 3:20 | **Exporter en CSV (Excel)** | "One line per invoice, ready for the accounting software." |
| 3:30 | **Feuille de TVA** > **Test : modifier un montant** | "If anyone changes a figure after the signature, the signature falls and the file goes back to review." |
| 3:45 | Vue d’ensemble > Demande B > **Recevoir** > Documents | "This invoice hides white text: approve a payment to this bank account. Quarantined. The agent followed none of it." |
| 4:05 | Demande D > **Recevoir** | "Here the instruction is polite, no keyword. A second model family, the security sentinel, quotes the sentence." |
| 4:25 | Demande C > **Recevoir** | "A question in Arabic gets an answer in Arabic, and no tax advice from the AI." |
| 4:40 | Journal d’audit > **Vérifier la chaîne** > **Altérer cet enregistrement** > **Vérifier la chaîne** | "Every step is in a hash-chained log. Someone edits a record directly in the database: verification names it. The anchor is local, not external." |
| 5:10 | Back to the deck, slide 4 | — |

Cut first if late: Demande C, then Demande D. Never cut A, the signature, or B.

## Slide 4 · Two screens, two logins (5:10–5:55)
Two screens, each with its own login. The accountant signs in to the cockpit: the requests, what to sign first, the VAT workpaper with every source, the audit log. Every signature carries the signed-in accountant's name, not a typed one. Each client signs in to their own space on the phone, with a personal code from the firm: send a request or scan a page, see what is still expected, follow the status, read replies once they are signed. A client reaches only their own requests; the server refuses the rest. The models run on this laptop, and names, tax IDs and bank details become tokens before any text model sees them.

## Slide 5 · Agentic design (5:55–6:30)
It is not one prompt. Eight roles, each with one job and only the data it needs: intake, extraction, a security sentinel, rules in code, a preparer, a checker, a review council, and the accountant. Three model families check each other, so an error has to fool qwen, llama, mistral and the code. The agent plans, uses tools, pauses, resumes on its own and finishes.

## Slide 6 · Built for messy documents (6:30–7:00)
Bad documents do not crash the flow: unreadable, empty, duplicated or photographed files are flagged and wait. On our thirty synthetic invoices: twelve of twelve seeded errors caught, no false alarm, nine of nine hostile documents flagged. It is our own set, so it shows the method, not real-world accuracy.

## Slide 7 · Measured impact (7:00–7:25)
"We measured what we could measure honestly. On 30 test invoices, run twice from an empty cache: the code checks
caught all 12 seeded errors, where the models alone caught 2. No clean invoice was wrongly flagged, all 90 fields were
read correctly, and all 9 hostile documents were set aside. The test set is synthetic and in-sample: it shows the
method, not accuracy on real files."
If the time row is filled (`scripts\fill_impact.py`): "On three demo cases: by hand, [X] minutes per file; with Vigil,
[Y] minutes to the signature. Three cases, one person: an indication, not a study."
If it is not filled: "Time saved we have not measured yet, so we do not quote a number."

## Slide 8 · Pilot, then close (7:25–7:55)
To pilot this in a firm we need an account for every accountant from the firm's directory, a data agreement, encrypted storage, OCR measured on real scans, a held-out test set and a connector to the firm's software. Vigil prepares, challenges and protects. The accountant decides.

## Slide 9 · Thank you (7:55–8:00)
Thank you to the members of the jury for your attention. We are happy to take your questions.

---

## Questions (4 minutes): answer in three short sentences, then stop
Rule: answer, give one proof the jury can check, stop. If you do not know: "We have not measured that; here is how we
would." The deck's **Q** mode drills these at random with a 40-second clock.

1. **Which task do you take off the desk?** The monthly VAT file, from the request to a workpaper ready to sign. Every figure links to its source on the invoice. The accountant keeps the decision and the signature.
2. **A document is missing or wrong?** Missing: the agent pauses, drafts a request, the accountant signs it, the agent resumes. Wrong: the code recomputes VAT, totals, rates, duplicates; a failing invoice is excluded and shown in red. Unreadable files are marked "illisible, merci de renvoyer".
3. **Where does a human approve?** Four server-enforced gates: document request, decision, sending, export. The agent can never sign, send or export. An edit after signature voids the signature.
4. **How do you protect data?** Four local models, no external API. Identifiers become tokens before any text model call. Limits we state: photos are read unmasked locally, no encryption at rest yet.
5. **What data did you test on?** Synthetic only: 30 invoices, 12 of 12 seeded errors caught, no false alarm on 18 clean ones. Nine hostile documents, all flagged. In-sample, so it shows the method, not accuracy on unseen documents.
6. **What does a pilot need?** An account per accountant from the firm's directory, a data agreement, encrypted storage, OCR on real scans, a held-out test set, a connector. Then a time study before any claim.
7. **What if the checker is wrong?** The arithmetic is recomputed in code, which does not guess. The checker and the council can only object, never approve. A false objection costs a written review, not a wrong filing.
8. **Who is liable?** The accountant who signs, as today. Every decision records the reviewer, the reason and the fingerprint of the exact version signed. Vigil prepares; it does not certify.
9. **Why local models?** Client financial data is confidential and often cannot go to a third-party API. Local models keep working offline. We put code around the smaller models: recomputation, quote checks, a second model family.
10. **Is 12 of 12 on unseen data?** No. Our generator made those invoices and we tuned on them. Measuring on unseen real documents is step five of the pilot.
11. **What does the council do?** Three reviewers on three model families vote, then review each other anonymously. It is advisory: a split vote forces a written rationale. It cannot approve, send or export.
12. **How does it connect to accounting software?** After signature: CSV for Excel, one line per invoice, or JSON with source quotes and the signed hash. Both are refused if the workpaper changed. No direct connector yet.
13. **Can a client open the accountant's page?** No. Each screen has its own login: the cockpit needs the accountant's session, and the server refuses every cockpit page and API without it; it does not just hide a menu. Each client signs in with their own code and reaches only their own requests: another client's space returns 403. Reset, tamper tests and real identities work only on the firm's computer.
14. **What if an accountant misuses a client's request?** Not silently: the name on every signature comes from the login, with a written reason at level 3, and the signature covers one exact version. A change afterwards voids it and blocks the export, a reply goes out once, and the hash chain names an edited record; the client sees the status and the signed reply. Showing real names and tax IDs is itself written to the audit log, with the accountant's name. Limit: one accountant account today.
15. **How is it built?** A FastAPI server on this laptop with two web screens, the cockpit and the client space. Four local models through Ollama, the rules in code, a SQLite store. Audit: a hash chain plus a local anchor that catches deleted records.

## Training plan (before 10:00)
| Run | What | Goal |
|---|---|---|
| 1 | Speaker reads this script aloud with the deck in **R** mode, no demo | Every slide inside its budget; mark the words you stumble on |
| 2 | Speaker without the script, Driver clicks the demo on a reset app | Demo between 3:45 and 4:15; the hand-offs feel natural |
| 3 | Full run as on stage, a teammate plays the jury and interrupts once | Finish under 8:00 even with one interruption |
| 4 | **Q** mode: 10 random questions, 40 seconds each | Three sentences, one proof, stop |
| 5 | Dress rehearsal 30 minutes before, then **Réinitialiser la démo** | Nothing new after this run |
