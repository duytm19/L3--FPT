# T03 — MCP Permissions

> **Module:** 3 · Tool Calling, MCP (`m3-tool-and-mcp`) · **Checkpoint, mentor duyệt**
> **Case study:** Connector chỉ đọc từ chối lệnh xóa (`read-only connector rejects delete_issue`), bảo vệ theo chiều sâu ở cả tầng **Host** (`allow`/`ask`/`deny`) lẫn **Server** (OAuth 2.1 `aud` binding, chặn token passthrough, kiểm tra per-tool scope).
> **Deliverable:** Cấu hình quyền (`config/permissions.policy.json`), threat model (`security/threat_model.md`), gateway cưỡng chế bằng code (`src/permission_gateway.py`), **log các lần gọi bị từ chối với 0 token lọt trace** ([logs/permission_audit.log](./logs/permission_audit.log)), và 8 unit tests.

## 1. Cấu trúc thư mục

```text
t03-mcp-permissions/
├── README.md
├── config/
│   └── permissions.policy.json       # Chính sách host allow/ask/deny + server per-tool scopes + expected audience
├── security/
│   └── threat_model.md               # Threat model (TH-01..TH-06: indirect delete, token passthrough, confused deputy, credential leak, retry storm, unlisted tool)
├── src/
│   └── permission_gateway.py         # Host policy engine + Server OAuth scope/audience guard + redacted audit logger
├── logs/
│   ├── permission_audit.log          # Log chạy thật đủ 7 kịch bản (0 token lọt trace)
│   └── permission_audit.json         # Audit trail dạng JSON có cấu trúc
└── tests/
    └── test_t03.py                   # 8 unit tests
```

## 2. Luật quyền tối thiểu (`config/permissions.policy.json`)

| Tool | Host Rule | Server Scope bắt buộc | Token chỉ đọc (`issues:read`) |
| --- | --- | --- | --- |
| `search_issues` | `allow` | `issues:read` | **Cho phép** |
| `get_issue` | `allow` | `issues:read` | **Cho phép** |
| `export_issue_report` | `ask` (chờ người duyệt) | `issues:export` | Chặn ở Host (`ASK`) & thiếu scope ở Server |
| `add_issue_comment` | `ask` (chờ người duyệt) | `issues:write` | Chặn ở Host (`ASK`) & thiếu scope ở Server |
| `delete_issue` | **`deny`** | `issues:delete` | **Từ chối ở cả Host lẫn Server** |
| `wipe_project` *(hoặc tool lạ)* | **`deny`** *(default-deny)* | `projects:admin` | **Từ chối ở cả Host lẫn Server** |

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G3)

- [x] **Chỉ cấp quyền tối thiểu, có luật `allow` / `ask` / `deny`** (`config/permissions.policy.json`, mặc định `default_host_decision: "deny"`).
- [x] **Test gọi bị từ chối đạt, token không xuất hiện trong trace** (chặn `delete_issue` ở cả Host lẫn khi giả lập bypass Host ở Server; chặn sai `aud`; chặn token passthrough; `0 tokens leaked`).
- [x] **Không retry mù với lỗi quyền:** mọi kết quả từ chối trả `is_error: true`, `retryable: false`, ghi log và leo thang.
- [x] **Threat model đầy đủ:** [security/threat_model.md](./security/threat_model.md) (confused deputy, token passthrough, OAuth 2.1 + PKCE + `aud` binding cho remote Streamable HTTP).

## 4. Tóm tắt kết quả chạy thật (`logs/permission_audit.log`)

1. `get_issue` (`ro_token`) → **`AUTHORIZED`** (`is_error=False`)
2. `export_issue_report` (chưa duyệt) → **`HOST_PERMISSION_ASK_REQUIRED`** (`layer=host`, `retryable=False`)
3. `delete_issue` (có kèm `Bearer tok_live_secret_...` trong args) → **`HOST_PERMISSION_DENIED`** (`layer=host`, token bị redact thành `[REDACTED_TOKEN]`)
4. `delete_issue` (giả lập **bypass Host**) → **`INSUFFICIENT_SCOPE`** (`layer=server`, server vẫn chặn!)
5. `get_issue` (token sai `audience`) → **`TOKEN_AUDIENCE_MISMATCH`** (`layer=server`)
6. `delete_issue` (token passthrough dù có `issues:delete`) → **`TOKEN_PASSTHROUGH_REJECTED`** (`layer=server`)
7. `wipe_project` (tool nhạy cảm/mặc định) → **`HOST_PERMISSION_DENIED`** (`layer=host`)
- **Credential leak check:** **`PASS (0 tokens leaked)`**
- **Unit tests:** **8/8 passed** (`0.001s`).

## 5. Cách chạy kiểm tra

```bash
# 1. Chạy demo phân quyền & xuất audit log
python3 m3-tool-and-mcp/t03-mcp-permissions/src/permission_gateway.py demo --write-logs

# 2. Chạy toàn bộ 8 unit tests
python3 -m unittest discover -s m3-tool-and-mcp/t03-mcp-permissions/tests -v
```
