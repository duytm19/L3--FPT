# S01 — Agent Skill Anatomy

> **Module:** 2 · Skill (`m2-skill`)
> **Case study:** Code-review skill (`pr-code-review`).
> **Deliverable:** Thư mục skill chuẩn spec có `SKILL.md` (`pr-code-review/`), validator tự động + unit tests, **và ảnh chụp một lần agent gọi đúng skill** (bạn tự chụp khi kích hoạt skill trên agent local — hướng dẫn ở mục 5 bên dưới).

## 1. Cấu trúc thư mục

```text
s01-agent-skill-anatomy/
├── README.md
├── pr-code-review/                          # Thư mục skill chuẩn spec (tên folder == frontmatter `name`)
│   ├── SKILL.md                             # BẮT BUỘC: YAML frontmatter + quy trình 6 bước (69 dòng)
│   ├── references/
│   │   └── review-rubric.md                 # Đọc theo nhu cầu (1 tầng): thang P0–P3, checklist bảo mật/hiệu năng, false-positive checks
│   ├── scripts/
│   │   └── collect_diff_stats.py            # Script read-only: chỉ output JSON vào context, không sửa repo
│   └── assets/
│       └── review-report-template.md        # Template báo cáo chuẩn để output nhất quán
├── src/
│   └── validate_skill.py                    # Validator spec S01 (Python stdlib, không cần PyYAML)
└── tests/
    └── test_s01.py                          # 5 unit tests (positive + negative spec cases + helper script)
```

## 2. Đối chiếu tiêu chí tự kiểm & DoD (G2 Skill)

| Tiêu chí S01 | Trạng thái trong `pr-code-review/` |
| --- | --- |
| `name`: 1–64 ký tự, chữ thường `a–z`, `0–9`, dấu `-`, không ở đầu/cuối/lặp, **trùng tên thư mục** | `name: pr-code-review` (14 ký tự) trùng khớp thư mục `pr-code-review/` |
| `description`: không rỗng, ≤ 1,024 ký tự, ngôi thứ 3, nêu rõ **làm gì**, **khi nào dùng** và phạm vi **không dùng** | 485 ký tự, nêu rõ what + `Use when ...` + `Not for ...` |
| Phần thân gọn (< 500 dòng), có quy trình mặc định, điểm rẽ nhánh, loop cap, chống hallucination và ví dụ | 69 dòng: checklist 6 bước, verify tối đa 2 vòng, retry script tối đa 2 lần, dừng hỏi khi thiếu diff, có ví dụ output |
| Tài nguyên kèm theo đúng vai trò (`references/`, `scripts/`, `assets/`), reference chỉ sâu 1 tầng | Đầy đủ cả 3 thư mục, validator kiểm tra link tồn tại & chặn reference chain |
| Metadata quản trị (portable core) | Có `license`, `compatibility`, `metadata.owner`, `metadata.version`, `metadata.updated` |

## 3. Phân biệt Skill với các thành phần khác (tham chiếu `m2-skill`)

- **Skill (`SKILL.md`):** quy trình/tri thức tái sử dụng cho **một loại tác vụ** (review PR); metadata luôn nạp, thân nạp khi kích hoạt.
- **`AGENTS.md` / `CLAUDE.md`:** quy ước dự án cho **mọi tác vụ** trong repo.
- **Slash command:** prompt lưu sẵn do user tự gõ.
- **Subagent:** context riêng để chạy tác vụ cô lập hoặc song song.
- **MCP server:** kết nối truy cập hệ thống/dữ liệu bên ngoài.
- **Hook:** chặn/kiểm chứng tất định theo sự kiện vòng đời (nằm ngoài context).

## 4. Cách chạy kiểm tra (Python stdlib)

```bash
# 1. Validate cấu trúc skill pr-code-review
python3 m2-skill/s01-agent-skill-anatomy/src/validate_skill.py

# 2. Chạy thử script helper read-only trên working tree
python3 m2-skill/s01-agent-skill-anatomy/pr-code-review/scripts/collect_diff_stats.py --mode working

# 3. Chạy toàn bộ 5 unit tests
python3 -m unittest discover -s m2-skill/s01-agent-skill-anatomy/tests -v
```

**Kết quả gần nhất:**
- `validate_skill.py`: `valid: true`, `errors: []`, `warnings: []`, `description_length: 485`, `skill_md_lines: 69`.
- `unittest`: `5/5 passed` (`0.003s`).


