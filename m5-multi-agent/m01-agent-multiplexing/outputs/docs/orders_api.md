# Orders API Reference (Session B — Docs)

- **`POST /api/orders`** — Create a new order. Requires `Idempotency-Key` header; returns `201 Created` or `400 Bad Request`.
- **`GET /api/orders/{order_id}`** — Fetch order status and totals. Returns `200 OK` or `404 Not Found`.
- **`POST /api/orders/{order_id}/cancel`** — Cancel a pending order. Returns `200 OK` or `409 Conflict` if already shipped.
