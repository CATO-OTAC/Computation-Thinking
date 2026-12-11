export function initPlaceSuggestions(token) {
  const section = document.getElementById("place-suggestions");
  const dialog = document.getElementById("place-suggestion-dialog");
  const confirmation = document.getElementById("place-suggestion-confirmation");
  const form = document.getElementById("place-suggestion-form");
  const notice = document.getElementById("place-suggestion-notice");
  const history = document.getElementById("place-suggestion-history");
  const historyToggle = document.getElementById("toggle-place-suggestion-history");
  const list = document.getElementById("my-place-suggestions");
  const statusLabels = { pending: "Chờ duyệt", approved: "Đã duyệt", rejected: "Từ chối" };
  section.hidden = false;

  function showHistory(open) {
    history.hidden = !open;
    historyToggle.setAttribute("aria-expanded", String(open));
  }
  historyToggle.addEventListener("click", () => showHistory(history.hidden));

  const shortcut = document.createElement("button");
  shortcut.type = "button";
  shortcut.className = "btn btn-primary";
  shortcut.textContent = "+ Đề xuất địa điểm";
  shortcut.setAttribute("aria-controls", dialog.id);
  shortcut.setAttribute("aria-haspopup", "dialog");
  const openForm = () => {
    confirmation.textContent = "";
    dialog.showModal();
    form.elements.name.focus();
  };
  shortcut.addEventListener("click", openForm);
  document.querySelector(".profile-right-actions")?.prepend(shortcut);
  document.getElementById("open-place-suggestion").addEventListener("click", openForm);
  dialog.querySelectorAll("[data-close-place-suggestion]").forEach(button => {
    button.addEventListener("click", () => dialog.close());
  });

  async function request(path, options = {}) {
    const response = await fetch("/api/poi-submissions" + path, {
      ...options,
      headers: { Authorization: `Bearer ${token}`, ...options.headers }
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(typeof payload.detail === "string" ? payload.detail : "Hãy kiểm tra lại các thông tin đã nhập.");
    }
    return payload;
  }

  function text(parent, tag, value, className) {
    const element = document.createElement(tag);
    element.textContent = value;
    if (className) element.className = className;
    parent.append(element);
    return element;
  }

  async function loadSuggestions() {
    try {
      const { items } = await request("/mine");
      list.replaceChildren();
      if (!items.length) {
        text(list, "li", "Bạn chưa gửi đề xuất nào.");
        return;
      }
      const dateFormat = new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeZone: "Asia/Ho_Chi_Minh" });
      for (const item of items) {
        const row = document.createElement("li");
        row.className = "place-suggestion-entry";
        const heading = document.createElement("div");
        heading.className = "place-suggestion-entry-heading";
        text(heading, "strong", item.name);
        const badge = text(heading, "span", statusLabels[item.status] || "Đang xử lý", "place-suggestion-status");
        badge.dataset.status = item.status;
        row.append(heading);
        const sentAt = item.submitted_at ? new Date(item.submitted_at) : null;
        const sentDate = sentAt && Number.isFinite(sentAt.getTime()) ? `Gửi ngày ${dateFormat.format(sentAt)}` : "";
        text(row, "small", [item.city, sentDate].filter(Boolean).join(" · "));
        if (item.review_note) text(row, "small", item.review_note, "place-suggestion-review-note");
        list.append(row);
      }
    } catch (error) {
      list.replaceChildren();
      text(list, "li", error.message);
    }
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector("button[type='submit']");
    const fields = Object.fromEntries(new FormData(form));
    if (Boolean(fields.open_time) !== Boolean(fields.close_time) ||
        (fields.open_time && fields.open_time === fields.close_time)) {
      notice.textContent = "Nhập cả hai giờ và chọn giờ đóng cửa khác giờ mở cửa.";
      return;
    }
    const payload = Object.fromEntries(Object.entries(fields)
      .map(([key, value]) => [key, value.trim()])
      .filter(([, value]) => value !== ""));
    payload.avg_price = Number(fields.avg_price);
    button.disabled = true;
    notice.textContent = "Đang gửi đề xuất…";
    try {
      await request("", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      form.reset();
      notice.textContent = "";
      confirmation.textContent = "Đã gửi đề xuất. Bạn có thể theo dõi kết quả trong Đề xuất của tôi.";
      showHistory(true);
      dialog.close();
      confirmation.scrollIntoView({ block: "nearest" });
      await loadSuggestions();
    } catch (error) {
      notice.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });

  loadSuggestions();
}
