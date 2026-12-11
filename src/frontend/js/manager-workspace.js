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

function renderSubmissions(counts) {
  for (const control of filterButtons) {
    const count = counts?.[control.dataset.status];
    control.textContent = filterLabels.get(control) + (Number.isInteger(count) ? ` (${numberFormat.format(count)})` : "");
  }
  status.textContent = items.length ? numberFormat.format(items.length) + " đề xuất" : "Không có đề xuất trong mục này.";
  list.innerHTML = items.map(item => `<details class="submission-item">
    <summary>
      <span><strong>${escapeText(item.name)}</strong><small>${escapeText(item.city)} · ${escapeText(typeLabels[item.type] || item.type)}</small></span>
      <span class="admin-workspace-badge">${statusLabels[item.status] || ""}</span>
    </summary>
    <div class="submission-detail">
      <dl>
        <div><dt>Khu vực</dt><dd>${escapeText(item.area || "Trung tâm")}</dd></div>
        <div><dt>Chi phí dự kiến</dt><dd>${numberFormat.format(Number(item.avg_price || 0))} ₫</dd></div>
        <div><dt>Địa chỉ</dt><dd>${escapeText(item.new_address || "Chưa cung cấp")}</dd></div>
        <div><dt>Người gửi</dt><dd>${escapeText(item.submitted_by_name || item.submitted_by)}</dd></div>
        ${item.review_note ? `<div><dt>Ghi chú</dt><dd>${escapeText(item.review_note)}</dd></div>` : ""}
      </dl>
      ${item.status === "pending" ? `<div class="admin-workspace-actions">
        ${button("approve", item.id, "Duyệt và thêm", true)}${button("reject", item.id, "Từ chối")}
      </div>` : ""}
    </div>
  </details>`).join("");
}

function confirmRoleChange(user, nextRole) {
  const dialog = document.getElementById("role-dialog");
  document.getElementById("role-dialog-user").textContent = [user.name, user.email].filter(Boolean).join(" · ");
  document.getElementById("role-dialog-change").textContent = roleLabel(user.role) + " → " + roleLabel(nextRole);
  dialog.returnValue = "cancel";
  dialog.showModal();
  return new Promise(resolve => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "confirm"), { once: true });
  });
}

async function load() {
  const id = ++requestId;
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
  }
}

async function init() {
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
      note = prompt("Lý do từ chối (tùy chọn)");
      if (note === null) return;
    } else if (!confirm("Duyệt và thêm điểm này vào danh mục?")) {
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
