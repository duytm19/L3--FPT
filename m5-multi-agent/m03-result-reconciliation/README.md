# M03 — Result Reconciliation

> **Module:** 5 · Multi-agent (`m5-multi-agent`) · **Checkpoint, mentor duyệt**
> **Case study:** Hòa giải 2 đề xuất API không tương thích (`CONF-01`), bất đồng số liệu (`CONF-02`), và merge văn bản (`CONF-03`) với một `integration_owner` duy nhất (`@duytm19`).
> **Deliverable:** Fixtures xung đột (`fixtures/conflicts.json`), reconciler (`src/reconciler.py`), nhật ký quyết định ([logs/reconciliation_log.md](./logs/reconciliation_log.md)), và 4 unit tests.

## Cách chạy kiểm tra

```bash
python3 m5-multi-agent/m03-result-reconciliation/src/reconciler.py
python3 -m unittest discover -s m5-multi-agent/m03-result-reconciliation/tests -v
```

