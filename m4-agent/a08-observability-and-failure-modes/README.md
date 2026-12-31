# A08 — Observability & Failure Modes

> **Module:** 4 · Agent (`m4-agent`) · **Checkpoint, mentor duyệt**
> **Deliverable:** Trace có cấu trúc của 5 lần chạy ([traces/sample_traces.json](./traces/sample_traces.json)), bảng phân loại lỗi + cảnh báo ([traces/failure_report.md](./traces/failure_report.md)), bộ regression eval sinh tự động từ từng loại lỗi ([evals/derived_regression_cases.json](./evals/derived_regression_cases.json)), và 4 unit tests.

## 1. Cấu trúc thư mục

```text
a08-observability-and-failure-modes/
├── README.md
├── traces/
│   ├── sample_traces.json              # 5 trace có trace_id, model_id, prompt_version, spans, token, latency, stop_reason
│   └── failure_report.md               # Báo cáo phân loại lỗi & alert sinh tự động
├── evals/
│   └── derived_regression_cases.json   # Mỗi failure class -> 1 ca regression eval (REG-OBS-01..04)
├── src/
│   └── observability.py                # Validate trace, tổng hợp taxonomy, phát alert, sinh regression eval
└── tests/
    └── test_a08.py                     # 4 unit tests
```

## 2. Đối chiếu tiêu chí tự kiểm

- [x] **Mỗi lần chạy có trace ID, ghi tool, token, độ trễ và lý do dừng** (kiểm tra tự động bởi `validate_traces()`).
- [x] **Mỗi loại lỗi gặp phải trở thành một ca đánh giá** (4/4 failure classes → `REG-OBS-01`..`REG-OBS-04`).
- [x] **Phát cảnh báo cho tín hiệu `loop_no_progress` và `budget_exhaustion`** (ngưỡng ≥ 10%).

## 3. Cách chạy kiểm tra

```bash
python3 m4-agent/a08-observability-and-failure-modes/src/observability.py --write-artifacts
python3 -m unittest discover -s m4-agent/a08-observability-and-failure-modes/tests -v
```

