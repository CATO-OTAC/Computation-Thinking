import { SessionStorage } from "./api.js?v=12";
import { renderWeatherAlternatives } from "./weather-place-details.js";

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
  const weather = document.createElement("section");
  weather.className = "trip-weather";
  weather.tabIndex = -1;
  addText(weather, "h3", "Trợ lý thời tiết");
  weatherContainer.append(weather);
  if (weatherContainer !== container) {
    const viewWeather = addText(actions, "button", "Xem thời tiết", "btn btn-secondary btn-sm");
    viewWeather.type = "button";
    viewWeather.addEventListener("click", () => {
      weather.focus({ preventScroll: true });
      weather.scrollIntoView({ block: "start" });
    });
  }
  if (trip.is_completed) {
    addText(weather, "p", "Chuyến đi đã kết thúc. Dự báo và gợi ý hành lý áp dụng cho các chuyến đi sắp tới hoặc đang diễn ra.");
    const recap = addText(actions, "a", "Xuất Frame", "btn btn-primary btn-sm");
    recap.href = `photo-frame.html?trip=${encodeURIComponent(trip.id)}`;
    return;
  }

  button("Kết thúc chuyến đi sớm", async () => {
    if (!window.confirm("Kết thúc chuyến đi ngay để mở đánh giá và xuất frame?")) return null;
    const result = await tripRequest(tripPath(trip.id, "finish"), { method: "PUT" });
    return result.itinerary;
  });

  const forecast = addText(weather, "div", "Đang tải dự báo…");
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
        if (!data.alerts.length) addText(forecast, "p", "Chưa có cảnh báo cho các khung giờ đã có dự báo.");
        for (const alert of data.alerts) {
          const card = document.createElement("article");
          card.className = "trip-weather-alert";
          forecast.append(card);
          addText(card, "strong", `${formatTripDate(alert.date)} · ${alert.time} · ${alert.place}`);
          addText(card, "p", alert.conditions.join(" · "));
          renderWeatherAlternatives(card, alert);
          if (alert.conditions.includes("Dông hoặc gió giật mạnh")) addText(card, "p", "Cân nhắc hoãn di chuyển và theo dõi cảnh báo địa phương.");
        }
        if (data.packing?.length) {
          const packing = document.createElement("section");
          packing.className = "trip-weather-packing";
          forecast.append(packing);
          addText(packing, "h4", "Hành lý theo thời tiết");
          for (const item of data.packing) {
            const label = document.createElement("label");
            const check = document.createElement("input");
            check.type = "checkbox";
            const copy = document.createElement("span");
            addText(copy, "strong", item.title);
            addText(copy, "small", item.reason + " " + item.dates.map(formatTripDate).join(", "));
            label.append(check, copy);
            packing.append(label);
          }
        } else {
          addText(forecast, "p", "Chưa có gợi ý hành lý bổ sung theo dự báo.");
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
