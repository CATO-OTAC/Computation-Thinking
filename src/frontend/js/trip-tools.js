import { SessionStorage } from "./api.js?v=12";

export async function tripRequest(path, options = {}) {
  const response = await fetch("/api/itinerary" + path, {
    ...options,
    headers: { Authorization: `Bearer ${SessionStorage.getToken() || ""}`, ...options.headers }
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Không thể cập nhật chuyến đi.");
  return data;
}

export function tripPath(id, action = "") {
  return `/saved/${encodeURIComponent(id)}${action ? "/" + action : ""}`;
}

export function formatTripDate(date) {
  return /^\d{4}-\d{2}-\d{2}$/.test(date || "") ? date.split("-").reverse().join("/") : "";
}

function addText(parent, tag, text, className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  parent.append(element);
  return element;
}

export function mountTripTools(container, trip, { activate, onUpdate, weatherContainer = container, activateClass, activateIcon }) {
  container.replaceChildren();
  if (weatherContainer !== container) weatherContainer.replaceChildren();
  const actions = document.createElement("div");
  actions.className = "trip-tool-actions";
  container.append(actions);
  const notice = addText(container, "p", "", "trip-tool-status");
  notice.setAttribute("role", "status");

  function button(label, callback, className = "btn btn-secondary btn-sm", icon) {
    const control = addText(actions, "button", label, className);
    control.type = "button";
    if (icon) {
      const symbol = document.createElement("span");
      symbol.className = "planner-action-icon";
      symbol.setAttribute("aria-hidden", "true");
      symbol.textContent = icon;
      control.prepend(symbol);
    }
    control.addEventListener("click", async () => {
      control.disabled = true;
      notice.textContent = "";
      try {
        const updated = await callback();
        if (updated) {
          onUpdate(updated);
          window.dispatchEvent(new Event("travel:active-trip-changed"));
        }
      } catch (error) {
        notice.textContent = error.message;
      } finally {
        control.disabled = false;
      }
    });
  }

  if (!trip?.is_active) {
    button("Áp dụng lịch trình", activate, activateClass, activateIcon);
    return;
  }
  addText(actions, "span", "Đang áp dụng", "trip-active-badge");
  if (trip.is_completed) {
    const recap = addText(actions, "a", "Xuất Frame", "btn btn-primary btn-sm");
    recap.href = `photo-frame.html?trip=${encodeURIComponent(trip.id)}`;
    return;
  }

  button("Kết thúc chuyến đi sớm", async () => {
    if (!window.confirm("Kết thúc chuyến đi ngay để mở đánh giá và xuất frame?")) return null;
    const result = await tripRequest(tripPath(trip.id, "finish"), { method: "PUT" });
    return result.itinerary;
  });

  const weather = document.createElement("section");
  weather.className = "trip-weather";
  addText(weather, "h3", "Trợ lý thời tiết");
  const forecast = addText(weather, "div", "Đang tải dự báo…");
  weatherContainer.append(weather);
  let lastRequestedDay = "";

  async function refresh() {
    const day = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Ho_Chi_Minh" }).format(new Date());
    if (day === lastRequestedDay || !weather.isConnected) return;
    lastRequestedDay = day;
    forecast.replaceChildren();
    try {
      const data = await tripRequest(tripPath(trip.id, "weather"));
      if (data.status === "completed") {
        onUpdate((await tripRequest(tripPath(trip.id))).itinerary);
      } else if (data.status === "countdown") {
        addText(forecast, "p", `Còn ${data.days_until_start} ngày đến chuyến đi. Dự báo chi tiết bắt đầu trước ngày khởi hành ${data.lead_days} ngày.`);
      } else if (data.status === "ready") {
        const daily = document.createElement("ul");
        forecast.append(daily);
        for (const entry of data.days) {
          const temperature = entry.min == null ? "" : ` · ${Math.round(entry.min)}–${Math.round(entry.max)} °C`;
          const rain = entry.rain == null ? "" : ` · Khả năng mưa đến ${entry.rain}%`;
          addText(daily, "li", formatTripDate(entry.date) + temperature + rain);
        }
        for (const alert of data.alerts) {
          const card = document.createElement("article");
          card.className = "trip-weather-alert";
          forecast.append(card);
          addText(card, "strong", `${formatTripDate(alert.date)} · ${alert.time} · ${alert.place}`);
          addText(card, "p", alert.conditions.join(" · "));
          if (alert.alternatives.length) addText(card, "p", "Gợi ý trong nhà gần đó: " + alert.alternatives.join(", "));
          if (alert.conditions.includes("Dông hoặc gió giật mạnh")) addText(card, "p", "Cân nhắc hoãn di chuyển và theo dõi cảnh báo địa phương.");
        }
        const source = addText(forecast, "a", "Dữ liệu dự báo từ OpenWeather · mỗi 3 giờ");
        source.href = "https://openweathermap.org/api/forecast5";
      } else {
        addText(forecast, "p", "Chưa có dự báo cho các khung giờ trong chuyến đi.");
      }
    } catch (error) {
      addText(forecast, "p", error.message);
      const retry = addText(forecast, "button", "Thử lại", "btn btn-secondary btn-sm");
      retry.type = "button";
      retry.onclick = () => { lastRequestedDay = ""; refresh(); };
    }
  }

  refresh();
  const timer = setInterval(() => {
    if (!weather.isConnected) clearInterval(timer);
    else refresh();
  }, 60_000);
}
