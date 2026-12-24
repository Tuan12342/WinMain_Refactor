// Nội dung hộp thoại Đổi vị trí tải về rồi mới mở. Lưu bị báo lỗi thì chỉ nội dung được thay.
const moveDialog = document.getElementById("move-dialog");

document.addEventListener("htmx:afterSwap", ({ detail: { target } }) => {
  if (target !== moveDialog) return;
  if (!moveDialog.open) moveDialog.showModal();
});

// Tới lúc này ô chọn có tìm kiếm mới dựng xong để nhận con trỏ.
document.addEventListener("htmx:afterSettle", ({ detail: { target } }) => {
  if (target !== moveDialog) return;
  const wrong = moveDialog.querySelector(".has-error :is(input, select, textarea)");
  if (wrong) focusField(wrong);
  else (moveDialog.querySelector("[role=alert]") || moveDialog.querySelector("h2")).focus();
});

moveDialog?.addEventListener("click", (event) => {
  if (event.target.closest("[data-close]")) moveDialog.close();
});

moveDialog?.addEventListener("close", () => {
  moveDialog.replaceChildren();
  // Nút mở bị khoá lúc đang tải nên trình duyệt không tự trả con trỏ về được.
  document.getElementById("move-button").focus();
});

// Đổi vị trí xong thì trang tải lại, nên phải hỏi trước khi bỏ các ô chưa lưu.
const moveButton = document.getElementById("move-button");
function warnUnsaved() {
  moveButton?.setAttribute("hx-confirm", "Các ô vừa sửa trên trang chưa lưu và sẽ mất sau khi đổi vị trí.");
}
if (document.querySelector(".order-problems")) warnUnsaved();
document.addEventListener("change", ({ target }) => {
  if (target.form?.id === "asset-form") warnUnsaved();
});
