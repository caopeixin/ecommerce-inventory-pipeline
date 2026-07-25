# Architecture and controls

## Data stages

1. **Extract** — read approved tables or exported CSV files.
2. **Normalise** — convert platform-specific fields into canonical order and product schemas.
3. **Map** — standardise renamed products and map sold products to stock components.
4. **Validate** — report missing columns, unmatched products, duplicate keys, and invalid quantities.
5. **Apply** — deduct inventory only for order-line keys not previously processed.
6. **Report** — calculate platform sales, fulfilment queues, stock value, recent sales velocity, and estimated days of cover.

## Important controls

- **Idempotency:** an `inventory_updated` flag and stable order-line key prevent repeat deductions.
- **External mappings:** product-name and component mappings are data files rather than hard-coded business rules.
- **Human review:** unmatched records are written to exception files rather than silently forced into a match.
- **Least privilege:** database extraction uses a read-only account and an allow-list of tables.
- **Synthetic demo:** public sample files contain no customer or business-confidential information.

## Production extensions

A production version should add database transactions, structured logging, job orchestration, schema versioning, automated reconciliation totals, alerting, access control, encrypted secret management, and integration/API tests.
