# Invoice Generator

Generate professional PDF invoices with customer and product information. Data is stored in `invoices.json` next to the code. Use it from the command line or from the web app below.

## Web app

```bash
cd invoice-generator
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web app covers customers and invoices: create an invoice with line items, view it, mark it paid, and download a real PDF.
 Set the `PORT` environment variable to run on a different port.

## Requirements

- Python 3.12+
- Flask (for the web app only; see `requirements.txt`)
- reportlab (for PDF generation; see `requirements.txt`)

## Command line

```bash
cd invoice-generator
python3 invoice.py --help
```

### Customers

```bash
python3 invoice.py add-customer --name <name>
python3 invoice.py list-customers
python3 invoice.py edit-customer 1 --name <new-value>
python3 invoice.py delete-customer 1
```

### Invoices

```bash
python3 invoice.py add-invoice --customer-id <customer_id> --date <date>
python3 invoice.py list-invoices
python3 invoice.py edit-invoice 1 --customer-id <new-value>
python3 invoice.py delete-invoice 1
```

## Tests

```bash
python -m pytest tests/ -q
```

## Data

Records are saved in `invoices.json` in this folder.
