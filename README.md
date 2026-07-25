# Multi-channel E-commerce Inventory & Sales Pipeline

A Python data pipeline based on a real small-business e-commerce workflow based on a real small-business workflow that combined **Shopify** and **WeChat Mini Program** data for order processing, product matching, inventory updates, sales reporting, and replenishment planning.

> This public version contains **synthetic data only**. It does not include live credentials, customer records, real order data, private product mappings, or internal server details.

## Business problem

A small e-commerce business sold products through two channels. Each platform used different order, product, status, location, and variant structures. Manual reconciliation created several risks:

- inconsistent product names across channels;
- duplicate or missing product mappings;
- repeated inventory deductions when historical orders were reprocessed;
- poor visibility of unfulfilled orders and stock coverage;
- time-consuming monthly sales and replenishment analysis.

## What the pipeline does

```mermaid
flowchart LR
    A[Shopify exports] --> C[Normalise and validate]
    B[Mini Program database exports] --> C
    C --> D[Canonical orders and products]
    D --> E[Product and component mapping]
    E --> F[Idempotent inventory update]
    D --> G[Sales and fulfilment reports]
    F --> H[Stock cover and replenishment report]
```

- Extracts approved Mini Program tables from MySQL using environment variables.
- Normalises Shopify and Mini Program orders into one schema.
- Standardises renamed products through an external mapping file.
- Merges product and variant records across platforms.
- Detects unmapped products and data-quality exceptions.
- Updates component-level inventory from new order lines only.
- Supports bundles where one sold product consumes multiple stock components.
- Produces monthly sales, unfulfilled-order, stock-value, and days-of-cover reports.

## Refactoring improvements

The original operational scripts were converted into a safer, maintainable project:

- credentials moved to environment variables;
- real business data replaced with synthetic samples;
- script blocks split into reusable modules;
- `eval()` replaced with a normalised CSV mapping structure;
- timezone-aware date conversion added;
- order-line keys used to prevent duplicate inventory deductions;
- validation and exception reports added;
- command-line entry points and automated tests added.

## Repository structure

```text
.
├── data/sample/                 # Synthetic demonstration data
├── docs/architecture.md         # Design and operational controls
├── outputs/                     # Generated reports (gitignored except .gitkeep)
├── src/ecommerce_pipeline/
│   ├── cli.py                   # Demo and database-extraction commands
│   ├── config.py                # Environment-based database settings
│   ├── extract.py               # MySQL extraction
│   ├── transform.py             # Order and catalogue normalisation
│   ├── inventory.py             # Inventory deduction and stock metrics
│   ├── reporting.py             # Sales and fulfilment reports
│   └── validation.py            # Reusable validation helpers
└── tests/                       # Unit tests for core business rules
```

## Quick start

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
pip install -e . --no-build-isolation
python -m ecommerce_pipeline.cli demo
```

Generated files are written to `outputs/demo/`:

- `combined_orders.csv`
- `product_catalogue.csv`
- `unmatched_order_lines.csv`
- `inventory_updated.csv`
- `inventory_exceptions.csv`
- `monthly_sales_summary.csv`
- `profitability_summary.csv`
- `unfulfilled_orders.csv`
- `replenishment_report.csv`

Run the tests:

```bash
pytest
```

## Optional database extraction

Copy `.env.example` to `.env`, use a **read-only database user**, and enter local credentials. Never commit `.env`.

```bash
python -m ecommerce_pipeline.cli extract-db --output-dir data/raw
```

Only the tables explicitly allow-listed in `extract.py` can be exported.

## Scope and limitations

This repository demonstrates the business rules and data workflow. It is not presented as a production ERP, PIM, or real-time inventory service. A production implementation would also require role-based access, encrypted secret storage, database transactions, monitoring, reconciliation controls, API rate-limit handling, and formal backup/rollback procedures.
