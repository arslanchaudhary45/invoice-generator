#!/usr/bin/env python3
"""Invoice Generator — Generate professional PDF invoices with customer and product information.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`InvoiceError` on bad input or a missing
record instead of printing or exiting, so the command-line app and
the Flask web app (``app.py``) can both use them. Data is stored as
JSON in ``invoices.json`` next to this file. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "invoices.json")

DATA_KEYS = ['customers', 'invoices']

class InvoiceError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load_data() -> dict:
    """Load the whole store; missing/corrupt file -> empty store."""
    if not os.path.exists(DATA_FILE):
        return {k: [] for k in DATA_KEYS}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting empty.",
                  file=sys.stderr)
            return {k: [] for k in DATA_KEYS}
    if not isinstance(data, dict):
        return {k: [] for k in DATA_KEYS}
    for k in DATA_KEYS:
        data.setdefault(k, [])
    return data


def save_data(data: dict) -> None:
    """Persist the whole store as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(items: list[dict]) -> int:
    """Return the next free id for a list of records."""
    return max((r["id"] for r in items), default=0) + 1


def find(items: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for r in items:
        if r["id"] == record_id:
            return r
    return None


def parse_date(value: str, name: str = "date") -> date:
    """Parse a ``YYYY-MM-DD`` string; raise InvoiceError on bad input."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise InvoiceError(f"invalid {name} {value!r}: expected YYYY-MM-DD")


def parse_float(value, name: str = "value") -> float:
    """Parse a number; raise InvoiceError on bad input."""
    try:
        return float(value)
    except (TypeError, ValueError):
        raise InvoiceError(f"invalid {name} {value!r}: expected a number")


def parse_int(value, name: str = "value") -> int:
    """Parse an integer; raise InvoiceError on bad input."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise InvoiceError(f"invalid {name} {value!r}: expected a whole number")


def _require_str(value, name: str) -> str:
    value = (value or "").strip() if isinstance(value, str) else value
    if not value or not isinstance(value, str):
        raise InvoiceError(f"{name} is required.")
    return value


def _validate(field: dict, value):
    """Validate/coerce one field value; returns the stored value."""
    name, typ = field["name"], field["type"]
    if value is None or value == "":
        if field.get("required"):
            raise InvoiceError(f"{field['label']} is required.")
        return field.get("default")
    if typ == "str":
        value = str(value).strip()
        if field.get("required") and not value:
            raise InvoiceError(f"{field['label']} is required.")
        return value
    if typ == "float":
        value = parse_float(value, field["label"])
        if value < 0:
            raise InvoiceError(f"{field['label']} cannot be negative.")
        return value
    if typ == "int":
        value = parse_int(value, field["label"])
        if value < 0:
            raise InvoiceError(f"{field['label']} cannot be negative.")
        return value
    if typ == "date":
        if isinstance(value, date):
            return value.isoformat()
        return parse_date(str(value), field["label"]).isoformat()
    if typ == "select":
        value = str(value).strip()
        if value not in (field.get("choices") or []):
            raise InvoiceError(f"invalid {field['label']} {value!r}: expected one of "
                        f"{chr(44).join(field['choices'])}.")
        return value
    return value


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------

FIELDS_CUSTOMER = [{'name': 'name', 'type': 'str', 'label': 'Name', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'email', 'type': 'str', 'label': 'Email', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'address', 'type': 'str', 'label': 'Address', 'required': False, 'default': None, 'choices': None, 'step': None}]


def add_customer(name=None, email=None, address=None) -> dict:
    """Create a customer, persist it and return it."""
    data = load_data()
    record = {"id": next_id(data["customers"])}
    for field in FIELDS_CUSTOMER:
        record[field["name"]] = _validate(field, locals()[field["name"]])
    data["customers"].append(record)
    save_data(data)
    return record


def list_customers() -> list[dict]:
    """Return all customers."""
    return load_data()["customers"]


def get_customer(record_id: int) -> dict:
    """Return one customer or raise InvoiceError."""
    record = find(load_data()["customers"], record_id)
    if record is None:
        raise InvoiceError(f"No customer with id {record_id}.")
    return record


def update_customer(record_id: int, name=None, email=None, address=None) -> tuple[dict, list[str]]:
    """Update a customer; returns ``(record, changed_fields)``."""
    data = load_data()
    record = find(data["customers"], record_id)
    if record is None:
        raise InvoiceError(f"No customer with id {record_id}.")
    changed: list[str] = []
    for field in FIELDS_CUSTOMER:
        value = locals()[field["name"]]
        if value is not None and value != "":
            record[field["name"]] = _validate(field, value)
            changed.append(field["label"])
    if not changed:
        raise InvoiceError("Nothing to change.")
    save_data(data)
    return record, changed


def delete_customer(record_id: int) -> dict:
    """Delete a customer and return it."""
    data = load_data()
    record = find(data["customers"], record_id)
    if record is None:
        raise InvoiceError(f"No customer with id {record_id}.")
    data["customers"].remove(record)
    save_data(data)
    return record


def format_customer(record: dict) -> str:
    """Render one customer as a line for the command line."""
    bits = [f"{f['name']}={record.get(f['name'], '-')}" for f in FIELDS_CUSTOMER]
    return f"[{record['id']}] " + " | ".join(bits)

# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------

FIELDS_INVOICE = [{'name': 'customer_id', 'type': 'int', 'label': 'Customer ID', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'date', 'type': 'date', 'label': 'Date', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'due_date', 'type': 'date', 'label': 'Due date', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'tax_rate', 'type': 'float', 'label': 'Tax %', 'required': False, 'default': 0.0, 'choices': None, 'step': None}, {'name': 'status', 'type': 'select', 'label': 'Status', 'required': False, 'default': 'unpaid', 'choices': ['draft', 'unpaid', 'paid'], 'step': None}]


def add_invoice(customer_id=None, date=None, due_date=None, tax_rate=None, status=None) -> dict:
    """Create a invoice, persist it and return it."""
    data = load_data()
    record = {"id": next_id(data["invoices"])}
    for field in FIELDS_INVOICE:
        record[field["name"]] = _validate(field, locals()[field["name"]])
    if find(data["customers"], record["customer_id"]) is None:
        raise InvoiceError(f"No customer with id {record['customer_id']}.")
    record["invoice_no"] = f"INV-{next_id(data['invoices']):04d}"
    record["items"] = []
    data["invoices"].append(record)
    save_data(data)
    return record


def list_invoices() -> list[dict]:
    """Return all invoices."""
    return load_data()["invoices"]


def get_invoice(record_id: int) -> dict:
    """Return one invoice or raise InvoiceError."""
    record = find(load_data()["invoices"], record_id)
    if record is None:
        raise InvoiceError(f"No invoice with id {record_id}.")
    return record


def update_invoice(record_id: int, customer_id=None, date=None, due_date=None, tax_rate=None, status=None) -> tuple[dict, list[str]]:
    """Update a invoice; returns ``(record, changed_fields)``."""
    data = load_data()
    record = find(data["invoices"], record_id)
    if record is None:
        raise InvoiceError(f"No invoice with id {record_id}.")
    changed: list[str] = []
    for field in FIELDS_INVOICE:
        value = locals()[field["name"]]
        if value is not None and value != "":
            record[field["name"]] = _validate(field, value)
            changed.append(field["label"])
    if not changed:
        raise InvoiceError("Nothing to change.")
    save_data(data)
    return record, changed


def delete_invoice(record_id: int) -> dict:
    """Delete a invoice and return it."""
    data = load_data()
    record = find(data["invoices"], record_id)
    if record is None:
        raise InvoiceError(f"No invoice with id {record_id}.")
    data["invoices"].remove(record)
    save_data(data)
    return record


def format_invoice(record: dict) -> str:
    """Render one invoice as a line for the command line."""
    bits = [f"{f['name']}={record.get(f['name'], '-')}" for f in FIELDS_INVOICE]
    return f"[{record['id']}] " + " | ".join(bits)


def parse_items(text: str) -> list[dict]:
    """Parse invoice line items from text, one per line as ``desc | qty | price``."""
    items = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 3:
            raise InvoiceError(f"bad item line {line!r}: expected 'description | qty | price'")
        try:
            qty = int(parts[1]); price = float(parts[2])
        except ValueError:
            raise InvoiceError(f"bad item line {line!r}: qty and price must be numbers")
        if qty <= 0 or price < 0:
            raise InvoiceError(f"bad item line {line!r}: qty must be > 0 and price >= 0")
        items.append({"description": parts[0], "quantity": qty, "unit_price": price})
    return items


def add_item(invoice_id: int, description: str, quantity: int, unit_price: float) -> dict:
    """Add one line item to an invoice and return the invoice."""
    data = load_data()
    inv = find(data["invoices"], invoice_id)
    if inv is None:
        raise InvoiceError(f"No invoice with id {invoice_id}.")
    description = _require_str(description, "Description")
    if quantity <= 0:
        raise InvoiceError("Quantity must be greater than 0.")
    if unit_price < 0:
        raise InvoiceError("Unit price cannot be negative.")
    inv.setdefault("items", []).append(
        {"description": description, "quantity": quantity, "unit_price": unit_price})
    save_data(data)
    return inv


def totals(inv: dict) -> dict:
    """Return ``{subtotal, tax, total}`` for an invoice."""
    subtotal = sum(i["quantity"] * i["unit_price"] for i in inv.get("items", []))
    tax = round(subtotal * (inv.get("tax_rate") or 0) / 100, 2)
    return {"subtotal": round(subtotal, 2), "tax": tax, "total": round(subtotal + tax, 2)}


def mark_paid(invoice_id: int) -> dict:
    """Mark an invoice paid and return it."""
    data = load_data()
    inv = find(data["invoices"], invoice_id)
    if inv is None:
        raise InvoiceError(f"No invoice with id {invoice_id}.")
    inv["status"] = "paid"
    save_data(data)
    return inv


def generate_pdf(invoice_id: int, path: str | None = None) -> str:
    """Render an invoice as a PDF with reportlab; returns the file path."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors

    data = load_data()
    inv = find(data["invoices"], invoice_id)
    if inv is None:
        raise InvoiceError(f"No invoice with id {invoice_id}.")
    customer = find(data["customers"], inv["customer_id"]) or {}
    t = totals(inv)
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                f"{inv.get('invoice_no', 'INV')}.pdf")
    styles = getSampleStyleSheet()
    story = [Paragraph(f"Invoice {inv.get('invoice_no', '')}", styles["Title"]),
             Paragraph(f"Date: {inv.get('date', '')} &nbsp;&nbsp; Due: {inv.get('due_date') or '-'} &nbsp;&nbsp; Status: {inv.get('status', '')}", styles["Normal"]),
             Spacer(1, 6 * mm),
             Paragraph(f"<b>Bill to:</b> {customer.get('name', '-')}<br/>{customer.get('email', '')}<br/>{customer.get('address', '')}", styles["Normal"]),
             Spacer(1, 6 * mm)]
    rows = [["Description", "Qty", "Unit price (Rs)", "Amount (Rs)"]]
    for i in inv.get("items", []):
        rows.append([i["description"], str(i["quantity"]), f"{i['unit_price']:,.2f}",
                     f"{i['quantity'] * i['unit_price']:,.2f}"])
    rows.append(["", "", "Subtotal", f"{t['subtotal']:,.2f}"])
    rows.append(["", "", f"Tax ({inv.get('tax_rate') or 0}%)", f"{t['tax']:,.2f}"])
    rows.append(["", "", "Total", f"{t['total']:,.2f}"])
    table = Table(rows, colWidths=[85 * mm, 15 * mm, 35 * mm, 35 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(table)
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Thank you for your business.", styles["Normal"]))
    SimpleDocTemplate(path, pagesize=A4).build(story)
    return path


def stats() -> list[dict]:
    """Dashboard stat cards."""
    data = load_data()
    outstanding = sum(totals(i)["total"] for i in data["invoices"] if i.get("status") != "paid")
    paid = sum(totals(i)["total"] for i in data["invoices"] if i.get("status") == "paid")
    return [
        {"label": "Customers", "value": len(data["customers"]), "class": ""},
        {"label": "Invoices", "value": len(data["invoices"]), "class": ""},
        {"label": "Outstanding (Rs)", "value": f"{outstanding:,.0f}", "class": "amber" if outstanding else "green"},
        {"label": "Paid (Rs)", "value": f"{paid:,.0f}", "class": ""},
    ]


# ---------------------------------------------------------------------------
# Command-line interface
# ---------------------------------------------------------------------------

def _cmd(fn, *args, **kwargs) -> int:
    """Run a service call, printing errors instead of crashing."""
    try:
        result = fn(*args, **kwargs)
    except InvoiceError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if isinstance(result, tuple):
        result = result[0]
    if isinstance(result, dict):
        print(f"OK: {result}")
    elif isinstance(result, list):
        if not result:
            print("No records found.")
        for r in result:
            print(r if isinstance(r, str) else r)
    elif result is not None:
        print(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(prog="invoice.py",
        description="Invoice Generator — Generate professional PDF invoices with customer and product information.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add-customer", help="Add a customer.")
    p.add_argument("--name", default=None, help="Name.")
    p.add_argument("--email", default=None, help="Email.")
    p.add_argument("--address", default=None, help="Address.")
    p.set_defaults(func=lambda a: _cmd(add_customer, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_CUSTOMER}))

    p = sub.add_parser("list-customers", help="List customers.")
    p.set_defaults(func=lambda a: _cmd(list_customers))

    p = sub.add_parser("delete-customer", help="Delete a customer.")
    p.add_argument("id", type=int, help="Customer id.")
    p.set_defaults(func=lambda a: _cmd(delete_customer, a.id))

    p = sub.add_parser("edit-customer", help="Edit a customer.")
    p.add_argument("id", type=int, help="Customers id.")
    p.add_argument("--name", default=None, help="New name.")
    p.add_argument("--email", default=None, help="New email.")
    p.add_argument("--address", default=None, help="New address.")
    p.set_defaults(func=lambda a: _cmd(update_customer, a.id, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_CUSTOMER}))

    p = sub.add_parser("add-invoice", help="Add a invoice.")
    p.add_argument("--customer-id", type=parse_int, default=None, help="Customer ID.")
    p.add_argument("--date", type=parse_date, default=None, help="Date.")
    p.add_argument("--due-date", type=parse_date, default=None, help="Due date.")
    p.add_argument("--tax-rate", type=parse_float, default=None, help="Tax %.")
    p.add_argument("--status", choices=['draft', 'unpaid', 'paid'], default=None, help="Status.")
    p.set_defaults(func=lambda a: _cmd(add_invoice, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_INVOICE}))

    p = sub.add_parser("list-invoices", help="List invoices.")
    p.set_defaults(func=lambda a: _cmd(list_invoices))

    p = sub.add_parser("delete-invoice", help="Delete a invoice.")
    p.add_argument("id", type=int, help="Invoice id.")
    p.set_defaults(func=lambda a: _cmd(delete_invoice, a.id))

    p = sub.add_parser("edit-invoice", help="Edit a invoice.")
    p.add_argument("id", type=int, help="Invoices id.")
    p.add_argument("--customer-id", type=parse_int, default=None, help="New customer id.")
    p.add_argument("--date", type=parse_date, default=None, help="New date.")
    p.add_argument("--due-date", type=parse_date, default=None, help="New due date.")
    p.add_argument("--tax-rate", type=parse_float, default=None, help="New tax %.")
    p.add_argument("--status", choices=['draft', 'unpaid', 'paid'], default=None, help="New status.")
    p.set_defaults(func=lambda a: _cmd(update_invoice, a.id, **{f["name"]: getattr(a, f["name"]) for f in FIELDS_INVOICE}))


    p = sub.add_parser("add-item", help="Add a line item to an invoice.")
    p.add_argument("invoice_id", type=int, help="Invoice id.")
    p.add_argument("description", help="Item description.")
    p.add_argument("quantity", type=parse_int, help="Quantity.")
    p.add_argument("unit_price", type=parse_float, help="Unit price.")
    p.set_defaults(func=lambda a: _cmd(add_item, a.invoice_id, a.description, a.quantity, a.unit_price))
    p = sub.add_parser("pdf", help="Generate the PDF for an invoice.")
    p.add_argument("invoice_id", type=int, help="Invoice id.")
    p.add_argument("--out", default=None, help="Output path (default: <invoice_no>.pdf).")
    p.set_defaults(func=lambda a: _cmd(generate_pdf, a.invoice_id, a.out))
    p = sub.add_parser("pay", help="Mark an invoice paid.")
    p.add_argument("invoice_id", type=int, help="Invoice id.")
    p.set_defaults(func=lambda a: _cmd(mark_paid, a.invoice_id))

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
