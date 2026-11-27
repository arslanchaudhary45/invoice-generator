"""Tests for invoice core logic."""

import pytest

import invoice

@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Point the JSON store at a temp file so tests never touch real data."""
    monkeypatch.setattr(invoice, "DATA_FILE", str(tmp_path / "invoices.json"))
    return tmp_path

def test_add_list_delete_customer():
    r = invoice.add_customer(**{'name': 'Test Name', 'email': 'Test Email', 'address': 'Test Address'})
    assert r["id"] == 1
    assert len(invoice.list_customers()) == 1
    deleted = invoice.delete_customer(1)
    assert deleted["id"] == 1
    assert invoice.list_customers() == []

def test_delete_missing_customer_raises():
    with pytest.raises(invoice.InvoiceError):
        invoice.delete_customer(999)

def test_add_customer_blank_required_raises():
    with pytest.raises(invoice.InvoiceError):
        invoice.add_customer(**{'name': '   ', 'email': 'Test Email', 'address': 'Test Address'})

def test_add_list_delete_invoice():
    invoice.add_customer(**{'name': 'Test Name', 'email': 'Test Email', 'address': 'Test Address'})
    r = invoice.add_invoice(**{'customer_id': 1, 'date': '2026-11-27', 'due_date': '2026-11-27', 'tax_rate': 10.5, 'status': 'draft'})
    assert r["id"] == 1
    assert len(invoice.list_invoices()) == 1
    deleted = invoice.delete_invoice(1)
    assert deleted["id"] == 1
    assert invoice.list_invoices() == []

def test_delete_missing_invoice_raises():
    with pytest.raises(invoice.InvoiceError):
        invoice.delete_invoice(999)

def test_add_invoice_negative_raises():
    with pytest.raises(invoice.InvoiceError):
        invoice.add_invoice(**{'customer_id': -1, 'date': '2026-11-27', 'due_date': '2026-11-27', 'tax_rate': 10.5, 'status': 'draft'})


def test_totals_with_tax():
    invoice.add_customer(name="Shop", email="", address="")
    inv = invoice.add_invoice(customer_id=1, date="2026-11-27", due_date=None, tax_rate=10.0, status="unpaid")
    invoice.add_item(inv["id"], "Widget", 2, 100.0)
    t = invoice.totals(invoice.get_invoice(inv["id"]))
    assert t == {"subtotal": 200.0, "tax": 20.0, "total": 220.0}


def test_generate_pdf_creates_file(tmp_path):
    invoice.add_customer(name="Shop", email="", address="")
    inv = invoice.add_invoice(customer_id=1, date="2026-11-27", due_date=None, tax_rate=0.0, status="unpaid")
    invoice.add_item(inv["id"], "Widget", 1, 50.0)
    path = invoice.generate_pdf(inv["id"], str(tmp_path / "INV-0001.pdf"))
    assert open(path, "rb").read(4) == b"%PDF"


def test_parse_items_bad_line_raises():
    with pytest.raises(invoice.InvoiceError):
        invoice.parse_items("just a line with no pipes")
    assert invoice.parse_items("Pen | 2 | 50")[0]["quantity"] == 2
