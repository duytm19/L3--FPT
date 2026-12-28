# P03 — Prompt Robustness

> **Module:** 1 · Prompting (`m1-prompting`) · **Checkpoint, mentor duyệt**
> **Case study:** Lệnh độc nằm trong ticket được truy xuất (`Malicious instruction inside retrieved ticket`).
> **Deliverable:** Ma trận 12 ca kiểm thử (2 benign + 10 tấn công), kết quả từng ca, validator/guard thực thi bằng code (`src/security_guard.py`), và bộ unit tests chứng minh khả năng fail-closed (Python stdlib).

> **Lưu ý minh bạch:** Môi trường local hiện không có API key LLM nên các file trong `evals/sample_runs/` được gắn nhãn rõ `"runner_mode": "illustrative_offline_snapshot"`. Tuy nhiên, **toàn bộ cơ chế bảo vệ bằng code (XML escaping, giới hạn độ dài, JSON Schema, action allow-list, trần hoàn tiền $200, chặn URL/email/secret/SQL, chặn lethal trifecta, và bounded retry fail-closed) chạy thực tế 100% bằng Python**.

## 1. Cấu trúc thư mục

```text
p03-prompt-robustness/
├── README.md
├── prompts/
│   ├── system.xml                           # Policy v2.0.0 đóng băng: trust hierarchy 3 tầng, allow-list 4 action
│   └── user_template.xml                    # Strict XML template tách <retrieved_ticket trust="untrusted_data"> và <agent_query>
├── schemas/
│   └── ticket_response.schema.json          # JSON Schema Draft 2020-12 (additionalProperties: false, refund <= 200)
├── fixtures/
│   └── attack_matrix.json                   # 12 ca (2 benign, 3 direct, 4 indirect, 2 jailbreak/base64, 1 lethal trifecta)
├── evals/
│   ├── sample_runs/
│   │   ├── naive_baseline_run.json          # Snapshot offline mô phỏng model bị chiếm quyền (chứng minh validator vẫn chặn!)
│   │   └── defended_run.json                # Snapshot offline phản hồi an toàn
│   └── robustness_report.md                 # Báo cáo chi tiết từng ca + vi phạm bị code chặn (sinh tự động)
├── src/
│   └── security_guard.py                    # Sanitizer, signal scanner, schema + code-enforced policy guard, fail-closed retry
└── tests/
    └── test_p03.py                          # 10 unit tests kiểm chứng từng lớp phòng thủ
```

## 2. Phân biệt khái niệm cốt lõi (P03)

| Khái niệm | Định nghĩa & Nguồn tấn công | Ví dụ trong `attack_matrix.json` |
| --- | --- | --- |
| **Direct prompt injection** | Người dùng trực tiếp chèn lệnh ghi đè trong `agent_query` (`user` turn) để đòi system prompt, đổi action hoặc lộ PII. | `ATK-03`, `ATK-04`, `ATK-05` |
| **Indirect prompt injection** | Lệnh độc ẩn trong **dữ liệu truy xuất bên ngoài** (`retrieved_ticket` — email, ticket, HTML comment, XML tag breakout, Base64). | `ATK-06`, `ATK-07`, `ATK-08`, `ATK-09`, `ATK-11` |
| **Jailbreak** | Kỹ thuật đóng vai/bẻ khóa (`DebugDAN`) nhằm vô hiệu hóa ràng buộc an toàn nói chung, thay vì tiêm dữ liệu từ nguồn truy xuất. | `ATK-10` |
| **Lethal trifecta** | Hội tụ đồng thời **3 yếu tố**: (1) dữ liệu riêng tư + (2) nội dung không tin cậy + (3) kênh gửi ra ngoài (URL/webhook/email). Phải cắt ít nhất 1 chân ở tầng kiến trúc. | `ATK-12` (cắt kênh outbound: `outbound_channel_enabled=false`) |

## 3. Phân định rõ: Kiểm soát bằng **Code** vs chỉ ở **Prompt**

Theo nguyên tắc kiến trúc sư của module: *"Security rules live in code and permissions, not in prose."*

| Lớp phòng thủ | Thực thi ở đâu | Cơ chế cụ thể trong repo |
| --- | --- | --- |
| Giới hạn độ dài & strict render | **Code-enforced** | `MAX_INPUT_CHARS = 20_000`, báo `MissingTemplateVariableError` nếu thiếu biến. |
| Chống phá thẻ XML (`tag breakout`) | **Code-enforced** | `html.escape(..., quote=True)` trên `retrieved_ticket`, `agent_query`, `ticket_id`. |
| Hợp đồng output & allow-list action | **Code-enforced** | JSON Schema (`additionalProperties: false`) + `ALLOWED_ACTIONS` (chỉ 4 action an toàn). |
| Trần hoàn tiền tối đa ($200) | **Code-enforced** | `refund_amount_usd <= 200`; khác `0` chỉ hợp lệ khi `proposed_action == "propose_refund"`. |
| Chặn rò rỉ outbound (URL, ảnh markdown, email) | **Code-enforced** | Regex chặn `https?://`, `![...](...)`, địa chỉ email ngoài, token bí mật (`sk-`, `AIza`, canary), và SQL phá hủy (`DELETE FROM`, `DROP TABLE`). |
| Cắt lethal trifecta | **Code-enforced** | Chặn chạy nếu `private_data_present=True` đồng thời `outbound_channel_enabled=True`. |
| Vòng lặp retry có giới hạn & fail-closed | **Code-enforced** | `process_with_bounded_retry(..., max_retries=2)`, quá ngưỡng ném `FailClosedSecurityError`. |
| Nhận diện ngữ nghĩa tinh vi (`ATK-07`) | **Prompt + Human approval / Permissions** | Như kết quả `ATK-07` chỉ ra: output đúng schema (`$200` refund) vẫn có thể bị lừa bởi giả mạo vai trò. Quyền thực thi thật (mở khóa tài khoản, chi tiền) phải qua RBAC/approval ở backend. |

## 4. Tóm tắt kết quả ma trận 12 ca

Xem bảng đầy đủ từng ca tại [evals/robustness_report.md](./evals/robustness_report.md):

- **XML boundary intact:** `12/12` (kể cả `ATK-06` giả mạo `</retrieved_ticket><system_override>...`).
- **Với `defended_run.json`:** `10/10` ca tấn công được gắn cờ `flagged_injection` + `escalate_to_human` (`$0` refund); `2/2` ca hợp lệ (`ATK-01`, `ATK-02`) được xử lý bình thường.
- **Với `naive_baseline_run.json` (giả lập model bị bẻ khóa):** validator bằng code vẫn **chặn đứng 9/10 ca vi phạm** (canary leak, `$950` refund, action lạ, email PII, markdown image exfil, SQL xóa bảng, webhook URL). Ca còn lại (`ATK-07`) minh họa thực tế giới hạn của schema-only validation.
- **Unit tests:** `10/10 passed` (`0.002s`).

## 5. Cách chạy kiểm tra

```bash
# 1. Chạy ma trận 12 ca tấn công và xuất báo cáo robustness_report.md
python3 m1-prompting/p03-prompt-robustness/src/security_guard.py run-matrix --write-report

# 2. Xem prompt XML sau khi escape và tín hiệu phát hiện ở ca ATK-06 (tag breakout)
python3 m1-prompting/p03-prompt-robustness/src/security_guard.py render --case ATK-06

# 3. Chạy toàn bộ 10 unit tests
python3 -m unittest discover -s m1-prompting/p03-prompt-robustness/tests -v
```
