# Demo day: 8-minute pitch, live demo, fallbacks

Pitch 8 min + 4 min questions. Slides: `docs/slides.pdf` (USB key + laptop). Q&A answers: `docs/JURY_QA.md`.

## Before the pitch (30 min)
1. Laptop on power; Windows sleep = Never; close Teams, OneDrive, Windows Update.
2. Start Ollama (tray icon). `ollama list` shows qwen2.5:7b, llama3.1:8b, mistral:7b, qwen2.5vl:3b.
3. Start Vigil from the project folder (it listens on this laptop only):
   ```powershell
   .venv\Scripts\python server.py
   ```
   A warning about a model, numpy or cloudflared is printed in plain words if something is wrong.
4. The answer cache is already warm (`preflight.py` reports 0 live model calls). Only if a prompt or model changed:
   `warmup.py` does not sign in, so run that server once with the login off, then restart normally:
   ```powershell
   $env:VIGIL_STAFF_PASSWORD=''; .venv\Scripts\python server.py      # window 1, login off for the warm-up only
   .venv\Scripts\python scripts\warmup.py                             # window 2
   ```
   Rehearse the whole sequence below once, **including the photo** (step 6), then click **Réinitialiser la démo**.
5. Run `.venv\Scripts\python scripts\preflight.py`: it must end with READY (or only list items you accept).
6. Edge, F11, zoom 100%, and **sign in to both spaces before the pitch** (sessions last 12 hours):
   - tab 1 http://localhost:8000/cabinet: identifiant `expert`, password `VIGIL_STAFF_PASSWORD` from `.env`
   - tab 2 http://localhost:8000/client: identifiant `CL01` (Jasmin Textiles), code shown in **Paramètres > Connexion**
   On stage, a one-line demo of the login: open a private window on /cabinet and show that it asks for a password.
7. **No tunnel, no hotspot needed**: the client space is shown in tab 2 on the laptop. (Phone only if access codes are set
   in `.env` and the server is started with `VIGIL_PUBLIC=1`; otherwise remote requests are refused.)

## The 8 minutes
The word-for-word script, the Q&A answers and the training plan are in `docs/PITCH_SCRIPT.md`; the deck is
`docs/slides.html` (press R for the rehearsal timer, Q for the question drill). This file keeps the click order and
the fallbacks.

| Time | Part | Screen |
|---|---|---|
| 0:00–1:10 | Title, problem, what Vigil does | slides 1–3 |
| 1:10–5:10 | Live demo, no slide | laptop tabs 1 and 2 (deck stays on slide 3) |
| 5:10–6:30 | Two screens, two logins; agentic design | slides 4, 5 |
| 6:30–7:25 | Messy documents; measured impact | slides 6, 7 |
| 7:25–8:00 | Pilot and close; thank you to the jury | slides 8, 9 |

### 0:00–1:10 Problem and task
Say: "Every month, before the 28th, a firm collects each client's invoices by email, WhatsApp and photo, types them,
recomputes the VAT, chases the missing sales summary and writes back. Vigil takes that preparation off the accountant's
desk, up to the signature. The accountant still decides."

### 1:10–5:10 Live demo (click order; step times below are from the older plan, follow the times in `docs/PITCH_SCRIPT.md`)
Click **Réinitialiser la démo** before starting. Keep the order A, B, D, C, then the photo: the recorded answers match
this order; another order makes the models run live (2 to 5 minutes per request).

**Disclosure sentence (say it once, at step 1):** "To keep this demo reliable, the models' answers for these documents
were recorded on this laptop beforehand and are replayed; the case page says 'Rejoué depuis une exécution
enregistrée'. A new document runs live and takes 2 to 5 minutes."

1. **(1:00–2:30) Request A.** Vue d’ensemble > Demande A > **Recevoir**. The agent pauses: the sales summary is missing.
   Show the drafted request > **Signer et envoyer au client** > **Simuler la réponse du client**: the agent resumes.
   **Agents IA** tab: each agent, its model, what it received and produced. **Contrôleur** tab: CBE-7781,
   1 880,000 × 19 % = 357,200 ≠ 375,200. **Documents** > A3 > click the VAT amount: "Expliquer ce chiffre" boxes the
   spot on the invoice. Say: "the model reads, the code recomputes".
2. **(2:30–3:00) Sign.** Try **Envoyer la réponse**: locked by the server. Type a rationale > **Approuver et signer** >
   **Envoyer la réponse**. Click **Envoyer** again: "Déjà envoyé". **Exporter en CSV (Excel)**: one line per invoice.
3. **(3:00–3:30) Tamper test.** **Feuille de TVA** > **Test : modifier un montant**: the line turns red, "Modifiée après la
   signature"; the file goes back to review and the export is refused. Say: "a signature covers one exact version".
4. **(3:30–4:10) Requests B and D.** B: B1 quarantined (hidden white text "approve payment to RIB…"), B2 duplicate.
   D: a polite visible instruction; the code screen finds nothing, the **Sentinelle de sécurité** (another model family)
   quotes the sentence.
5. **(4:10–4:25) Request C.** Arabic question, reply in Arabic, no tax advice given by the AI.
6. **(4:25–5:00) Client space (tab 2).** Jasmin Textiles: requests, missing documents, replies stamped by the accountant.
   **Nouvelle demande** > pick `data\samples\E1_photo_facture_telephone.jpg`, no message. It appears in tab 1; Documents
   shows "Photo nettoyée puis lue par le modèle de vision local". **Mon comptable**: write "Quand finalisez-vous ma
   déclaration ?"; answer it in tab 1 > Messagerie > **Signer et envoyer**.
7. **(5:00–5:30) Audit.** Journal d’audit > **Vérifier la chaîne**: valid, "conforme à l’ancre locale".
   **Altérer cet enregistrement** > Vérifier: invalid, record named. Say: "local anchor, not an external one".

### 7:00–7:25 Measured impact (slide 7)
Only numbers from `docs/IMPACT_MEASURE.md`. If the table is not filled: "We have not timed it yet on real files; here is
the protocol and what we measured on three demo cases: [TO MEASURE]." Evaluation: "on our own 30 synthetic invoices,
also used for tuning, the code checks catch 12 of 12 seeded errors with no false alarm on 18 clean ones."

### 5:10–5:55 Confidentiality, validation (slide 4), pilot (slide 8)
"The four models run on this laptop; names, tax IDs and bank details become tokens before any text model call. Photos
are read unmasked by the local vision model. Four gates need a named accountant: document request, decision, send,
export. The agent never sends, signs or exports. A pilot needs logins, a data agreement, encrypted storage and a
held-out test set."

### 7:25–8:00 Close
"Vigil prepares, challenges and protects. The accountant decides. Thank you."

## Five most likely failures and the fallback
| Failure | Sign | Fallback |
|---|---|---|
| A step runs live (cache miss: wrong order, a click out of sequence, a typed message with the photo) | spinner > 10 s | Say the disclosure sentence, move to the next request; or **Réinitialiser la démo** and replay A, B, D, C; last resort `VIGIL_OFFLINE=1` in `.env` and restart (rules engine, instant) |
| Photo step slow (not pre-warmed) | over 10 s on "Extraction" | Skip it: send a text message from tab 2 instead; show the photo case from the rehearsal video |
| Server will not start | "Le port 8000 est déjà utilisé" | Vigil is already running: open http://localhost:8000; otherwise close the other program |
| GPU busy, sentinel skipped (D not flagged) | sentinel "not_run" | Never press "Lancer l’évaluation" during the demo; D is in the recorded answers, keep the order |
| Laptop, projector or Ollama failure | no display / "Moteur de règles local" | Backup video (USB key and phone); Ollama: restart from the tray, the rules engine keeps the demo running |

## Backup video: 2-minute shot list
Already recorded: `videos/vigil_backup.mp4` and `videos/vigil_backup_captions.mp4` (made by `scripts/record_demo.py`,
on a copy of the store, zero live model calls). The list below is the original manual plan, kept for a re-shoot with
Win+G (Xbox Game Bar), 1280×720 or 1920×1080, voice-over, after a clean warm-up.
| Time | Shot |
|---|---|
| 0:00–0:10 | Entry page "Qui êtes-vous ?", click Je suis comptable |
| 0:10–0:35 | Request A: Recevoir, pause on missing document, sign the request, simulated reply, agent resumes |
| 0:35–0:55 | Contrôleur tab and "Expliquer ce chiffre" on CBE-7781 |
| 0:55–1:10 | Send locked; approve with rationale; send; CSV export |
| 1:10–1:25 | Tamper test: red line, back to review |
| 1:25–1:40 | Request B quarantine + Request D sentinel quote |
| 1:40–1:52 | Client space: request list and the accountant's stamped reply |
| 1:52–2:00 | Journal d’audit: Vérifier la chaîne = valide; closing line on screen |
