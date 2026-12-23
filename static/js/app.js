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

// Trình đọc màn hình chỉ đọc nội dung thêm vào vùng aria-live sau khi trang đã tải.
window.addEventListener("load", () => {
  const region = document.getElementById("toasts");
  document.querySelectorAll("#pending-toasts > [data-toast]").forEach((toast) => {
    region.append(toast);
    startToast(toast);
  });
});
