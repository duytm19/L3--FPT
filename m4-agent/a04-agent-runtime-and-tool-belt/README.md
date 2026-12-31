# A04 — Agent Runtime & Tool Belt

> **Module:** 4 · Agent (`m4-agent`)
> **Case study:** CI-failure agent với repo **read-only**, shell bị khóa chỉ cho **test runner**, và MCP tool **Jira comment** cần người duyệt.
> **Deliverable:** Cấu hình runtime + danh sách tool tối thiểu (`config/runtime.config.json`), lý do chọn harness thay vì tự viết vòng lặp thô, bộ thực thi chính sách (`src/runtime_policy.py`), và 5 unit tests.

## 1. Quyết định kiến trúc: Tự viết vòng lặp vs Harness có sẵn

| Tiêu chí | Tự viết vòng lặp thô | Dùng Harness có sẵn + policy config *(đã chọn)* |
| --- | --- | --- |
| Tốc độ dựng & bảo trì | Phải tự viết tool dispatch, compaction, retry, tracing | Có sẵn loop controller, built-in tools, hooks, MCP integration |
| Độ an toàn | Dễ sót edge-case stop reason / timeout | Tách rõ `plan` vs `execute` mode + allow-list cưỡng chế bằng config/code |
| Khi nào chọn | Học cơ chế (`A01`) hoặc sản phẩm siêu tối giản | Triển khai agent thực tế như `ci-failure-triage-agent` |

## 2. Bộ tool tối thiểu (`config/runtime.config.json`)

| Tool | Nguồn | Quyền | Mode | Lý do giữ lại |
| --- | --- | --- | --- | --- |
| `read_file`, `glob_files`, `grep_search` | `built_in` | `read_only` | `plan` | Đọc code/test và truy vết lỗi |
| `get_ci_logs` | `mcp_ci` | `read_only` | `plan` | Đọc log job CI bị fail |
| `run_tests` | `restricted_shell` | `execute_bounded` | `execute` | Chỉ cho phép `pytest`, `python3 -m unittest`, `npm test` (chặn shell metacharacters) |
| `jira_add_comment` | `mcp_jira` | `write_requires_approval` | `execute` | Đăng chẩn đoán lên ticket sau khi người duyệt |

**Các tool chủ động LOẠI BỎ (least privilege):** `write_file`, `edit_file`, `arbitrary_bash`, `jira_delete_issue`, `web_fetch` (loại bỏ kênh outbound, cắt lethal trifecta).

## 3. Đối chiếu tiêu chí tự kiểm

- [x] **Bộ tool nhỏ nhất đủ giải quyết việc, mặc định chỉ đọc** (`default_mode: "plan"`, toàn bộ 4 tool của `plan` là `read_only`).
- [x] **Tách chế độ lập kế hoạch (`plan`) và chế độ thực thi (`execute`) cho việc rủi ro** (`run_tests` và `jira_add_comment` bị chặn trong `plan` mode; `jira_add_comment` cần `human_approved=True` ngay cả trong `execute` mode).

## 4. Cách chạy kiểm tra

```bash
python3 m4-agent/a04-agent-runtime-and-tool-belt/src/runtime_policy.py
python3 -m unittest discover -s m4-agent/a04-agent-runtime-and-tool-belt/tests -v
```
