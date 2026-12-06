"""Deterministic checks. These run in code, inside the firm, on unmasked values.

The model never decides whether numbers are right: Python recomputes them.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .config import CONFIDENCE_ABSTAIN, CONFIDENCE_MIN, VALID_VAT_RATES

_TOKEN = re.compile(r"\[(ORG|PERSON|MF|EMAIL|PHONE|RIB|IBAN|ADDR)_\d+\]")

Q = Decimal("0.001")
TOL = Decimal("0.010")
MF_STRICT = re.compile(r"^\d{7}\s*/?\s*[A-Z]\s*/?\s*[APBDN]\s*/?\s*[MPCNE]\s*/?\s*\d{3}$")

MANDATORY_INVOICE = ["invoice_number", "invoice_date", "supplier_name", "supplier_tax_id",
                     "total_ht", "vat_rate", "vat_amount", "total_ttc"]
MATERIAL_FIELDS = MANDATORY_INVOICE + ["stamp_duty", "client_tax_id"]


def q3(x) -> Decimal:
    return Decimal(x).quantize(Q, ROUND_HALF_UP)


def parse_amount(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float, Decimal)):
        return q3(Decimal(str(v)))
    s = str(v)
    s = re.sub(r"(?i)\b(tnd|dt|dinars?|د\.?ت)\b", "", s)
    s = s.replace(" ", "").replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    s = re.sub(r"[^0-9.\-]", "", s)
    if s.count(".") > 1:
        head, _, tail = s.rpartition(".")
        s = head.replace(".", "") + "." + tail
    try:
        return q3(Decimal(s))
    except (InvalidOperation, ValueError):
        return None


def parse_rate(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        r = float(v)
    else:
        m = re.search(r"\d+(?:[.,]\d+)?", str(v))
        if not m:
            return None
        r = float(m.group(0).replace(",", "."))
    if 0 < r < 1:
        r *= 100
    return round(r, 2)


def parse_date(v):
    if not v:
        return None
    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", str(v))
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(v))
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip().lower()


def fval(ext, name):
    f = (ext.get("fields") or {}).get(name) or {}
    return f.get("value")


def res(rule, status, message, field=None, severity="medium", expected=None, found=None):
    return {"rule": rule, "status": status, "message": message, "field": field,
            "severity": severity, "expected": expected, "found": found}


def field_statuses(ext, masked_text):
    """Evidence + confidence policy per field. Mutates ext['fields'][*]['status']."""
    out = []
    text_n = norm(masked_text)
    for name, f in (ext.get("fields") or {}).items():
        if not isinstance(f, dict):
            continue
        val, quote = f.get("value"), f.get("quote") or ""
        conf = float(f.get("confidence") or 0)
        evidence_ok = bool(quote) and norm(quote) in text_n
        # A masked identifier ([ORG_2], [MF_5]) copied exactly from the text is certain: the model cannot "read" a
        # token, so small models report confidence 0 on it. The real value is checked locally (tax-ID format etc.).
        if isinstance(val, str) and _TOKEN.fullmatch(val.strip()) and evidence_ok and norm(val) in text_n:
            conf = 1.0
            f["confidence_note"] = "masked identifier, copied verbatim"
        f["evidence_verified"] = evidence_ok
        if val in (None, ""):
            f["status"] = "abstained" if name in MANDATORY_INVOICE else "absent"
        elif conf < CONFIDENCE_ABSTAIN:
            f["status"] = "abstained"
        elif conf < CONFIDENCE_MIN or not evidence_ok:
            f["status"] = "needs_review"
        else:
            f["status"] = "extracted"
        if val not in (None, "") and not evidence_ok and name in MATERIAL_FIELDS:
            out.append(res("R_EVIDENCE", "warn", f"Aucune citation exacte trouvée pour « {name} »", name, "medium"))
        if val not in (None, "") and conf < CONFIDENCE_MIN and name in MATERIAL_FIELDS:
            out.append(res("R_CONFIDENCE", "abstain", f"Confiance faible ({conf:.2f}) sur « {name} » : transmis au comptable",
                           name, "high"))
    return out


def check_invoice(ext, tax_ids, period=None):
    """ext: extraction dict with masked values; tax_ids: dict of unmasked tax IDs."""
    out = []
    # mandatory
    for name in MANDATORY_INVOICE:
        if fval(ext, name) in (None, ""):
            out.append(res("R_MANDATORY", "fail", f"Mention obligatoire manquante : {name}", name, "high"))

    # tax ID format (on the real value, locally)
    mf = tax_ids.get("supplier_tax_id")
    if mf:
        if not MF_STRICT.match(mf.strip().upper()):
            out.append(res("R_TAXID_FORMAT", "warn",
                           "Le matricule fiscal du fournisseur ne respecte pas le format à 13 caractères "
                           "(contrôle de format seulement, lettre clé non vérifiable) : ne pas rejeter automatiquement",
                           "supplier_tax_id", "medium", found="format invalid"))
        else:
            out.append(res("R_TAXID_FORMAT", "pass", "Format du matricule fiscal du fournisseur correct", "supplier_tax_id", "low"))

    ht = parse_amount(fval(ext, "total_ht"))
    rate = parse_rate(fval(ext, "vat_rate"))
    vat = parse_amount(fval(ext, "vat_amount"))
    ttc = parse_amount(fval(ext, "total_ttc"))
    stamp = parse_amount(fval(ext, "stamp_duty")) or Decimal("0")
    fodec = parse_amount(fval(ext, "fodec")) or Decimal("0")

    if rate is not None:
        if rate not in VALID_VAT_RATES:
            out.append(res("R_VAT_RATE", "fail", f"Le taux de TVA {rate} % n’est pas un taux tunisien (7, 13 ou 19 %)",
                           "vat_rate", "high", expected="7, 13 or 19", found=str(rate)))
        else:
            out.append(res("R_VAT_RATE", "pass", f"Taux de TVA {rate:g} % valide", "vat_rate", "low"))

    if ht is not None and rate is not None and vat is not None:
        exp = q3((ht + fodec) * Decimal(str(rate)) / 100)
        if abs(exp - vat) > TOL:
            out.append(res("R_VAT_ARITH", "fail",
                           f"La TVA ne correspond pas à base × taux : attendu {exp}, la facture indique {vat}",
                           "vat_amount", "high", expected=str(exp), found=str(vat)))
        else:
            out.append(res("R_VAT_ARITH", "pass", f"TVA recalculée = {exp}", "vat_amount", "low"))

    lines = ext.get("lines") or []
    amounts = [parse_amount(l.get("amount_ht")) for l in lines if isinstance(l, dict)]
    if ht is not None and amounts and all(a is not None for a in amounts):
        s = q3(sum(amounts))
        if abs(s - ht) > TOL:
            out.append(res("R_LINES_SUM", "fail", f"Somme des lignes {s} ≠ total HT {ht}", "total_ht", "high",
                           expected=str(s), found=str(ht)))
        else:
            out.append(res("R_LINES_SUM", "pass", "Les lignes correspondent au total HT", "total_ht", "low"))

    if ht is not None and vat is not None and ttc is not None:
        exp_ttc = q3(ht + fodec + vat + stamp)
        if abs(exp_ttc - ttc) > TOL:
            out.append(res("R_TTC_SUM", "fail", f"Le total TTC devrait être {exp_ttc}, la facture indique {ttc}",
                           "total_ttc", "high", expected=str(exp_ttc), found=str(ttc)))
            if exp_ttc > 0:
                ratio = ttc / exp_ttc
                if Decimal("990") < ratio < Decimal("1010") or Decimal("0.00099") < ratio < Decimal("0.00101"):
                    out.append(res("R_MILLIME", "fail",
                                   "Confusion probable entre millimes et dinars (facteur 1000) : vérifier la convention décimale",
                                   "total_ttc", "high"))
        else:
            out.append(res("R_TTC_SUM", "pass", "Total TTC = HT + TVA + timbre", "total_ttc", "low"))

    if period:
        d = parse_date(fval(ext, "invoice_date"))
        if d and f"{d.year:04d}-{d.month:02d}" != period:
            out.append(res("R_PERIOD", "warn", f"Facture datée du {d:%d/%m/%Y}, hors de la période {period}",
                           "invoice_date", "medium"))

    if ht is not None and ht > 50_000:
        out.append(res("R_MATERIAL", "info", f"Montant significatif ({ht} TND HT)", "total_ht", "medium"))
    return out


def dup_key(tax_ids, ext):
    sup = (tax_ids.get("supplier_tax_id") or fval(ext, "supplier_name") or "").strip().upper()
    num = str(fval(ext, "invoice_number") or "").strip().upper()
    ttc = parse_amount(fval(ext, "total_ttc"))
    if not (sup and num):
        return None
    return f"{sup}|{num}|{ttc}"


def check_sales_summary(ext):
    out = []
    rows = ext.get("sales_rows") or []
    total_vat = parse_amount(fval(ext, "total_vat_collected"))
    s = Decimal("0")
    for r in rows:
        base, rate, vat = parse_amount(r.get("base_ht")), parse_rate(r.get("vat_rate")), parse_amount(r.get("vat_amount"))
        if None in (base, rate, vat):
            continue
        exp = q3(base * Decimal(str(rate)) / 100)
        s += vat
        if abs(exp - vat) > TOL:
            out.append(res("R_SALES_VAT", "fail", f"Ventes à {rate:g} % : la TVA devrait être {exp}, l’état indique {vat}",
                           "sales_rows", "high", expected=str(exp), found=str(vat)))
    if total_vat is not None and rows:
        if abs(q3(s) - total_vat) > TOL:
            out.append(res("R_SALES_TOTAL", "fail", f"Somme des lignes de TVA {q3(s)} ≠ TVA collectée totale {total_vat}",
                           "total_vat_collected", "high"))
        else:
            out.append(res("R_SALES_TOTAL", "pass", "Les lignes de TVA de l’état des ventes concordent", "total_vat_collected", "low"))
    return out
