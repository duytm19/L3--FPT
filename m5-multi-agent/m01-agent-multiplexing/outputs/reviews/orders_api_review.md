# Orders API Security & Edge-Case Review (Session C — Review)

- **[P1] Verify tenant isolation on `GET /api/orders/{order_id}`** — Confirm server checks `order.org_id == session.org_id` to prevent IDOR.
- **[P1] Enforce atomic idempotency key lock on `POST /api/orders`** — Unique constraint on `(org_id, idempotency_key)` prevents double charging under concurrent retries.
- **[P2] Validate state transition on cancel** — Reject cancelling `shipped` or `refunded` orders with HTTP `409`.
