const element = document.getElementById("calendar");
const problem = document.getElementById("calendar-error");

function showProblem(text) {
  problem.querySelector("p").textContent = text;
  problem.hidden = !text;
}

if (element && typeof Temporal === "undefined") {
  showProblem("Trình duyệt này quá cũ để hiện lịch. Hãy cập nhật Chrome hoặc Edge, hoặc xem dạng Danh sách.");
} else if (element) {
  const narrow = window.matchMedia("(max-width: 767.98px)").matches;
  new FullCalendar.Calendar(element, {
    locale: "vi",
    initialView: narrow ? "listMonth" : "dayGridMonth",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: narrow ? "" : "dayGridMonth,timeGridWeek,listMonth",
    },
    height: "auto",
    toolbarTitleClass: "calendar-title",
    dayMaxEvents: 4,
    // Màn hình hẹp: nhường chỗ cho tên phiếu.
    displayEventTime: !narrow,
    events: {
      url: element.dataset.events,
      failure: () => showProblem("Không tải được phiếu. Kiểm tra mạng rồi tải lại trang."),
      success: () => showProblem(""),
    },
  }).render();
}
