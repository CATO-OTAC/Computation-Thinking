import { tripPath, tripRequest } from "./trip-tools.js";

export function mountWeatherNotifications(header, menuButton) {
  if (header.querySelector(".weather-notifications")) return;
  const style = document.createElement("link");
  style.rel = "stylesheet";
  style.href = new URL("../css/weather-notifications.css", import.meta.url).href;
  document.head.append(style);

  const root = document.createElement("div");
  root.className = "weather-notifications";
  root.innerHTML = `
    <button type="button" class="weather-bell" aria-label="Thông báo thời tiết"
            aria-controls="weather-notification-panel" aria-expanded="false" title="Thông báo thời tiết">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
           stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21a2 2 0 0 0 4 0"/>
      </svg>
      <span class="weather-bell-count" hidden aria-hidden="true"></span>
    </button>
    <section class="weather-notification-panel" id="weather-notification-panel" aria-labelledby="weather-notification-title" hidden>
      <h2 id="weather-notification-title">Thông báo thời tiết</h2>
      <p>Hôm nay · Lịch trình đang áp dụng</p>
      <div class="weather-notification-list" aria-live="polite"></div>
    </section>
  `;
  header.insertBefore(root, menuButton || header.querySelector(".nav-links-wrap"));
  const button = root.querySelector(".weather-bell");
  const badge = root.querySelector(".weather-bell-count");
  const panel = root.querySelector(".weather-notification-panel");
  const list = root.querySelector(".weather-notification-list");
  let pendingRefresh;
  let refreshAgain = false;
  let hasLoaded = false;

  function text(parent, tag, value) {
    const element = document.createElement(tag);
    element.textContent = value;
    parent.append(element);
    return element;
  }

  function render(data) {
    const alerts = data.alerts || [];
    badge.hidden = alerts.length === 0;
    badge.textContent = alerts.length > 9 ? "9+" : alerts.length;
    button.setAttribute("aria-label", alerts.length ? `Thông báo thời tiết, ${alerts.length} cảnh báo mưa` : "Thông báo thời tiết");
    list.replaceChildren();
    const messages = {
      no_active_trip: "Áp dụng một lịch trình để nhận cảnh báo mưa.",
      upcoming: "Chuyến đi chưa bắt đầu.",
      completed: "Chuyến đi đã kết thúc.",
      unavailable: "Chưa có dự báo cho khung giờ trong lịch hôm nay."
    };
    if (!alerts.length) {
      text(list, "p", messages[data.status] || "Chưa có cảnh báo mưa cho lịch hôm nay.");
      return;
    }

    text(list, "strong", data.trip_title || "Chuyến đi đang áp dụng");
    for (const alert of alerts) {
      const card = document.createElement("article");
      card.className = "weather-notification-card";
      list.append(card);
      text(card, "strong", `${alert.time} · ${alert.place}`);
      text(card, "p", alert.conditions.join(" · "));
      if (alert.schedule_swap) {
        const proposal = document.createElement("div");
        proposal.className = "weather-schedule-proposal";
        card.append(proposal);
        text(proposal, "strong", "Gợi ý đổi lịch trong ngày");
        text(proposal, "p", `${alert.time} · ${alert.schedule_swap.place}`);
        text(proposal, "p", `${alert.schedule_swap.time} · ${alert.place}`);
        const apply = text(proposal, "button", "Áp dụng đổi khung giờ");
        apply.className = "btn btn-secondary btn-sm";
        apply.type = "button";
        const status = text(proposal, "p", "");
        status.setAttribute("role", "status");
        apply.addEventListener("click", async () => {
          if (!window.confirm(`Hoán đổi giờ của ${alert.place} và ${alert.schedule_swap.place} trong lịch trình đang áp dụng?`)) return;
          apply.disabled = true;
          try {
            await tripRequest(tripPath(data.trip_id, "weather-swap"), {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                day_index: alert.day_index, activity_index: alert.activity_index,
                swap_index: alert.schedule_swap.activity_index
              })
            });
            location.href = `planner.html?saved=${encodeURIComponent(data.trip_id)}`;
          } catch (error) {
            status.textContent = error.message;
            apply.disabled = false;
          }
        });
      }
      if (alert.alternatives.length) {
        text(card, "p", `Gợi ý trong nhà: ${alert.alternatives.join(", ")}`);
      }
      if (alert.can_change && alert.alternatives.length) {
        const url = new URL("./planner.html", location.href);
        url.search = new URLSearchParams({ saved: data.trip_id, rainDay: alert.day_index, rainSlot: alert.activity_index });
        const link = text(card, "a", "Xem lựa chọn thay thế →");
        link.href = url.href;
      } else if (alert.conditions.includes("Dông hoặc gió giật mạnh")) {
        text(card, "p", "Cân nhắc hoãn di chuyển và theo dõi cảnh báo địa phương.");
      } else if (alert.can_change && !alert.schedule_swap) {
        text(card, "p", "Chưa có điểm trong nhà phù hợp ở gần. Bạn có thể dời khung giờ này.");
      }
    }
  }

  function refresh(force = false) {
    if (pendingRefresh) {
      refreshAgain ||= force;
      return pendingRefresh;
    }
    pendingRefresh = tripRequest("/active/weather-alerts").then(render).catch(error => {
      render({ status: "unavailable" });
      list.replaceChildren();
      text(list, "p", error.message);
    }).finally(() => {
      pendingRefresh = null;
      hasLoaded = true;
      if (refreshAgain) {
        refreshAgain = false;
        refresh();
      }
    });
    return pendingRefresh;
  }

  function setOpen(open) {
    panel.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    if (open) {
      if (!hasLoaded) {
        list.replaceChildren();
        text(list, "p", "Đang tải dự báo…");
      }
      refresh();
    }
  }

  button.addEventListener("click", () => setOpen(panel.hidden));
  document.addEventListener("click", event => {
    if (!root.contains(event.target)) setOpen(false);
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !panel.hidden) {
      setOpen(false);
      button.focus();
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh();
  });
  window.addEventListener("travel:active-trip-changed", () => refresh(true));
  setInterval(() => { if (!document.hidden) refresh(); }, 5 * 60_000);
  refresh();
}
