# A07 — Subagents

> **Module:** 4 · Agent (`m4-agent`) · **Checkpoint, mentor duyệt**
> **Case study:** Subagent `log-investigator` đọc log lớn trong context cô lập và trả về bản tóm tắt nguyên nhân gốc cho main agent (chạy song song cùng `test-verifier` độc lập).
> **Deliverable:** Mô tả 2 subagent (`agents/log-investigator.md`, `agents/test-verifier.md`), orchestrator (`src/orchestrator.py`), **log chạy thật giao việc song song và kết quả trả về** ([logs/delegation_run.log](./logs/delegation_run.log)), và 4 unit tests.

## 1. Cấu trúc thư mục

```text
a07-subagents/
├── README.md
├── agents/
│   ├── log-investigator.md       # Subagent hẹp: chỉ đọc/grep log, trả JSON root-cause gọn, max_depth=1
│   └── test-verifier.md          # Subagent hẹp: chỉ đọc test report, chạy song song độc lập, max_depth=1
├── src/
│   └── orchestrator.py           # Giao việc song song (ThreadPoolExecutor), chặn độ sâu lồng nhau, verify output
├── logs/
│   └── delegation_run.log        # Log chạy thật: tiết kiệm >98% token vào main context
└── tests/
    └── test_a07.py               # 4 unit tests
```

## 2. Đối chiếu tiêu chí tự kiểm

- [x] **Mỗi subagent có mô tả hẹp, ít tool và định dạng output rõ** (`log-investigator`: 2 tool đọc log; `test-verifier`: 1 tool đọc báo cáo; `max_depth: 1`).
- [x] **Chỉ chạy song song các việc độc lập** (`log-investigator` và `test-verifier` đều read-only, không phụ thuộc nhau).
- [x] **Main agent nhận tóm tắt ngắn thay vì toàn bộ transcript**, được verify schema bắt buộc trước khi dùng.

## 3. Cách chạy kiểm tra

```bash
python3 m4-agent/a07-subagents/src/orchestrator.py demo --write-log
python3 -m unittest discover -s m4-agent/a07-subagents/tests -v
```
