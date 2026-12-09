# ER diagram (implemented schema)

Every tenant table carries `business_id`. Branch references are **composite foreign keys** `(branch_id, business_id) -> branches(id, business_id)`, so the database itself refuses a row that points at another business's branch (covered by `test_db_rejects_cross_tenant_rows`).

```mermaid
erDiagram
  businesses ||--o{ users : has
  businesses ||--o{ branches : has
  businesses ||--o{ invitations : issues
  users ||--o{ user_branch_assignments : "manager scope"
  branches ||--o{ user_branch_assignments : ""
  branches ||--o{ employees : ""
  branches ||--o{ customers : ""
  branches ||--o{ inventory : ""
  branches ||--o{ sales : ""
  branches ||--o{ appointments : ""
  customers ||--o{ sales : "optional"
  customers ||--o{ appointments : ""
  employees ||--o{ appointments : ""
  inventory ||--o{ inventory_transactions : "stock ledger"
  sales ||--o| appointments : "created on completion"
  businesses ||--o{ audit_logs : ""
```
Money is `NUMERIC(12,2)`, timestamps `TIMESTAMPTZ`, IDs `UUID`; the human-readable Business ID (e.g. `FAI-7K2M9Q`) is a separate unique column.
