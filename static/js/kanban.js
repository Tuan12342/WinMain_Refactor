// Chuyển trạng thái bằng kéo thả, hoặc bằng menu trên thẻ cho người dùng bàn phím.
const board = document.querySelector(".kanban.is-movable");

function explain(text) {
  const notice = document.getElementById("board-notice");
  notice.replaceChildren();
  if (!text) return;
  const box = document.createElement("div");
  box.className = "alert alert-danger board-refused";
  const line = document.createElement("p");
  line.textContent = text;
  box.append(line);
  notice.append(box);
  notice.scrollIntoView({ block: "nearest" });
}

async function send(card, fields) {
  const headers = JSON.parse(document.body.getAttribute("hx-headers"));
  const body = new URLSearchParams({ source: card.dataset.source, ...fields });
  try {
    const response = await fetch(card.dataset.moveUrl, { method: "POST", headers, body });
    return await response.json();
  } catch {
    // Mất mạng, hoặc máy chủ trả trang HTML vì lỗi hay hết phiên đăng nhập.
    return { error: "Chưa chuyển được. Kiểm tra mạng, hoặc tải lại trang nếu đã đăng nhập từ lâu." };
  }
}

// Trả true khi máy chủ đã chuyển và thẻ đã được thay.
async function move(card, fields) {
  explain("");
  card.classList.add("is-moving");
  let reply = await send(card, fields);
  if (reply.confirm) {
    const agreed = await askConfirm("Chuyển trạng thái", reply.confirm);
    reply = agreed ? await send(card, { ...fields, confirmed: "1" }) : {};
  }
  card.classList.remove("is-moving");
  if (!reply.card) {
    if (reply.error) explain(reply.error);
    return false;
  }
  place(card, reply);
  showToast(reply.message);
  return true;
}

function place(card, reply) {
  const holder = document.createElement("template");
  holder.innerHTML = reply.card.trim();
  const fresh = holder.content.firstElementChild;
  const columns = [...board.querySelectorAll(".kanban-cards")];
  const target = columns.find((column) => column.dataset.column === reply.column);
  changeCount(columns.find((column) => column.dataset.column === card.dataset.source), -1);
  if (target && card.parentElement === target) card.replaceWith(fresh);
  else {
    card.remove();
    // Cột đích có thể chưa hiện trên bảng; câu báo vẫn nói phiếu đã sang đâu.
    if (!target) return;
    target.prepend(fresh);
  }
  changeCount(target, 1);
  (fresh.querySelector("[data-bs-toggle]") || fresh.querySelector("a")).focus();
}

function changeCount(column, step) {
  const count = column.closest(".kanban-column").querySelector("[data-count]");
  count.textContent = Number(count.textContent) + step;
}

if (board) {
  board.querySelectorAll(".kanban-cards").forEach((column) => {
    new Sortable(column, {
      group: "orders",
      sort: false,
      draggable: ".card-item",
      filter: ".dropdown",
      preventOnFilter: false,
      // Trên điện thoại phải giữ một lát mới nhấc thẻ, để vuốt vẫn cuộn được bảng.
      delay: 250,
      delayOnTouchOnly: true,
      async onEnd({ item, from, to, oldDraggableIndex }) {
        if (from === to) return;
        if (await move(item, { target: to.dataset.column })) return;
        from.insertBefore(item, from.querySelectorAll(".card-item")[oldDraggableIndex] || from.querySelector(".kanban-more"));
      },
    });
  });
  board.addEventListener("click", ({ target }) => {
    const choice = target.closest("[data-move-action]");
    if (!choice) return;
    move(choice.closest(".card-item"), { action: choice.dataset.moveAction }).then((moved) => {
      if (!moved) backTo(choice);
    });
  });
}
