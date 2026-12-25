const tokenInput = document.getElementById("admin-token");
const tokenState = document.getElementById("token-state");
const statusBox = document.getElementById("admin-status");
const appsBox = document.getElementById("admin-apps");

let token = localStorage.getItem("nfs_admin_token") || "";
tokenInput.value = token;
tokenState.textContent = token ? "المفتاح محفوظ في هذا المتصفح." : "يُحفظ في هذا المتصفح فقط.";

function setStatus(message, kind = "") {
  statusBox.hidden = false;
  statusBox.className = `status ${kind}`.trim();
  statusBox.textContent = message;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[ch]));
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (token) headers.set("X-Admin-Token", token);
  const response = await fetch(path, { ...options, headers });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `HTTP ${response.status}`);
  }
  return data;
}

document.getElementById("save-token").addEventListener("click", () => {
  token = tokenInput.value.trim();
  localStorage.setItem("nfs_admin_token", token);
  tokenState.textContent = token ? "تم حفظ المفتاح." : "لم يتم إدخال مفتاح.";
  loadApps();
});

async function loadApps() {
  if (!token) {
    appsBox.innerHTML = '<p class="muted">أدخل مفتاح الإدارة أولاً.</p>';
    return;
  }
  appsBox.innerHTML = '<p class="muted">جارٍ التحميل…</p>';
  try {
    const data = await api("/api/v1/admin/apps?limit=100");
    if (!data.items.length) {
      appsBox.innerHTML = '<p class="muted">لا توجد تطبيقات بعد.</p>';
      return;
    }
    appsBox.innerHTML = data.items.map((app) => {
      const release = app.current_release;
      return `
        <div class="admin-row" data-slug="${escapeHtml(app.slug)}">
          <div>
            <b>${escapeHtml(app.name)}</b>
            <div class="meta">${escapeHtml(app.slug)} · ${release ? "v" + escapeHtml(release.version_name) : "بلا إصدار"} · ${app.is_published ? "منشور" : "مسودة"} · ⬇ ${app.downloads}</div>
          </div>
          <div class="actions">
            ${app.is_published
              ? `<button class="btn btn-small" data-action="unpublish">إخفاء</button>`
              : `<button class="btn btn-small btn-primary" data-action="publish">نشر</button>`}
            <a class="btn btn-small" href="/app/${encodeURIComponent(app.slug)}" target="_blank">عرض</a>
            <button class="btn btn-small" data-action="delete">حذف</button>
          </div>
        </div>`;
    }).join("");
  } catch (error) {
    appsBox.innerHTML = `<p class="muted">${escapeHtml(error.message)}</p>`;
  }
}

appsBox.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const row = button.closest(".admin-row");
  const slug = row.dataset.slug;
  const action = button.dataset.action;
  if (action === "delete" && !confirm(`حذف ${slug} وكل إصداراته؟`)) return;
  try {
    if (action === "delete") {
      await api(`/api/v1/admin/apps/${encodeURIComponent(slug)}`, { method: "DELETE" });
      setStatus("تم حذف التطبيق.", "ok");
    } else {
      await api(`/api/v1/admin/apps/${encodeURIComponent(slug)}/${action}`, { method: "POST" });
      setStatus(action === "publish" ? "تم النشر." : "تم الإخفاء.", "ok");
    }
    loadApps();
  } catch (error) {
    setStatus(error.message, "err");
  }
});

document.getElementById("reload-apps").addEventListener("click", loadApps);

document.getElementById("app-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  data.set("is_open_source", form.elements.is_open_source.checked ? "true" : "false");
  data.set("publish", form.elements.publish.checked ? "true" : "false");
  setStatus("جارٍ رفع الملف وتحليل APK…");
  try {
    const app = await api("/api/v1/admin/apps", { method: "POST", body: data });
    setStatus(`تم إنشاء ${app.name} (${app.package_name}).`, "ok");
    form.reset();
    loadApps();
  } catch (error) {
    setStatus(error.message, "err");
  }
});

document.getElementById("release-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const slug = form.elements.slug.value.trim();
  const data = new FormData(form);
  data.set("publish", form.elements.publish.checked ? "true" : "false");
  setStatus("جارٍ إضافة الإصدار…");
  try {
    const app = await api(`/api/v1/admin/apps/${encodeURIComponent(slug)}/releases`, {
      method: "POST",
      body: data,
    });
    setStatus(`تمت إضافة الإصدار إلى ${app.name}.`, "ok");
    form.reset();
    loadApps();
  } catch (error) {
    setStatus(error.message, "err");
  }
});

if (token) loadApps();
