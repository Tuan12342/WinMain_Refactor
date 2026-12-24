# Review code Phase 8: kế hoạch bảo trì và sinh phiếu

**Điểm 8,1/10. 0 critical, 7 important, 6 minor.** Đạt ngưỡng merge của rubric (≥ 7, không tiêu chí critical nào < 6), nhưng nên sửa I1 đến I5 trước khi đóng phase: cả năm đều làm thiếu, thừa hoặc sai máy của phiếu.

## Phạm vi

- Khoảng: `HEAD` (dd19b86) tới cây làm việc, gồm file chưa theo dõi. `plans/` bỏ qua theo yêu cầu.
- Độ phủ: 124 đường dẫn đổi = 123 đã đọc + 1 bỏ qua.
- Bỏ qua: `apps/planning/migrations/0001_initial.py` (file sinh tự động, 1.304 dòng; chỉ xem danh sách bảng và ràng buộc).
- Không chạy: pytest, ruff, mypy, container. Không đo hiệu năng.
- Đã chạy: `schedule.py` thật, tách riêng, Django thay bằng bản giả tối thiểu, để kiểm I1, I3, I4. Các phát hiện khác dựa trên đọc và lần theo code.

## Thay đổi hành vi

- Trang chủ: trước là hàm không có dữ liệu, nay `HomeView` khai `Scope.SITE` và hiện cảnh báo sinh phiếu cho Quản trị, Quản lý bảo trì (`apps/core/views.py:17`).
- `run_scheduler`: trước không làm gì, nay sinh phiếu thật. Công tắc `generation_enabled` mặc định bật (`apps/core/models.py:66`).
- Nhập lần đọc và ghi sự kiện: nay có thể sinh phiếu trong cùng transaction (`apps/meters/services.py:80`, `apps/assets/line_forms.py:30`).
- Quản lý bảo trì: nay xoá được phiếu chưa hoàn thành (`apps/workorders/removal.py:32`).
- Xoá tài sản có kế hoạch, xoá thông số có luật: nay bị chặn (`apps/assets/services.py:187`, `apps/meters/services.py:198`).

## Important

### I1. Một luật nhập số quá lớn làm dừng việc sinh phiếu của mọi Site
- `apps/planning/generation.py:83`, `apps/planning/schedule.py:93,102`, `apps/planning/rule_models.py:96-104`
- `due_to_generate` ở vòng lặp nằm ngoài `try` của `_run_one`. Form nhận tần suất tới 1000 và số kỳ sinh trước tới 60 với mọi đơn vị, nên phép lùi kỳ có thể ra năm âm.
- Kịch bản: tần suất 365, để nhầm đơn vị "Năm", sinh trước 7 kỳ. Duyệt vẫn chạy bình thường và ra 1 phiếu. Lượt sau ném lỗi.
- **Đã chạy**: lượt hai báo `ValueError: year -164 is out of range`.
- Hậu quả: các luật có id lớn hơn không được xét, `retry_failed` không chạy, không ghi heartbeat, lặp lại mỗi 10 phút. Cảnh báo ở trang chủ bảo khởi động lại container, làm vậy không hết. "Sinh lịch ngay bây giờ" và trang duyệt lại của kế hoạch đó trả 500.
- Không xếp critical vì cần tổ hợp số hiếm gặp (tần suất năm × (số kỳ trước − 1) từ khoảng 2026) và có cảnh báo sau 25 phút.
- Sửa: đưa cả phép tính ở vòng lặp vào `try`, ghi `failed` cho luật đó. Thêm kiểm ở `TimeRuleForm.clean`: tần suất × số kỳ trước không quá một mức, ví dụ 10 năm.

### I2. Đổi tài sản của thông số làm kế hoạch đã duyệt sinh phiếu cho máy khác
- `apps/meters/services.py:171-190`, `apps/planning/rule_models.py:234-237`
- Tài sản của phiếu là `rule.meter.asset`. `update_meter` cho đổi tài sản và đơn vị tính khi chưa có lần đọc, không xét luật đang trỏ tới, không gỡ duyệt.
- Kịch bản: kế hoạch đã duyệt có luật "Độ rung > 8" trên thông số mới lập của máy A. Nhân viên tài sản, không có `plan_create`, đổi thông số sang máy B. Lần đọc đầu tiên vượt 8 sinh phiếu cho máy B. Trái quy tắc 25 (đổi tài sản phải duyệt lại). Đổi đơn vị tính cũng làm ngưỡng mang nghĩa khác.
- Phiên bản kế hoạch không đổi, nên người đang xem trước để duyệt cũng không biết.
- Sửa: khi `moved or recounted` và `current.rules.exists()` thì từ chối, giống `delete_meter`.

### I3. Duyệt lại làm mất kỳ của các luật không hề sửa
- `apps/planning/approval.py:84-85`, `apps/planning/schedule.py:129-133`
- `approve_plan` tính lại `next_due` cho mọi luật đang bật, và bỏ mọi kỳ trước hiện tại.
- Kịch bản: kế hoạch có luật tháng A và luật năm B, kỳ của B là 10/01/2027. Ngày 09/01 có người sửa A nên kế hoạch mất duyệt; 11/01 Quản lý duyệt lại. B nhảy sang 10/01/2028.
- **Đã chạy**: `restart` trả 10/01/2028; nếu không mất duyệt thì B sinh phiếu cho 10/01/2027.
- Trang xem trước chỉ ghi "Chưa sinh" và kỳ 2028, không nói có kỳ bị bỏ. Nhật ký cũng không có dòng nào.
- Code làm đúng câu chữ spec ("không trước hiện tại"), nhưng câu đó viết cho luật đổi lịch. Cần bạn chốt.
- Sửa: chỉ tính lại luật có ô lịch đổi từ lần duyệt trước; luật khác giữ `next_due` để sinh 1 phiếu cho kỳ gần nhất như quy tắc 2. Tối thiểu: xem trước phải ghi số kỳ bị bỏ.

### I4. Nhập nhầm một lần thì lịch đứng im rất lâu, sửa lại cũng không hết
Hai đường, cùng nguyên nhân: mốc đã đẩy tới không bao giờ lùi khi dữ liệu gốc được sửa.

- **Luật `mỗi`**: `apps/planning/triggers.py:82-84`, `apps/planning/services.py:83-86`, `apps/meters/services.py:86,104`. Luật 250 giờ, đồng hồ đang 9.990, gõ nhầm 99.999. Sinh phiếu và mốc kế tiếp thành khoảng 100.000. Sửa hoặc xoá lần đọc, rồi huỷ hay xoá phiếu, mốc vẫn thế. Máy chạy thêm 90.000 giờ mới có phiếu. Sửa tần số cũng không cứu được khi phiếu chỉ bị huỷ, vì `first_milestone` lấy `meter_at_generation` của phiếu đó.
- **Luật thời gian**: `apps/planning/schedule.py:132-133`. Gõ mốc 24/12/2027 thay vì 2026, duyệt thì sinh ngay phiếu cho 2027. Xoá phiếu, sửa mốc về 28/12/2026, duyệt lại. **Đã chạy**: kỳ kế tiếp là 27/12/2027, trống một năm.
- Người dùng chỉ thoát được bằng cách xoá luật rồi lập lại, và không có chỗ nào nói điều đó.
- Sửa: khi xoá hoặc huỷ phiếu mới nhất của luật, và khi sửa hoặc xoá lần đọc đã sinh ra nó, tính lại `next_value` hoặc `last_scheduled_for` từ các phiếu còn hiệu lực trước đó.

### I5. Sửa luật `mỗi` có "cảnh báo trước" thì sinh trùng phiếu của mốc vừa làm
- `apps/planning/services.py:83-86`
- Kịch bản: bắt đầu 100, tần số 100, cảnh báo trước 10. Đọc 92 thì sinh phiếu cho mốc 100, mốc kế tiếp thành 200. Đóng phiếu, đổi tần số thành 50, duyệt lại. `used` = 92 < 100 nên mốc trở lại 100; đọc 95 sinh phiếu thứ hai cho cùng mốc 100.
- Tương tự với `used` = 192: mốc 200 được dùng lại.
- Luật `mỗi` lịch động cũng sai sau khi sửa: mốc quay về lưới của giá trị bắt đầu, không tính từ lúc làm xong.
- `test_new_start_value_resumes_after_the_last_order` chỉ thử với cảnh báo trước bằng 0.
- Sửa: lưu mốc đã dùng trên luật hoặc phiếu rồi tính từ mốc đó, thay vì từ giá trị đọc. Luật động thì dùng `meter_when_done` + tần số.

### I6. Lộ tên thông số và mã phiếu của Site khác
- `apps/planning/rule_models.py:240-245`, `templates/planning/rules.html:13`, `templates/planning/approve.html:22,30`
- Luật thông số trỏ sang tài sản Site khác được che ở cột Tài sản (`detail_context.py:106`), nhưng cột Điều kiện ngay bên cạnh vẫn in tên thông số, ngưỡng, đơn vị. Trang duyệt không che gì.
- Nhật ký thay đổi của kế hoạch cũng có câu này (`services.py:54-56`); `redact_log` chỉ che `asset` và `project`.
- Trang duyệt không có cột Tài sản, nên người duyệt chỉ thuộc Site A không biết mình đang cho sinh phiếu ở Site B.
- Mã phiếu: `log.html` che phiếu không xem được, nhưng danh sách và Excel của nhật ký vẫn có cột mã (`list_definitions.py:77`), và lý do có câu "Phiếu … của luật này chưa đóng" (`triggers.py:70`).
- Gặp khi người thuộc hai Site lập luật, hoặc tài sản của kế hoạch chuyển Site.
- `test_rule_on_foreign_asset_is_hidden` tạo đúng tình huống này nhưng chỉ tìm tên tài sản, không tìm "Độ rung".
- Sửa: dựng câu điều kiện theo người xem, dùng chung cho hai trang; thêm cột Tài sản ở trang duyệt; che dòng `rules` trong `redact_log` khi không chắc.

### I7. Sau khi duyệt lại, luật động tính sai với phiếu bị huỷ hoặc bị xoá
- `apps/planning/approval.py:56-59`, so với `apps/workorders/transitions.py:99` và `apps/workorders/removal.py:44`
- Quy tắc: phiếu huỷ hoặc xoá thì tính từ lúc huỷ, xoá. `order_finished` làm đúng, nhưng `restarted` tính lại bằng `actual_end` hoặc `updated_at` của phiếu cuối còn lại.
- Huỷ: phiếu tuần có kết thúc thực tế 04/12, huỷ ngày 20/12, kỳ kế tiếp đúng là 27/12. Huỷ duyệt rồi duyệt lại ngày 21/12 thì thành hôm nay, sinh phiếu ngay.
- Xoá: phiếu mới nhất bị xoá thì `restarted` lấy phiếu trước đó, cũng sinh ngay.
- Phiếu huỷ không có ngày thực tế: sửa ghi chú về sau làm `updated_at` đổi, lịch trôi theo.
- `tests/planning/test_approval.py:142` đang khẳng định hành vi sai này (huỷ phiếu nhưng tính từ `actual_end`).
- Sửa: luật động không đổi lịch thì giữ `next_due` đã có. Cách sửa của I3 giải quyết luôn phần lớn.

## Minor

### M1. Sửa luật có thể ghi đè `next_due` vừa tính
- `apps/planning/rule_views.py:96-103`, `apps/planning/follow_ups.py:23-32`
- `transitions.apply` khoá phiếu rồi khoá luật, không giữ khoá cây hay kế hoạch. Trang sửa luật đọc luật không khoá dòng, rồi `form.save()` ghi mọi cột, gồm `next_due`, `next_value`. Đóng phiếu đúng khoảng giữa thì mất kỳ mới. Nếu giá trị cũ là trống (kỳ sau từng vượt hạn), luật động dừng âm thầm. Khoảng hở chỉ vài chục mili giây.
- Sửa: `select_for_update` dòng luật ngay sau `lock_plan`, trước khi đọc.

### M2. Chữ trên giao diện chưa đúng
- `detail_context.py:103`: hiện "Khi duyệt" cho luật chưa từng sinh, kể cả khi kế hoạch đã duyệt mà luật hết hạn hoặc công tắc đang tắt.
- `rule_form.html:20`: nói chỉ sửa khối "Khi nào sinh phiếu" mới mất duyệt. "Đang bật" và "sinh phiếu với trạng thái Mở" nằm ở khối trên nhưng cũng làm mất duyệt (`rule_models.py:74-84`).

### M3. Truy vấn lặp ở trang duyệt
- `approve_view.py:43` với `approval.py:62-63`: không `select_related`, nên mỗi luật thông số thêm 2 truy vấn, mỗi luật sự kiện thêm 1. `rule_tables` đã làm đúng.

### M4. Test không thể đỏ
- `test_plan_pages.py:141`, `test_rule_pages.py:136`: `assert ….status_code` luôn đúng; cần so với số cụ thể.
- `test_approval.py:198`: `timezone.now() >= rule.updated_at` luôn đúng.
- `test_removal.py:29`: `RepairRequest` chưa từng được tạo trong test, nên không kiểm gì.

### M5. Xoá phiếu có yêu cầu gốc chưa có test
- `apps/repair_requests/services.py:141`: không test nào gọi tới nhánh đưa yêu cầu về Mới (quy tắc 22). Việc xoá dòng dừng máy đã vô hiệu (`removal.py:46`) cũng vậy.

### M6. Code thừa
- `rule_models.py:150-153`: `TimeRule.upcoming` không nơi nào dùng.

## Đã kiểm, không thấy lỗi

- Quyền GET và POST của mọi trang kế hoạch, luật, vật tư, duyệt, nhật ký, xoá phiếu.
- Sửa luật từ bản cũ (`merged_form`): so với bản đang khoá, nên vẫn gỡ duyệt đúng. Kiểm phiên bản khi duyệt đúng, trừ I2.
- Vật tư, công việc riêng của luật không gỡ duyệt: đúng danh sách của KB-08.
- Savepoint từng luật, lần đọc và sự kiện vẫn còn khi luật lỗi, ràng buộc duy nhất, chạy song song.
- Khoá: không tìm thấy vòng khoá chéo.
- File dùng chung: `delete_chatter` chỉ trả file không còn ai trỏ tới; hiện không có chỗ xoá từng file đính kèm.
- Xoá tài sản chỉ được luật trỏ tới: `ProtectedError` đã được bắt.

## Khoảng trống test

| Phần | Cần | Ưu tiên |
|---|---|---|
| `generation.py`, luật ném lỗi lúc tính kỳ | luật khác vẫn sinh, có `failed` | Cao |
| `meters/services.update_meter` khi có luật | bị từ chối hoặc gỡ duyệt | Cao |
| Duyệt lại khi luật khác vừa tới kỳ | không mất kỳ | Cao |
| `first_milestone` với cảnh báo trước > 0 và luật động | không sinh trùng | Cao |
| Sửa lần đọc gõ nhầm của luật `mỗi` | mốc lùi lại | Cao |
| Xoá phiếu có yêu cầu gốc | yêu cầu về Mới | Trung bình |

## Để ngoài, không tính điểm

- Sửa lần đọc làm giá trị vượt ngưỡng không sinh phiếu: chủ ý, có ghi trong `update_reading`.
- Nhập CSV không báo phiếu vừa sinh: spec không yêu cầu; phiếu vẫn có trong danh sách.
- Hiệu năng nhập 1.000 lần đọc: chưa đo lại, phase file yêu cầu đo.

## Chấm điểm

| Tiêu chí | Điểm | Căn cứ |
|---|---|---|
| Đúng đắn (25%) | 7 | I1 đến I5, I7; phần lõi và chống trùng đúng |
| Bảo mật (25%) | 8 | I2, I6; quyền các trang đủ |
| Dễ bảo trì (20%) | 9 | Tách module rõ, tên và chú thích tốt |
| Hiệu năng (15%) | 8,5 | M3; nhập CSV chưa đo |
| Test (10%) | 8 | Đủ Success Criteria, thiếu các ca trên |
| Phong cách (5%) | 9,5 | Nhất quán |
| **Tổng** | **8,1** | **Đạt, 0 critical** |

## Câu hỏi cần chốt

1. I3: luật không đổi lịch mà lỡ kỳ trong lúc kế hoạch chờ duyệt lại, có sinh 1 phiếu cho kỳ đó không? Tôi đề nghị có.
2. Tài sản đã "Ngừng sử dụng" vẫn được sinh phiếu theo kế hoạch, không cảnh báo. Có cần chặn hoặc nhắc không?

`mark-evidence.cjs` chưa chạy vì yêu cầu chỉ cho ghi file báo cáo này; cần chạy riêng trước khi commit.

---

# Vòng 2: review các chỗ đã sửa

**Điểm 8,6/10. 0 critical, 2 important, 3 minor mới.** Đạt. 12/13 phát hiện đã đóng, I4 còn một phần. Nên sửa N1, N2 trước khi đóng phase.

Phạm vi: chỉ các file sửa cho 13 phát hiện. Không chạy pytest, container. N2 đã kiểm bằng cách chạy `schedule.py` tách riêng; phần còn lại là lần theo code.

## Trạng thái 13 phát hiện

| Mã | Kết quả |
|---|---|
| I1 | Đóng. Phép tính nằm trong `try` (`generation.py:90`); form chặn năm và độ dài kỳ (`rule_forms.py:109-124`) |
| I2 | Đóng. `meters/services.py:185` từ chối khi thông số có luật |
| I3 | Đóng. Duyệt lại không đụng `next_due`; xem trước hiện kỳ sẽ sinh và số kỳ bỏ qua |
| I4 | **Một phần.** Luật `mỗi`: đóng. Luật thời gian: còn N2 |
| I5 | Đóng. `counted_from` ghi mốc đã dùng (`triggers.py:84`) |
| I6 | Đóng theo quyết định. Tên thông số không còn ở bảng luật, trang duyệt, nhật ký; mã phiếu giữ nguyên |
| I7 | Đóng. `finished_at` ghi đúng lúc huỷ, xoá |
| M1 | Đóng. `rule_views.py:99` khoá dòng luật trước khi đọc |
| M2 đến M6 | Đóng |

## Important

### N1. Đổi thông số của luật rồi vẫn lấy số của thông số cũ
- `apps/planning/follow_ups.py:45-57` và `60-72`
- `reset_milestone` đếm lại từ đầu khi đổi thông số, nhưng hai đường sau không kiểm phiếu hoặc lần đọc có thuộc thông số hiện tại không.
- **Sửa lần đọc cũ**: luật `mỗi` 100 sinh phiếu ở lần đọc 9.000 của thông số A. Đổi luật sang B, bắt đầu 100, duyệt lại. Có người sửa lần đọc 9.000 của A, chỉ sửa ghi chú cũng vậy. `counted_from` thành 9.000, mốc của B thành 9.100.
- **Đóng phiếu cũ**: luật động, phiếu của A còn mở khi đổi sang B. Đóng phiếu với "thông số khi thực hiện" 9.130 thì mốc của B thành 9.230.
- Cả hai làm luật trên B im cho tới 9.100 hoặc 9.230, trên kế hoạch đã duyệt, không có dấu vết trong nhật ký.
- Sửa: `rules_fired_by` lọc thêm `meter=reading.meter_id`. `_restart_meter_rule` bỏ qua khi `order.source_reading` thuộc thông số khác; lần đọc có thể đã bị xoá nên chắc hơn là lưu thông số lúc sinh phiếu.

### N2. Sửa ngày gõ nhầm vẫn có thể làm luật im một năm
- `apps/planning/milestones.py:32-42`, `apps/planning/follow_ups.py:35-37`
- Kỳ sinh nhầm chỉ được bỏ khi ô sửa là `anchor_at` **và** phiếu nhầm đã xoá hoặc huỷ từ trước.
- **Sửa ngày trước, xoá phiếu sau** (thứ tự tự nhiên): mốc 24/12/2027 sửa thành 28/12/2026 lúc phiếu nhầm còn mở. **Đã chạy**: kỳ kế tiếp 27/12/2027. Xoá phiếu sau đó chỉ ghi `finished_at`, không tính lại.
- **Nhầm đơn vị**: "1 năm, sinh trước 1 kỳ" thay vì tuần. Lượt sau sinh phiếu cho 24/12/2027. Xoá phiếu, đổi sang tuần. `anchor_at` không đổi nên kỳ cũ vẫn giữ chỗ. **Đã chạy**: kỳ kế tiếp 30/12/2027.
- `test_wrong_start_date_can_be_corrected` chỉ thử thứ tự xoá trước, sửa sau.
- Sửa: khi đổi bất kỳ ô nào trong `TIMING`, bỏ qua kỳ đã sinh nằm xa hơn hiện tại quá (số kỳ trước + 1) kỳ theo lịch mới, dù phiếu còn hay đã xoá.

## Minor

- **N3.** `milestones.py:35-39`: luật chỉ có phiếu đã huỷ hoặc xoá mà đổi `anchor_at`, dù chỉ một giờ, thì được coi như chưa từng sinh và sinh ngay khi duyệt. Với luật động, việc này bỏ qua quy tắc "tính từ lúc huỷ". Xem trước có hiện. Nên chỉ xoá trạng thái khi kỳ cũ nằm trong tương lai; cách sửa N2 bao luôn ca này.
- **N4.** `meters/services.py:98`: `reading_corrected` chạy cả khi chỉ sửa ghi chú hoặc ngày đọc. Ví dụ tần số 100, cảnh báo trước 10, đọc 295: mốc đang là 300, sửa ghi chú thì thành 400. Chỉ nên gọi khi giá trị đổi.
- **N5.** Giả định 32 về tài sản ngừng sử dụng chưa có trong `reference-rules.md`: mục 6 hiện dừng ở số 27.

## Đã lần theo, không thấy lỗi

- **Khoá**: `update_reading`, `delete_reading` giữ khoá cây (qua `lock_meter`) → thông số → luật. `transitions.apply` giữ phiếu → luật, không xin khoá cây sau đó. Sửa luật giữ cây → kế hoạch → luật, không khoá phiếu. Không có vòng.
- **Sửa khi phiếu còn mở**: luật động vẫn chờ, đóng phiếu thì tính lại.
- **Động ↔ tĩnh của luật thời gian**: có `finished_at` cho cả hai loại nên tính đúng.
- **Tắt rồi bật**: tính từ hiện tại, không sinh bù, phải duyệt lại.
- **Sửa trước lần duyệt đầu**: giữ nguyên trạng thái chưa từng sinh.
- **Sửa lần đọc cũ khi đã có phiếu mới hơn**: mốc không đổi.
- **Vượt duyệt**: không còn đường nào đổi điều kiện hay máy của phiếu mà không gỡ duyệt. N1 đổi mốc kế tiếp, không đổi điều kiện.

## Chấm điểm vòng 2

| Tiêu chí | Điểm |
|---|---|
| Đúng đắn | 7,5 |
| Bảo mật | 9 |
| Dễ bảo trì | 9 |
| Hiệu năng | 9 |
| Test | 8,5 |
| Phong cách | 9,5 |
| **Tổng** | **8,6, đạt, 0 critical** |

Test cần thêm: đổi thông số rồi sửa lần đọc cũ và đóng phiếu cũ (N1); sửa ngày trước khi xoá phiếu, sửa đơn vị sau khi sinh nhầm (N2).

`mark-evidence.cjs` vẫn chưa chạy.

---

# Vòng 3: review các chỗ sửa N1 đến N5

**Điểm 8,7/10. 0 critical, 2 important, 1 minor.** Đạt. N1, N3, N4, N5 đã đóng; N2 còn một ca. P1 có từ vòng 2 mà tôi bỏ sót, không phải do lần sửa này.

Không chạy pytest, container. P2 đã kiểm bằng cách chạy `schedule.py` tách riêng; phần còn lại là lần theo code.

| Mã | Kết quả |
|---|---|
| N1 | Đóng. `source_meter` và bộ lọc theo thông số chặn cả hai đường |
| N2 | **Một phần.** Sai đơn vị và sai quá một kỳ: đóng. Còn P2 |
| N3 | Đóng. Kỳ đã qua vẫn giữ chỗ dù phiếu bị huỷ |
| N4 | Đóng. Chỉ tính lại khi giá trị đổi |
| N5 | Đóng. Mục 28 đến 32 đã có |

## Important

### P1. Luật thông số động vẫn đứng im khi huỷ phiếu trước rồi mới sửa lần đọc
- `apps/planning/follow_ups.py:57-61` và `74-77`
- Luật `mỗi` 250, lịch động. Gõ nhầm 99.999 thay vì 9.999, sinh phiếu. Người dùng **huỷ** phiếu: không có "thông số khi thực hiện" nên lấy `last_value` = 99.999, mốc thành 100.249. Sau đó sửa lần đọc về 9.999: phiếu đã ở trạng thái 8 nên `rules_fired_by` bỏ qua luật. Mốc giữ 100.249, luật im.
- Cùng lỗi khi lần đọc gõ nhầm không phải lần sinh phiếu: phiếu đang mở, gõ nhầm (nhật ký ghi "không sinh"), đóng phiếu, rồi sửa lần đọc.
- Test gõ nhầm chỉ dùng luật tĩnh, và xoá chứ không huỷ phiếu.
- Sửa: khi sửa hoặc xoá lần đọc, với mọi luật `mỗi` động của thông số đó có `counted_from` bằng giá trị cũ, tính lại từ giá trị mới (hoặc của lần đọc trước). Giá trị do người dùng nhập ở `meter_when_done` thì giữ.

### P2. Sửa ngày gõ nhầm trước khi xoá phiếu vẫn mất một kỳ
- `apps/planning/milestones.py:47-51`, `apps/planning/follow_ups.py:35-37`
- Kỳ nhầm nằm trong tầm (số kỳ trước + 1) kỳ và phiếu còn mở thì vẫn giữ chỗ. Xoá phiếu sau đó, luật tĩnh không tính lại.
- Luật năm, gõ mốc 28/11/2027 thay vì 28/12/2026. Sửa mốc lúc phiếu còn mở, rồi xoá phiếu. **Đã chạy**: kỳ kế tiếp 28/12/2027, mất trọn năm 2026. Luật tuần thì chỉ mất một tuần.
- Sửa: khi huỷ hoặc xoá phiếu mới nhất của luật tĩnh, nếu kỳ của nó bằng `last_scheduled_for`, ở tương lai và không nằm trên lưới của lịch hiện tại, thì tính lại như `reschedule`.

## Minor

### P3. Xoá lần đọc gõ nhầm có thể bỏ qua một mốc chưa có phiếu
- `apps/planning/follow_ups.py:90-95`
- Code coi lần đọc liền trước đã được xét và có phiếu. Không đúng khi lần đọc trước bị bỏ qua vì phiếu cũ còn mở, hoặc là dòng giữa của file CSV.
- Tần số 100, mốc đang là 200. File CSV có 205 rồi 99.999 (gõ nhầm); chỉ dòng cuối được xét và sinh phiếu. Xoá phiếu và lần đọc 99.999: mốc thành 300, mốc 200 không bao giờ có phiếu. Đúng ra phải về 200.
- Sửa: lưu mốc đang nhằm tới (`next_value` trước khi sinh) cùng dòng nhật ký, rồi dùng lại số đó thay vì suy ra từ lần đọc trước.

## Đã lần theo, không thấy lỗi

- Đổi thông số A → B rồi sửa, xoá lần đọc hoặc đóng phiếu của A: mốc của B không đổi. `source_meter` trống thì bỏ qua an toàn.
- Lần đọc sửa lại của luật tĩnh, khi lần trước đã được xét: cùng mốc với lần nhập mới, kể cả trong khoảng cảnh báo.
- Luật động bị đưa về "chưa sinh" lúc phiếu còn mở: phiếu mở vẫn chặn; đóng phiếu thì tính từ lúc xong.
- Đổi tháng sang tuần có sinh trước: không mất kỳ, không trùng.
- Thứ tự khoá không đổi, không có đường vượt duyệt mới.

## Chấm điểm vòng 3

Đúng đắn 8; bảo mật 9; dễ bảo trì 9; hiệu năng 9; test 8,5; phong cách 9,5. **Tổng 8,7, đạt, 0 critical.**

`mark-evidence.cjs` vẫn chưa chạy.

---

# Vòng 4: xem lại bản sửa P1 đến P3

Chỉ lần theo code và đọc test, không chạy gì ở vòng này. **0 critical, 0 important, 2 minor.**

| Mã | Kết quả |
|---|---|
| P1 | Đóng. Mọi luật động có `counted_from` bằng giá trị cũ được tính lại, kể cả khi phiếu đã huỷ hoặc lần gõ nhầm không phải lần sinh phiếu. Số người dùng nhập ở `meter_when_done` được giữ |
| P2 | Đóng. Huỷ hay xoá phiếu đều nhả kỳ nhầm; kỳ nằm trên lịch hiện tại thì vẫn là đã bỏ |
| P3 | Đóng. `counted_before` đưa mốc về đúng chỗ trước khi sinh, gồm cả dòng giữa của file CSV và lần đọc bị bỏ qua vì phiếu còn mở |

## Minor

### Q1. Xoá phiếu rồi mới sửa lần đọc thì mốc vừa chạm có thể không có phiếu
- `apps/planning/follow_ups.py:101-105`
- Luật tĩnh, bắt đầu 250, tần số 250. Gõ 99.999 thay vì 260, sinh phiếu. Người dùng xoá phiếu, rồi sửa lần đọc về 260. Code coi mốc 250 đã có phiếu nên mốc kế tiếp là 500, trong khi sửa lần đọc không sinh lại phiếu.
- Sửa trước, xoá phiếu sau cũng ra 500, nhưng khi đó người dùng xoá phiếu của một lần đọc đúng, nên là bỏ kỳ có chủ ý.
- Sửa: nếu phiếu của dòng nhật ký đã bị xoá hoặc huỷ thì giữ `counted_from = counted_before`, để lần đọc sau sinh phiếu.

### Q2. Xoá lần đọc rồi nhập lại, khi phiếu đã xong, sinh phiếu thứ hai
- `apps/planning/follow_ups.py:101-105`
- Luật tĩnh, bắt đầu 100. Đọc 105, sinh phiếu, làm xong. Xoá lần đọc 105 và nhập lại 105 (thay vì bấm sửa): mốc về 100, sinh phiếu nữa cho việc đã làm.
- Đúng theo giả định 29 (xoá thì tính lại mốc), và phiếu thừa thì nhìn thấy được. Nếu muốn chặn: phiếu của dòng nhật ký đã ở trạng thái xong thì không lùi mốc khi xoá.

## Đã lần theo, không thấy lỗi

- Kế hoạch đã duyệt lại trước khi xoá phiếu nhầm: luật về "chưa sinh", lượt chạy sau vẫn sinh, không đứng im. Kỳ đã có phiếu, kể cả phiếu huỷ, không bị sinh trùng.
- Nhiều phiếu sinh trước theo lịch cũ: xoá theo thứ tự nào cũng nhả đúng kỳ.
- Đóng phiếu không tự điền `meter_when_done`, nên không giữ nhầm giá trị gõ sai.
- Luật đã chuyển sang thông số khác: sửa, xoá lần đọc của thông số cũ không đụng tới.
- Không có vòng khoá mới, không có đường vượt duyệt mới.

## Chấm điểm vòng 4

Đúng đắn 9; bảo mật 9; dễ bảo trì 9; hiệu năng 9; test 9; phong cách 9,5. **Tổng 9,0, đạt, 0 critical.**

Q1 và Q2 chưa có test. `mark-evidence.cjs` vẫn chưa chạy.

---

# Vòng 5: tài sản ngừng sử dụng không sinh phiếu

Lần theo code, đọc test, và chạy riêng `schedule.py` thật với một vòng lặp mô phỏng lượt chạy. Không chạy pytest. **0 critical, 1 important, 0 minor.** Q1, Q2 của vòng 4 được giữ lại là minor đã biết.

## Important

### R1. Kỳ còn ở tương lai cũng bị bỏ, nên dùng lại tài sản trước ngày đó vẫn mất phiếu
- `apps/planning/generation.py:134-144`; trang duyệt cũng báo theo cách này ở `apps/planning/approval.py:47-48`
- `due_to_generate` trả cả kỳ chưa tới ngày: lần duyệt đầu (`_first`) và luật có `periods_ahead`. Nhánh bị chặn vẫn ghi `last_scheduled_for` và sang kỳ sau.
- **Đã mô phỏng**, luật năm, bắt đầu 10/01/2027: duyệt 24/12/2026 lúc tài sản đang ngừng, dùng lại 03/01/2027. Kỳ 10/01/2027 đã bị bỏ, phiếu đầu tiên là 10/01/2028.
- **Đã mô phỏng**, luật tháng, sinh trước 2 kỳ: ngừng từ 09/01 tới 12/01 thì mất phiếu của kỳ 10/03, hai tháng sau khi máy chạy lại.
- Đây không phải sinh bù: kỳ chưa tới khi tài sản đã dùng lại. Duyệt lại cũng không lấy lại được, vì kỳ đó đã giữ chỗ.
- Sửa: trong `generate_period`, khi bị chặn và `decision.due > now` thì trả `None, blocked`, không ghi gì. Tới ngày mà vẫn ngừng thì bỏ và ghi một dòng như hiện nay. Trong `forecast`, cùng trường hợp đó thì `next_due` là `decision.due`.
- Test cần thêm: hai tình huống trên. Test hiện có chỉ dùng kỳ đã tới ngày.

## Đã lần theo, không thấy lỗi

- Kỳ đã tới: mỗi kỳ một dòng nhật ký, không sinh bù khi dùng lại.
- Luật động còn phiếu mở: vẫn chờ phiếu, không bỏ kỳ.
- Luật thông số giữ nguyên mốc; lần đọc sau khi dùng lại sinh phiếu. Sự kiện bị bỏ. Thử lại dòng lỗi cũng bị chặn.
- `target` lấy đúng tài sản của luật, của thông số, hoặc của kế hoạch; không xét tài sản cha.
- Migration 0006 chạy sau khi 0002 đã tạo trạng thái có `legacy_id` 3. `with_target` và `rule_tables` nạp sẵn trạng thái, không phát sinh N+1.

## Chấm điểm vòng 5

Đúng đắn 8; bảo mật 9; dễ bảo trì 9; hiệu năng 9; test 8,5; phong cách 9,5. **Tổng 8,7, đạt, 0 critical.** Nên sửa R1 trước khi commit.

`mark-evidence.cjs` vẫn chưa chạy.
