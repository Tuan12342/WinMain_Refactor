// Ô chọn có tìm kiếm. data-lookup: hỏi máy chủ; data-choices: mọi lựa chọn có sẵn trong trang.
const TEXT = { none: "Không tìm thấy", loading: "Đang tìm…", failed: "Không tải được, thử lại" };

function message(text) {
  const element = document.createElement("div");
  element.className = "no-results";
  // Hộp danh sách chỉ được chứa mục chọn.
  element.setAttribute("role", "option");
  element.setAttribute("aria-disabled", "true");
  element.textContent = text;
  return element;
}

function enhance(select) {
  const lookup = select.dataset.lookup;
  let failed = false;
  let latest = 0;
  const options = {
    plugins: select.multiple ? { remove_button: { title: "Bỏ chọn" } } : { clear_button: { title: "Bỏ chọn" } },
    maxOptions: null,
    allowEmptyOption: false,
    // Mặc định chờ 300 ms rồi mở lại danh sách, kể cả khi người dùng đã sang ô khác: ô đó mất chữ.
    refreshThrottle: 0,
    clearAfterSelect: true,
    render: {
      no_results: () => message(failed ? TEXT.failed : TEXT.none),
      loading: () => message(TEXT.loading),
      not_loading: () => null,
    },
  };
  // Ô lọc hiện sẵn không có nhãn nhìn thấy được, nên tên ô nằm trong chữ gợi ý.
  const hint = select.closest("[data-placeholder]")?.dataset.placeholder;
  if (hint) Object.assign(options, { placeholder: hint, hidePlaceholder: true });
  if (lookup) {
    Object.assign(options, {
      valueField: "value",
      labelField: "text",
      searchField: [],
      preload: "focus",
      loadThrottle: 250,
      // Máy chủ đã tìm không dấu; lọc lại ở đây sẽ làm mất kết quả.
      score: () => () => 1,
      shouldLoad: () => true,
      // Chọn xong thì hiện lại danh sách đầy đủ thay cho kết quả của từ vừa tìm.
      onItemAdd() {
        this.load("");
      },
      load(query, callback) {
        latest += 1;
        const request = latest;
        fetch(`${lookup}?q=${encodeURIComponent(query)}`)
          .then((response) => {
            if (!response.ok) throw new Error(String(response.status));
            return response.json();
          })
          .then((data) => {
            // Trả lời cũ về sau trả lời mới thì bỏ.
            if (request !== latest) {
              delete this.loadedSearches[query];
              return callback();
            }
            failed = false;
            this.clearOptions();
            callback(data.items);
            // Gõ rồi xoá về từ cũ: Tom Select tưởng đã có kết quả nên không hỏi lại.
            if (this.lastValue !== query) this.load(this.lastValue);
          })
          .catch(() => {
            if (request === latest) {
              failed = true;
              this.loadedSearches = {};
            }
            callback();
          });
      },
    });
  }
  const picker = new TomSelect(select, options);
  // Khi chỉ còn dòng thông báo, Tom Select vẫn trỏ tới mục đã xoá, làm trình đọc màn hình lạc.
  picker.hook("after", "refreshOptions", () => {
    if (picker.activeOption && !picker.dropdown.contains(picker.activeOption)) picker.clearActiveOption();
  });
  // Nhãn đã chuyển sang ô nhập của Tom Select, ô gốc chỉ còn để gửi form.
  select.setAttribute("aria-hidden", "true");
}

const PICKERS = "select[data-lookup], select[data-choices]";
document.querySelectorAll(PICKERS).forEach(enhance);

// Phần trang do HTMX thay cũng cần nâng cấp; sự kiện này bắn cả cho phần đã có sẵn lúc đầu.
document.addEventListener("htmx:load", ({ detail: { elt } }) => {
  elt.querySelectorAll(PICKERS).forEach((select) => {
    if (!select.tomselect) enhance(select);
  });
});
