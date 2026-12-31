# T02 — MCP Architecture

> **Module:** 3 · Tool Calling, MCP (`m3-tool-and-mcp`) · **Checkpoint, mentor duyệt**
> **Case study:** Issue search MCP server (`issue-search-mcp`) chạy **thật** trên **JSON-RPC 2.0 (`stdio` transport)** bằng Python stdlib, cài đặt đầy đủ cả 3 server primitives (`tools`, `resources`, `prompts`).
> **Deliverable:** Link repo MCP server, cấu hình client (`mcp_config.example.json`), log giao tiếp thực tế ([logs/client_session.log](./logs/client_session.log)), **và ảnh/video client gọi được server** (bạn tự chụp terminal chạy `mcp_client_demo.py` hoặc kết nối trong Antigravity/Claude Code — xem mục 6).

## 1. Cấu trúc thư mục

```text
t02-mcp-architecture/
├── README.md
├── mcp_config.example.json               # File cấu hình MCP client mẫu (stdio)
├── fixtures/
│   └── issues.json                       # 4 issue mẫu (PROJ-104, PROJ-108, PROJ-112, AIM-12)
├── src/
│   ├── issue_search_mcp_server.py        # MCP server thật: initialize, tools/*, resources/*, prompts/*
│   └── mcp_client_demo.py                # MCP client thật spawn server qua stdin/stdout pipes
├── logs/
│   └── client_session.log                # Log JSON-RPC 2.0 đầy đủ một phiên giao tiếp thực tế
└── tests/
    └── test_t02.py                       # 6 integration tests qua subprocess stdio thật
```

## 2. Kiến trúc Host / Client / Server & Primitives

```text
┌─────────────────── MCP Host (Antigravity / IDE / Claude) ───────────────────┐
│  Quản lý UX, trust boundary, phân quyền người dùng & LLM                    │
│   └─ MCP Client (1:1 với 1 server)                                          │
│       • Đàm phán capability khi `initialize`                                │
│       • Client primitives: `sampling`, `roots`, `elicitation`               │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │ JSON-RPC 2.0 over stdio (stdin/stdout)
                                   ▼
┌─────────────────── MCP Server: issue-search-mcp ────────────────────────────┐
│  Server primitives (log chẩn đoán đi riêng vào `stderr`!)                   │
│   • tools:     `search_issues`, `get_issue`         (model-controlled)      │
│   • resources: `issue://PROJ/summary`, `AIM`        (app-controlled)        │
│   • prompts:   `triage_issue_report`                (user-controlled)       │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Phân biệt 3 server primitives

| Primitive | Ai kiểm soát? | Bản chất | Trong `issue-search-mcp` |
| --- | --- | --- | --- |
| **`tools`** | **Model** chọn gọi | Hành động / truy vấn có `inputSchema` chặt, trả `isError` khi lỗi | `search_issues`, `get_issue` |
| **`resources`** | **Ứng dụng / Host** đính kèm | Dữ liệu chỉ đọc theo URI (`mimeType`), không gây tác dụng phụ | `issue://PROJ/summary`, `issue://AIM/summary` |
| **`prompts`** | **Người dùng** chủ động chọn | Template prompt có tham số tái sử dụng | `triage_issue_report` |

### Khi nào dùng `stdio` vs `Streamable HTTP`?

| Tiêu chí | `stdio` (local) | `Streamable HTTP` (remote) |
| --- | --- | --- |
| Nơi chạy server | Tiến trình con ngay trên máy người dùng | Server từ xa (cloud / internal cluster) |
| Bảo mật / Auth | Kế thừa quyền OS của tiến trình; không mở cổng mạng | Bắt buộc TLS, OAuth/token, kiểm tra `Origin` & authz server-side |
| Chia sẻ cho nhiều người | Khó (mỗi máy tự cài & cấu hình) | Dễ (1 endpoint dùng chung, scale ngang, hỗ trợ streaming SSE) |
| Dùng khi nào | Tool local, đọc repo/file cá nhân, test nhanh (`issue-search-mcp`) | Dịch vụ team/enterprise (Jira, GitHub, CRM, dữ liệu tập trung) |

> **Quy tắc sống còn với `stdio`:** tuyệt đối không `print()` log debug ra `stdout` vì sẽ làm hỏng frame JSON-RPC 2.0; mọi log chẩn đoán phải đi vào `stderr` (đã áp dụng trong `issue_search_mcp_server.py`).

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G3)

- [x] **Phân biệt được `tools`, `resources` và `prompts`** (đủ cả 3 primitive chạy thật trong server).
- [x] **Giải thích được khi nào dùng `stdio`, khi nào dùng `Streamable HTTP`** (bảng so sánh ở mục 2).
- [x] **Đàm phán capability tại `initialize`** và gửi `notifications/initialized`, trả `-32601` cho method lạ.
- [x] **6/6 integration tests chạy qua pipe `stdio` thật đều pass.**

## 4. Cách chạy kiểm tra (Python stdlib)

```bash
# 1. Chạy client gọi thật server qua stdio và lưu log
python3 m3-tool-and-mcp/t02-mcp-architecture/src/mcp_client_demo.py --write-log

# 2. Chạy toàn bộ 6 integration tests qua subprocess stdio thật
python3 -m unittest discover -s m3-tool-and-mcp/t02-mcp-architecture/tests -v
```

## 5. Cách chụp ảnh client gọi được server (bắt buộc trước khi nộp)

Đề T02 yêu cầu: *"Link repo MCP server, kèm **ảnh hoặc video client gọi được server**."*

- **Cách nhanh nhất (30 giây):** chạy lệnh `python3 m3-tool-and-mcp/t02-mcp-architecture/src/mcp_client_demo.py` trong terminal rồi chụp màn hình thấy đủ các dòng `--> initialize`, `--> tools/call search_issues`, `--> resources/read`, `--> prompts/get` cùng phản hồi `<-- {"jsonrpc": "2.0", ...}`.
- **Cách nâng cao:** dán nội dung `mcp_config.example.json` (dùng đường dẫn tuyệt đối tới `issue_search_mcp_server.py`) vào cấu hình MCP của IDE/client, sau đó nhờ agent gọi `search_issues` rồi chụp lại.
- Lưu ảnh tại `m3-tool-and-mcp/t02-mcp-architecture/evidence/t02-mcp-call.png` (hoặc đính kèm link ảnh khi nộp).

## 6. Gợi ý nội dung điền ô "Bạn đã làm thế nào" khi nộp bài

> Mình xây dựng MCP server `issue-search-mcp` bằng Python stdlib chạy giao thức JSON-RPC 2.0 qua `stdio` (`src/issue_search_mcp_server.py`), cài đặt đầy đủ cả 3 server primitives: `tools` (`search_issues`, `get_issue` có `isError`), `resources` (`issue://PROJ/summary`, `issue://AIM/summary`), và `prompts` (`triage_issue_report`). Log chẩn đoán tách riêng sang `stderr` để không phá frame `stdout`. Mình kèm client thật (`src/mcp_client_demo.py`) thực hiện handshake `initialize` + `notifications/initialized`, file cấu hình `mcp_config.example.json`, log phiên gọi thật tại `logs/client_session.log`, bảng phân biệt `tools/resources/prompts` và `stdio` vs `Streamable HTTP`. Toàn bộ 6/6 integration tests qua pipe `stdio` thật đều pass.
