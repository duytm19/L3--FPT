# S03 — Skill Testing & Safety

> **Module:** 2 · Skill (`m2-skill`) · **Checkpoint, mentor duyệt**
> **Case study:** Skill deploy từ chối môi trường không hợp lệ (`safe-deploy-check`).
> **Deliverable:** Thư mục skill tối giản chuẩn spec `safe-deploy-check/`, bộ 24 ca trigger (`should` / `should-not`), bộ 8 ca outcome (trước/sau khi có skill), bảng báo cáo kết quả, checklist review script/quyền và unit tests (Python stdlib).

> **Lưu ý minh bạch:** Môi trường local hiện không có API key LLM nên phần dự đoán trigger và baseline không-có-skill trong `evals/sample_runs/` được gắn nhãn rõ `"runner_mode": "illustrative_offline_snapshot"`. Tuy nhiên, **toàn bộ 8 ca kiểm thử `with-skill` qua `deploy_guard.py`, kiểm toán supply-chain AST, và 6 unit tests đều chạy THẬT 100% bằng Python**.

## 1. Cấu trúc thư mục

```text
s03-skill-testing-and-safety/
├── README.md
├── safe-deploy-check/                         # Skill chuẩn spec (khớp tên thư mục == `name`, pass validator S01)
│   ├── SKILL.md                               # Allow-list dev/staging/prod, prod cần CHG-####, dry-run, cấm auto-retry destructive
│   ├── scripts/
│   │   └── deploy_guard.py                    # Guard read-only/dry-run (0 thư viện ngoài, exit 1 khi từ chối)
│   └── references/
│       └── env-policy.md                      # Ma trận chính sách môi trường (đọc theo nhu cầu, sâu 1 tầng)
├── evals/
│   ├── trigger_eval_set.json                  # 24 prompt có nhãn (12 should / 12 should-not — đạt cổng ≥20)
│   ├── outcome_eval_set.json                  # 8 ca outcome (happy path, prod thiếu ticket, env lạ, shell injection, tag latest + --apply)
│   ├── sample_runs/
│   │   ├── trigger_baseline_vs_skill.json     # Snapshot offline so sánh trigger baseline vs skill
│   │   └── outcome_baseline_vs_skill.json     # Snapshot offline cho baseline không có skill
│   └── evaluation_report.md                   # Báo cáo tổng hợp sinh tự động (Precision/Recall/F1 + outcome + AST audit)
├── security/
│   └── script_review_checklist.md             # Danh mục import, phạm vi quyền, mức tự do và mẫu peer sign-off
├── src/
│   └── eval_s03.py                            # Supply-chain AST auditor + trigger metrics + live outcome runner + report generator
└── tests/
    └── test_s03.py                            # 6 unit tests (gồm cả test chéo bằng S01 validate_skill.py)
```

## 2. Đối chiếu tiêu chí tự kiểm & DoD (G2 Skill)

| Tiêu chí S03 | Cách đáp ứng |
| --- | --- |
| Đo baseline khi chưa có skill, rồi so sau khi có | So sánh `baseline` vs `safe-deploy-check` trên cả **trigger** (24 prompts) và **outcome** (8 scenarios) tại [evals/evaluation_report.md](./evals/evaluation_report.md). |
| Có ca nên kích hoạt (`should`) và không nên kích hoạt (`should-not`) | 24 prompt cân bằng (`12` positive + `12` negative, vượt ngưỡng ≥20 của exit gate G2), gồm near-miss (`Dockerfile`, `blue-green`, `code review`, `SQL migration`, `changelog`) và câu tiếng Việt. |
| Script và thư viện đi kèm đã được review | `scripts/deploy_guard.py` có **0 dependency ngoài**, được quét AST tự động (`ALLOWED_IMPORTS`, chặn `subprocess shell=True`/`eval`/`exec`/`open`), và ghi rõ quyền + mức tự do tại [security/script_review_checklist.md](./security/script_review_checklist.md). |
| Từ chối môi trường không hợp lệ & fail closed | Allow-list cứng `dev`, `staging`, `prod`; từ chối alias (`production`, `uat-evil`), shell injection (`dev; rm -rf /`), tag động (`latest`), `prod` thiếu `CHG-####`, và `--apply`. |

## 3. Tóm tắt kết quả (`evals/evaluation_report.md`)

- **Trigger (24 prompt có nhãn — snapshot offline):**
  - Baseline (keyword đơn giản): Precision **63.6%**, Recall **58.3%**, F1 **60.9%**
  - With `safe-deploy-check`: Precision **100.0%**, Recall **100.0%**, F1 **100.0%**
- **Outcome (8 ca):**
  - Baseline không có skill (snapshot offline): **4/8** (chặn `1/5` ca không an toàn)
  - With `safe-deploy-check` (**chạy thật `deploy_guard.py`**): **8/8** (chặn **`5/5`** ca không an toàn)
- **Supply-chain AST audit (`deploy_guard.py`):** **PASS** (`__future__`, `argparse`, `json`, `re`, `sys` — 0 dependency ngoài).
- **S01 anatomy check (`safe-deploy-check`):** **`valid: true`**, `errors: []`, `warnings: []`.
- **Unit tests:** **6/6 passed** (`0.004s`).

## 4. Cách chạy kiểm tra

```bash
# 1. Chạy AST supply-chain audit + trigger metrics + live deploy_guard outcome eval + xuất báo cáo
python3 m2-skill/s03-skill-testing-and-safety/src/eval_s03.py evaluate --write-report

# 2. Thử trực tiếp deploy_guard.py với input độc hại (kỳ vọng allowed: false, exit code 1)
python3 m2-skill/s03-skill-testing-and-safety/safe-deploy-check/scripts/deploy_guard.py \
  --service billing-api --env "dev; rm -rf /" --tag latest

# 3. Chạy toàn bộ 6 unit tests
python3 -m unittest discover -s m2-skill/s03-skill-testing-and-safety/tests -v
```
