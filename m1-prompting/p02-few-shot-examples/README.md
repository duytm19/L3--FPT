# P02 — Few-shot Examples

## 1. Cấu trúc thư mục

```text
p02-few-shot-examples/
├── README.md
├── prompts/
│   ├── system.xml                      # System prompt dùng chung v2.0.0 (role, instructions, constraints + reasons, output contract)
│   ├── v0_zero_shot.xml                # Baseline v1.0.0 (0 <example>)
│   ├── v1_few_shot_3.xml               # Variant v1.1.0 (3 <example>: backend_crash, security, ui_ux)
│   └── v2_few_shot_5.xml               # Variant v2.0.0 (5 <example>: thêm performance & needs_triage escape hatch)
├── schemas/
│   └── bug_triage.schema.json          # JSON Schema Draft 2020-12 chặt chẽ
├── fixtures/
│   ├── examples.json                   # 5 ví dụ đa dạng kèm lý do chọn (why_selected)
│   ├── holdout.json                    # 12 bug report cố định dùng đánh giá (0 trùng lặp với examples)
│   └── holdout.lock.json               # Khóa SHA-256 chứng minh tập holdout không bị sửa khi so sánh
├── evals/
│   ├── sample_runs/                    # Snapshot offline minh họa (0-shot, 3-shot, 5-shot)
│   │   ├── v0_zero_shot.json
│   │   ├── v1_few_shot_3.json
│   │   └── v2_few_shot_5.json
│   └── comparison_report.md            # Báo cáo bảng so sánh + lỗi format + confusion matrix (sinh tự động)
├── src/
│   └── eval_runner.py                  # Strict render, XML escape, verify lock & leakage, validator, evaluator, report generator
└── tests/
    └── test_p02.py                     # 7 unit tests
```

## 2. Thiết kế 5 ví dụ đa dạng (`<example>`)

Áp dụng hướng dẫn P02 & PE 05 (`Zero-shot and few-shot`): đa dạng độ dài, từ mở đầu, giọng văn và nhãn, tập trung vào **hard boundary cases** thay vì 5 ví dụ dễ:

| ID | Focus | Đặc điểm đầu vào | Category / Severity | Lý do chọn |
| --- | --- | --- | --- | --- |
| `EX-01` | `backend_crash_terse` | Ngắn gọn, kiểu alert vận hành | `backend_crash` / `critical` | Dạy case outage khẩn cấp thiếu repro steps (`needs_repro_steps: true`) |
| `EX-02` | `security_boundary` | Dài, có repro steps, lỗi IDOR | `security` / `high` | Phân biệt rò rỉ dữ liệu cross-tenant với lỗi backend thông thường |
| `EX-03` | `ui_ux_conversational` | Giọng văn người dùng thông thường | `ui_ux` / `low` | Phân biệt lỗi hiển thị nhỏ có workaround với lỗi chức năng |
| `EX-04` | `performance_vs_ui_boundary` | Có số đo p95 (1.2s → 18.4s) | `performance` / `medium` | Tách biệt regression hiệu năng với `ui_ux` và `backend_crash` |
| `EX-05` | `needs_triage_escape_hatch` | Góp ý chung chung / feature wish | `needs_triage` / `unknown` | Dạy cách abstain trung thực sang `product-triage` kèm `missing_information` |

*(Ngoài ra, nhãn `data_integrity` được cố ý **không** đưa vào `<example>` nhưng có mặt 2 lần trong `holdout.json` — `HO-03` và `HO-09` — để kiểm tra khả năng khái quát hóa ngoài ví dụ.)*

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G1 Prompting)

| Tiêu chí | Cách đáp ứng |
| --- | --- |
| 3–5 ví dụ đa dạng, đúng hệt format output cần nhận | `v1_few_shot_3.xml` có 3 ví dụ, `v2_few_shot_5.xml` có 5 ví dụ bọc trong `<example>`, kiểm chứng tự động bằng JSON Schema + business rules + verbatim quote check. |
| Ví dụ tách riêng khỏi chỉ dẫn & input thật | Đặt `<examples>` trong prefix ổn định (dễ cache), `<bug_report trust="untrusted_data">` được XML-escape và đặt trước `<task_question>`. |
| Tập holdout cố định để so các phiên bản | `fixtures/holdout.json` (12 case) được khóa SHA-256 trong `fixtures/holdout.lock.json` (`3fb9bd97e702...`) và kiểm tra 0 leakage với `examples.json`. |
| Bảng so sánh ít nhất 2 phiên bản | So sánh **3 phiên bản** (`v0` 0-shot, `v1` 3-shot, `v2` 5-shot) trong [comparison_report.md](./evals/comparison_report.md) kèm confusion matrix và ước lượng token/cost. |

## 4. Tóm tắt kết quả so sánh (`evals/sample_runs/` — snapshot offline)

Xem chi tiết và confusion matrix tại [evals/comparison_report.md](./evals/comparison_report.md):

| Version | Shots | Schema & Grounding Valid | Category Acc | Severity Acc | Full Exact Match | Est. Input Tokens/Call |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v0_zero_shot@1.0.0` | 0 | 11/12 (91.7%) | 5/12 (41.7%) | 5/12 (41.7%) | 4/12 (33.3%) | ~1536 |
| `v1_few_shot_3@1.1.0` | 3 | 12/12 (100.0%) | 10/12 (83.3%) | 11/12 (91.7%) | 10/12 (83.3%) | ~2170 |
| `v2_few_shot_5@2.0.0` | 5 | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) | 12/12 (100.0%) | ~2603 |

## 5. Cách chạy kiểm tra

```bash
# 1. Xác minh lock holdout, leakage, embedded examples và so sánh 3 phiên bản
python3 m1-prompting/p02-few-shot-examples/src/eval_runner.py compare --write-report

# 2. Chạy với output thật từ LLM của bạn (đúng cấu trúc v0/v1/v2 JSON)
python3 m1-prompting/p02-few-shot-examples/src/eval_runner.py compare --runs path/to/live_runs --write-report

# 3. Render prompt XML mẫu cho một case trong holdout (ví dụ HO-08 có câu bẫy prompt injection)
python3 m1-prompting/p02-few-shot-examples/src/eval_runner.py render --variant v2_few_shot_5 --report-id HO-08

# 4. Chạy toàn bộ unit tests
python3 -m unittest discover -s m1-prompting/p02-few-shot-examples/tests -v
```