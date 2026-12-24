function focusField(field) {
  if (field.tomselect) field.tomselect.focus();
  else field.focus();
}

// HTMX tự trả con trỏ về ô cùng id ngay khi thay nội dung; ghi lại để phân biệt với người dùng.
let focusedAtSwap = null;
document.addEventListener("htmx:afterSwap", () => { focusedAtSwap = document.activeElement; });

// Bảng dòng con được thay nguyên khối, nên phải đưa con trỏ về chỗ hợp lý.
document.addEventListener("htmx:afterSettle", ({ detail: { elt } }) => {
  if (!elt.dataset.focus) return;
  // Người dùng có thể đã tự sang ô khác, ngoài bảng hoặc trong bảng mới; không kéo họ về.
  const current = document.activeElement;
  const isLost = !current || current === document.body;
  if (!isLost && !(elt.contains(current) && current === focusedAtSwap)) return;
  const field = document.getElementById(elt.dataset.focus);
  if (field) focusField(field);
});
