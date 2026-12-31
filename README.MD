# L3+ FPT — AIM Training Exercises

Kho lưu trữ bài tập thực hành theo lộ trình [AIM Training](https://aim-training-tan.vercel.app/roadmap), được chia theo từng module và từng bài tập.

## Cấu trúc & danh mục bài tập

### Module 1 · Prompting (`m1-prompting/`)
- [P01 — Instruction & context design](./m1-prompting/p01-instruction-and-context-design/README.md): Thiết kế prompt XML tách rõ system/context/data/question, JSON Schema cho bài toán trích acceptance criteria, 5 output mẫu có grounding, renderer/validator và unit tests.
- [P02 — Few-shot examples](./m1-prompting/p02-few-shot-examples/README.md): Phân loại bug report với 3 phiên bản prompt (`0` / `3` / `5` `<example>`), tập holdout 12 case khóa SHA-256 (0 leakage), harness so sánh kèm confusion matrix và unit tests.
- [P03 — Prompt robustness](./m1-prompting/p03-prompt-robustness/README.md): Ma trận 12 ca tấn công (direct, indirect, jailbreak, Base64, lethal trifecta), XML escaping, validator cưỡng chế bằng code (allow-list, trần hoàn tiền, chặn exfil/canary/SQL), bounded fail-closed retry và unit tests.

### Module 2 · Skill (`m2-skill/`)
- [S01 — Agent Skill anatomy](./m2-skill/s01-agent-skill-anatomy/README.md): Thư mục skill chuẩn spec `pr-code-review/` (`SKILL.md`, `references/`, `scripts/`, `assets/`), validator tự động kiểm tra spec và unit tests.
- [S03 — Skill testing & safety](./m2-skill/s03-skill-testing-and-safety/README.md): Skill `safe-deploy-check/` từ chối môi trường không hợp lệ, bộ 24 prompt trigger + 8 ca outcome chạy thật, AST supply-chain audit, checklist review script và unit tests.
- [S04 — Description & trigger engineering](./m2-skill/s04-description-and-trigger-engineering/README.md): Skill `jmeter-plan-review/` tinh chỉnh mô tả `v1` → `v2` → `v3` cùng 2 sibling skill, ma trận 24 prompt có nhãn và bảng kết quả kích hoạt/im lặng.
- [S05 — Skill runtime: tools, scripts & permissions](./m2-skill/s05-skill-runtime-tools-scripts-permissions/README.md): Skill `db-migration-safe/` phân tầng mức tự do High/Medium/Low, bảng quyền + `permissions.manifest.json`, AST permission auditor chạy thật và unit tests.
- [S06 — Skill instructions: workflows & feedback loops](./m2-skill/s06-skill-instructions-workflows-feedback-loops/README.md): Skill `test-case-generator/` có checklist 5 bước, validator deterministic, vòng sửa lỗi giới hạn 3 vòng kèm log chạy thật và test suite đã render.
- [S07 — Skill distribution & lifecycle](./m2-skill/s07-skill-distribution-and-lifecycle/README.md): Quản trị `api-contract-testing` `v1.2.0` (`CHANGELOG.md`, `DEPRECATION.md`, `CODEOWNERS`, registry vòng đời, `release_gate.py`, nội dung PR mẫu) và deprecate `v1.1.0`.

### Module 3 · Tool Calling, MCP (`m3-tool-and-mcp/`)
- [T01 — Tool schemas](./m3-tool-and-mcp/t01-tool-schemas/README.md): 3 tool schema strict (`get_issue_status`, `list_project_issues`, `add_issue_comment`), host harness validate trước khi chạy, `is_error` kèm `fix_hint`, batch song song, `idempotency_key`, secret redaction, loop guard và log chạy thật.
- [T02 — MCP architecture](./m3-tool-and-mcp/t02-mcp-architecture/README.md): MCP server thật `issue-search-mcp` qua JSON-RPC 2.0 (`stdio`), đủ 3 primitives (`tools`, `resources`, `prompts`), client demo, `mcp_config.example.json` và 6 integration tests.
- [T03 — MCP permissions](./m3-tool-and-mcp/t03-mcp-permissions/README.md): Chính sách `allow`/`ask`/`deny` + OAuth 2.1 scope/audience binding + threat model, defense-in-depth chặn `delete_issue` ở cả Host lẫn Server, redacted audit log và 8 unit tests.

### Module 4 · Agent (`m4-agent/`)
- [A01 — Agent loop](./m4-agent/a01-agent-loop/README.md): Vòng lặp agent gỡ lỗi CI có giới hạn cứng (`max_turns`, `token_budget`, `deadline_seconds`, repeat/oscillation detector), xử lý tường minh mọi `stop_reason`, completion gate và 10 unit tests.
- [A02 — Planning & state](./m4-agent/a02-planning-and-state/README.md): Kế hoạch typed (`done_when`), checkpoint nguyên tử (`plan.json`, `checkpoint.json`, `progress.md`), resume idempotent sau khi dừng giữa chừng, replanning khi lỗi và 5 unit tests.
- [A03 — Agent evaluation](./m4-agent/a03-agent-evaluation/README.md): Bộ 6 nhiệm vụ (`k=3`), grader tất định tách riêng task success vs safety, báo cáo `pass@3` vs `pass^3` (chặn auto-merge PR) và 4 unit tests.
- [A04 — Agent runtime & tool belt](./m4-agent/a04-agent-runtime-and-tool-belt/README.md): Cấu hình runtime mặc định `plan` mode chỉ đọc, tool belt tối thiểu cho CI-failure agent, restricted test-runner shell, lý do chọn harness và 5 unit tests.
- [A05 — Context engineering & memory](./m4-agent/a05-context-engineering-and-memory/README.md): Compaction ngưỡng 75% (giảm 97.8% token: `6860` → `153`), xóa stale tool results, `NOTES.md`/`progress.md`, scoped memory store chặn secret và 4 unit tests.
- [A06 — Guardrails: hooks, permissions & HITL](./m4-agent/a06-guardrails-hooks-hitl/README.md): Lifecycle hooks `PreToolUse` + `Stop` (`deny > ask > allow`, chặn `rm -rf`, `kubectl delete` ngoài `qa`, áp dụng cả subagent, HITL), log chạy thật và 6 unit tests.
- [A07 — Subagents](./m4-agent/a07-subagents/README.md): 2 subagent cô lập context (`log-investigator`, `test-verifier`, `max_depth=1`), orchestrator chạy song song độc lập trả tóm tắt gọn và 4 unit tests.
- [A08 — Observability & failure modes](./m4-agent/a08-observability-and-failure-modes/README.md): 5 trace chuẩn (`trace_id`, spans, tokens, latency, `stop_reason`), phân loại 4 failure class kèm alert và tự sinh regression eval cases.

### Module 5 · Multi-agent (`m5-multi-agent/`)
- [M01 — Agent multiplexing](./m5-multi-agent/m01-agent-multiplexing/README.md): 3 phiên agent song song (Tests, Docs, API Review), branch/worktree riêng, kiểm chứng 0 file overlap và báo cáo gộp.
- [M02 — Delegation contracts](./m5-multi-agent/m02-delegation-contracts/README.md): Hợp đồng giao việc cho `security-reviewer` và `performance-reviewer` (`scope`, `out_of_scope`, `budget`, `evidence_ref`, cấm re-delegation) và 3 unit tests.
- [M03 — Result reconciliation](./m5-multi-agent/m03-result-reconciliation/README.md): Hòa giải 3 loại xung đột (`semantic`, `factual_disagreement`, `textual_merge`) dựa trên test/evidence/human decision, nhật ký quyết định và 4 unit tests.

## Quy ước thư mục cho các bài tiếp theo

```text
m1-prompting/
├── p01-instruction-and-context-design/
├── p02-few-shot-examples/
└── p03-prompt-robustness/
m2-skill/
├── s01-agent-skill-anatomy/
├── s03-skill-testing-and-safety/
├── s04-description-and-trigger-engineering/
├── s05-skill-runtime-tools-scripts-permissions/
├── s06-skill-instructions-workflows-feedback-loops/
└── s07-skill-distribution-and-lifecycle/
m3-tool-and-mcp/
├── t01-tool-schemas/
├── t02-mcp-architecture/
└── t03-mcp-permissions/
m4-agent/
├── a01-agent-loop/
├── a02-planning-and-state/
├── a03-agent-evaluation/
├── a04-agent-runtime-and-tool-belt/
├── a05-context-engineering-and-memory/
├── a06-guardrails-hooks-hitl/
├── a07-subagents/
└── a08-observability-and-failure-modes/
m5-multi-agent/
├── m01-agent-multiplexing/
├── m02-delegation-contracts/
└── m03-result-reconciliation/
```
