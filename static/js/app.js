// Toast chỉ báo việc đã xong, nên tự ẩn sau 4 giây; còn trỏ chuột hoặc focus thì chờ thêm.
const TOAST_DURATION_MS = 4000;

function startToast(toast) {
  const hideWhenIdle = () => {
    if (toast.matches(":hover, :focus-within")) {
      setTimeout(hideWhenIdle, TOAST_DURATION_MS);
    } else {
      toast.remove();
    }
  };
  setTimeout(hideWhenIdle, TOAST_DURATION_MS);
  toast.querySelector("[data-toast-close]").addEventListener("click", () => toast.remove());
}

function showToast(text) {
  const toast = document.getElementById("toast-template").content.firstElementChild.cloneNode(true);
  toast.querySelector("span").textContent = text;
  document.getElementById("toasts").append(toast);
  startToast(toast);
}

// Trình đọc màn hình chỉ đọc nội dung thêm vào vùng aria-live sau khi trang đã tải.
window.addEventListener("load", () => {
  const region = document.getElementById("toasts");
  document.querySelectorAll("#pending-toasts > [data-toast]").forEach((toast) => {
    region.append(toast);
    startToast(toast);
  });
});

// Màn hình hẹp: hàng tab cuộn ngang, đưa tab đang chọn vào chỗ nhìn thấy.
// Chỉ cuộn hàng tab; scrollIntoView cuộn luôn cả trang khi tab nằm dưới màn hình đầu.
document.querySelectorAll(".quick-tabs [aria-current], .order-tabs .active").forEach((tab) => {
  const strip = tab.closest(".quick-tabs, .order-tabs");
  const offset = tab.getBoundingClientRect().left - strip.getBoundingClientRect().left;
  strip.scrollLeft += offset - (strip.clientWidth - tab.offsetWidth) / 2;
});

// Bấm hai lần không gửi hai lần. Quay lại trang bằng nút Back thì nút dùng lại được.
document.querySelectorAll("form[data-submit-once]").forEach((form) => {
  const buttons = form.querySelectorAll("[type=submit]");
  // Chờ một nhịp: nút bị khoá ngay thì trình duyệt không gửi tên nút vừa bấm.
  const lock = (locked) => buttons.forEach((button) => { button.disabled = locked; });
  form.addEventListener("submit", () => { setTimeout(() => lock(true)); });
  window.addEventListener("pageshow", () => lock(false));
});

// HTMX không báo gì khi máy chủ lỗi hoặc mất mạng. Báo ngay tại chỗ, giữ nguyên phần đang nhập.
const failureNotes = new WeakMap();

function showFailure({ detail: { elt } }) {
  const note = document.createElement("div");
  note.className = "alert alert-danger request-failure";
  note.setAttribute("role", "alert");
  const text = document.createElement("p");
  note.append(text);
  if (elt.matches("details, [data-lazy]")) {
    const what = elt.matches("details") ? "nhóm" : "phần";
    text.textContent = `Không tải được ${what} này. Kiểm tra mạng rồi thử lại.`;
    const retry = document.createElement("button");
    retry.type = "button";
    retry.className = "btn";
    retry.textContent = "Thử lại";
    retry.addEventListener("click", () => {
      retry.disabled = true;
      htmx.trigger(elt, "retry");
    });
    note.append(retry);
    (elt.querySelector(":scope > .group-body") || elt).replaceChildren(note);
    return;
  }
  text.textContent = "Chưa thực hiện được. Kiểm tra mạng rồi bấm lại.";
  failureNotes.get(elt)?.remove();
  failureNotes.set(elt, note);
  if (elt.matches("form")) elt.append(note);
  else elt.before(note);
}

document.addEventListener("htmx:responseError", showFailure);
document.addEventListener("htmx:sendError", showFailure);
document.addEventListener("htmx:beforeRequest", ({ detail: { elt } }) => failureNotes.get(elt)?.remove());
