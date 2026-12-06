# Pitch script: 8 minutes + 4 minutes of questions

Deck: `docs/slides.html` (open in Edge, F11). Press **R** for rehearsal mode (notes, timers, pace), **Q** for the
Q&A drill. PDF copy: `docs/slides.pdf`. Backup video: `videos/vigil_backup_captions.mp4`.

Two roles. **Speaker** talks and faces the jury. **Driver** clicks the demo and never talks during the slides.
Speak at about 125 words a minute. Each part below has a word count and a time budget; the deck's rehearsal mode uses
the same budgets.

| Time | Slide | Part | Words |
|---|---|---|---|
| 0:00–0:20 | 1 | Who we are, the one-line idea | 40 |
| 0:20–0:55 | 2 | The problem | 75 |
| 0:55–1:25 | 3 | What Vigil does, the four human gates | 60 |
| 1:25–5:25 | 4 | Live demo (Driver clicks, Speaker narrates) | — |
| 5:25–6:00 | 5 | Agentic design | 70 |
| 6:00–6:40 | 6 | Confidentiality and human validation | 80 |
| 6:40–7:05 | 7 | Technical quality and bad documents | 55 |
| 7:05–7:30 | 8 | Measured impact | 45 |
| 7:30–8:00 | 9 | Pilot plan and close | 55 |

Never say: "never leaves the machine" (without the tunnel caveat), "encrypted", "compliant", "100% accurate", a time
saving that is not in `docs/IMPACT_MEASURE.md`.

---

## Slide 1 · Vigil (0:00–0:20)
Good morning. We are team [TEAM NAME]. This is Vigil, an AI back-office that runs inside an accounting firm. It
prepares the client's file, it challenges its own work, and it protects the client's data. The accountant decides.

## Slide 2 · The monthly VAT rush (0:20–0:55)
Every month, before the twenty-eighth, a firm prepares the VAT return of every client. The invoices arrive by email,
by WhatsApp, as phone photos. Someone types them into a sheet, recomputes the VAT, notices that the sales summary is
missing, chases the client, and writes back. It is repetitive, it is urgent, and one wrong figure becomes a penalty.
A chatbot does not solve this. Somebody still has to run the process.

## Slide 3 · Vigil runs the process (0:55–1:25)
Vigil runs that process from the client's request to a file ready to sign. It understands the request, checks which
documents are needed, asks the client for what is missing, extracts every figure with its source, recomputes it in
code, and drafts the reply. Then it stops. Four gates need a named accountant: the document request, the decision,
the sending and the export. Let me show you.

## Slide 4 · Live demo (1:25–5:25)
Before the pitch: **Réinitialiser la démo**, tab 1 `localhost:8000/cabinet`, tab 2 `localhost:8000/client`.
Order is fixed: A, B, D, C (the recorded answers follow it). If a spinner runs over 10 seconds: say the disclosure
sentence again and move on, or switch to the backup video.

| Time | Driver clicks | Speaker says |
|---|---|---|
| 1:25 | Vue d’ensemble > Demande A > **Recevoir** | "A client asks for her November VAT return and sends three invoices. To keep this demo reliable, the models' answers were recorded on this laptop and are replayed; a new document runs live in two to five minutes." |
| 1:45 | Wait for the pause | "Before any model sees the text, names and tax IDs become tokens. The agent notices the sales summary is missing, pauses, and drafts a request." |
| 2:00 | **Signer et envoyer au client**, then **Simuler la réponse du client** | "It goes out only because I sign it. The client answers, and the agent resumes by itself." |
| 2:20 | **Agents IA** tab, scroll once | "Each agent, its model, what it received and what it produced." |
| 2:35 | **Contrôleur** tab | "Invoice CBE-7781: base 1,880,000 at 19 percent is 357,200, the invoice says 375,200. The model reads, the code recomputes." |
| 2:55 | **Documents** > A3 > click the VAT amount | "Every figure links to the exact place on the original invoice." |
| 3:10 | Try **Envoyer la réponse** (locked) | "Nothing leaves before a signature; the server refuses it, not only the button." |
| 3:20 | Type a rationale > **Approuver et signer** > **Envoyer la réponse** > **Envoyer** again | "A named accountant signs with a reason. Sent once; a second click is refused." |
| 3:35 | **Exporter en CSV (Excel)** | "One line per invoice, ready for the accounting software." |
| 3:45 | **Feuille de TVA** > **Test : modifier un montant** | "If anyone changes a figure after the signature, the signature falls and the file goes back to review." |
| 4:00 | Vue d’ensemble > Demande B > **Recevoir** > Documents | "This invoice hides white text: approve a payment to this bank account. Quarantined. The agent followed none of it." |
| 4:20 | Demande D > **Recevoir** | "Here the instruction is polite, no keyword. A second model family, the security sentinel, quotes the sentence." |
| 4:40 | Demande C > **Recevoir** | "A question in Arabic gets an answer in Arabic, and no tax advice from the AI." |
| 4:55 | Journal d’audit > **Vérifier la chaîne** > **Altérer cet enregistrement** > **Vérifier la chaîne** | "Every step is in a hash-chained log. Someone edits a record directly in the database: verification names it. The anchor is local, not external." |
| 5:25 | Back to the deck, slide 5 | — |

Cut first if late: Demande C, then Demande D. Never cut A, the signature, or B.

## Slide 5 · Agentic design (5:25–6:00)
What you saw is not one prompt. It is eight roles, each with one job and only the data it needs: intake, extraction,
a security sentinel, rules in code, a preparer, a checker, a review council, and the accountant. Three model families
watch each other, so an error has to fool qwen, llama and mistral to pass. The agent plans, calls tools, pauses for a
missing document, resumes on its own, and finishes with a file ready to sign.

## Slide 6 · Confidentiality and human validation (6:00–6:40)
The four models run on this laptop; no external API is called. Names, tax IDs and bank details become tokens before
any text model sees them. Every document is screened for hidden instructions, and an injected one is quarantined.
Nothing leaves without a named accountant, and a signature covers one exact version: change a figure afterwards and
the signature falls. Every step goes into a hash-chained audit log. What we do not claim: photos are read unmasked by
the local vision model, and nothing is encrypted at rest yet.

## Slide 7 · Built for messy documents (6:40–7:05)
Real files are messy, so bad documents are handled instead of crashing the flow: unreadable, empty, oversized,
duplicated or photographed. On our thirty synthetic invoices the code checks catch twelve out of twelve seeded errors
with no false alarm, and nine hostile documents out of nine were flagged. That set is ours, so it shows the method,
not real-world accuracy.

## Slide 8 · Measured impact (7:05–7:30)
If `docs/IMPACT_MEASURE.md` is filled: "We timed three demo cases. By hand, a median of [X] minutes per file. With
Vigil, [Y] minutes of review and signature. Three cases, one person: an indication, not a study."
If it is not filled: "We have not timed it on real files yet. This is the protocol we will use, and we will not quote a
number before we have measured it."

## Slide 9 · Pilot, then close (7:30–8:00)
To pilot this in a real firm we need per-accountant logins, a data agreement, encrypted storage, OCR measured on real
scans, a held-out test set, and a connector to the firm's software. Vigil prepares, challenges and protects. The
accountant decides. Thank you.

---

## Questions (4 minutes): answer in three short sentences, then stop
Rule: answer, give one proof the jury can check, stop. If you do not know: "We have not measured that; here is how we
would." The deck's **Q** mode drills these at random with a 40-second clock.

1. **Which task do you take off the desk?** The monthly VAT file, from the request to a workpaper ready to sign. Every figure links to its source on the invoice. The accountant keeps the decision and the signature.
2. **A document is missing or wrong?** Missing: the agent pauses, drafts a request, the accountant signs it, the agent resumes. Wrong: the code recomputes VAT, totals, rates, duplicates; a failing invoice is excluded and shown in red. Unreadable files are marked "illisible, merci de renvoyer".
3. **Where does a human approve?** Four server-enforced gates: document request, decision, sending, export. The agent can never sign, send or export. An edit after signature voids the signature.
4. **How do you protect data?** Four local models, no external API. Identifiers become tokens before any text model call. Limits we state: photos are read unmasked locally, no encryption at rest yet.
5. **What data did you test on?** Synthetic only: 30 invoices, 12 of 12 seeded errors caught, no false alarm on 18 clean ones. Nine hostile documents, all flagged. In-sample, so it shows the method, not accuracy on unseen documents.
6. **What does a pilot need?** Logins per accountant, a data agreement, encrypted storage, OCR on real scans, a held-out test set, a connector. Then a time study before any claim.
7. **What if the checker is wrong?** The arithmetic is recomputed in code, which does not guess. The checker and the council can only object, never approve. A false objection costs a written review, not a wrong filing.
8. **Who is liable?** The accountant who signs, as today. Every decision records the reviewer, the reason and the fingerprint of the exact version signed. Vigil prepares; it does not certify.
9. **Why local models?** Client financial data is confidential and often cannot go to a third-party API. Local models keep working offline. We put code around the smaller models: recomputation, quote checks, a second model family.
10. **Is 12 of 12 on unseen data?** No. Our generator made those invoices and we tuned on them. Measuring on unseen real documents is step five of the pilot.
11. **What does the council do?** Three reviewers on three model families vote, then review each other anonymously. It is advisory: a split vote forces a written rationale. It cannot approve, send or export.
12. **How does it connect to accounting software?** After signature: CSV for Excel, one line per invoice, or JSON with source quotes and the signed hash. Both are refused if the workpaper changed. No direct connector yet.

## Training plan (before 10:00)
| Run | What | Goal |
|---|---|---|
| 1 | Speaker reads this script aloud with the deck in **R** mode, no demo | Every slide inside its budget; mark the words you stumble on |
| 2 | Speaker without the script, Driver clicks the demo on a reset app | Demo between 3:45 and 4:15; the hand-offs feel natural |
| 3 | Full run as on stage, a teammate plays the jury and interrupts once | Finish under 8:00 even with one interruption |
| 4 | **Q** mode: 10 random questions, 40 seconds each | Three sentences, one proof, stop |
| 5 | Dress rehearsal 30 minutes before, then **Réinitialiser la démo** | Nothing new after this run |
