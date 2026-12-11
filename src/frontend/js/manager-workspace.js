import { AuthAPI, SessionStorage } from "./api.js?v=11";

const workspace = document.body.dataset.workspace;
const filter = document.getElementById("workspace-filter");
const list = document.getElementById("workspace-list");
const status = document.getElementById("workspace-status");
const resource = workspace === "users" ? "users" : "poi-submissions";
const statusLabels = { pending: "Chờ duyệt", approved: "Đã duyệt", rejected: "Đã từ chối" };
const typeLabels = { Attraction: "Tham quan", Restaurant: "Ăn uống", "Café": "Cà phê", Accommodation: "Lưu trú" };
const numberFormat = new Intl.NumberFormat("vi-VN");
let items = [];
let requestId = 0;

function escapeText(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

async function request(path, method = "GET", body) {
  const response = await fetch("/api/manager/" + path, {
    method,
    headers: { Authorization: "Bearer " + SessionStorage.getToken(), "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (response.status === 401 || response.status === 403) location.replace("login.html");
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Không thể hoàn thành thao tác.");
  return data;
}

function button(action, id, label, primary = false) {
  const style = primary ? "admin-btn-primary" : "admin-btn-outline";
  return `<button type="button" class="btn ${style}" data-action="${action}" data-id="${escapeText(id)}">${label}</button>`;
}

function roleLabel(role) {
  return role === "manager" ? "Quản trị viên" : "Du khách";
}

function renderUsers() {
  const query = filter.value.trim().toLowerCase();
  const role = document.getElementById("workspace-role").value;
  const visible = items.filter(user =>
    (!role || user.role === role) &&
    [user.name, user.email].some(value => String(value ?? "").toLowerCase().includes(query))
  );
  status.textContent = visible.length ? numberFormat.format(visible.length) + " tài khoản" : "Không tìm thấy tài khoản phù hợp.";
  list.innerHTML = visible.map(user => `<tr>
    <th scope="row">${escapeText(user.name || "Người dùng")}</th>
    <td>${escapeText(user.email)}</td>
    <td><span class="admin-workspace-badge" data-role="${user.role === "manager" ? "manager" : "traveler"}">${roleLabel(user.role)}</span></td>
    <td>${button(user.role === "manager" ? "traveler" : "manager", user.id, "Đổi vai trò")}</td>
  </tr>`).join("");
}

let selectedStatus = "pending";
const filterButtons = [...filter.querySelectorAll("[data-status]")];
const filterLabels = new Map(filterButtons.map(control => [control, control.textContent]));

const submissionSpaceLabels = { Indoor: "Trong nhà", Outdoor: "Ngoài trời", Both: "Trong nhà và ngoài trời" };
const submissionDateFormat = new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh"
});

function formatSubmissionDate(value) {
  const date = new Date(value || "");
  return Number.isNaN(date.getTime()) ? "" : submissionDateFormat.format(date);
}

function submissionField(label, value, wide = false) {
  return `<div${wide ? ' class="submission-note"' : ""}><dt>${label}</dt><dd>${value ? escapeText(value) : '<span class="submission-missing">Chưa cung cấp</span>'}</dd></div>`;
}

function submissionLink(value) {
  try {
    const url = new URL(value);
    if (url.protocol === "http:" || url.protocol === "https:") {
      return `<div class="submission-note"><dt>Liên kết tham khảo</dt><dd><a href="${escapeText(url.href)}" target="_blank" rel="noopener noreferrer">${escapeText(url.href)}</a></dd></div>`;
    }
  } catch {
    return submissionField("Liên kết tham khảo", value, true);
  }
  return submissionField("Liên kết tham khảo", value, true);
}

function renderSubmissions(counts) {
  for (const control of filterButtons) {
    const count = counts?.[control.dataset.status];
    control.textContent = filterLabels.get(control) + (Number.isInteger(count) ? ` (${numberFormat.format(count)})` : "");
  }
  status.textContent = items.length ? numberFormat.format(items.length) + " đề xuất" : "Không có đề xuất trong mục này.";
  list.innerHTML = items.map(item => `<details class="submission-item">
    <summary>
      <span class="submission-heading"><strong>${escapeText(item.name)}</strong><small>${escapeText(item.city)} · ${escapeText(typeLabels[item.type] || item.type)}</small></span>
      <span class="admin-workspace-badge submission-status" data-status="${escapeText(item.status)}">${statusLabels[item.status] || ""}</span>
    </summary>
    <div class="submission-detail">
      <div class="submission-groups">
        <section class="submission-group">
          <h2>Địa điểm</h2>
          <dl>
            ${submissionField("Thành phố", item.city)}
            ${submissionField("Loại hình", typeLabels[item.type] || item.type)}
            ${submissionField("Khu vực", item.area)}
            ${submissionField("Không gian hoạt động", submissionSpaceLabels[item.weather_suitability] || item.weather_suitability)}
            ${submissionField("Địa chỉ", item.new_address, true)}
            ${submissionLink(item.link)}
            ${item.description ? submissionField("Lý do đề xuất", item.description, true) : ""}
          </dl>
        </section>
        <section class="submission-group">
          <h2>Thông tin hoạt động</h2>
          <dl>
            ${submissionField("Chi phí dự kiến", item.avg_price == null || item.avg_price === "" ? "" : `${numberFormat.format(item.avg_price)} ₫`)}
            ${submissionField("Giờ mở cửa", item.open_time)}
            ${submissionField("Giờ đóng cửa", item.close_time)}
            ${submissionField("Điểm đánh giá", item.rating ? `${numberFormat.format(item.rating)} / 5` : "")}
            ${submissionField("Thẻ sở thích", Array.isArray(item.vibes) ? item.vibes.join(", ") : "", true)}
          </dl>
        </section>
        <section class="submission-group">
          <h2>Thông tin gửi và duyệt</h2>
          <dl>
            ${submissionField("Người gửi", item.submitted_by_name || item.submitted_by)}
            ${submissionField("Thời gian gửi", formatSubmissionDate(item.submitted_at))}
            ${item.status !== "pending" ? submissionField("Người xử lý", item.reviewed_by) + submissionField("Thời gian xử lý", formatSubmissionDate(item.reviewed_at)) : ""}
            ${item.review_note ? submissionField("Ghi chú xử lý", item.review_note, true) : ""}
          </dl>
        </section>
      </div>
      ${item.status === "pending" ? `<footer class="admin-workspace-actions submission-actions">
        ${button("reject", item.id, "Từ chối")}
        ${button("approve", item.id, "Duyệt", true)}
      </footer>` : ""}
    </div>
  </details>`).join("");
}

function confirmRoleChange(user, nextRole) {
  const dialog = document.getElementById("role-dialog");
  document.getElementById("role-dialog-user").textContent = user.name || "Người dùng";
  document.getElementById("role-dialog-email").textContent = user.email || "—";
  document.getElementById("role-dialog-current").textContent = roleLabel(user.role);
  document.getElementById("role-dialog-next").textContent = roleLabel(nextRole);
  dialog.returnValue = "cancel";
  dialog.showModal();
  return new Promise(resolve => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "confirm"), { once: true });
  });
}

function requestRejectionNote(submission) {
  const dialog = document.getElementById("reject-dialog");
  const note = document.getElementById("reject-note");
  document.getElementById("reject-place").textContent = submission.name;
  note.value = "";
  dialog.returnValue = "cancel";
  dialog.showModal();
  return new Promise(resolve => {
    dialog.addEventListener("close", () => {
      resolve(dialog.returnValue === "confirm" ? note.value.trim() : null);
    }, { once: true });
  });
}

async function load() {
  const id = ++requestId;
  const refreshButton = document.getElementById("admin-refresh");
  refreshButton.disabled = true;
  status.textContent = "Đang tải dữ liệu…";
  list.replaceChildren();
  try {
    const query = workspace === "submissions" ? "?status=" + encodeURIComponent(selectedStatus) : "";
    const data = await request(resource + query);
    if (id !== requestId) return;
    items = data[workspace] || [];
    if (workspace === "users") renderUsers();
    else renderSubmissions(data.counts);
  } catch (error) {
    if (id === requestId) status.textContent = error.message;
  } finally {
    if (id === requestId) refreshButton.disabled = false;
  }
}

async function init() {
  document.getElementById("admin-refresh").addEventListener("click", load);
  try {
    const { user } = await AuthAPI.getMe();
    if (user?.role !== "manager") throw new Error();
    document.getElementById("nav-username").textContent = user.name;
  } catch {
    location.replace("login.html");
    return;
  }
  document.getElementById("manager-logout").addEventListener("click", async event => {
    event.preventDefault();
    await AuthAPI.logout();
    location.assign("login.html");
  });
  if (workspace === "users") {
    filter.addEventListener("input", renderUsers);
    document.getElementById("workspace-role").addEventListener("change", renderUsers);
  } else {
    for (const control of filterButtons) {
      control.addEventListener("click", () => {
        selectedStatus = control.dataset.status;
        for (const tab of filterButtons) tab.setAttribute("aria-pressed", String(tab === control));
        load();
      });
    }
  }

  list.addEventListener("click", async event => {
    const target = event.target.closest("button[data-action]");
    if (!target) return;
    const { action, id } = target.dataset;
    let note;
    if (workspace === "users") {
      const user = items.find(item => String(item.id) === id);
      if (!user || !await confirmRoleChange(user, action)) return;
    } else if (action === "reject") {
      const submission = items.find(item => String(item.id) === id);
      if (!submission) return;
      note = await requestRejectionNote(submission);
      if (note === null) return;
    } else if (!confirm("Duyệt và thêm điểm này vào danh sách địa điểm ?")) {
      return;
    }
    const encodedId = encodeURIComponent(id);
    const buttons = [...list.querySelectorAll("button")];
    buttons.forEach(control => { control.disabled = true; });
    try {
      if (workspace === "users") await request(resource + "/" + encodedId + "/role", "PATCH", { role: action });
      else await request(resource + "/" + encodedId + "/" + action, "POST", {
        review_note: note ?? "Đã duyệt bởi Quản trị viên"
      });
      await load();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      buttons.forEach(control => { control.disabled = false; });
    }
  });
  await load();
}

init();
