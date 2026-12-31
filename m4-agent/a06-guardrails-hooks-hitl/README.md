# A06 — Guardrails: Hooks, Permissions & Human-in-the-Loop

> **Module:** 4 · Agent (`m4-agent`) · **Checkpoint, mentor duyệt**
> **Case study:** `PreToolUse` hook chặn `rm -rf` và `kubectl delete` ngoài namespace `qa`; `Stop` hook từ chối hoàn tất cho đến khi test xanh.
> **Deliverable:** Cấu hình hook (`config/hooks.json`), code hook tất định (`src/guardrails.py`), **log chạy thật các hành động bị chặn** ([logs/blocked_actions.log](./logs/blocked_actions.log)), và 6 unit tests.

## 1. Cấu trúc thư mục

```text
a06-guardrails-hooks-hitl/
├── README.md
├── config/
│   └── hooks.json                # Khai báo PreToolUse + Stop, precedence deny > ask > allow, applies_to_subagents=true
├── src/
│   └── guardrails.py             # Hook tất định chạy độc lập với prompt, áp dụng cả main agent lẫn subagent
├── logs/
│   └── blocked_actions.log       # Log chạy thật: rm -rf, kubectl prod, subagent, git push --force, Stop hook
└── tests/
    └── test_a06.py               # 6 unit tests
```

## 2. Quy tắc kết hợp & Đối chiếu tự kiểm

- **Luật ưu tiên khi nhiều hook bất đồng:** **`deny` > `ask` > `allow`**.
- [x] **Luật bắt buộc nằm trong hook hoặc quyền, không nằm trong prompt** (`PreToolUse` + `Stop` thực thi bằng Python, áp dụng cho cả `subagent:*`).
- [x] **Hành động không thể hoàn tác cần người duyệt** (`kubectl delete -n qa`, `git push --force`, `DROP/TRUNCATE TABLE` đều trả `ask` nếu chưa có `human_approved=True`).

## 3. Cách chạy kiểm tra

```bash
python3 m4-agent/a06-guardrails-hooks-hitl/src/guardrails.py demo --write-log
python3 -m unittest discover -s m4-agent/a06-guardrails-hooks-hitl/tests -v
```

