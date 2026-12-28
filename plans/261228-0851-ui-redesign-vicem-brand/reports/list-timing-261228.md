# Thời gian trả trang danh sách phiếu, trước và sau

Đo ngày 2026-12-28 trên DB phát triển (`seed_demo`, 5.000 phiếu), tài khoản thấy mọi Site. Gọi thẳng view trong container `web`, bỏ lần đầu, lấy trung vị 10 lần. Mỗi bản đo hai lượt xen kẽ.

| Trang | Trước (ms) | Sau (ms) | Chênh |
|---|---|---|---|
| `view=list` | 112 / 116 | 103 / 96 | nhanh hơn 9–20 |
| `view=list&preset=unfinished&q=bơm` | 149 / 156 | 178 / 166 | chậm hơn 10–29 |
| `view=kanban` | 218 / 227 | 246 / 227 | chậm hơn 0–28 |

Không trang nào chậm hơn quá 50 ms, nên giữ số đếm ở mọi tab.
