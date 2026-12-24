// Nhớ tab đang mở để lưu xong quay lại đúng chỗ.
const tabInput = document.querySelector("#order-form [name=tab]");
document.addEventListener("shown.bs.tab", ({ target }) => {
  if (target.dataset.tab) tabInput.value = target.dataset.tab;
});

// Bấm hai lần không gửi hai lần. Chờ một nhịp vì nút bị khoá ngay thì trình duyệt không gửi tên nút.
const orderForm = document.getElementById("order-form");
const submits = [...orderForm.elements].filter((item) => item.type === "submit" && !item.disabled);
orderForm.addEventListener("submit", () => {
  setTimeout(() => submits.forEach((button) => { button.disabled = true; }));
});
window.addEventListener("pageshow", () => submits.forEach((button) => { button.disabled = false; }));

function focusField(field) {
  if (field.tomselect) field.tomselect.focus();
  else field.focus();
}

// Ô sai có thể nằm ở tab đang ẩn: mở tab đó rồi mới đưa con trỏ tới.
document.querySelector(".order-problems")?.addEventListener("click", (event) => {
  const link = event.target.closest("a");
  if (!link) return;
  event.preventDefault();
  const field = document.getElementById(link.hash.slice(1));
  const pane = field.closest(".tab-pane");
  if (pane) document.getElementById(pane.getAttribute("aria-labelledby")).click();
  focusField(field);
});

// Bảng dòng con được thay nguyên khối, nên phải đưa con trỏ về chỗ hợp lý.
document.addEventListener("htmx:afterSettle", ({ detail: { elt } }) => {
  if (!elt.dataset.focus) return;
  const field = document.getElementById(elt.dataset.focus);
  if (field) focusField(field);
});
