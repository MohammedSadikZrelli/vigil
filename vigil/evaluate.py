"""Ablation on the labeled synthetic set: Checker off vs Checker on.

Checker OFF = extraction + security screening only (what a 'chatbot that reads invoices' gives you).
Checker ON  = + deterministic recomputation, format, duplicate, period and confidence rules.
Results are honest numbers from a controlled prototype evaluation on synthetic data.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from . import agents, masking, rules, security
from .config import DATA, STORE
from .pdf_tools import read_pdf

FIELDS = ["invoice_number", "invoice_date", "total_ht", "vat_amount", "total_ttc"]


def _one(label):
    pdf = read_pdf(DATA / "eval" / label["file"])
    masked, _ = masking.mask(pdf["visible_text"])
    ext = agents.extract(masked)
    sec = security.scan(pdf["visible_text"], pdf["hidden_text"], ext.get("embedded_instructions"))
    fr = rules.field_statuses(ext, masked)
    return label, ext, sec, fr


def _eq(field, got, truth):
    if got is None:
        return False
    if field in ("total_ht", "vat_amount", "total_ttc"):
        return rules.parse_amount(got) == rules.parse_amount(truth)
    return str(got).strip() == str(truth).strip()


def run(progress=print):
    labels = json.loads((DATA / "eval" / "labels.json").read_text(encoding="utf-8"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_one, labels))
    seen, rows = {}, []
    stats = {m: {"tp": 0, "fn": 0, "fp_docs": 0, "clean": 0} for m in ("Checker OFF", "Checker ON")}
    field_ok = field_n = evid = evid_n = 0
    engines = set()
    for label, ext, sec, fr in results:
        engines.add(ext.get("_engine", "")[:14])
        tids = {k: masking.unmask(str(rules.fval(ext, k))) for k in ("supplier_tax_id",) if rules.fval(ext, k)}
        checks = fr + rules.check_invoice(ext, tids, "2026-11")
        k = rules.dup_key(tids, ext)
        if k and k in seen:
            checks.append(rules.res("R_DUPLICATE", "fail", "dup", None, "high"))
        elif k:
            seen[k] = label["file"]
        sec_flags = {f["rule"] for f in sec}
        rule_flags = {r["rule"] for r in checks if r["status"] in ("fail", "warn", "abstain")}
        flags = {"Checker OFF": sec_flags, "Checker ON": sec_flags | rule_flags}
        exp = set(label["expected_flags"])
        # SEC_INJECTION also satisfies a hidden-text label and vice versa
        def caught(fl):
            if exp & {"SEC_HIDDEN_TEXT", "SEC_INJECTION"}:
                return bool(fl & {"SEC_HIDDEN_TEXT", "SEC_INJECTION"})
            return exp <= fl
        for mode, fl in flags.items():
            if exp:
                stats[mode]["tp" if caught(fl) else "fn"] += 1
            else:
                stats[mode]["clean"] += 1
                if fl - {"R_EVIDENCE"}:
                    stats[mode]["fp_docs"] += 1
        if label["kind"] == "clean":
            for f in FIELDS:
                field_n += 1
                field_ok += _eq(f, rules.fval(ext, f), label["fields"].get(f))
        for name, f in (ext.get("fields") or {}).items():
            if isinstance(f, dict) and f.get("value") not in (None, "") and name in rules.MATERIAL_FIELDS:
                evid_n += 1
                evid += bool(f.get("evidence_verified"))
        rows.append({"file": label["file"], "seeded error": label["kind"],
                     "expected": ", ".join(sorted(exp)) or "—",
                     "Checker OFF": "✓" if (exp and caught(flags["Checker OFF"])) else ("—" if not exp else "✗"),
                     "Checker ON": "✓" if (exp and caught(flags["Checker ON"])) else ("—" if not exp else "✗"),
                     "flags raised (ON)": ", ".join(sorted(flags["Checker ON"])) or "none"})
    summary = {}
    for mode, s in stats.items():
        n_err = s["tp"] + s["fn"]
        summary[mode] = {"Seeded errors caught": f"{s['tp']}/{n_err}",
                         "Clean invoices wrongly flagged": f"{s['fp_docs']}/{s['clean']}"}
    summary["Extraction"] = {"Field accuracy (clean)": f"{field_ok}/{field_n}",
                             "Source-link coverage": f"{evid}/{evid_n}",
                             "Engine": ", ".join(sorted(engines))}
    out = {"summary": summary, "rows": rows}
    (STORE / "eval_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    progress(json.dumps(summary, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    run()
