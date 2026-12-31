# T01 — Tool Schemas

> **Module:** 3 · Tool Calling, MCP (`m3-tool-and-mcp`)
> **Case study:** Tra trạng thái issue (`get_issue_status`), kèm tool phân trang (`list_project_issues`) và tool ghi có `idempotency_key` (`add_issue_comment`).
> **Deliverable:** Code định nghĩa tool schema chặt (`schemas/tools.json` + `src/tool_host.py`), **log chạy thật cả lần gọi đúng lẫn lần trả lỗi `is_error`** ([logs/tool_call_trace.log](./logs/tool_call_trace.log)), và 8 unit tests (Python stdlib).

## 1. Cấu trúc thư mục

```text
t01-tool-schemas/
├── README.md
├── schemas/
│   └── tools.json                    # 3 tool schema strict (additionalProperties: false, pattern, enum, idempotency_key)
├── fixtures/
│   ├── mock_issues.json              # Dữ liệu issue mẫu (PROJ-104, PROJ-108, AIM-12)
│   └── tool_selection_eval.json      # 8 prompt có nhãn kiểm tra chọn đúng tool & schema tham số
├── logs/
│   ├── tool_call_trace.log           # Log chạy thật: gọi đúng, lỗi schema is_error, batch song song, unknown tool, idempotency, redact secret, loop guard
│   └── tool_call_trace.json          # Trace JSON có cấu trúc (0 credential lọt vào trace)
├── src/
│   └── tool_host.py                  # Host harness: strict schema validator, parallel dispatcher, is_error builder, idempotency cache, loop guard, secret redactor
└── tests/
    └── test_t01.py                   # 8 unit tests
```

## 2. Thiết kế 3 tool chuẩn công thái học cho agent (`schemas/tools.json`)

| Tool | Loại | Mục đích & Ràng buộc |
| --- | --- | --- |
| `get_issue_status` | `read` | Tra trạng thái 1 issue theo mã dễ đọc (`^[A-Z]{2,10}-[0-9]{1,6}$`), tùy chọn `include_history`. |
| `list_project_issues` | `read` | Liệt kê backlog theo `project_key` + `status` enum, phân trang cứng `limit` `1..20` kèm `next_cursor`. |
| `add_issue_comment` | `write` | Ghi bình luận text ngắn (`1..500`), **bắt buộc `idempotency_key`** để retry không tạo bình luận trùng. |

Cả 3 tool đều bật `"strict": true`, `"additionalProperties": false`, nêu rõ mô tả **làm gì / dùng khi nào / không dùng khi nào**.

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G3 Tool Calling, MCP)

- [x] **Mô tả tool rõ ràng, input được validate theo schema trước khi chạy** (`validate_args` kiểm tra `type`, `required`, `additionalProperties: false`, `pattern`, `enum`, `min/max`).
- [x] **Lỗi trả về là `is_error: true` kèm lý do và `fix_hint` để model sửa được** (`INVALID_INPUT_SCHEMA`, `UNKNOWN_TOOL`, `ISSUE_NOT_FOUND`, `DUPLICATE_CALL_BLOCKED`).
- [x] **Khớp `tool_use_id` và gom đủ kết quả song song** (`dispatch_batch` trả toàn bộ `tool_result` cùng trong 1 message `user` tiếp theo).
- [x] **Chống vòng lặp & chống rò rỉ credential:** chặn lời gọi giống hệt nhau lần thứ 3 (`MAX_IDENTICAL_CALLS = 2`), và redact `Bearer`, `sk-`, `ghp_`, `AIza` trước khi ghi log/trả vào context.
- [x] **Hỗ trợ `tool_choice` an toàn:** `select_tool_choice_mode()` hạ từ forced (`any`/`tool`) về `auto` + `strict: true` trên model không chấp nhận forced tool choice (như Claude Opus 5.5 / Sonnet 5.5).

## 4. Tóm tắt kết quả chạy thật (`logs/tool_call_trace.log`)

1. `toolu_01` (`get_issue_status` hợp lệ trên `PROJ-104`) → **`is_error=false`**, trả JSON trạng thái & lịch sử.
2. `toolu_02` (sai pattern `proj104`, thiếu `include_history`, thừa `extra_field`) → **`is_error=true`**, `INVALID_INPUT_SCHEMA` + `fix_hint`.
3. `toolu_03a` + `toolu_03b` (gọi song song 2 tool) → trả cả 2 `tool_result` khớp ID trong cùng 1 message.
4. `toolu_04` (tool không tồn tại `delete_all_issues`) → **`is_error=true`**, `UNKNOWN_TOOL` liệt kê tool hợp lệ.
5. `toolu_05` (`PROJ-999` không tồn tại) → **`is_error=true`**, `ISSUE_NOT_FOUND` + gợi ý gọi `list_project_issues`.
6. `toolu_06a` + `toolu_06b` (ghi trùng `idempotency_key` có token `Bearer abcdef123456`) → lần 2 trả `deduplicated: true`, token bị đổi thành **`[REDACTED_SECRET]`**.
7. `toolu_07a/b/c` (gọi y hệt 3 lần liên tiếp) → lần 3 bị chặn **`DUPLICATE_CALL_BLOCKED`**.
- **Secret leak check:** **PASS (0 leaked)**.
- **Unit tests:** **8/8 passed** (`0.001s`).

## 5. Cách chạy kiểm tra

```bash
# 1. Chạy lại live demo và cập nhật log
python3 m3-tool-and-mcp/t01-tool-schemas/src/tool_host.py demo --write-logs

# 2. Chạy toàn bộ 8 unit tests
python3 -m unittest discover -s m3-tool-and-mcp/t01-tool-schemas/tests -v
```