// Nhớ tab đang mở để lưu xong quay lại đúng chỗ.
const tabInput = document.querySelector("form[data-tabbed] [name=tab]");
document.addEventListener("shown.bs.tab", ({ target }) => {
  if (target.dataset.tab) tabInput.value = target.dataset.tab;
});

// Bấm hai lần không gửi hai lần. Chờ một nhịp vì nút bị khoá ngay thì trình duyệt không gửi tên nút.
const mainForm = document.querySelector("form[data-tabbed]");
const submits = [...mainForm.elements].filter((item) => item.type === "submit" && !item.disabled);
mainForm.addEventListener("submit", () => {
  setTimeout(() => submits.forEach((button) => { button.disabled = true; }));
});
window.addEventListener("pageshow", () => submits.forEach((button) => { button.disabled = false; }));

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
