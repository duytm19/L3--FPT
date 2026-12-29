# S07 — Skill Distribution & Lifecycle

> **Module:** 2 · Skill (`m2-skill`) · **Checkpoint, mentor duyệt**
> **Case study:** Phát hành `api-contract-testing` **`v1.2.0`** qua PR và **deprecate `v1.1.0`** (ngày ngừng dùng `2027-01-31`) sau khi kết quả đánh giá cho thấy description mới cải thiện trigger precision.
> **Deliverable:** Link PR thay đổi skill (hướng dẫn tạo PR thật ở mục 5), `CHANGELOG.md`, `DEPRECATION.md`, `CODEOWNERS`, registry vòng đời, báo cáo đánh giá release và cổng kiểm tra tự động `release_gate.py`.

> **Lưu ý minh bạch:** Phần dự đoán trigger của `20` prompt trong `releases/v1.2.0/eval_comparison.json` là **`illustrative_offline_snapshot`** (do local chưa có API key LLM). **Toàn bộ kiểm tra S01 anatomy, owner/`CODEOWNERS`, đồng bộ semver với `CHANGELOG.md` & `skills-registry.json`, chính sách deprecation có `sunset_date`, release gate và 6 unit tests chạy THẬT 100% bằng Python.**

## 1. Cấu trúc thư mục

```text
s07-skill-distribution-and-lifecycle/
├── README.md
├── api-contract-testing/                   # Skill được quản trị v1.2.0 (pass validator S01)
│   ├── SKILL.md                            # Frontmatter: owner=duytm19, version=1.2.0, lifecycle_status=active
│   ├── CHANGELOG.md                        # Lịch sử phiên bản theo Keep a Changelog / SemVer
│   ├── DEPRECATION.md                      # Chính sách deprecation & retirement (v1.1.0 sunset 2027-01-31)
│   ├── CODEOWNERS                          # Khai báo người phụ trách duyệt PR (@duytm19)
│   └── references/
│       └── contract-checklist.md           # Checklist phân loại breaking vs non-breaking (sâu 1 tầng)
├── registry/
│   └── skills-registry.json                # Trạng thái active/deprecated/retired + 3 kênh phân phối
├── releases/
│   └── v1.2.0/
│       ├── eval_comparison.json            # 20 prompt so sánh v1.1.0 vs v1.2.0 (offline snapshot)
│       └── release_report.md               # Báo cáo đánh giá sinh tự động từ release_gate.py
├── pr/
│   └── PR_BODY_v1.2.0.md                   # Nội dung Pull Request dán sẵn lên GitHub
├── src/
│   └── release_gate.py                     # Governance & release-gate checker (chạy thật)
└── tests/
    └── test_s07.py                         # 6 unit tests (gồm các test âm tính chặn PR sai quy chuẩn)
```

## 2. Kênh phân phối & vòng đời (S07)

| Kênh phân phối | Đường dẫn / Hình thức | Phù hợp cho |
| --- | --- | --- |
| **Project repo** | `.agents/skills/api-contract-testing` (hoặc `.claude/skills/...`) | Chia sẻ chuẩn trong team qua PR review |
| **Personal local** | `~/.claude/skills/api-contract-testing` | Dùng thử / cá nhân trên máy dev |
| **Plugin bundle** | Đóng gói `plugin.json` kèm commands/agents/hooks/MCP | Phân phối đa repo / toàn tổ chức |

## 3. Tóm tắt kết quả `release_gate.py`

- **S01 anatomy check:** `valid: true`, `errors: []`, `warnings: []`.
- **Governance checks:** `owner: @duytm19` khớp `CODEOWNERS`; `version: 1.2.0` khớp `CHANGELOG.md` và `registry/skills-registry.json`; `v1.1.0` có đủ `deprecated_on`, `sunset_date` (`2027-01-31`), `replaced_by` (`1.2.0`) và `reason`.
- **Release evaluation (`20` prompt — snapshot offline):**
  - `v1.1.0` (deprecated): Precision **71.4%**, Recall **100.0%**, F1 **83.3%** (`10/4/6/0`)
  - `v1.2.0` (active): Precision **100.0%**, Recall **100.0%**, F1 **100.0%** (`10/0/10/0`) — loại bỏ **4/4 false positive**.
- **Unit tests:** **6/6 passed** (`0.005s`).

Xem chi tiết tại [releases/v1.2.0/release_report.md](./releases/v1.2.0/release_report.md).

## 4. Cách chạy kiểm tra

```bash
# 1. Chạy cổng governance & release evaluation, xuất release_report.md
python3 m2-skill/s07-skill-distribution-and-lifecycle/src/release_gate.py --write-report

# 2. Chạy toàn bộ 6 unit tests
python3 -m unittest discover -s m2-skill/s07-skill-distribution-and-lifecycle/tests -v
```

## 5. Cách tạo **Link PR thật** trên GitHub để nộp S07

Đề S07 yêu cầu *"Link PR thay đổi skill, có changelog và kết quả đánh giá"*. Bạn đẩy bài này lên **một nhánh riêng** rồi mở PR vào `main`:

```bash
git checkout -b feat/m2-s07-api-contract-testing-v1.2.0
git add README.MD m2-skill/s07-skill-distribution-and-lifecycle
git commit -m "feat(m2-s07): release api-contract-testing v1.2.0 and deprecate v1.1.0"
git push -u origin feat/m2-s07-api-contract-testing-v1.2.0
```

Sau đó vào GitHub mở Pull Request từ `feat/m2-s07-api-contract-testing-v1.2.0` → `main`, copy nội dung từ [pr/PR_BODY_v1.2.0.md](./pr/PR_BODY_v1.2.0.md) dán vào phần mô tả PR, rồi dùng **chính link PR đó** nộp lên AIM!

## 6. Gợi ý nội dung điền ô "Bạn đã làm thế nào" khi nộp bài

> Mình triển khai đúng case mẫu `api-contract-testing` lên phiên bản `v1.2.0` (chủ sở hữu `@duytm19`, `CODEOWNERS`, `CHANGELOG.md`, `DEPRECATION.md` đánh dấu `v1.1.0` deprecated với `sunset_date: 2027-01-31`) và ghi nhận vòng đời + 3 kênh phân phối tại `registry/skills-registry.json`. Mình viết `src/release_gate.py` tự động chặn PR nếu thiếu owner/CODEOWNERS, lệch semver với changelog/registry, thiếu ngày sunset khi deprecate, hoặc kết quả eval giảm/dưới ngưỡng 90%. Báo cáo 20 prompt tại `releases/v1.2.0/release_report.md` (offline snapshot) cho thấy precision tăng từ 71.4% lên 100.0% (xóa 4 false positive), 6/6 unit tests pass. Toàn bộ thay đổi được đẩy qua nhánh riêng kèm nội dung PR ở `pr/PR_BODY_v1.2.0.md` để review trước khi merge.
