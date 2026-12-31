# M01 — Agent Multiplexing

> **Module:** 5 · Multi-agent (`m5-multi-agent`)
> **Case study:** Chạy **3 phiên agent song song** tách biệt cho **Tests**, **Docs**, và **API Review** trên cùng `Orders API` — **0 file trùng lặp**, mỗi phiên một branch/worktree riêng.
> **Deliverable:** Manifest phiên song song (`config/sessions.manifest.json`), 3 output rời nhau (`outputs/tests/`, `outputs/docs/`, `outputs/reviews/`), kiểm chứng gộp ([logs/merge_verification.md](./logs/merge_verification.md)), và 3 unit tests.

## 1. Phân chia 3 phiên song song (0 overlap)

| Session | Branch | Worktree | File sở hữu (rời nhau) |
| --- | --- | --- | --- |
| `session-a-tests` | `feat/m5-m01-session-a-tests` | `../wt-m01-tests` | `outputs/tests/orders_api_test_cases.json` |
| `session-b-docs` | `feat/m5-m01-session-b-docs` | `../wt-m01-docs` | `outputs/docs/orders_api.md` |
| `session-c-review` | `feat/m5-m01-session-c-review` | `../wt-m01-review` | `outputs/reviews/orders_api_review.md` |

## 2. Lệnh tạo 3 git worktree thật (nếu muốn demo branch riêng)

```bash
git worktree add ../wt-m01-tests -b feat/m5-m01-session-a-tests
git worktree add ../wt-m01-docs -b feat/m5-m01-session-b-docs
git worktree add ../wt-m01-review -b feat/m5-m01-session-c-review
```

## 3. Cách chạy kiểm tra

```bash
python3 m5-multi-agent/m01-agent-multiplexing/src/verify_multiplexing.py
python3 -m unittest discover -s m5-multi-agent/m01-agent-multiplexing/tests -v
```
