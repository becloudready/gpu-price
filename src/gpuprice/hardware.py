"""Hardware vendor submissions: one Excel template in, validated records out.

Separate from the rental `Offer` schema on purpose (that one is USD per GPU-hour). Only the headline spec is
modelled (GPU, count, CPU, RAM); buyers contact the vendor for the rest. Vendor files and prices are private:
keep them out of git. See docs/HARDWARE.md.

    python -m gpuprice.hardware template blank.xlsx
    python -m gpuprice.hardware validate submission.xlsx [--out records.json]
    python -m gpuprice.hardware publish submission.xlsx --bucket NAME
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path

SCHEMA_VERSION = 1

VENDOR_FIELDS = {  # field -> hint shown in the template
    "vendor_name": "Legal company name (blank = listed without a name)",
    "website": "https://...",
    "contact_email": "Private, never published",
    "status": "draft or final",
    "publish_consent": "yes or no: may we publish these prices under your company name?",
    "valid_from": "YYYY-MM-DD",
    "valid_until": "YYYY-MM-DD (blank = 30 days from valid_from)",
}
OFFER_FIELDS = ["product", "category", "gpu", "gpus_per_unit", "cpu", "ram", "price_unit", "price_type",
                "price_low", "price_high", "currency", "condition", "lead_time_min_weeks", "lead_time_max_weeks",
                "warranty", "eligibility", "notes"]
CHOICES = {
    "category": ("gpu_server", "gpu_rack", "gpu_card", "network", "storage", "other"),
    "price_unit": ("system", "rack", "card", "piece"),
    "price_type": ("list", "guide", "firm_quote", "on_request"),
    "condition": ("new", "refurbished", "used"),
}
NUMBERS = ("gpus_per_unit", "price_low", "price_high", "lead_time_min_weeks", "lead_time_max_weeks")
DEFAULT_VALID_DAYS = 30
PUBLISHED_KEY = "published/hardware/listings.json"  # the only hardware object the website can read
# Allow-lists: contact email, vendor-added columns and anything added later stay private by default.
PUBLIC_VENDOR_FIELDS = ("vendor_name", "website", "valid_from", "valid_until")
PUBLIC_OFFER_FIELDS = tuple(OFFER_FIELDS[:-1])  # everything except free-text notes


def _clean(v):
    if isinstance(v, (date, datetime)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, str):
        v = v.strip()
    return None if v == "" else v


def parse_offer(row: dict, line: int) -> tuple[dict, list[str]]:
    """One Offers row -> record plus errors. Blank stays None: nothing is guessed."""
    r = {k: _clean(row.get(k)) for k in OFFER_FIELDS}
    errors = []
    extra = {k: _clean(v) for k, v in row.items() if k and k not in OFFER_FIELDS and _clean(v) is not None}
    for k in NUMBERS:
        if r[k] is not None:
            try:
                r[k] = float(str(r[k]).replace(",", "").replace("$", ""))
            except ValueError:
                errors.append(f"{k} is not a number: {r[k]!r}")
                r[k] = None
                continue
            if r[k] <= 0:
                errors.append(f"{k} must be positive")
    for k, allowed in CHOICES.items():
        if r[k] is not None:
            r[k] = str(r[k]).lower()
            if r[k] not in allowed:
                errors.append(f"{k} must be one of {', '.join(allowed)}")
    for k in ("product", "category", "price_unit", "price_type", "condition"):
        if r[k] is None:
            errors.append(f"{k} is required")
    lo, hi = r["price_low"], r["price_high"]
    if r["price_type"] == "on_request":
        if lo is not None or hi is not None:
            errors.append("on_request rows must have no price")
    elif r["price_type"] is not None:
        if lo is None or hi is None:
            errors.append("price_low and price_high are required (repeat the value for a single price)")
        elif lo > hi:
            errors.append("price_low is above price_high")
        if r["currency"] is None:
            errors.append("currency is required with a price")
    if r["currency"] is not None:
        r["currency"] = str(r["currency"]).upper()
        if not re.fullmatch(r"[A-Z]{3}", r["currency"]):
            errors.append("currency must be a 3-letter code")
    tmin, tmax = r["lead_time_min_weeks"], r["lead_time_max_weeks"]
    if tmin is not None and tmax is not None and tmin > tmax:
        errors.append("lead_time_min_weeks is above lead_time_max_weeks")
    r["extra"] = extra  # columns a vendor added: kept, not published
    return r, [f"Offers row {line}: {e}" for e in errors]


def parse_vendor(raw: dict) -> tuple[dict, list[str]]:
    v = {k: _clean(raw.get(k)) for k in VENDOR_FIELDS}
    errors = [f"Vendor: {k} is required" for k in ("status", "valid_from") if v[k] is None]
    v["status"] = str(v["status"] or "draft").lower()
    if v["status"] not in ("draft", "final"):
        errors.append("Vendor: status must be draft or final")
    v["publish_consent"] = str(v["publish_consent"] or "no").lower() == "yes"
    for k in ("valid_from", "valid_until"):
        if v[k] is not None:
            try:
                date.fromisoformat(v[k])
            except (TypeError, ValueError):
                errors.append(f"Vendor: {k} must be YYYY-MM-DD")
                v[k] = None
    return v, errors


def build(vendor: dict, offers: list[dict], today: date) -> dict:
    """Validated submission. `publishable` is true only if nothing blocks it from going on the site."""
    v, errors = parse_vendor(vendor)
    records = []
    for i, row in enumerate(offers, start=2):  # row 1 is the header
        if all(_clean(x) is None for x in row.values()):
            continue
        rec, errs = parse_offer(row, i)
        records.append(rec)
        errors += errs
    if not records:
        errors.append("Offers: no rows")
    blockers = []
    if errors:
        blockers.append("validation errors")
    if v["status"] != "final":
        blockers.append("submission is a draft")
    if not v["publish_consent"]:
        blockers.append("no publish consent")
    if v["valid_from"]:
        start = date.fromisoformat(v["valid_from"])
        end = (date.fromisoformat(v["valid_until"]) if v["valid_until"]
               else date.fromordinal(start.toordinal() + DEFAULT_VALID_DAYS))
        v["valid_until"] = end.isoformat()
        if today > end:
            blockers.append(f"expired on {end.isoformat()}")
        if today < start:
            blockers.append(f"not valid until {start.isoformat()}")
    return {"schema_version": SCHEMA_VERSION, "vendor": v, "offers": records, "errors": errors,
            "publishable": not blockers, "blockers": blockers}


def public_view(res: dict) -> dict:
    """What goes on the website. Raises if the submission may not be published."""
    if not res["publishable"]:
        raise ValueError("not publishable: " + "; ".join(res["blockers"]))
    return {"schema_version": res["schema_version"], "publishable": True, "blockers": [],
            "vendor": {k: res["vendor"][k] for k in PUBLIC_VENDOR_FIELDS},
            "offers": [{k: o[k] for k in PUBLIC_OFFER_FIELDS} for o in res["offers"]]}


def read_xlsx(path: Path) -> tuple[dict, list[dict]]:
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    missing = {"Vendor", "Offers"} - set(wb.sheetnames)
    if missing:
        raise ValueError(f"not the submission template: missing sheet {', '.join(sorted(missing))}")
    vendor = {str(r[0]).strip(): r[1] for r in wb["Vendor"].iter_rows(values_only=True) if len(r) > 1 and r[0]}
    rows = wb["Offers"].iter_rows(values_only=True)
    header = [str(h).strip() if h else "" for h in next(rows, [])]
    return vendor, [dict(zip(header, r)) for r in rows]


def write_template(path: Path, vendor: dict | None = None, offers: list[dict] | None = None) -> None:
    import openpyxl
    from openpyxl.styles import Font
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Vendor"
    ws.append(["field", "value", "help"])
    for k, hint in VENDOR_FIELDS.items():
        ws.append([k, (vendor or {}).get(k), hint])
    os_ = wb.create_sheet("Offers")
    os_.append(OFFER_FIELDS)
    for o in offers or []:
        os_.append([o.get(k) for k in OFFER_FIELDS])
    for k, allowed in CHOICES.items():
        col = openpyxl.utils.get_column_letter(OFFER_FIELDS.index(k) + 1)
        dv = DataValidation(type="list", formula1=f'"{",".join(allowed)}"', allow_blank=True)
        dv.add(f"{col}2:{col}500")
        os_.add_data_validation(dv)
    for sheet, width in ((ws, 28), (os_, 18)):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
            sheet.column_dimensions[cell.column_letter].width = width
    ws.column_dimensions["C"].width = 70
    wb.save(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m gpuprice.hardware")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("template").add_argument("path", type=Path)
    val = sub.add_parser("validate")
    val.add_argument("path", type=Path)
    val.add_argument("--out", type=Path)
    pub = sub.add_parser("publish", help="put one publishable submission on the website (replaces the previous one)")
    pub.add_argument("path", type=Path)
    pub.add_argument("--bucket", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "template":
        write_template(args.path)
        print(f"wrote {args.path}")
        return 0
    res = build(*read_xlsx(args.path), today=date.today())
    res["source_file_sha256"] = hashlib.sha256(args.path.read_bytes()).hexdigest()
    for e in res["errors"]:
        print(f"ERROR {e}")
    if args.cmd == "publish":
        try:
            body = json.dumps(public_view(res), indent=2)
        except ValueError as exc:
            print(f"REFUSED {exc}")
            return 1
        import boto3

        boto3.client("s3").put_object(Bucket=args.bucket, Key=PUBLISHED_KEY, Body=body.encode(),
                                      ContentType="application/json")
        print(f"published {len(res['offers'])} offers to s3://{args.bucket}/{PUBLISHED_KEY}")
        return 0
    print(f"{len(res['offers'])} offers, {len(res['errors'])} errors, publishable: {res['publishable']}"
          + (f" ({'; '.join(res['blockers'])})" if res["blockers"] else ""))
    if args.out:
        args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 1 if res["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
