# A05 — Context Engineering & Memory

> **Module:** 4 · Agent (`m4-agent`) · **Checkpoint, mentor duyệt**
> **Case study:** Migration nhiều ngày (`progress.md` + `NOTES.md` + git commit checkpoint) giúp session mới tiếp tục ở **bước 14/20** mà không phải đọc lại cả codebase.
> **Deliverable:** Bản ghi số token trước & sau khi dọn ngữ cảnh ([logs/token_compaction_report.md](./logs/token_compaction_report.md)), file quyết định/tiến độ bền vững (`memory/NOTES.md`, `memory/progress.md`, `memory/memory_store.json`), và code + 4 unit tests.

## 1. Cấu trúc thư mục

```text
a05-context-engineering-and-memory/
├── README.md
├── memory/
│   ├── NOTES.md                      # Quyết định kiến trúc kèm ngày + nguồn (0 credential)
│   ├── progress.md                   # Con trỏ tiếp tục ở bước 14/20 (just-in-time paths)
│   └── memory_store.json             # Long-term memory theo scope tenant/user (cập nhật tại chỗ, cấm secret)
├── logs/
│   └── token_compaction_report.md    # Báo cáo đo số token trước & sau khi dọn ngữ cảnh
├── src/
│   └── context_manager.py            # Clear stale tool outputs, compact tại ngưỡng 75%, giữ stable prefix, upsert memory
└── tests/
    └── test_a05.py                   # 4 unit tests
```

## 2. Kết quả đo số token trước & sau ([logs/token_compaction_report.md](./logs/token_compaction_report.md))

| Metric | Trước khi dọn | Sau khi dọn | Thay đổi |
| --- | ---: | ---: | ---: |
| Số token ước lượng | `6860` | **`153`** | **`-6707 (-97.8%)`** |
| Tỷ lệ cửa sổ ngữ cảnh (`8000`) | `85.8%` | **`1.9%`** | Dưới ngưỡng `75%` |

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G4 Agent)

- [x] **Chỉ nạp nội dung khi cần, bỏ kết quả tool đã cũ** (`3` tool output lớn đã cũ được xóa và thay bằng con trỏ `ref` just-in-time).
- [x] **Quyết định quan trọng nằm trong file, không chỉ trong hội thoại** (`memory/NOTES.md`, `memory/progress.md`, `memory/memory_store.json`).
- [x] **Giữ stable prefix (`system` + `tools`)** cho prompt caching và **nhắc lại mục tiêu** sau compaction (DoD G4 #10).
- [x] **Long-term memory theo scope `tenant:` / `user:`**, cập nhật in-place thay vì append, có `source` + `updated_on`, chặn credential (DoD G4 #13).

## 4. Cách chạy kiểm tra

```bash
python3 m4-agent/a05-context-engineering-and-memory/src/context_manager.py --write-artifacts
python3 -m unittest discover -s m4-agent/a05-context-engineering-and-memory/tests -v
```

