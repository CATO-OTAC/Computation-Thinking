const encoder = new TextEncoder();
const vietnamOffset = 7 * 60 * 60 * 1000;

function textValue(value) {
  return String(value ?? "")
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "")
    .replace(/\\/g, "\\\\")
    .replace(/\r\n|\r|\n/g, "\\n")
    .replace(/([;,])/g, "\\$1");
}

function fold(line) {
  const lines = [];
  let part = "";
  let bytes = 0;
  for (const character of line) {
    const width = encoder.encode(character).length;
    if (bytes + width > 75) {
      lines.push(part);
      part = " ";
      bytes = 1;
    }
    part += character;
    bytes += width;
  }
  return [...lines, part].join("\r\n");
}

function calendarTime(timestamp) {
  return new Date(timestamp).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

export function buildTripCalendar(trip, days, now = new Date()) {
  const date = trip.start_date;
  const start = Date.parse(date + "T00:00:00Z");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !Number.isFinite(start) ||
      new Date(start).toISOString().slice(0, 10) !== date || !days.length) {
    throw new Error("Lịch trình chưa có ngày bắt đầu hoặc hoạt động hợp lệ.");
  }

  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Group 02//Smart Travel Planner//VI", "CALSCALE:GREGORIAN"];
  let eventCount = 0;
  for (const day of days) {
    if (!Number.isInteger(day.day_number) || day.day_number < 1) {
      throw new Error("Không đọc được số thứ tự ngày trong lịch trình.");
    }
    const dayStart = start + (day.day_number - 1) * 86400000;
    for (const [index, activity] of day.activities.entries()) {
      const times = /^(\d{2}):(\d{2})\s*[-–]\s*(\d{2}):(\d{2})$/.exec(activity.time);
      if (!times) throw new Error("Không đọc được giờ của một hoạt động.");
      const [hour, minute, endHour, endMinute] = times.slice(1).map(Number);
      const from = hour * 60 + minute;
      const to = endHour * 60 + endMinute;
      if (hour > 23 || endHour > 23 || minute > 59 || endMinute > 59 || to <= from) {
        throw new Error("Một hoạt động có giờ bắt đầu hoặc kết thúc không hợp lệ.");
      }
      const location = [activity.place.new_address || activity.place.address, day.city].filter(Boolean).join(", ");
      const placeId = encodeURIComponent(String(activity.place.stt ?? activity.place.name));
      const cityId = encodeURIComponent(String(day.city ?? ""));
      lines.push(
        "BEGIN:VEVENT",
        `UID:${date}-${day.day_number}-${index + 1}-${cityId}-${placeId}@group02.travel`,
        `DTSTAMP:${calendarTime(now)}`,
        `DTSTART:${calendarTime(dayStart + from * 60000 - vietnamOffset)}`,
        `DTEND:${calendarTime(dayStart + to * 60000 - vietnamOffset)}`,
        `SUMMARY:${textValue(activity.place.name || activity.category)}`,
        `LOCATION:${textValue(location)}`,
        `DESCRIPTION:${textValue([`Ngày ${day.day_number}`, activity.category, activity.note].filter(Boolean).join("\n"))}`,
        "END:VEVENT",
      );
      eventCount++;
    }
  }
  if (!eventCount) throw new Error("Lịch trình chưa có hoạt động để tải.");
  return [...lines, "END:VCALENDAR"].map(fold).join("\r\n") + "\r\n";
}
