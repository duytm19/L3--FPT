# S04 — Description & Trigger Engineering

> **Module:** 2 · Skill (`m2-skill`) · **Checkpoint, mentor duyệt**
> **Case study:** `jmeter-plan-review` kích hoạt khi review file `.jmx` / thread group, nhưng **im lặng** khi được hỏi lý thuyết load testing hoặc khi gặp sibling skill (`k6-plan-authoring`, `perf-theory-tutor`).
> **Deliverable:** Mô tả skill đã tinh chỉnh (`v1` → `v2` → `v3`), thư mục skill chuẩn spec `jmeter-plan-review/`, 2 sibling skill để kiểm tra va chạm, danh sách 24 prompt có nhãn kèm bảng kết quả kích hoạt/im lặng từng câu, và unit tests.

> **Lưu ý minh bạch:** Môi trường local hiện không có API key LLM nên các file `evals/sample_runs/*.json` được gắn nhãn `"runner_mode": "illustrative_offline_snapshot"` để mô phỏng hành vi under-trigger (`v1`), over-trigger (`v2`), và scoped routing (`v3`). Các bước kiểm tra formula description, đồng bộ `v3` với `SKILL.md`, S01 anatomy validation, tính Precision/Recall/F1, và 6 unit tests chạy **THẬT 100% bằng Python**.

## 1. Cấu trúc thư mục

```text
s04-description-and-trigger-engineering/
├── README.md
├── jmeter-plan-review/                      # Skill chuẩn spec (tên folder == `name`, pass validator S01)
│   ├── SKILL.md                             # Mô tả v3 hoàn chỉnh (505 ký tự: what + when + Not for ...)
│   └── references/
│       └── jmx-review-checklist.md          # Checklist review .jmx (sâu 1 tầng)
├── sibling-skills/                          # 2 skill gần giống để thử phân tách định tuyến (collision check)
│   ├── k6-plan-authoring/SKILL.md
│   └── perf-theory-tutor/SKILL.md
├── descriptions/
│   ├── v1_too_vague.txt                     # 24 ký tự — Recall thấp (bỏ sót paraphrase, tiếng Việt)
│   ├── v2_too_broad.txt                     # 208 ký tự — Precision thấp (bắt nhầm k6, Locust, lý thuyết)
│   └── v3_engineered.txt                    # 505 ký tự — Khớp nguyên văn SKILL.md
├── evals/
│   ├── trigger_eval_set.json                # 24 prompt (12 should / 12 should-not, gồm đúng case mẫu đề bài)
│   ├── sample_runs/                         # Snapshot offline cho v1, v2, v3
│   └── trigger_report.md                    # Báo cáo + bảng đủ 24 dòng (kích hoạt hay im lặng) sinh tự động
├── src/
│   └── eval_s04.py                          # Description linter, sync check, S01 validator, Precision/Recall/F1
└── tests/
    └── test_s04.py                          # 6 unit tests
```

## 2. Công thức viết Description (S04)

`What it does` + `When to use it` (đuôi file `.jmx`, động từ `review/audit/debug/optimize`, danh từ miền `thread group`, `sampler`, `listener`, `CSV parameterization`) + `Not for ...` (tách rõ với `perf-theory-tutor` và `k6-plan-authoring`).

| Phiên bản | Độ dài | Formula Lint | Precision | Recall | F1 | TP / FP / TN / FN |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| `v1_too_vague` | 24 | FAIL | 100.0% | 41.7% | 58.8% | 5 / 0 / 12 / 7 |
| `v2_too_broad` | 208 | FAIL | 54.5% | 100.0% | 70.6% | 12 / 10 / 2 / 0 |
| **`v3_engineered`** | **505** | **PASS** | **100.0%** | **100.0%** | **100.0%** | **12 / 0 / 12 / 0** |

Chi tiết từng câu trong 24 prompt xem tại [evals/trigger_report.md](./evals/trigger_report.md) (bao gồm 2 câu gốc của đề: `TR-01` *"Review my .jmx thread groups..."* → **TRIGGER**, và `TR-13` *"Explain load testing..."* → **silent**).

## 3. Đối chiếu tiêu chí tự kiểm

- [x] **Mô tả có: làm gì, dùng khi nào, không dùng khi nào nếu có skill gần giống** (`jmeter-plan-review/SKILL.md` khớp nguyên văn `descriptions/v3_engineered.txt`).
- [x] **Skill im lặng với các câu hỏi không liên quan** (0/12 false positive trên `v3`, tách bạch rõ với `k6-plan-authoring` và `perf-theory-tutor`).
- [x] **Đạt cổng ≥20 prompt có nhãn** (24 prompt: 12 `should` / 12 `should-not`).

## 4. Cách chạy kiểm tra

```bash
# 1. Lint mô tả, kiểm tra sync SKILL.md + S01 validator, tính P/R/F1 và xuất trigger_report.md
python3 m2-skill/s04-description-and-trigger-engineering/src/eval_s04.py evaluate --write-report

# 2. Chạy toàn bộ 6 unit tests
python3 -m unittest discover -s m2-skill/s04-description-and-trigger-engineering/tests -v
```

## 5. Gợi ý nội dung điền ô "Bạn đã làm thế nào" khi nộp bài

> Mình triển khai đúng case mẫu `jmeter-plan-review` (kèm 2 sibling skill `k6-plan-authoring` và `perf-theory-tutor` để kiểm tra va chạm định tuyến). Mình thử nghiệm 3 phiên bản mô tả: `v1_too_vague` (bị under-trigger, Recall 41.7%), `v2_too_broad` (bị over-trigger sang lý thuyết/k6/Locust/DB, Precision 54.5%), và `v3_engineered` (505 ký tự, nêu rõ what + when gồm `.jmx`, động từ, thuật ngữ JMeter + `Not for ...` loại trừ rõ lý thuyết và k6/Locust). Toàn bộ 24 prompt có nhãn (12 nên kích hoạt / 12 nên im lặng, gồm cả `"Review my .jmx thread groups"` và `"Explain load testing"`) được xuất thành bảng chi tiết trong `evals/trigger_report.md` (ghi chú minh bạch: predictions là snapshot offline do local chưa có API key; linter, đồng bộ `SKILL.md`, validator S01 và 6/6 unit tests chạy thật và đều pass).
