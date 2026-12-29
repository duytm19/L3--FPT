# S06 — Skill Instructions: Workflows & Feedback Loops

> **Module:** 2 · Skill (`m2-skill`) · **Checkpoint, mentor duyệt**
> **Case study:** `test-case-generator` — đọc requirement → nháp test case → chạy validator → sửa lỗi (tối đa **3 vòng**) → render template.
> **Deliverable:** `SKILL.md` có đủ bước tuần tự, checklist copy được, điểm rẽ nhánh, giới hạn vòng sửa lỗi, **kèm log thực tế một lần chạy có vòng sửa lỗi 3 vòng** ([logs/feedback_loop_run.log](./logs/feedback_loop_run.log)).

## 1. Cấu trúc thư mục

```text
s06-skill-instructions-workflows-feedback-loops/
├── README.md
├── test-case-generator/                      # Skill chuẩn spec (tên folder == `name`, pass validator S01)
│   ├── SKILL.md                              # Checklist copy được, 5 bước mặc định, decision points, hard cap 3 vòng
│   ├── scripts/
│   │   └── validate_test_cases.py            # Validator deterministic: schema, unique ID, traceability REQ-##, positive/negative/boundary
│   └── assets/
│       └── test-suite-template.md            # Template Markdown cố định cho output cuối
├── fixtures/
│   ├── requirement.md                        # Spec mẫu Password Reset API (REQ-01..REQ-04)
│   ├── drafts/
│   │   ├── round1_invalid.json               # Lỗi: trùng ID, REQ-99 bịa, priority 'urgent', thiếu REQ-02..04 & boundary
│   │   ├── round2_partial_fix.json           # Sửa được phần lớn; còn thiếu REQ-03 & boundary
│   │   └── round3_valid.json                 # Pass 100% (4 TC phủ REQ-01..04 và cả 3 loại)
│   └── rendered_test_suite.md                # Output sinh từ Round 3 bằng template
├── logs/
│   ├── feedback_loop_run.log                 # Log chạy thật: Round 1 FAIL -> Round 2 FAIL -> Round 3 PASS + cap safety check
│   └── feedback_loop_run.json                # Trace dạng JSON có cấu trúc
├── src/
│   └── run_workflow_demo.py                  # Chạy thật vòng validate -> fix -> re-validate (max 3 vòng) + sinh log & template
└── tests/
    └── test_s06.py                           # 6 unit tests (gồm check chéo validator S01)
```

## 2. Luồng quy trình mặc định (`SKILL.md`)

```text
Step 1: Parse REQ-## (dừng hỏi nếu thiếu spec, cấm bịa)
   ↓
Step 2: Draft test cases JSON
   ↓
Step 3: Run scripts/validate_test_cases.py
   ↓
  valid? ── YES ──→ Step 5: Render assets/test-suite-template.md
   │
   NO (round < 3) → Step 4: Fix EVERY listed error → quay lại Step 3
   │
   NO (round == 3) → DỪNG ngay, xuất unresolved errors + `NEEDS_HUMAN_REVIEW`
```

## 3. Đối chiếu tiêu chí tự kiểm & DoD (G2 Skill)

- [x] **Có các bước theo thứ tự và điểm ra quyết định** (checklist `- [ ] Step 1..5`, nhánh thiếu spec, lỗi script retry tối đa 2 lần, nhánh đạt cap 3 vòng).
- [x] **Vòng kiểm tra rồi sửa có giới hạn số lần** (`max 3 rounds`, không bao giờ vào vòng 4; báo rõ `NEEDS_HUMAN_REVIEW`).
- [x] **Log chạy thật một lần có vòng sửa lỗi:** xem [logs/feedback_loop_run.log](./logs/feedback_loop_run.log) và [fixtures/rendered_test_suite.md](./fixtures/rendered_test_suite.md).

## 4. Tóm tắt kết quả chạy thật (100% live Python)

- `Round 1/3` (`round1_invalid.json`): **FAIL** — 5 lỗi cụ thể (trùng `TC-01`, `REQ-99` không tồn tại, priority `'urgent'`, thiếu `REQ-02..REQ-04`, thiếu `boundary`).
- `Round 2/3` (`round2_partial_fix.json`): **FAIL** — 2 lỗi cụ thể (thiếu `REQ-03`, thiếu `boundary`).
- `Round 3/3` (`round3_valid.json`): **PASS** → **`VALIDATED in 3/3 rounds`** → render [fixtures/rendered_test_suite.md](./fixtures/rendered_test_suite.md).
- **Cap-Reached Safety Check (4 draft đều lỗi):** dừng đúng ở **`3/3` vòng**, không vào vòng 4, trả **`NEEDS_HUMAN_REVIEW`** kèm 5 lỗi tồn đọng.
- **S01 anatomy check:** `valid: true`, `errors: []`, `warnings: []`.
- **Unit tests:** **6/6 passed** (`0.002s`).

## 5. Cách chạy kiểm tra

```bash
# 1. Chạy lại vòng feedback loop 3 vòng và cập nhật log + test suite đã render
python3 m2-skill/s06-skill-instructions-workflows-feedback-loops/src/run_workflow_demo.py --write-artifacts

# 2. Chạy validator trực tiếp trên bản nháp vòng 1 (kỳ vọng exit 1 kèm lỗi cụ thể)
python3 m2-skill/s06-skill-instructions-workflows-feedback-loops/test-case-generator/scripts/validate_test_cases.py \
  --req m2-skill/s06-skill-instructions-workflows-feedback-loops/fixtures/requirement.md \
  --cases m2-skill/s06-skill-instructions-workflows-feedback-loops/fixtures/drafts/round1_invalid.json

# 3. Chạy toàn bộ 6 unit tests
python3 -m unittest discover -s m2-skill/s06-skill-instructions-workflows-feedback-loops/tests -v
```

