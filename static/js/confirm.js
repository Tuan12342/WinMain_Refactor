// Hộp hỏi lại trước việc khó lấy lại. Con trỏ đứng sẵn ở nút an toàn; Esc cũng là không.
function askConfirm(title, text) {
  const dialog = document.getElementById("confirm-dialog");
  dialog.querySelector("h2").textContent = title;
  dialog.querySelector("p").textContent = text;
  dialog.querySelector("[value=yes]").textContent = title;
  dialog.returnValue = "no";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "yes"), { once: true });
  });
}

// Nút vừa bấm có thể nằm trong menu đã đóng; khi đó con trỏ về nút mở menu.
function backTo(button) {
  (button.closest(".dropdown")?.querySelector("[data-bs-toggle]") || button).focus();
}

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-confirm]");
  if (!button) return;
  event.preventDefault();
  if (await askConfirm(button.dataset.confirmLabel, button.dataset.confirm)) button.form.requestSubmit(button);
  else backTo(button);
});

document.addEventListener("htmx:confirm", async (event) => {
  const { question, elt, issueRequest } = event.detail;
  if (!question) return;
  event.preventDefault();
  if (await askConfirm(elt.dataset.confirmLabel, question)) issueRequest(true);
});
