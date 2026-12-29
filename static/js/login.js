const form = document.querySelector("[data-login]");
const password = form.querySelector("[name=password]");
const reveal = form.querySelector(".login-reveal");
const submit = form.querySelector("[type=submit]");
const submitText = submit.textContent;

function showPassword(shown) {
  password.type = shown ? "text" : "password";
  reveal.setAttribute("aria-pressed", shown);
}

reveal.hidden = false;
// Firefox nhớ trạng thái khoá của nút khi tải lại trang.
submit.disabled = false;
reveal.addEventListener("click", () => showPassword(password.type === "password"));

form.addEventListener("submit", () => {
  // Trả ô về kiểu mật khẩu để trình duyệt không nhớ nó như chữ thường.
  showPassword(false);
  submit.disabled = true;
  submit.textContent = submit.dataset.busyText;
});

// Bấm Quay lại thì trình duyệt có thể dựng lại trang lúc nút còn khoá.
window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  submit.disabled = false;
  submit.textContent = submitText;
});
