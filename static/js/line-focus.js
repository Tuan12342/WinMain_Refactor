function focusField(field) {
  if (field.tomselect) field.tomselect.focus();
  else field.focus();
}

// Bảng dòng con được thay nguyên khối, nên phải đưa con trỏ về chỗ hợp lý.
document.addEventListener("htmx:afterSettle", ({ detail: { elt } }) => {
  if (!elt.dataset.focus) return;
  const field = document.getElementById(elt.dataset.focus);
  if (field) focusField(field);
});
