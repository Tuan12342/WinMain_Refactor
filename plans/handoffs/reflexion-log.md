## Cook Reflexion: phase 1, nền tảng và đăng nhập (2026-12-23)

**Tốt:** test trình duyệt bắt được lỗi mà test thường không thấy (tên đảo, tiêu đề bị cắt, sidebar mất nền). Review độc lập tìm ra lỗi đăng xuất khi hết phiên.
**Chưa tốt:** ổ C: đầy giữa chừng làm Docker sập, kéo theo Atlas CMMS; không kiểm dung lượng trước khi tải image.
**Lần sau:** chạy `df -h` và xem RAM trước khi dựng image; máy 8GB nên chạy lần lượt các container nặng.

## Cook Reflexion: phase 2, tổ chức, quyền, cây tài sản (2026-12-23)

**Tốt:** bỏ thử khoá cây thì test tranh chấp đỏ, nên biết test có giá trị. Tester và reviewer độc lập tìm ra số người dùng của Site đếm sai và các lỗ của test quét phạm vi.
**Chưa tốt:** chạy test trình duyệt cùng lúc với tester, hai bên dùng chung tên DB test nên hỏng cả lượt.
**Lần sau:** mỗi lúc chỉ một tiến trình pytest; test canh lỗi phải thử với code sai trước khi tin.

## Cook Reflexion: phase 3, khung danh sách và trao đổi (2026-12-23)

**Tốt:** gỡ từng bản sửa rồi chạy lại test mới, test nào cũng đỏ. Ghi lại từng lệnh gọi của Tom Select cho thấy test "chập chờn" là hai lỗi thật.
**Chưa tốt:** hai phiên Claude cùng làm một phase, phá test của nhau. Test đếm "16 kiểu nhóm" che việc thiếu 3 kiểu, vì chú thích ghi sai lý do. Sửa con trỏ của Tom Select hai lần theo suy đoán trước khi đo.
**Lần sau:** kiểm phiên khác trước khi bắt đầu; đối chiếu site cũ theo tên, không theo số lượng; đo trước rồi mới sửa.

## Cook Reflexion: phase 4, phiếu công việc (2026-12-24)

**Tốt:** test trình duyệt lộ ra JS kéo thả chưa từng được nạp, dù mọi test máy chủ đều xanh. Tester tái hiện bằng hai kết nối thật lỗi khoá dòng mà reviewer chỉ suy luận.
**Chưa tốt:** bản đầu của `lock_work_order` khoá bằng câu có nối bảng, nên người chờ khoá mất phiếu. Chạy lại cả bộ test chỉ vì vài lỗi import.
**Lần sau:** khoá dòng không nối bảng, đọc lại sau; mọi thao tác ghi có khoá phải có test hai kết nối; chạy lint và mypy trước khi chạy test.

## Cook Reflexion: phase 5, màn hình tài sản (2026-12-24)

**Tốt:** tester và reviewer độc lập tìm ra tên Site cũ bị lộ sau khi chuyển tài sản và lần lưu thứ hai đè mất dữ liệu người khác. Bỏ khoá thử thì hai test tranh chấp mới đều đỏ, có deadlock thật.
**Chưa tốt:** tab Vật tư lồng vào chính nó mà e2e không thấy, vì chỉ bấm nút BOM chứ không sửa dòng. Bản sửa khoá đầu tiên lại sinh ra khoá chéo khi nhập CSV.
**Lần sau:** mỗi bảng sửa tại chỗ phải có e2e thêm và sửa một dòng; thêm khoá mới thì xét cả đường gọi nhiều lần trong một transaction; `evaluate` trong test trình duyệt luôn có hạn chờ.

## Cook Reflexion: phase 6, yêu cầu sửa chữa (2026-12-24)

**Tốt:** test trình duyệt "chập chờn" được truy tới cùng, ra lỗi thật: bảng dòng con kéo con trỏ khỏi ô người dùng vừa sang. Reviewer chứng minh ngày năm 0001 lưu được rồi làm hỏng cả danh sách, trong khi tester chỉ xếp mức Thấp.
**Chưa tốt:** test bấm hai lần vẫn xanh khi bỏ khoá dòng, vì khoá cây đã xếp hàng giúp. Email theo người phát hiện quên xét Site.
**Lần sau:** lỗi 500 do dữ liệu nhập thì kiểm luôn dòng đó có lưu được không; mỗi khoá phải có test riêng cho đúng khoá đó; email cũng là một đường lộ dữ liệu, xét Site như màn hình. Chạy test trình duyệt song song với test máy chủ được nếu đặt `APP_DB_NAME` khác.

## Cook Reflexion: phase 7, thông số vận hành (2026-12-24)

**Tốt:** gỡ từng khoá thì đúng test của khoá đó đỏ. Reviewer đo toạ độ trên biểu đồ nên thấy hai khung lệch trục thời gian, trong khi ảnh chụp với dữ liệu cùng ngày trông vẫn đúng.
**Chưa tốt:** sửa `timeline.js` sau lượt e2e cuối mà không chạy lại, hàm tên `top` trùng `window.top` làm hỏng mọi biểu đồ. Bảng lịch sử chỉ hiện 20 dòng nên lần đọc cũ không sửa được.
**Lần sau:** đổi JS dù một dòng cũng chạy lại e2e của màn hình đó; danh sách bị cắt ngắn thì hỏi "dòng thứ 21 sửa ở đâu"; test biểu đồ cần dữ liệu dài ngắn khác nhau.

## Cook Reflexion: phase 8, kế hoạch và sinh phiếu (2026-12-24)

**Tốt:** reviewer chạy riêng `schedule.py` nên thấy một luật nhập số quá lớn làm dừng việc sinh phiếu của mọi Site. Phần lớn lỗi quan trọng nằm ở "gõ nhầm rồi sửa lại", đường mà test theo spec không đi qua.
**Chưa tốt:** mất ba vòng sửa cho cùng một lớp lỗi vì hai vòng đầu suy ngược mốc cũ từ dữ liệu còn lại; lưu mốc trước khi sinh phiếu thì gọn hơn và đúng ngay. Script sửa file dừng giữa chừng mà vẫn báo reviewer là đã ghi tài liệu.
**Lần sau:** trạng thái đẩy tới tự động thì lưu luôn giá trị trước đó để quay lại; với mỗi ô nhập, thử đủ thứ tự "sửa trước, xoá sau" và ngược lại; script sửa file phải chạy hết rồi mới báo xong.

## Cook Reflexion: phase 9, báo cáo, in, bảng làm việc (2026-12-24)

**Tốt:** chạy cả bộ test chung một tiến trình nên lộ ra WeasyPrint tắt việc chặn ảnh tải lên bị cụt. Mở file PDF, Excel thật để xem nên thấy sai dấu tiếng Việt, điều mà test trích chữ không báo.
**Chưa tốt:** chạy test, e2e và mypy cùng lúc làm hết RAM, sinh hàng chục lỗi giả. Lượt soát đầu bị treo gần một tiếng mới dừng. Test ô biểu đồ có `if` nên phần kiểm không bao giờ chạy.
**Lần sau:** thư viện mới thì tìm xem nó đổi cờ toàn cục nào; test không có `if` quanh `assert`; agent không ghi gì sau 15 phút thì kiểm tra và chạy lại ngay; tối đa `-n 2`, không chạy e2e cùng lúc.

## Cook Reflexion: phase 10, triển khai và vận hành (2026-12-24)

**Tốt:** thử hỏng thật từng bước cập nhật (nginx sai, app hỏng, migrate hỏng) trên stack riêng nên thấy lỗi mà đọc mã không thấy, như `compose run` nuốt câu trả lời xác nhận.
**Chưa tốt:** chạy pytest không có `-n` cùng lúc với e2e nên đụng chung DB `test_cmms`. Tester treo hơn 30 phút mới dừng.
**Lần sau:** pytest chạy song song với e2e phải có `-n`; script hỏi xác nhận thì thử bằng `echo ... |`; viết lại script vận hành thì chạy lại cả nhánh lỗi.

## Cook Reflexion: làm mới giao diện ViCem (2026-12-28)

**Tốt:** ghép ảnh trước/sau thành tờ nên soát được mọi màn hình. Mỗi lượt test có DB riêng và một Postgres tạm, chạy song song không đụng nhau. Test "chuyển phiếu cuối cùng" lộ ra lỗi số đếm mà đọc mã không thấy.
**Chưa tốt:** thêm `aria-current` vào đường dẫn mà không chạy lại test danh mục, phải chạy `check.sh` hai lần. Dùng `scrollIntoView` cho hàng tab làm cuộn cả trang. Bốn phần e2e cùng lúc chỉ còn 226 MB RAM.
**Lần sau:** sửa `base.html` thì chạy cả bộ unit; tối đa ba phần test một lúc; cuộn hàng tab bằng `scrollLeft`.

## Cook Reflexion: tách phiếu tồn (2026-12-28)

**Tốt:** test đặt "chỉ sửa ưu tiên" cạnh "đã đổi trạng thái" nên điều kiện của migration được kiểm thật. Hai nửa e2e dùng `APP_DB_NAME` riêng, chạy song song không đụng nhau.
**Chưa tốt:** đọc nhầm mã thoát của `tail` thành của `check.sh`, báo đạt khi mypy đang lỗi. Test đo tốc độ M4 hỏng vì chạy cùng lúc với e2e.
**Lần sau:** ghi mã thoát của từng lệnh ra file riêng; test đo thời gian thì chạy lại một mình trước khi kết luận.
