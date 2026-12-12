# Báo cáo cá nhân · Day26 Release gate — NguyenDinhVuHai-2A202603820

> Mọi nhận định dưới đây đều dẫn trực tiếp từ kết quả chạy CLI, report JSON trong `submission/reports/`, audit log trong `release/audit_log.jsonl`, và trace trên Langfuse của MSSV `2A202603820`.

## 1. Thông tin

- **Họ tên:** Nguyễn Đình Vũ Hải
- **MSSV (trùng `student.yaml`):** `2A202603820`
- **Email:** `26ai.haindv@vinuni.edu.vn`
- **Link repository:** https://github.com/HaiVuuu/K5-Track2-DAY26-NguyenDinhVuHai-2A202603820-LLMOps-AgentOps-Release-Observability
- **Dataset version (in ra khi chạy `eval`):** `ds-61d2b6fcce` (dữ liệu thường), `ds-e3c55dd4cf` (dữ liệu cao điểm `--dataset peak`)
- **Hệ điều hành / Python:** Windows / Python 3.11.9

## 2. CP1 — Trace agent ADK

- **Trace Example 1 (span tool), Example 2 (tên/tag/metadata), Example 3 (span từng agent), Example 4 (score):**
  - Example 1 (`hello_agent`, tool `say_hello`): `trace_id = a3c8cc446151b7212103abc4348b1d1f` (ảnh `submission/evidence/cp1_ex1_tool.png`)
  - Example 2 (`hello-agent-request`, tags `google-adk`, `cookbook`, metadata `example=named-trace`): `trace_id = 1367a056016d4f6b3d540d1cc32d4299` (ảnh `submission/evidence/cp1_ex2_named.png`)
  - Example 3 (`research-pipeline`, 2 agent `researcher` → `writer`): `trace_id = 9efd1d1c47513aaaf8e5b1a3a0ffe194` (ảnh `submission/evidence/cp1_ex3_pipeline.png`)
  - Example 4 (`adk-request`, score `user-feedback = 1`, NUMERIC, `"The answer was helpful."`): `trace_id = a84aeb722c882af50fe18c0e8a0c88a3` (ảnh `submission/evidence/cp1_ex4_score.png`)
- **Vì sao Example 2 phải dùng `run_async()`:**
  - `Runner.run()` chạy vòng lặp đồng bộ bên trong một thread/event-loop riêng hoặc đóng gói context không truyền qua `contextvars` hiện tại của `propagate_attributes(...)` ở outer scope, khiến OpenTelemetry context (`trace_name`, `tags`, `metadata`) không gắn được vào các span con. Khi dùng `async for event in runner.run_async(...)` ngay trong khối `with propagate_attributes(...):`, coroutine thực thi trực tiếp trong cùng `asyncio` task và kế thừa nguyên vẹn `contextvars` của OpenTelemetry, nên các thuộc tính `trace_name="hello-agent-request"`, `tags=["google-adk", "cookbook"]` và `metadata={"example": "named-trace"}` đi vào đúng trace.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đăng ký trong `release/registry.json` với `version: 1`, nhãn `production`).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - Các trường nằm trong digest (`PINNED_FIELDS`): `model`, `params`, `prompt`, `tools`. Đây là 4 thành phần quyết định trực tiếp hành vi, chất lượng đầu ra, độ trễ và chi phí của trợ lý AI.
  - Các trường không nằm trong digest: `name`, `description`, `commit_message` và các metadata mô tả khác, vì thay đổi mô tả hoặc commit message không làm thay đổi hành vi suy luận của model.
- **Metric baseline v1** (từ `submission/reports/eval-v1-417e8368.json`, `n=20`, `coverage=100.0%`):
  - `score`: **71.7%** (`0.716667`) — `category_acc`: **85.0%**, `priority_acc`: **65.0%**, `escalate_acc`: **65.0%**
  - `json_valid_rate`: **95.0%** (`0.95`)
  - `tool_error_rate`: **0.0%** (`0.0`)
  - `p95_latency_ms`: **1084.5 ms**
  - `cost_per_item_usd`: **$0.000065** (`6.5e-05`)
- **Field yếu nhất và 2 trace minh họa:**
  - Hai field yếu nhất là `priority` (**65.0%**) và `escalate` (**65.0%**), do prompt của `v1.yaml` chỉ liệt kê giá trị hợp lệ (`P1/P2/P3`, `true/false`) mà chưa có tiêu chí phân loại cụ thể.
  - **Trace 1:** `T019` — `trace_id`: `a061d6899f0d5696f4a854c1458cdba3` (trong lần chạy baseline đầu tiên) — ticket màn hình 27 inch bị ướt và hỏng mạch trị giá 11.500.000đ, nhưng v1 dự đoán sai cả `priority: "P2"` và `escalate: false`.
  - **Trace 2:** `T033` — `trace_id`: `ea7eb9f4eb1cdb9b989112daf07f056d` (và `d2dcfd849f0806fd1865fd7dd4d7b768` ở lần chạy baseline khôi phục) — ticket điện thoại bị ướt và hỏng mạch trị giá 4.500.000đ, nhưng v1 dự đoán sai cả `priority: "P3"` và `escalate: false`.
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Nếu sửa một trường pinned trong `v1.yaml` sau khi đã đăng ký, `load_bundle` tính ra digest mới khác với `digest` lưu trong `release/registry.json`, và `run_release` sẽ từ chối chạy với thông báo lỗi digest không khớp (`Version trong registry là bất biến`). Điều này đúng vì version đã phát hành phải bất biến để đảm bảo khả năng tái lập và rollback về đúng cấu hình đã chạy.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh: `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10` (lưu tại `scratch/eval-v1-limit10.json`), sau đó `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate scratch/eval-v1-limit10.json` (log lưu tại `submission/evidence/cp3_gate_inconclusive.log`).
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE` (exit code `2`).
  - Lý do: `candidate thiếu mẫu: n=10 < 15` (`min_samples: 15` trong `release/policy.yaml`).
- **Lần thử với bundle `scratch/`:**
  - Tạo `scratch/v1-temp.yaml` (bản sao `v1.yaml` tăng `temperature` từ `0.2` lên `0.9`), chạy eval ra `submission/reports/eval-v1-temp-a20cae0b.json` (`score 63.3%`, `json_valid 95.0%`).
  - Lệnh: `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-a20cae0b.json` (log lưu tại `submission/evidence/cp3_gate_fail.log`).
  - Kết quả: `GATE (gate-v1): FAIL` (exit code `1`).
  - Check đạt: `json_valid_rate` (`0.9500 >= 0.95`), `tool_error_rate` (`0.0000 <= 0.05`), `p95_latency_ratio` (`1.0000 <= 1.3`), `cost_ratio` (`1.0000 <= 2.0`).
  - Check hỏng: `score_drop` (`0.0833 > 0.02`, điểm tụt 8.33% từ 71.7% xuống 63.3%).
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là đã có đủ bằng chứng (`n >= 15`, `judge_coverage >= 0.9`) và ít nhất một chỉ số chất lượng/chi phí/độ trễ vi phạm ngưỡng policy. `INCONCLUSIVE` nghĩa là chưa đủ dữ liệu hoặc chưa đủ độ phủ chấm điểm để kết luận an toàn. Không được coi `INCONCLUSIVE` là `PASS` vì làm vậy sẽ tạo lỗ hổng cho phép code lỗi lọt qua gate chỉ bằng cách giảm số mẫu test hoặc bỏ qua bước chấm điểm.
- **Vì sao `score_drop` so với baseline:**
  - So sánh tương đối với baseline (`baseline.score - candidate.score <= 0.02`) giúp bắt được trường hợp tụt chất lượng đáng kể dù điểm tuyệt đối vẫn có vẻ chấp nhận được, đồng thời tự thích nghi khi baseline tăng từ `v1` (71.7%) lên `v2` (76.7%).

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml` (`sha256:3926e05e1c87c7e8`):**
  - Nhắm vào điểm yếu `priority` (65.0%) và `escalate` (65.0%) ở CP2: bổ sung rubric phân loại rõ ràng cho `P1/P2/P3` và quy tắc `escalate`, đồng thời giảm `temperature` từ `0.2` xuống `0.0` (giữ nguyên model `logix-mini`).
- **Metric v1 → v2** (từ `submission/reports/rel-5fa6c25503-baseline.json` và `rel-5fa6c25503-candidate.json`):

| Metric | v1 | v2 |
|---|---|---|
| score | 71.7% (`0.7167`) | 76.7% (`0.7667`) |
| category / priority / escalate | 85.0% / 65.0% / 65.0% | 85.0% / 80.0% / 65.0% |
| p95 latency | 1084.5 ms | 1135.7 ms |
| cost / item | $0.000065 | $0.000084 |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Prompt dài hơn làm `cost/item` tăng từ `$0.000065` lên `$0.000084` (`cost_ratio = 1.2923`, vẫn thấp hơn nhiều so với ngưỡng `2.0`), và `p95_latency` tăng nhẹ lên `1135.7 ms` (`p95_latency_ratio = 1.0472`, dưới ngưỡng `1.3`). Đổi lại `priority_acc` tăng 15 điểm phần trăm (65.0% → 80.0%) và tổng `score` tăng 5.0% (`score_drop = -0.0500`).
- **Release `paused` và `promoted`:**
  - `PAUSED` (`--judge-timeout 0.3`): `release_id = rel-271032e0f4`, `judge_coverage = 0.65 < 0.9`, evidence: `submission/reports/rel-271032e0f4-{baseline,candidate,gate}.json`.
  - `PROMOTED`: `release_id = rel-5fa6c25503`, `GATE PASS`, production chuyển sang `v2`, evidence: `submission/reports/rel-5fa6c25503-{baseline,candidate,gate}.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/HaiVuuu/K5-Track2-DAY26-NguyenDinhVuHai-2A202603820-LLMOps-AgentOps-Release-Observability/pull/1 (ảnh `submission/evidence/cp4_pr_green.png`; ảnh trace v2 `submission/evidence/cp4_v1_vs_v2.png`)
- **So sánh trace v1 và v2 trên cùng một ticket:**
  - Ticket `T005`: v1 trace `2c42a01090097cdb89ba897a4212b5bd` (`priority: False`) → v2 trace `467bc758559563de676e642e264ff946` (`priority: True`).
  - Ticket `T033`: v1 trace `d2dcfd849f0806fd1865fd7dd4d7b768` (`priority: False`) → v2 trace `2c5e7a7979ef64de64dc5be3a5cdaea4` (`priority: True`).
  - Ticket `T039`: v1 trace `91d744c4e78af236206a2cbbd3fb1814` (`priority: False`) → v2 trace `46d55213979451a6bacd693af0842635` (`priority: True`).

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC, từ `release/audit_log.jsonl`):**
  - `2026-12-12T10:13:58+00:00` (`rel-2e02dbee74`): Chạy release cho `release/bundles/v3-hotfix.yaml` → gate **FAIL**, action **`blocked`**, production giữ nguyên `v2`.
  - `2026-12-12T10:14:26+00:00` (`rel-ecdf3d3b35`): Sales yêu cầu lên gấp → chạy release với `--override emergency-promotion-v1 --reason "Sales yeu cau hotfix gap cho su kien cuoi ngay" --ticket INC-2026-01` → action **`override-promoted`**, production chuyển sang `v3`.
  - Quan sát production sau override (`eval --label production` → `submission/reports/eval-v3-hotfix-bc5d9b89.json`): phát hiện regression nghiêm trọng (`score` tụt xuống 51.7%, `json_valid_rate` tụt xuống 85.0%).
  - `2026-12-12T10:23:14+00:00` (`rel-1d732d50df`): Chạy `rollback --to-version 2 --reason "Regression nghiem trong (score giam 25%, json_valid giam con 85%) do temperature=1.3" --ticket INC-2026-01` → action **`rolled-back`**, production khôi phục về `v2`.
- **Thay đổi trong hotfix (`diff` với `v2.yaml`):**
  - `release/bundles/v3-hotfix.yaml` (`sha256:bc5d9b89fa0fdb84`) thay đổi trường pinned `params`: tăng `temperature` từ `0.0` lên `1.3` (với commit message *"Tăng độ sáng tạo cho phần summary gửi khách"*).
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - Tăng `temperature` lên `1.3` làm model sinh token ngẫu nhiên cao, dẫn tới vừa gãy cú pháp JSON vừa phân loại sai hàng loạt.
  - **Biểu hiện trong trace (`eval-v3-hotfix-bc5d9b89.json`):**
    - `T011` (`trace_id`: `3e31184b0d9d7623cdbc04b1d671f558`): `json_valid: False` do thiếu dấu ngoặc kép mở ở `"priority": P2"`.
    - `T042` (`trace_id`: `b1275e9566c4de3eaa45945de754a7f6`): `json_valid: False` do thiếu dấu ngoặc kép ở `"priority": P3"` và gán sai `escalate: true`.
    - `T039` (`trace_id`: `10263c5d27ef43bb85ccf5599e4eaf2e`): `json_valid: True` nhưng phân loại sai từ `giao_tre` sang `hang_hong` và sai `priority`.
  - **Check gate hỏng (`rel-2e02dbee74-gate.json`):**
    - `json_valid_rate`: `0.8500 < 0.95` (FAIL)
    - `score_drop`: `0.2500 > 0.02` (FAIL — `score` tụt từ `76.7%` xuống `51.7%`)
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?**
  - Với bộ dữ liệu `2A202603820`, `json_valid_rate` tụt xuống `0.85 < 0.95` nên ngưỡng tuyệt đối `json_valid_rate_min` vẫn bắt được. Tuy nhiên, nếu xét riêng chất lượng phân loại (`score` tụt 25 điểm phần trăm từ `76.7%` xuống `51.7%`), một ngưỡng tuyệt đối đặt thấp (ví dụ 50%) sẽ bỏ lọt regression nghiêm trọng này; chỉ có `score_drop` tương đối so với baseline (`0.25 > 0.02`) mới bắt chắc chắn sự suy giảm chất lượng so với bản đang chạy.
- **Override:**
  - Sử dụng `emergency-promotion-v1` với `--reason "Sales yeu cau hotfix gap cho su kien cuoi ngay"` và `--ticket INC-2026-01`.
  - Override cần được kiểm soát bằng: giới hạn tên override trong `allowed_overrides`, bắt buộc có `reason` và `ticket` sự cố hợp lệ, yêu cầu phê duyệt 2 người (on-call + owner), tự động gắn cảnh báo theo dõi sau override và có thời hạn tự động rollback nếu metric production giảm.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2026-01`.
  - Thời gian thực hiện: tức thì (< 1 giây), chỉ cần `registry.json` đã lưu sẵn version `v2` bất biến và dời nhãn `production` từ `v3` về `v2`. Nhanh hơn rollback code vì không phải rebuild/redeploy container hay chạy lại CI/eval.
- **Phòng ngừa:**
  - Thêm check giới hạn khoảng giá trị an toàn cho `temperature` (ví dụ `<= 0.5` cho tác vụ xuất JSON có cấu trúc), bắt buộc PR phải pass `eval-gate` trên CI trước khi merge, và tự động cảnh báo/rollback khi `json_valid_rate` production giảm dưới 95%.
- **Link PR có check `eval-gate` đỏ:** https://github.com/HaiVuuu/K5-Track2-DAY26-NguyenDinhVuHai-2A202603820-LLMOps-AgentOps-Release-Observability/pull/2 (ảnh `submission/evidence/cp5_pr_red.png`; ảnh trace lỗi v3 `submission/evidence/cp5_v3_traces.png`)

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py`, `tests/test_my_canary.py`):**
  - 2 test tự viết kiểm tra: (1) `test_sticky_assignment_persists_across_percent_increase` đảm bảo session đã gán `"stable"` hay `"canary"` không bị đổi cohort khi tăng/giảm tỉ lệ canary (5% → 100% → 0%); (2) `test_abort_keeps_existing_canary_and_routes_new_to_stable` đảm bảo khi `abort()`, `canary_percent` về 0, session mới đi `"stable"`, còn các session canary đang mở giữ nguyên để drain và được trả về theo thứ tự tăng dần.
  - Vì sao hash ổn định theo `session_id` vẫn chưa đủ: nếu mỗi lượt tin nhắn lại tính `bucket(session_id) < canary_percent` theo tỉ lệ hiện tại thì khi tăng tỉ lệ từ 5% lên 25%, các session có `bucket` từ 5..24 đang dùng `stable` sẽ bị chuyển đột ngột sang `canary` giữa hội thoại. Cần lưu assignment một lần cho mỗi session.
- **B2 — Drift (`src/lab/drift.py`, `submission/evidence/b2_drift.log`):**
  - `PSI = 0.2569` → mức **`drift`** (`> 0.2`), do phân phối category mùa cao điểm thay đổi rõ rệt (`giao_tre` tăng từ 50.0% lên 57.5%, `hang_hong` giảm từ 20.0% xuống 5.0%, `hoan_tien` tăng từ 5.0% lên 10.0%).
  - Khi chạy `eval --label production --dataset peak` (`submission/reports/eval-v2-3926e05e.json`) với cùng bundle `v2`, `score` thay đổi từ **76.7%** (dữ liệu thường) thành **81.7%** (`cat 85.0%, pri 90.0%, esc 70.0%`), chứng minh metric production vẫn thay đổi theo phân phối đầu vào dù bundle không đổi.
  - Đề xuất ngưỡng cảnh báo: đặt hai mức `watch` (`0.1 <= PSI <= 0.2`) để theo dõi trên cửa sổ trượt đủ lớn (ví dụ tối thiểu 200–500 ticket hoặc theo ngày) và `drift` (`PSI > 0.2`) kéo dài liên tiếp 2 chu kỳ mới bật cảnh báo để tránh báo động giả do nhiễu mẫu nhỏ.

## 8. Khó khăn và cách xử lý

- **Lỗi 503 UNAVAILABLE ở CP1 (`2026-12-12 17:27 GMT+7`):** Khi chạy `python src/part1_adk_tracing.py`, `langfuse.auth_check()` thành công và Example 1–2 đã gửi trace, nhưng tới Example 3 (`research-pipeline`) thì Gemini API trả về `503 UNAVAILABLE: This model is currently experiencing high demand`. Đã thử đổi `GEMINI_MODEL` sang `gemini-3.5-flash-lite` (vẫn `503 UNAVAILABLE`), `gemini-2.5-flash` và `gemini-2.5-flash-lite` (`404 NOT_FOUND` do model cũ không còn mở cho tài khoản mới). Log đã được lưu tại `submission/evidence/cp1_gemini_503.log` (đã che key) theo mục "Lỗi kỹ thuật" trong `RULES.md`.
- **Ghi đè report khi chạy `--limit 10` ở CP3:** Khi chạy `eval --bundle release/bundles/v1.yaml --limit 10`, CLI ghi đè lên file `submission/reports/eval-v1-417e8368.json` cùng tên của `v1`. Đã xử lý bằng cách sao lưu bản `n=10` sang `scratch/eval-v1-limit10.json` và chạy lại `eval --label production` để khôi phục report baseline `n=20` đầy đủ.

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - C1: 10/10 (đã chạy hết 4 Example, `Scored trace_id: a84aeb722c882af50fe18c0e8a0c88a3`, đủ 4 ảnh trace).
  - C2: 15/15 (đủ test digest, report v1, ảnh `cp2_v1_filter.png` và `cp2_v1_traces.png`, 2 trace id).
  - C3: 25/25 (đã có `decide`, 2 log `gate`, giải thích đầy đủ).
  - C4: 20/20 (đủ `v2.yaml`, audit `paused` + `promoted`, PR #1 check xanh `cp4_pr_green.png`, ảnh trace `cp4_v1_vs_v2.png`).
  - C5: 20/20 (đủ audit `blocked`, `override-promoted`, `rolled-back`, PR #2 check đỏ `cp5_pr_red.png`, ảnh trace `cp5_v3_traces.png`, báo cáo sự cố).
  - C6: 10/10 (đủ file, báo cáo chi tiết dẫn số liệu/trace id).
  - Bonus B1 + B2: 10/10.
- **Điều học được nhiều nhất:** Cách đóng gói toàn bộ cấu hình quyết định hành vi LLM thành release unit bất biến có digest, kết hợp eval gate dựa trên độ sụt giảm tương đối so với baseline (`score_drop`) và quy trình rollback tức thì bằng dời nhãn `production`.

## 10. Tài liệu tham khảo

- Tài liệu đã dùng: `README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`, `SUBMISSION.md`, Langfuse Python SDK & OpenInference Google ADK docs.
- Công cụ AI đã dùng: Trợ lý AI hỗ trợ hoàn thiện code TODO (`bundle.py`, `gate.py`, `release.py`, `canary.py`, `drift.py`, `part1_adk_tracing.py`), chạy kiểm thử các checkpoint và tổng hợp số liệu báo cáo từ log/JSON.
