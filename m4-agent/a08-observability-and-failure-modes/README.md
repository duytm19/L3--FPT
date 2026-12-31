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

## 4. Gợi ý nội dung điền ô "Bạn đã làm thế nào" khi nộp bài

> Mình chuẩn hóa schema trace (`trace_id`, `model_id`, `prompt_version`, `spans`, `tool`, `tokens`, `latency_ms`, `stop_reason`) cho 5 lần chạy tại `traces/sample_traces.json`. Script `src/observability.py` kiểm tra tính đầy đủ của trace, gom nhóm 4 loại lỗi (`loop_no_progress`, `hallucinated_tool_or_arg`, `permission_denial`, `budget_exhaustion`), phát cảnh báo loop/budget, và **tự động chuyển mỗi loại lỗi thành 1 ca regression eval** tại `evals/derived_regression_cases.json`. Báo cáo tổng hợp ở `traces/failure_report.md` và 4/4 unit tests pass.
