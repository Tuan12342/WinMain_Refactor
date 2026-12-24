// Nhắc khi ngày đọc sớm hơn lần đọc trước. Cả hai viết dạng ISO cùng độ dài nên so chữ là đủ.
document.querySelectorAll("[data-watch]").forEach((hint) => {
  const input = document.getElementById(hint.dataset.watch);
  const check = () => {
    const early = input.value && input.value < hint.dataset.last;
    hint.textContent = early ? hint.dataset.text : "";
  };
  input.addEventListener("change", check);
  check();
});
