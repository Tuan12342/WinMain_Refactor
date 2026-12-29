"""Bản mẫu đăng nhập kiểu phần mềm hiện đại, ba bộ màu: python build.py"""
import re
from pathlib import Path

HERE = Path(__file__).parent
SPRITE = (HERE / "../../../../static/img/icons.svg").read_text(encoding="utf-8")
EXTRA = {
    "lock": '<path d="M5 13a2 2 0 0 1 2 -2h10a2 2 0 0 1 2 2v6a2 2 0 0 1 -2 2h-10a2 2 0 0 1 -2 -2z"/><path d="M8 11v-4a4 4 0 1 1 8 0v4"/><path d="M12 15v2"/>',
    "eye": '<path d="M10 12a2 2 0 1 0 4 0a2 2 0 0 0 -4 0"/><path d="M21 12c-2.4 4 -5.4 6 -9 6c-3.6 0 -6.6 -2 -9 -6c2.4 -4 5.4 -6 9 -6c3.6 0 6.6 2 9 6"/>',
    "eye-off": '<path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/><path d="M16.7 16.7a8.7 8.7 0 0 1 -4.7 1.3c-3.6 0 -6.6 -2 -9 -6c1.3 -2.1 2.7 -3.7 4.3 -4.7m2.9 -1.1a9 9 0 0 1 1.8 -.2c3.6 0 6.6 2 9 6c-.7 1.1 -1.4 2.1 -2.1 2.9"/><path d="M3 3l18 18"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="M13 6l6 6l-6 6"/>',
}


def icon(name):
    if name in EXTRA:
        inner = EXTRA[name]
    else:
        inner = re.search(rf'<symbol id="{name}"[^>]*>(.*?)</symbol>', SPRITE, re.S).group(1)
    return f'<svg class="i" viewBox="0 0 24 24" aria-hidden="true">{inner}</svg>'


ROWS = [("tool", "Thay vòng bi quạt làm mát", "Quạt làm mát clinker", "Đang thực hiện", "run", "72%"),
        ("engine", "Bảo dưỡng máy nghiền xi măng", "Máy nghiền bi", "Chờ duyệt đóng", "wait", "90%"),
        ("gauge", "Kiểm tra độ rung gối đỡ lò", "Lò quay", "Mở", "open", "24%"),
        ("package", "Thay băng tải cấp liệu", "Băng tải đá vôi", "Đang thực hiện", "run", "48%")]
rows = "".join(f'<li><span class="ic">{icon(i)}</span><span class="nm"><b>{n}</b><small>{a}</small></span><span class="st {k}">{s}</span></li>' for i, n, a, s, k, _ in ROWS)
steps = "".join(f'<li class="{c}"><span>{icon("check") if c == "done" else ""}</span>{t}</li>' for t, c in
                (("Kiểm tra", "done"), ("Duyệt mở", "done"), ("Thực hiện", "now"), ("Duyệt đóng", ""), ("Hoàn thành", "")))


def page(error):
    alert = f'<div class="alert-box" role="alert" tabindex="-1">{icon("alert-circle")}<p>Tên đăng nhập hoặc mật khẩu không đúng. Kiểm tra lại rồi thử lần nữa.</p></div>' if error else ""
    return f'''<!doctype html><html lang="vi" data-color="blue"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Đăng nhập · WinMain CMMS</title><link rel="stylesheet" href="../../../../static/css/fonts.css"><link rel="stylesheet" href="login.css"></head><body>
<main class="sign"><div class="inner">
<img class="logo" src="../logo-transparent.png" alt="ViCem Bút Sơn" width="984" height="200">
<h1>Đăng nhập</h1><p class="lead">Dùng tài khoản WinMain CMMS do quản trị cấp.</p>
<form novalidate>{alert}
<label for="u">Tên đăng nhập</label><div class="field">{icon("user")}<input id="u" autocomplete="username" autocapitalize="none" spellcheck="false" value="{"nguyenvana" if error else ""}"></div>
<label for="p">Mật khẩu</label><div class="field">{icon("lock")}<input id="p" type="password" autocomplete="current-password"><button type="button" class="eye" aria-label="Hiện mật khẩu" aria-pressed="false">{icon("eye")}{icon("eye-off")}</button></div>
<button class="go" type="submit"><span>Đăng nhập</span>{icon("arrow-right")}</button></form>
<p class="help">{icon("key")}<span>Quên mật khẩu? Nhờ quản trị hệ thống đặt lại.</span></p>
</div></main>
<aside class="show" aria-hidden="true"><div class="intro"><h2>Quản lý bảo trì thiết bị,<br>gọn trong một màn hình</h2><p>Yêu cầu sửa chữa, phiếu công việc, kế hoạch và vật tư ở cùng một nơi.</p></div>
<div class="scene"><div class="win"><div class="bar"><b>Phiếu công việc</b><span class="tab on">Của tôi</span><span class="tab">Chưa hoàn thành</span><span class="tab">Quá hạn</span></div><ul class="rows">{rows}</ul></div>
<div class="float steps"><b>Thay vòng bi quạt làm mát</b><ol>{steps}</ol></div>
<div class="float note"><span class="ok">{icon("circle-check")}</span><span><b>Phiếu đã được duyệt</b><small>Có thể bắt đầu thực hiện</small></span></div></div></aside>
<div class="pick" role="group" aria-label="Chọn màu bản mẫu"><span>Thử màu</span><button data-c="blue" aria-pressed="true">Xanh dương</button><button data-c="green" aria-pressed="false">Xanh ngọc</button><button data-c="navy" aria-pressed="false">Xanh đêm</button></div>
<script>
const $=s=>document.querySelector(s),p=$("#p"),e=$(".eye"),g=$(".go");
e.onclick=()=>{{const on=p.type==="password";p.type=on?"text":"password";e.setAttribute("aria-pressed",on);e.setAttribute("aria-label",on?"Ẩn mật khẩu":"Hiện mật khẩu")}};
const color=c=>{{document.documentElement.dataset.color=c;document.querySelectorAll(".pick button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.c===c))}};
document.querySelectorAll(".pick button").forEach(b=>b.onclick=()=>color(b.dataset.c));if(location.hash)color(location.hash.slice(1));
$(".alert-box")?.focus();
$("form").onsubmit=x=>{{x.preventDefault();g.classList.add("busy");g.firstElementChild.textContent="Đang đăng nhập…";setTimeout(()=>{{g.classList.remove("busy");g.firstElementChild.textContent="Đăng nhập"}},1800)}};
</script></body></html>'''


(HERE / "index.html").write_text(page(False), encoding="utf-8")
(HERE / "error.html").write_text(page(True), encoding="utf-8")
