#!/usr/bin/env python3
"""Invoice Generator — web UI (Flask).

Reuses the logic in invoice.py; this file only adds HTTP routes and pages.
Run it with:

    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
Set the PORT environment variable to use a different port.
The command-line app still works exactly as before: python3 invoice.py --help
"""

import os
import sys
from datetime import date, datetime

from flask import Flask, flash, redirect, render_template, request, url_for
from flask import send_file

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import invoice

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-key")

APP_NAME = "Invoice Generator"
APP_TAGLINE = "Generate professional PDF invoices with customer and product information."

ENTITIES = [{'key': 'customers', 'singular': 'customer', 'label': 'Customers', 'fields': [{'name': 'name', 'type': 'str', 'label': 'Name', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'email', 'type': 'str', 'label': 'Email', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'address', 'type': 'str', 'label': 'Address', 'required': False, 'default': None, 'choices': None, 'step': None}]}, {'key': 'invoices', 'singular': 'invoice', 'label': 'Invoices', 'fields': [{'name': 'customer_id', 'type': 'int', 'label': 'Customer ID', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'date', 'type': 'date', 'label': 'Date', 'required': True, 'default': None, 'choices': None, 'step': None}, {'name': 'due_date', 'type': 'date', 'label': 'Due date', 'required': False, 'default': None, 'choices': None, 'step': None}, {'name': 'tax_rate', 'type': 'float', 'label': 'Tax %', 'required': False, 'default': 0.0, 'choices': None, 'step': None}, {'name': 'status', 'type': 'select', 'label': 'Status', 'required': False, 'default': 'unpaid', 'choices': ['draft', 'unpaid', 'paid'], 'step': None}], 'extra_add': '    if find(data["customers"], record["customer_id"]) is None:\n        raise InvoiceError(f"No customer with id {record[\'customer_id\']}.")\n    record["invoice_no"] = f"INV-{next_id(data[\'invoices\']):04d}"\n    record["items"] = []'}]


def _entity(key):
    for e in ENTITIES:
        if e["key"] == key:
            return e
    return None


def _parse_field(field, raw):
    """Coerce one form value; returns None for blank, raises ValueError."""
    raw = (raw or "").strip()
    if not raw:
        return None
    typ = field["type"]
    if typ == "float":
        return float(raw)
    if typ == "int":
        return int(raw)
    if typ == "date":
        return datetime.strptime(raw, "%Y-%m-%d").date()
    return raw


def _display(record, field, data):
    """Human-readable cell value; resolves *_id fields to names."""
    value = record.get(field["name"])
    if value is None or value == "":
        return "–"
    name = field["name"]
    if name.endswith("_id"):
        plural = name[:-3] + "s"
        if plural.endswith("ys"):
            plural = plural[:-3] + "ies"
        for other in data.get(plural, []):
            if other["id"] == value:
                return other.get("name") or other.get("title") or str(value)
        return str(value)
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


@app.context_processor
def inject_globals():
    return {"app_name": APP_NAME, "app_tagline": APP_TAGLINE}


@app.route("/")
def index():
    data = invoice.load_data()
    stats = invoice.stats() if hasattr(invoice, "stats") else []
    sections = []
    for e in ENTITIES:
        rows = []
        for r in data.get(e["key"], []):
            cells = [_display(r, f, data) for f in e["fields"]]
            rows.append({"id": r["id"], "cells": cells, "raw": r})
        sections.append({**e, "rows": rows})
    extra = {}
    if hasattr(invoice, "index_extra"):
        extra = invoice.index_extra(data) or {}
    return render_template("index.html", stats=stats, sections=sections, extra=extra)


@app.route("/add/<key>", methods=["POST"])
def add(key):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    kwargs = {}
    try:
        for f in e["fields"]:
            kwargs[f["name"]] = _parse_field(f, request.form.get(f["name"]))
    except ValueError:
        flash("Check the numbers and dates — one value was invalid.", "error")
        return redirect(url_for("index"))
    try:
        record = getattr(invoice, "add_" + e["singular"])(**kwargs)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    flash(f"Added {e['singular']} #{record['id']}.", "success")
    return redirect(url_for("index"))


@app.route("/delete/<key>/<int:record_id>", methods=["POST"])
def delete(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    try:
        getattr(invoice, "delete_" + e["singular"])(record_id)
    except Exception as exc:
        flash(str(exc), "error")
    else:
        flash(f"Deleted {e['singular']} #{record_id}.", "success")
    return redirect(url_for("index"))


@app.route("/edit/<key>/<int:record_id>")
def edit_form(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    try:
        record = getattr(invoice, "get_" + e["singular"])(record_id)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return render_template("edit.html", entity=e, record=record)


@app.route("/edit/<key>/<int:record_id>", methods=["POST"])
def edit(key, record_id):
    e = _entity(key)
    if e is None:
        flash(f"Unknown section {key}.", "error")
        return redirect(url_for("index"))
    kwargs = {}
    try:
        for f in e["fields"]:
            kwargs[f["name"]] = _parse_field(f, request.form.get(f["name"]))
    except ValueError:
        flash("Check the numbers and dates — one value was invalid.", "error")
        return redirect(url_for("edit_form", key=key, record_id=record_id))
    try:
        getattr(invoice, "update_" + e["singular"])(record_id, **kwargs)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("edit_form", key=key, record_id=record_id))
    flash(f"Updated {e['singular']} #{record_id}.", "success")
    return redirect(url_for("index"))



@app.route("/invoice/<int:invoice_id>")
def invoice_detail(invoice_id):
    try:
        inv = invoice.get_invoice(invoice_id)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    data = invoice.load_data()
    customer = invoice.find(data["customers"], inv["customer_id"])
    return render_template("invoice.html", inv=inv, customer=customer,
                           totals=invoice.totals(inv))


@app.route("/invoice/<int:invoice_id>/add-item", methods=["POST"])
def invoice_add_item(invoice_id):
    try:
        qty = int(request.form.get("quantity", "0"))
        price = float(request.form.get("unit_price", "0"))
        invoice.add_item(invoice_id, request.form.get("description", ""),
                         qty, price)
    except Exception as exc:
        flash(str(exc), "error")
    else:
        flash("Item added.", "success")
    return redirect(url_for("invoice_detail", invoice_id=invoice_id))


@app.route("/invoice/<int:invoice_id>/pay", methods=["POST"])
def invoice_pay(invoice_id):
    try:
        invoice.mark_paid(invoice_id)
    except Exception as exc:
        flash(str(exc), "error")
    else:
        flash(f"Invoice #{invoice_id} marked paid.", "success")
    return redirect(url_for("invoice_detail", invoice_id=invoice_id))


@app.route("/invoice/<int:invoice_id>/pdf")
def invoice_pdf(invoice_id):
    import tempfile
    try:
        inv = invoice.get_invoice(invoice_id)
        tmp = os.path.join(tempfile.gettempdir(), f"{inv.get('invoice_no', 'invoice')}.pdf")
        path = invoice.generate_pdf(invoice_id, tmp)
    except Exception as exc:
        flash(str(exc), "error")
        return redirect(url_for("index"))
    return send_file(path, as_attachment=True,
                     download_name=f"{inv.get('invoice_no', 'invoice')}.pdf")



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port)
