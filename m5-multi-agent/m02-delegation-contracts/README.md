# M02 — Delegation Contracts

> **Module:** 5 · Multi-agent (`m5-multi-agent`) · **Checkpoint, mentor duyệt**
> **Case study:** Tách riêng 2 worker review độc lập: `security-reviewer` và `performance-reviewer`.
> **Deliverable:** Delegation briefs đầy đủ trường bắt buộc (`contracts/delegation_briefs.json`), output gọn có `evidence_ref` (`outputs/worker_results.json`), validator (`src/contract_validator.py`), và 3 unit tests.

## 1. Cấu trúc Delegation Brief

Mỗi brief khai báo đủ: `worker_id`, `objective`, `scope`, `out_of_scope`, `inputs`, `allowed_tools`, `output_format`, `effort_budget` (`max_turns`/`max_tokens`/`max_seconds`), `stop_condition`, và **`allow_re_delegation: false`** (cấm worker giao ngược lại parent).

## 2. Cách chạy kiểm tra

```bash
python3 m5-multi-agent/m02-delegation-contracts/src/contract_validator.py
python3 -m unittest discover -s m5-multi-agent/m02-delegation-contracts/tests -v
```
