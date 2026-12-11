let dialog;
let stylesheetLoaded = false;

function text(parent, tag, value, className) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (className) node.className = className;
  parent.append(node);
  return node;
}

function openPlaceDetails(place, city) {
  if (!dialog) {
    dialog = document.createElement("dialog");
    dialog.className = "weather-place-dialog";
    dialog.setAttribute("aria-labelledby", "weather-place-title");
    document.body.append(dialog);
  }
  dialog.replaceChildren();
  const header = document.createElement("header");
  dialog.append(header);
  const heading = text(header, "h2", place.name);
  heading.id = "weather-place-title";
  const close = text(header, "button", "×", "weather-place-close");
  close.type = "button";
  close.setAttribute("aria-label", "Đóng chi tiết");
  close.addEventListener("click", () => dialog.close());

  const body = document.createElement("div");
  body.className = "weather-place-body";
  dialog.append(body);
  const typeLabels = { Attraction: "Tham quan", Restaurant: "Ăn uống", "Café": "Cà phê", Cafe: "Cà phê" };
  text(body, "p", [city, typeLabels[place.type], "Trong nhà"].filter(Boolean).join(" · "), "weather-place-meta");
  if (place.description) text(body, "p", place.description);
  const facts = document.createElement("dl");
  body.append(facts);
  const currency = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
  const rows = [
    ["Địa chỉ", place.address],
    ["Giờ mở cửa", place.open_time && place.close_time ? `${place.open_time}–${place.close_time}` : ""],
    ["Chi phí dự kiến", place.avg_price == null ? "" : place.avg_price === 0 ? "Miễn phí" : `${currency.format(place.avg_price)} / người`],
    ["Cách điểm đề xuất đổi", place.distance_km == null ? "" : `${place.distance_km.toLocaleString("vi-VN")} km`],
    ["Đánh giá", place.rating > 0 ? `${Number(place.rating).toLocaleString("vi-VN")} / 5` : ""]
  ];
  for (const [label, value] of rows) {
    if (!value) continue;
    const row = document.createElement("div");
    facts.append(row);
    text(row, "dt", label);
    text(row, "dd", value);
  }
  const map = text(body, "a", "Xem trên Google Maps ↗", "btn btn-secondary btn-sm");
  const query = [place.name, place.address, city].filter(Boolean).join(", ");
  map.href = "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(query);
  map.target = "_blank";
  map.rel = "noopener noreferrer";
  dialog.showModal();
  body.scrollTop = 0;
}

export function renderWeatherAlternatives(parent, alert) {
  const places = alert.alternative_places || [];
  if (!places.length) return;
  if (!stylesheetLoaded) {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("../css/weather-place-details.css", import.meta.url).href;
    document.head.append(stylesheet);
    stylesheetLoaded = true;
  }
  const line = document.createElement("div");
  line.className = "weather-place-options";
  parent.append(line);
  text(line, "span", "Có thể đổi qua");
  for (const place of places) {
    const button = text(line, "button", place.name, "weather-place-option");
    button.type = "button";
    button.setAttribute("aria-haspopup", "dialog");
    button.addEventListener("click", () => openPlaceDetails(place, alert.city));
  }
}
