# S05 — Skill Runtime: Tools, Scripts & Permissions

> **Module:** 2 · Skill (`m2-skill`) · **Checkpoint, mentor duyệt**
> **Case study:** `db-migration-safe` — kiểm tra và dry-run migration SQL bằng script cố định với quyền tối thiểu (không network, không ghi file, không thực thi SQL trực tiếp).
> **Deliverable:** Thư mục skill có script (`db-migration-safe/`), bảng quyền chi tiết (`references/permission-matrix.md` + `permissions.manifest.json`), auditor AST chứng minh code không vượt quyền đã khai báo, và unit tests chạy thật 100%.

## 1. Cấu trúc thư mục

```text
s05-skill-runtime-tools-scripts-permissions/
├── README.md
├── db-migration-safe/                        # Skill chuẩn spec (tên folder == `name`, pass validator S01)
│   ├── SKILL.md                              # Frontmatter có `allowed-tools` (experimental) + workflow chia High/Medium/Low freedom
│   ├── permissions.manifest.json             # Khai báo quyền & degree of freedom dạng máy đọc cho mọi script
│   ├── scripts/
│   │   ├── inspect_migration.py              # MEDIUM freedom: đọc file .sql, tính SHA-256, gắn cờ DDL/DML rủi ro
│   │   └── dry_run_apply.py                  # LOW freedom (cố định, không lệch): khớp checksum, allow-list env, chặn DROP/TRUNCATE/prod thiếu ticket
│   └── references/
│       └── permission-matrix.md              # Bảng quyền dễ đọc: dùng tool nào, quyền gì, vì sao cần, mức tự do
├── fixtures/
│   └── migrations/
│       ├── 001_add_index.sql                 # Migration an toàn (staging allowed)
│       └── 002_drop_legacy_users.sql         # Migration phá hủy (bị chặn fail-closed)
├── src/
│   └── audit_runtime.py                      # Kiểm tra S01, độ phủ manifest 100%, AST enforcement, demo chạy thật
└── tests/
    └── test_s05.py                           # 6 unit tests
```

## 2. Bảng quyền & mức tự do (Degree of Freedom)

| Bước / Script | Host Tool | Reads | Writes | Network | Shell / Subprocess | Destructive | Mức tự do | Vì sao cần |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Lập kế hoạch & tóm tắt rollback | *(none — prose)* | No | No | No | No | No | **High** (prose) | Cần phán đoán ngữ cảnh và diễn đạt cho DBA/người duyệt. |
| `scripts/inspect_migration.py` | `Bash` (`python3`) | Có (1 `--file`) | **No** | **No** | **No** | **No** | **Medium** (script tham số hóa) | Trả checksum SHA-256 và cờ rủi ro chính xác qua stdout JSON để model không đoán. |
| `scripts/dry_run_apply.py` | `Bash` (`python3`) | Có (1 `--file`) | **No** | **No** | **No** | **No** | **Low** (script cố định, cấm ứng biến) | Chặn migration phá hủy, lệch checksum, env lạ hoặc `prod` thiếu `CHG-####` một cách tất định. |

> **Lưu ý về `allowed-tools`:** trường này trong frontmatter chỉ là gợi ý **experimental / phụ thuộc client** (như Claude Code) để pre-approve tool khi skill đang active; lớp bảo vệ thật vẫn nằm ở quyền sandbox của host runtime và CI/CD gate.

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G2 Skill)

- [x] **Giải thích được skill đang dùng quyền nào và vì sao** ([references/permission-matrix.md](./db-migration-safe/references/permission-matrix.md) + `permissions.manifest.json`, auditor AST kiểm tra **không có script nào thiếu khai báo hoặc vượt quyền**).
- [x] **Thao tác dễ hỏng hoặc phá hủy chạy bằng script cố định, không để agent tự ứng biến** (`dry_run_apply.py` = **Low freedom**, ép khớp SHA-256, allow-list `dev`/`staging`/`prod`, chặn `DROP`/`TRUNCATE`/unbounded `DELETE`, `auto_retry_permitted: false`).
- [x] **Chỉ stdout/stderr đi vào context**, không cần nạp mã nguồn script vào prompt khi chạy.

## 4. Kết quả chạy kiểm tra (100% live Python)

- `audit_runtime.py audit`: **`valid: true`**, `s01_valid: true`, `s01_warnings: []`, cả 2 script pass AST enforcement (`issues: []`).
- `audit_runtime.py demo`:
  - `001_add_index.sql` (`staging`) → **`allowed: true`** (`caution_flags: ["create_index"]`, `auto_retry_permitted: false`).
  - `002_drop_legacy_users.sql` (`prod`, thiếu ticket) → **`allowed: false`**, chặn cả **`drop_table`** lẫn **thiếu `--approval-ticket`**.
- `unittest`: **6/6 passed** (`0.004s`).

## 5. Cách chạy kiểm tra

```bash
# 1. Kiểm tra S01 anatomy, manifest coverage và AST permission enforcement
python3 m2-skill/s05-skill-runtime-tools-scripts-permissions/src/audit_runtime.py audit

# 2. Chạy live demo cả 2 script trên migration an toàn & migration phá hủy
python3 m2-skill/s05-skill-runtime-tools-scripts-permissions/src/audit_runtime.py demo

# 3. Chạy toàn bộ 6 unit tests
python3 -m unittest discover -s m2-skill/s05-skill-runtime-tools-scripts-permissions/tests -v
```
