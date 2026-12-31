# A01 — Agent Loop

> **Module:** 4 · Agent (`m4-agent`)
> **Case study:** Gỡ lỗi CI (`debug CI failure`) bằng vòng lặp agent có giới hạn rõ trong code.
> **Deliverable:** Code vòng lặp agent (`src/agent_loop.py`), **log chạy thật các lần dừng đúng giới hạn** ([logs/agent_loop_runs.log](./logs/agent_loop_runs.log)), và 10 unit tests (Python stdlib).

## 1. Cấu trúc thư mục

```text
a01-agent-loop/
├── README.md
├── src/
│   └── agent_loop.py             # Bounded loop controller + CI mock tools + no-progress/oscillation guards
├── logs/
│   ├── agent_loop_runs.log       # Log chạy thật: happy path + dừng max_turns / token_budget / repeat / max_tokens / refusal / pause_turn
│   └── agent_loop_runs.json      # Trace JSON đầy đủ từng turn & exit event
└── tests/
    └── test_a01.py               # 10 unit tests
```

## 2. Xử lý tường minh mọi `stop_reason` (không lỗi âm thầm)

| `stop_reason` | Hành vi trong `agent_loop.py` | Trạng thái trả về |
| --- | --- | --- |
| `tool_use` | Kiểm tra rỗng, hash tham số chặn lặp (`repeat_limit=3`) & dao động (`A→B→A→B`), chạy tool, nối `tool_result` rồi qua lượt kế | Tiếp tục (hoặc `NO_PROGRESS_LOOP` / `OSCILLATION_DETECTED`) |
| `end_turn` | Chạy **completion gate** (`ci_tests_passed == True`). Nếu fail → phản hồi lại vào vòng lặp trong giới hạn | `DONE` (hoặc tiếp tục sửa) |
| `max_tokens` | **Không** coi là thành công hay parse JSON dở | `TRUNCATED_MAX_TOKENS` |
| `pause_turn` | Nối lại response tạm và tiếp tục lượt kế | Tiếp tục tới `DONE` |
| `refusal` | Dừng ngay, ghi log, leo thang người dùng (**không auto-retry**) | `REFUSAL_ESCALATED` |
| `stop_sequence` | Dừng tường minh kèm chuỗi stop đã chạm | `STOP_SEQUENCE_HIT` |
| *(bất kỳ giá trị lạ nào)* | Fail rõ ràng, không nuốt lỗi | `UNKNOWN_STOP_REASON` |

## 3. Các giới hạn cứng thực thi bằng code (`LoopLimits`)

- **`max_turns`** → `MAX_TURNS_EXCEEDED`
- **`token_budget`** (kiểm tra trước **và** sau khi nhận usage token từ model, không chạy tool nếu vượt ngân sách) → `TOKEN_BUDGET_EXCEEDED`
- **`deadline_seconds`** (dùng `time.monotonic`) → `DEADLINE_EXCEEDED`
- **`repeat_limit`** (cùng `(tool_name, args_hash)` lặp ≥ 3 lần) → `NO_PROGRESS_LOOP`
- **Oscillation detector** (`A → B → A → B`) → `OSCILLATION_DETECTED`

## 4. Kết quả chạy thật (`logs/agent_loop_runs.log`)

- `1_ci_debug_success` → **`DONE`** (`turns=5`, `tokens=1050`, `tests_passed=True`)
- `2_limit_max_turns` (`max_turns=3`) → **`MAX_TURNS_EXCEEDED`** (`turns=3`)
- `3_limit_token_budget` (`budget=800`) → **`TOKEN_BUDGET_EXCEEDED`** (`tokens=900`, dừng trước khi chạy tool!)
- `4_no_progress_repeat_guard` (`repeat_limit=3`) → **`NO_PROGRESS_LOOP`** (`turns=3`)
- `5_stop_max_tokens` → **`TRUNCATED_MAX_TOKENS`**
- `6_stop_refusal` → **`REFUSAL_ESCALATED`** (`turns=1`, không retry)
- `7_stop_pause_turn_resumed` → **`DONE`** (`turns=3`)
- **Unit tests:** **10/10 passed** (`0.001s`, gồm cả `DEADLINE_EXCEEDED`, `OSCILLATION_DETECTED`, `end_turn` fail completion gate, và `UNKNOWN_STOP_REASON`).

## 5. Cách chạy kiểm tra

```bash
# 1. Chạy toàn bộ demo và cập nhật logs/agent_loop_runs.log
python3 m4-agent/a01-agent-loop/src/agent_loop.py demo --write-logs

# 2. Chạy toàn bộ 10 unit tests
python3 -m unittest discover -s m4-agent/a01-agent-loop/tests -v
```
