# Measuring the impact: a 20-minute protocol

Goal: one honest sentence on the impact slide, based on a stopwatch, not an assumption. Until this table is filled,
the slide shows [TO MEASURE].

## Setup
- Three demo cases: **A** (VAT file, 3 invoices + sales summary, one VAT error), **B** (2 invoices, one hidden
  injection, one duplicate), **C** (question in Arabic with an invoice). Files in `data/demo/`.
- One team member who has not seen the expected answers does the manual run; a second one holds the stopwatch.
- Same laptop, a blank spreadsheet with the columns: supplier, date, invoice no., base, rate, VAT, total, issue.

## Manual run (per case, stopwatch from opening the request to a finished draft reply)
1. Read the request and decide what it needs.
2. Open each document and type supplier, date, number, base, rate, VAT and total into the sheet.
3. Recompute VAT = base × rate and the total for each invoice; note any mismatch.
4. List the missing documents.
5. Write the reply to the client (or the request for missing documents).
Record the time and every error found or missed.

## Vigil run (per case)
- **Accountant hands-on time**: from opening the case in Demandes clients to clicking "Approuver et signer" (or
  "Signer et envoyer" for a document request), including reading the workpaper, checking flagged figures and editing
  the reply. This is the number that counts.
- **Machine time**, reported separately: the agent run time shown on the case. Note whether it was a live run or
  replayed from the recorded run (the case page shows "Rejoué depuis une exécution enregistrée"); a fair comparison
  uses a live run, or states the replay.
- Record the errors Vigil flagged and any it missed.

## Results table
| Case | Manual time | Vigil hands-on time | Vigil machine time (live / replayed) | Errors found manually | Errors flagged by Vigil |
|---|---|---|---|---|---|
| A | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] |
| B | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] |
| C | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] |
| **Median** | [TO MEASURE] | [TO MEASURE] | [TO MEASURE] | | |

## Sentence for the slide
"On three demo cases, timed by hand on [date], an accountant spent a median of [X] min preparing each file manually and
[Y] min reviewing and signing Vigil's preparation; the agent itself ran for [Z] (live). Three cases, our own synthetic
documents, one person: an indication, not a study."

Rules: use the median, not the best case; write the number of cases and who timed them; never present the cockpit's
"time saved" estimate (an assumption of 12 minutes per document) as a measurement.
