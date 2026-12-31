# A02 — Planning & State

> **Module:** 4 · Agent (`m4-agent`)
> **Case study:** Refactor nhiều file (`DateParser` dùng chung cho `billing.py` và `reporting.py`).
> **Deliverable:** File kế hoạch và trạng thái lưu ngoài context (`state/plan.json`, `state/checkpoint.json`, `state/progress.md`), **log chạy tiếp sau khi dừng giữa chừng** ([logs/crash_and_resume.log](./logs/crash_and_resume.log)), và 5 unit tests (Python stdlib).

## 1. Cấu trúc thư mục

```text
a02-planning-and-state/
├── README.md
├── state/
│   ├── plan.json                 # Kế hoạch dạng typed (mỗi bước có files + done_when kiểm được)
│   ├── checkpoint.json           # Checkpoint ghi nguyên tử (tmp + replace) sau MỖI bước
│   └── progress.md               # Tóm tắt tiến độ gọn nhẹ cho context mới đọc lại
├── logs/
│   ├── crash_and_resume.log      # Log chạy thật: Phase 1 dừng giữa chừng -> Phase 2 resume, skip S1/S2, replan S3, xong S4
│   └── crash_and_resume.json     # Trace JSON có cấu trúc
├── src/
│   └── planner_state.py          # Typed PlanStep/RunState, atomic checkpoint, idempotency ledger, replanner
└── tests/
    └── test_a02.py               # 5 unit tests
```

## 2. Đối chiếu tiêu chí tự kiểm & DoD (G4 Agent)

- [x] **Kế hoạch và tiến độ được lưu ra file** (`state/plan.json`, `state/checkpoint.json`, `state/progress.md`).
- [x] **Dừng giữa chừng vẫn tiếp tục được từ checkpoint** (Phase 1 crash trước `S3`, Phase 2 nạp lại từ đĩa, bỏ qua `S1` & `S2`).
- [x] **Typed plan có `done_when` kiểm được và tự `replan` khi bước fail** (DoD G4 #11: `S3` lỗi format `%d/%m/%Y` → replan thêm fallback rồi mới pass).
- [x] **Idempotency key (`run_id:step_id`)** (DoD G4 #14: `side_effect_counts` mỗi bước đúng bằng **`1`**, không lặp side effect khi resume).
- [x] **Ghi file nguyên tử (`tmp` + `replace`)** để không làm hỏng checkpoint khi sập giữa chừng.

## 3. Tóm tắt log chạy thật (`logs/crash_and_resume.log`)

- **Phase 1:** `[DONE] S1`, `[DONE] S2` → `[CRASH]` trước `S3` (lưu `checkpoint.json` với `completed=['S1', 'S2']`).
- **Phase 2 (fresh context resume):** `[RESUME]` → `[SKIP] S1` → `[SKIP] S2` → `[FAIL] S3` (legacy `%d/%m/%Y`) → `[REPLAN] S3` → `[DONE] S3` → `[DONE] S4` → **`completed`**.
- **Max side effects per idempotency key:** **`1`** (không lặp side effect).
- **Unit tests:** **5/5 passed** (`0.003s`).

## 4. Cách chạy kiểm tra

```bash
# 1. Chạy lại demo crash -> resume -> replan và sinh state/ + logs/
python3 m4-agent/a02-planning-and-state/src/planner_state.py demo --write-artifacts

# 2. Chạy toàn bộ 5 unit tests
python3 -m unittest discover -s m4-agent/a02-planning-and-state/tests -v
```