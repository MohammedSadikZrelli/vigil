# Export contract: `vigil.vat-workpaper/1`

Vigil does not write into an ERP or a ledger. After the accountant signs, **Exporter** writes one JSON file per case
(`store/exports/<case>_workpaper.json`) that the firm's accounting software, or a person, imports. The contract below
is the whole interface: nothing else leaves Vigil.

The server refuses the export until a named accountant has signed (`PolicyError`, HTTP 409).

## Top level

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | Always `vigil.vat-workpaper/1`. A breaking change gets a new number |
| `case_id`, `client_id` | string | Vigil identifiers |
| `approval` | object | Who signed, when, why, at which risk tier, and the fingerprint of what was signed |
| `workpaper` | object | The VAT workpaper, amounts as decimal strings with 3 decimals (millimes) |
| `lineage` | array | For every document, every extracted field with its source quote, confidence and status |
| `documents` | array | File name, SHA-256 of the file as received, quarantine flag |
| `audit_head` | string | Hash of the last audit record for this case; verifies against the audit chain |
| `status` | string | `prepared_and_approved_not_filed`. Vigil never files |

## `approval`

```json
{"approved_by": "Mme Expert-Comptable", "approved_at": "2026-12-05T22:38:15+00:00",
 "rationale": "CBE-7781 exclue, facture rectificative demandée au fournisseur", "tier": 3,
 "workpaper_sha256": "040822d5…", "signature_record": "dbbbaa…"}
```

`workpaper_sha256` is computed on canonical JSON (sorted keys, no spaces). If the `workpaper` in the file no longer
hashes to this value, it was changed after signature: reject the import.

## `workpaper`

| Key | Meaning |
|---|---|
| `period` | `YYYY-MM` |
| `invoices[]` | `doc_id`, `invoice_number`, `supplier`, `total_ht`, `vat_rate`, `vat_stated`, `status` (`verified` or `disputed`), `issues[]` (rule ids) |
| `vat_deductible_verified` | Sum of VAT on verified invoices only |
| `vat_deductible_by_rate` | Same, split by rate (`"19%"`, `"7%"`, …) |
| `vat_deductible_disputed` | VAT on invoices excluded pending correction |
| `vat_collected` | From the sales summary |
| `net_vat_payable` | `vat_collected − vat_deductible_verified`; negative = credit |
| `deadline` | Indicative filing date, to confirm for the client's regime |

## `lineage[]`

```json
{"doc_id": "D-13ED50", "file": "A3_facture_emballages_TVA_erronee.pdf", "sha256": "…", "doc_type": "purchase_invoice",
 "fields": {"vat_amount": {"value": "375,200 TND", "source_quote": "TVA 19 % : 375,200 TND",
                           "quote_found_in_document": true, "confidence": 1.0, "status": "extracted"}}}
```

`status` is `extracted` (prepared automatically), `needs_review`, `abstained` (the agent proposed nothing) or `absent`.

## Rules for the importing system

1. Check `schema` and `status`.
2. Recompute `workpaper_sha256` and compare it with `approval.workpaper_sha256`.
3. Import only `invoices[]` with `status = verified`; disputed ones stay open.
4. Keep `lineage` with the entry so any figure can be traced to its document and quote.

Out of scope in this prototype: TEIF / El Fatoora files, filing on the tax portal, TEJ certificates, CNSS.
