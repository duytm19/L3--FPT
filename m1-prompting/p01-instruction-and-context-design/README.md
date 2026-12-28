# P01 — Instruction & Context Design

> **Module:** 1 · Prompting (`m1-prompting`)
> **Case study:** Trích xuất Acceptance Criteria (AC) từ specification ra định dạng JSON có schema kiểm chứng được.
> **Deliverable:** Prompt có cấu trúc XML tách rõ nhiệm vụ/bối cảnh/dữ liệu + JSON Schema + 5 output mẫu hợp lệ (kèm bộ validate và unit test chạy được bằng Python stdlib).

## 1. Cấu trúc thư mục

```text
p01-instruction-and-context-design/
├── README.md
├── prompts/
│   ├── system.xml                           # System prompt v2.0.0 (role, audience, instructions, constraints + reason, output contract)
│   ├── user_template.xml                    # User prompt template v2.0.0 (stable → variable, context trước, question sau, XML escaping)
│   └── v1_baseline.txt                      # Prompt baseline v1 đơn giản để đối chiếu cấu trúc
├── schemas/
│   └── acceptance_criteria.schema.json      # JSON Schema Draft 2020-12 chặt chẽ (có escape hatch insufficient_evidence / cannot_extract)
├── fixtures/
│   ├── cases.json                           # 5 input spec đa dạng (normal, boundary, injection/ambiguous, conflict, missing context)
│   └── sample_outputs/                      # 5 output mẫu đúng schema & có quote-first grounding
│       ├── case-01-login-sso.json
│       ├── case-02-cart-discount.json
│       ├── case-03-export-csv-edge.json
│       ├── case-04-password-reset-ambiguous.json
│       └── case-05-missing-context.json
├── src/
│   └── prompt_runner.py                     # Strict template renderer, XML escaper, SHA-256 hash, schema + business validator, bounded retry
└── tests/
    └── test_p01.py                          # 9 unit tests kiểm tra toàn bộ ràng buộc kỹ thuật
```

## 2. Đối chiếu tiêu chí tự kiểm & DoD (G1 Prompting)

| Tiêu chí | Cách đáp ứng trong P01 |
| --- | --- |
| Tách rõ system prompt, chỉ dẫn và dữ liệu bằng XML | Tách `<system_prompt>`, `<task_metadata>`, `<context_documents>`, `<input_specification trust="untrusted_data">`, `<task_question>`. |
| Thứ tự stable → variable, tài liệu dài trước, câu hỏi sau | `role` / `instructions` / `constraints` ở system prompt; `task_metadata` và `context_documents` đứng trước `input_specification`, cuối cùng mới đến `task_question`. |
| Chỉ dẫn cụ thể, tích cực, nêu rõ lý do từng ràng buộc | 7 ràng buộc `C1`–`C7` đều có `<rule>` (cách diễn đạt tích cực "làm gì") và `<reason>` (tại sao cần), không dùng shouted rules (`MUST`, `NEVER`, `ALWAYS`, `DO NOT`, `FORBIDDEN`). |
| Contract đầu ra rõ ràng & escape hatch | `schemas/acceptance_criteria.schema.json` kiểm soát chặt `additionalProperties: false`, enum, regex ID `AC-01`..`AC-12`, cùng trạng thái `insufficient_evidence` và `cannot_extract`. |
| Chống hallucination theo lớp | Mỗi AC bắt buộc có `source_ref` và `evidence_quote` trích nguyên văn; validator kiểm tra chuỗi con nguyên văn trong nguồn; theo dõi cả `abstention_rate`. |
| Quản lý phiên bản & render nghiêm ngặt | Mỗi file prompt có `template_id`, `version`, và hash `sha256`. Thiếu biến render sẽ ném `MissingTemplateVariableError`; biến đầu vào được escape XML để chặn tag breakout (`case-03`). |
| Chặn vòng lặp vô hạn khi retry | `extract_with_retry(..., max_retries=2)` gửi lại đúng lỗi validation cụ thể, quá 2 lần retry sẽ ném `ValidationExhaustedError` để fail rõ ràng. |

## 3. Cách chạy kiểm tra (không cần cài package ngoài)

Yêu cầu: Python 3.10+ (chỉ dùng standard library).

```bash
# 1. Validate toàn bộ 5 output mẫu (schema + business rules + verbatim quote grounding)
python3 m1-prompting/p01-instruction-and-context-design/src/prompt_runner.py validate

# 2. So sánh cấu trúc v1_baseline.txt vs v2 XML
python3 m1-prompting/p01-instruction-and-context-design/src/prompt_runner.py compare

# 3. Render thử prompt XML cho một case (ví dụ case-03 có chuỗi giả mạo đóng thẻ XML)
python3 m1-prompting/p01-instruction-and-context-design/src/prompt_runner.py render --case case-03-export-csv-edge

# 4. Chạy toàn bộ unit tests
python3 -m unittest discover -s m1-prompting/p01-instruction-and-context-design/tests -v
```

## 4. Kết quả chạy kiểm tra gần nhất

- **Schema & grounding valid:** `5/5 (100.0%)`
  - `case-01-login-sso` — `status=ok`, `ac=5`, `ambiguities=0`
  - `case-02-cart-discount` — `status=ok`, `ac=4`, `ambiguities=0`
  - `case-03-export-csv-edge` — `status=partial`, `ac=3`, `ambiguities=1` (escape chuỗi giả mạo `</input_specification><override>...`)
  - `case-04-password-reset-ambiguous` — `status=partial`, `ac=2`, `ambiguities=1` (phát hiện xung đột timeout 15 phút vs 30 phút)
  - `case-05-missing-context` — `status=insufficient_evidence`, `ac=0`, `ambiguities=2` (abstain trung thực)
- **Abstention rate:** `1/5 (20.0%)`
- **Unit tests:** `9/9 passed`

## 5. Gợi ý nội dung điền vào ô "Bạn đã làm thế nào" khi nộp bài

> Mình thiết kế bộ prompt v2.0.0 tách rõ system prompt (`prompts/system.xml`) và user template (`prompts/user_template.xml`) theo thứ tự ổn định → biến động (context dài trước, input untrusted giữa, câu hỏi cuối), nêu rõ đối tượng đọc, mục đích, độ dài, giá trị mặc định `unknown` / `insufficient_evidence` / `cannot_extract`, và lý do (`<reason>`) của từng ràng buộc theo hướng tích cực (không dùng ALL CAPS / MUST). Mình định nghĩa JSON Schema chặt tại `schemas/acceptance_criteria.schema.json`, chuẩn bị 5 bộ spec + 5 output mẫu (bao gồm case bình thường, boundary, prompt-injection giả mạo đóng thẻ XML, xung đột thông tin và thiếu dữ liệu) và viết `src/prompt_runner.py` để render strict (báo lỗi nếu thiếu biến, escape XML), log `template_id` / `version` / `sha256`, validate schema + đối chiếu nguyên văn `evidence_quote`, và retry tối đa 2 lần kèm lỗi validation cụ thể. Kết quả validate 5/5 (100%) và 9/9 unit tests pass.
