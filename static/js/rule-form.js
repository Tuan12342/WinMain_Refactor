// Luật thông số có hai kiểu; chỉ hiện các ô của kiểu đang chọn. Máy chủ bỏ qua ô của kiểu kia.
const mode = document.getElementById("id_mode");

function showFields() {
  document.querySelectorAll("[data-mode]").forEach((input) => {
    input.closest(".field-grid > div").hidden = input.dataset.mode !== mode.value;
  });
}

mode.addEventListener("change", showFields);
showFields();
