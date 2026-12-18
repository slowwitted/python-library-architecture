/**
 * کنترلر خالص جاوااسکریپت نسخه وب کتابخانه (بدون فریم‌ورک).
 */
const state = {
  storageMode: "memory",
  token: null,
  user: null,
  supportsPasswordChange: false,
  clientAdapter: null,
  activeTab: "books",
  ebookVisitId: `visit_${Date.now()}`
};

const ROLE_FA = {
  member: "کاربر / عضو",
  librarian: "متصدی کتابخانه",
  finance: "امور مالی",
  manager: "مدیر کتابخانه"
};

const BOOK_TYPE_FA = {
  standard: "عادی (تک‌جلدی)",
  multi_volume: "چندجلدی",
  manuscript: "خطی / نایاب",
  ebook: "الکترونیکی"
};

function escapeHtml(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(msg, type = "auto") {
  const el = document.getElementById("toast");
  const text = String(msg ?? "");
  let resolved = type;
  if (resolved === "auto") {
    if (/(خطا|مسدود|عدم دسترسی|مجوز|نامعتبر|نادرست|ممنوع|سقف مجاز)/i.test(text)) {
      resolved = "error";
    } else if (/(هشدار|محدود|بدهی|تأخیر|خسارت)/i.test(text)) {
      resolved = "warning";
    } else if (/(موفق|انجام شد|ذخیره شد|ثبت شد|تسویه شد|اضافه شد|صادر شد|به‌روزرسانی شد)/i.test(text)) {
      resolved = "success";
    } else {
      resolved = "info";
    }
  }
  const icons = { success: "✅", error: "⛔", warning: "⚠️", info: "ℹ️" };
  el.className = `toast toast-${resolved}`;
  el.textContent = `${icons[resolved] || "ℹ️"} ${text}`;
  el.style.display = "block";
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => { el.style.display = "none"; }, 3800);
}

window.quickFill = function (username) {
  document.getElementById("loginUsername").value = username;
  document.getElementById("loginPassword").value = "123";
};

// --- تنظیمات فونت، سایز و حالت شب ---
function initPreferences() {
  const savedFont = localStorage.getItem("lib_ui_font") || "IRANSans";
  const savedSize = localStorage.getItem("lib_ui_size") || "14";
  const savedTheme = localStorage.getItem("lib_ui_theme") || "light";

  document.documentElement.style.setProperty("--app-font", `"${savedFont}", "IRANSans", Tahoma, sans-serif`);
  document.documentElement.style.setProperty("--app-font-size", `${savedSize}px`);
  document.getElementById("fontSelect").value = savedFont;
  document.getElementById("fontSizeRange").value = savedSize;
  if (savedTheme === "dark") document.documentElement.setAttribute("data-theme", "dark");

  document.getElementById("fontSelect").addEventListener("change", (e) => {
    document.documentElement.style.setProperty("--app-font", `"${e.target.value}", "IRANSans", Tahoma, sans-serif`);
  });
  document.getElementById("fontSizeRange").addEventListener("input", (e) => {
    document.documentElement.style.setProperty("--app-font-size", `${e.target.value}px`);
  });
  document.getElementById("saveFontDefaultBtn").addEventListener("click", () => {
    localStorage.setItem("lib_ui_font", document.getElementById("fontSelect").value);
    localStorage.setItem("lib_ui_size", document.getElementById("fontSizeRange").value);
    showToast("فونت و اندازه نمایش به‌عنوان پیش‌فرض ذخیره شد.");
  });
  document.getElementById("darkModeBtn").addEventListener("click", () => {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const next = isDark ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("lib_ui_theme", next);
  });
}

// --- ارتباط یکپارچه با بک‌اند پایتون یا ذخیره‌ساز مرورگر ---
async function apiCall(method, path, body = {}, query = {}) {
  if (state.storageMode === "localstorage" || state.storageMode === "indexeddb") {
    return await state.clientAdapter.request(method, path, body, query);
  }
  const qs = new URLSearchParams(
    Object.entries(query).filter(([, v]) => v !== "" && v !== null && v !== undefined)
  ).toString();
  const url = qs ? `${path}?${qs}` : path;
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers["X-Auth-Token"] = state.token;
  const res = await fetch(url, {
    method,
    headers,
    body: method === "POST" ? JSON.stringify(body) : undefined
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "خطا در ارتباط با سرور");
  return data;
}

// --- ورود و خروج ---
async function doLogin() {
  const mode = document.querySelector('input[name="storageMode"]:checked').value;
  const username = document.getElementById("loginUsername").value.trim();
  const password = document.getElementById("loginPassword").value;
  state.storageMode = mode;
  state.clientAdapter = (mode === "localstorage" || mode === "indexeddb") ? new ClientStorageAdapter(mode) : null;

  try {
    const data = await apiCall("POST", "/api/login", { username, password, storage: mode });
    state.token = data.token;
    state.user = data.user;
    state.supportsPasswordChange = !!data.supports_password_change;
    state.ebookVisitId = `visit_${Date.now()}`;

    document.getElementById("loginSection").classList.add("hidden");
    document.getElementById("appSection").classList.remove("hidden");
    const badge = document.getElementById("userBadge");
    badge.textContent = `${state.user.full_name} | ${ROLE_FA[state.user.role]} | مخزن: ${mode.toUpperCase()}`;
    badge.classList.remove("hidden");
    document.getElementById("logoutBtn").classList.remove("hidden");
    document.getElementById("changePassBtn").classList.toggle("hidden", !state.supportsPasswordChange);

    buildTabs();
    switchTab(state.user.role === "manager" ? "dashboard" : "books");
    showToast("ورود با موفقیت انجام شد.");
  } catch (err) {
    showToast(`خطا: ${err.message}`);
  }
}

function doLogout() {
  state.token = null;
  state.user = null;
  document.getElementById("appSection").classList.add("hidden");
  document.getElementById("loginSection").classList.remove("hidden");
  document.getElementById("userBadge").classList.add("hidden");
  document.getElementById("logoutBtn").classList.add("hidden");
  document.getElementById("changePassBtn").classList.add("hidden");
}

async function doChangePassword() {
  const old_password = prompt("رمز عبور فعلی را وارد کنید:");
  if (!old_password) return;
  const new_password = prompt("رمز عبور جدید (حداقل ۴ کاراکتر):");
  if (!new_password) return;
  try {
    await apiCall("POST", "/api/change-password", { old_password, new_password });
    showToast("رمز عبور با موفقیت تغییر یافت.");
  } catch (err) {
    showToast(`خطا: ${err.message}`);
  }
}

function buildTabs() {
  const role = state.user.role;
  const tabs = [
    ...(role === "manager" ? [{ id: "dashboard", label: "📊 داشبورد آماری" }] : []),
    { id: "books", label: "📚 کتاب‌ها و موجودی" },
    { id: "search", label: "🔍 جستجوی ترکیبی" },
    { id: "loans", label: "🔄 امانت و تحویل" },
    { id: "manuscripts", label: "📜 نسخ خطی" },
    { id: "ebooks", label: "💻 کتاب الکترونیکی (پرینت ۱۵ صفحه)" },
    ...(role !== "member" ? [{ id: "members", label: "👥 اعضا" }] : []),
    { id: "finance", label: "💰 امور مالی" },
    ...(role !== "member" ? [{ id: "reports", label: "📥 گزارش‌گیری (اکسل/CSV)" }] : []),
    ...(role === "manager" ? [{ id: "rules", label: "⚙️ قوانین کتابخانه" }] : [])
  ];
  const nav = document.getElementById("mainTabs");
  nav.innerHTML = tabs.map((t) => `<button class="tab-btn" data-tab="${t.id}" onclick="switchTab('${t.id}')">${t.label}</button>`).join("");
}

window.switchTab = async function (tabId) {
  state.activeTab = tabId;
  document.querySelectorAll("#mainTabs .tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  const container = document.getElementById("tabContent");
  container.innerHTML = "<div class='card'>در حال بارگذاری...</div>";
  try {
    if (tabId === "dashboard") await renderDashboard(container);
    else if (tabId === "books") await renderBooks(container);
    else if (tabId === "search") await renderSearch(container);
    else if (tabId === "loans") await renderLoans(container);
    else if (tabId === "manuscripts") await renderManuscripts(container);
    else if (tabId === "ebooks") await renderEbooks(container);
    else if (tabId === "members") await renderMembers(container);
    else if (tabId === "finance") await renderFinance(container);
    else if (tabId === "reports") await renderReports(container);
    else if (tabId === "rules") await renderRules(container);
  } catch (err) {
    container.innerHTML = `<div class="card"><span class="badge err">${err.message}</span></div>`;
  }
};

// --- ۱. داشبورد آماری مدیر + مدیریت محدودسازی/مسدودسازی اعضا (دستی و خودکار) ---
const MEMBER_STATUS_FA = {
  active: "فعال",
  restricted: "محدودشده",
  blocked: "مسدودشده"
};

async function renderDashboard(el) {
  const { stats } = await apiCall("GET", "/api/dashboard");
  const byType = stats.books_by_type || {};
  const maxVal = Math.max(1, ...Object.values(byType));
  const bars = Object.entries(byType).map(([k, v]) => `
    <div class="bar-row">
      <div class="bar-label">${escapeHtml(BOOK_TYPE_FA[k] || k)}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.round((v / maxVal) * 100)}%">${v}</div></div>
    </div>`).join("");

  const memberList = stats.member_statuses || [];
  const memberOptions = memberList.map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.member_code)} - ${escapeHtml(m.full_name)}</option>`).join("");
  const memberRows = memberList.map((m) => {
    const cls = m.status === "active" ? "ok" : (m.status === "restricted" ? "warn" : "err");
    return `<tr>
      <td>${escapeHtml(m.member_code)}</td>
      <td>${escapeHtml(m.full_name)}</td>
      <td><span class="badge ${cls}">${escapeHtml(MEMBER_STATUS_FA[m.status] || m.status)}</span></td>
      <td>${m.is_auto_restricted ? "خودکار" : (m.status === "active" ? "-" : "دستی (مدیر)")}</td>
      <td>${m.violation_count || 0}</td>
      <td>${escapeHtml(m.restriction_reason || "-")}</td>
    </tr>`;
  }).join("");

  el.innerHTML = `
    <div class="card">
      <h3>داشبورد آماری مدیر کتابخانه (مخزن فعال: ${escapeHtml(stats.storage_backend)})</h3>
      <div class="kpi-grid">
        <div class="kpi-card"><div>تعداد عناوین کتاب</div><div class="kpi-value">${stats.total_titles}</div></div>
        <div class="kpi-card"><div>اعضای فعال / کل</div><div class="kpi-value">${stats.active_members} / ${stats.total_members}</div></div>
        <div class="kpi-card"><div>اعضای محدود / مسدود</div><div class="kpi-value">${stats.restricted_members || 0} / ${stats.blocked_members || 0}</div></div>
        <div class="kpi-card"><div>امانت‌های فعال</div><div class="kpi-value">${stats.active_loans}</div></div>
        <div class="kpi-card"><div>درآمد تسویه‌شده (تومان)</div><div class="kpi-value">${Number(stats.total_paid_revenue).toLocaleString()}</div></div>
        <div class="kpi-card"><div>مطالبات معوق (تومان)</div><div class="kpi-value">${Number(stats.total_unpaid_dues).toLocaleString()}</div></div>
      </div>
      <h4>توزیع کتاب‌ها بر اساس نوع</h4>
      ${bars}
    </div>
    <div class="card">
      <h3>🛡️ مدیریت محدودیت و مسدودسازی اعضا (دستی و خودکار)</h3>
      <div class="row">
        <div class="col"><label>انتخاب عضو</label><select id="restMemberId">${memberOptions}</select></div>
        <div class="col"><label>وضعیت جدید</label>
          <select id="restStatus">
            <option value="restricted">محدود کردن (منع امانت/رزرو جدید)</option>
            <option value="blocked">مسدود کردن کامل حساب</option>
            <option value="active">رفع محدودیت / فعال‌سازی</option>
          </select>
        </div>
        <div class="col"><label>دلیل (برای محدودیت/مسدودی)</label><input id="restReason" type="text" placeholder="مثلاً آسیب به کتاب یا تخلف انضباطی" /></div>
        <div><button onclick="applyManualRestriction()">اعمال دستی</button></div>
        <div><button class="secondary" onclick="runAutoAudit()">بررسی خودکار همه اعضا</button></div>
      </div>
      <div class="table-wrap" style="margin-top:12px">
        <table>
          <thead><tr><th>کد عضو</th><th>نام</th><th>وضعیت</th><th>نوع اعمال</th><th>تخلفات</th><th>دلیل محدودیت/مسدودی</th></tr></thead>
          <tbody>${memberRows}</tbody>
        </table>
      </div>
    </div>`;
}

window.applyManualRestriction = async function () {
  try {
    await apiCall("POST", "/api/members/restrict", {
      member_id: document.getElementById("restMemberId").value,
      status: document.getElementById("restStatus").value,
      reason: document.getElementById("restReason").value.trim(),
      reset_violations: document.getElementById("restStatus").value === "active"
    });
    showToast("وضعیت محدودیت/مسدودیت عضو به‌روزرسانی شد.");
    switchTab("dashboard");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

window.runAutoAudit = async function () {
  try {
    await apiCall("POST", "/api/members/auto-audit", {});
    showToast("بررسی خودکار اعتبار سالانه، تأخیرها، بدهی‌ها و تخلفات همه اعضا انجام شد.");
    switchTab("dashboard");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۲. کتاب‌ها و موجودی ---
async function renderBooks(el) {
  const { items } = await apiCall("GET", "/api/books");
  const canAdd = ["librarian", "manager"].includes(state.user.role);
  const rows = items.map((b) => {
    const volText = b.book_type === "multi_volume"
      ? Object.entries(b.volumes || {}).map(([k, v]) => `ج${k}: ${v.available}/${v.total}`).join(" | ")
      : `${b.available_copies} / ${b.total_copies}`;
    return `<tr><td>${escapeHtml(b.id)}</td><td>${escapeHtml(b.title)}</td><td>${escapeHtml(b.author)}</td><td>${escapeHtml(b.category)}</td><td>${escapeHtml(BOOK_TYPE_FA[b.book_type] || b.book_type)}</td><td>${escapeHtml(volText)}</td><td>${Number(b.price).toLocaleString()}</td></tr>`;
  }).join("");

  el.innerHTML = `
    ${canAdd ? `
    <div class="card">
      <h3>افزودن کتاب جدید</h3>
      <div class="row">
        <div class="col"><label>شابک</label><input id="bkIsbn" type="text" value="978-600-888-001" /></div>
        <div class="col"><label>عنوان</label><input id="bkTitle" type="text" /></div>
        <div class="col"><label>نویسنده</label><input id="bkAuthor" type="text" /></div>
        <div class="col"><label>نوع</label><select id="bkType"><option value="standard">عادی</option><option value="multi_volume">چندجلدی</option><option value="manuscript">خطی</option><option value="ebook">الکترونیکی</option></select></div>
        <div class="col"><label>تعداد (یا جلد:تعداد)</label><input id="bkCopies" type="text" value="2" /></div>
        <div class="col"><label>قیمت</label><input id="bkPrice" type="number" value="400000" /></div>
        <div><button onclick="addNewBook()">ثبت کتاب</button></div>
      </div>
    </div>` : ""}
    <div class="card table-wrap">
      <h3>فهرست کتاب‌ها و موجودی</h3>
      <table><thead><tr><th>شناسه</th><th>عنوان</th><th>نویسنده</th><th>موضوع</th><th>نوع</th><th>موجودی</th><th>قیمت</th></tr></thead><tbody>${rows}</tbody></table>
    </div>`;
}

window.addNewBook = async function () {
  try {
    const btype = document.getElementById("bkType").value;
    const rawC = document.getElementById("bkCopies").value.trim();
    let volumes = null;
    let total_copies = 1;
    if (btype === "multi_volume") {
      volumes = {};
      rawC.split(",").forEach((p) => { const [k, v] = p.split(":"); if (k && v) volumes[Number(k)] = Number(v); });
    } else {
      total_copies = Number(rawC || 1);
    }
    await apiCall("POST", "/api/books", {
      isbn: document.getElementById("bkIsbn").value,
      title: document.getElementById("bkTitle").value,
      author: document.getElementById("bkAuthor").value,
      book_type: btype,
      total_copies,
      volumes,
      price: Number(document.getElementById("bkPrice").value)
    });
    showToast("کتاب با موفقیت اضافه شد.");
    switchTab("books");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۳. جستجوی تکی و ترکیبی ---
async function renderSearch(el) {
  el.innerHTML = `
    <div class="card">
      <h3>جستجوی تکی و ترکیبی در تمام بخش‌ها</h3>
      <div class="row">
        <div class="col"><label>بخش</label>
          <select id="sDomain">
            <option value="books">همه کتاب‌ها</option>
            <option value="available_books">کتاب‌های موجود</option>
            <option value="members">لیست اعضا</option>
            <option value="loans">کتاب‌های امانت‌رفته</option>
            <option value="finance">پرونده مالی</option>
          </select>
        </div>
        <div class="col"><label>کلیدواژه عمومی</label><input id="sQ" type="text" placeholder="عنوان، نام، کد..." /></div>
        <div class="col"><label>فیلتر دوم (نویسنده / نوع / وضعیت)</label><input id="sF2" type="text" placeholder="مثلاً active یا multi_volume" /></div>
        <div><button onclick="runCombinedSearch()">جستجو</button></div>
      </div>
      <div id="searchResults" class="table-wrap" style="margin-top:12px"></div>
    </div>`;
  runCombinedSearch();
}

window.runCombinedSearch = async function () {
  const dom = document.getElementById("sDomain").value;
  const q = document.getElementById("sQ").value.trim();
  const f2 = document.getElementById("sF2").value.trim();
  const box = document.getElementById("searchResults");
  try {
    let data;
    if (dom === "books") data = await apiCall("GET", "/api/books", {}, { q, author: f2 });
    else if (dom === "available_books") data = await apiCall("GET", "/api/books", {}, { q, author: f2, only_available: "true" });
    else if (dom === "members") data = await apiCall("GET", "/api/members", {}, { q, member_code: f2 });
    else if (dom === "loans") data = await apiCall("GET", "/api/loans", {}, { q, status: f2 });
    else data = await apiCall("GET", "/api/finance", {}, { q, record_type: f2 });
    const items = data.items || [];
    if (!items.length) { box.innerHTML = "<p>موردی یافت نشد.</p>"; return; }
    const keys = Object.keys(items[0]).filter((k) => k !== "ebook_pages" && k !== "volumes").slice(0, 6);
    box.innerHTML = `<table><thead><tr>${keys.map((k) => `<th>${escapeHtml(k)}</th>`).join("")}</tr></thead><tbody>${items.map((it) => `<tr>${keys.map((k) => `<td>${escapeHtml(it[k] ?? "-")}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  } catch (err) { box.innerHTML = `<span class="badge err">${err.message}</span>`; }
};

// --- ۴. امانت و تحویل ---
async function renderLoans(el) {
  const { items } = await apiCall("GET", "/api/loans");
  const canReturn = ["librarian", "manager"].includes(state.user.role);
  const rows = items.map((l) => `
    <tr>
      <td>${l.id}</td><td>${l.member_id}</td><td>${l.book_id}</td><td>${l.volume_number || "-"}</td>
      <td>${l.status}</td><td>${(l.due_date || "").slice(0, 10)}</td><td>${Number(l.late_fine + l.damage_fee).toLocaleString()}</td>
      <td>${canReturn && l.status === "active" ? `<button class="success" onclick="returnLoan('${l.id}')">تحویل</button>` : "-"}</td>
    </tr>`).join("");

  el.innerHTML = `
    <div class="card">
      <h3>امانت گرفتن کتاب (سیاست چندجلدی: مجاز به جلدهای متفاوت، حداکثر ۱ نسخه از هر جلد)</h3>
      <div class="row">
        <div class="col"><label>شناسه کتاب</label><input id="lnBook" type="text" value="bk_003" /></div>
        <div class="col"><label>شناسه عضو</label><input id="lnMem" type="text" value="${state.user.member_id || "mem_002"}" /></div>
        <div class="col"><label>شماره جلد (فقط چندجلدی)</label><input id="lnVol" type="number" placeholder="مثلاً 1 یا 4 یا 12" /></div>
        <div><button onclick="borrowNow()">ثبت امانت</button></div>
      </div>
    </div>
    <div class="card table-wrap">
      <h3>فهرست امانت‌ها</h3>
      <table><thead><tr><th>شناسه</th><th>عضو</th><th>کتاب</th><th>جلد</th><th>وضعیت</th><th>موعد</th><th>جریمه/خسارت</th><th>عملیات</th></tr></thead><tbody>${rows}</tbody></table>
    </div>`;
}

window.borrowNow = async function () {
  try {
    await apiCall("POST", "/api/loans/borrow", {
      book_id: document.getElementById("lnBook").value.trim(),
      member_id: document.getElementById("lnMem").value.trim(),
      volume_number: document.getElementById("lnVol").value.trim() || null
    });
    showToast("امانت با موفقیت ثبت شد.");
    switchTab("loans");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

window.returnLoan = async function (loanId) {
  const dmg = prompt("سطح آسیب کتاب (none / minor / moderate / severe / lost):", "none");
  if (!dmg) return;
  try {
    const res = await apiCall("POST", "/api/loans/return", { loan_id: loanId, damage_level: dmg });
    showToast(`تحویل شد. جریمه تأخیر: ${res.late_fine} | خسارت: ${res.damage_fee}`);
    switchTab("loans");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۵. نسخ خطی ---
async function renderManuscripts(el) {
  const { items } = await apiCall("GET", "/api/manuscripts");
  const canApprove = ["librarian", "manager"].includes(state.user.role);
  const rows = items.map((m) => `
    <tr>
      <td>${m.id}</td><td>${m.member_id}</td><td>${m.book_id}</td><td>${m.queue_position}</td>
      <td>${m.status}</td><td>${m.permission_code || "-"}</td><td>${m.appointment_date || "-"} ${m.appointment_slot || ""}</td>
      <td>${canApprove && m.status === "waiting_queue" ? `<button onclick="scheduleMs('${m.id}')">صدور مجوز و نوبت</button>` : "-"}</td>
    </tr>`).join("");
  el.innerHTML = `
    <div class="card">
      <h3>صف انتظار و سالن مخصوص مطالعه نسخ خطی</h3>
      <div class="row">
        <div class="col"><label>شناسه کتاب خطی</label><input id="msBook" type="text" value="bk_004" /></div>
        <div class="col"><label>شناسه عضو</label><input id="msMem" type="text" value="${state.user.member_id || "mem_003"}" /></div>
        <div class="col"><label>توضیحات پژوهش</label><input id="msNotes" type="text" value="مطالعه تخصصی در سالن خطی" /></div>
        <div><button onclick="reqManuscript()">ثبت در صف انتظار</button></div>
      </div>
    </div>
    <div class="card table-wrap">
      <table><thead><tr><th>شناسه</th><th>عضو</th><th>کتاب خطی</th><th>نوبت صف</th><th>وضعیت</th><th>مجوز</th><th>وقت سالن</th><th>عملیات</th></tr></thead><tbody>${rows}</tbody></table>
    </div>`;
}

window.reqManuscript = async function () {
  try {
    await apiCall("POST", "/api/manuscripts/request", {
      book_id: document.getElementById("msBook").value.trim(),
      member_id: document.getElementById("msMem").value.trim(),
      notes: document.getElementById("msNotes").value.trim()
    });
    showToast("درخواست شما در صف انتظار ثبت شد.");
    switchTab("manuscripts");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

window.scheduleMs = async function (reqId) {
  const date = prompt("تاریخ مطالعه در سالن مخصوص (مثلاً 1405-10-20):", "1405-10-20");
  const slot = prompt("بازه زمانی (مثلاً 10:00-12:00):", "10:00-12:00");
  if (!date || !slot) return;
  try {
    await apiCall("POST", "/api/manuscripts/schedule", { request_id: reqId, appointment_date: date, appointment_slot: slot });
    showToast("مجوز و وقت سالن مخصوص صادر شد.");
    switchTab("manuscripts");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۶. کتاب الکترونیکی (فقط‌خواندنی + شبیه‌سازی پرینت حداکثر ۱۵ صفحه) ---
async function renderEbooks(el) {
  const ebook = await apiCall("GET", "/api/ebooks/bk_005");
  window.__currentEbook = ebook;
  window.__currentPageIdx = 0;

  el.innerHTML = `
    <div class="card">
      <h3>💻 مطالعه فقط‌خواندنی: ${ebook.title} (${ebook.total_pages} صفحه)</h3>
      <div class="row" style="margin-bottom:8px;align-items:center">
        <button class="secondary" onclick="moveEbookPage(-1)">صفحه قبل</button>
        <span id="ebookPageIndicator" class="badge">صفحه 1 از ${ebook.total_pages}</span>
        <button class="secondary" onclick="moveEbookPage(1)">صفحه بعد</button>
        <button class="secondary" onclick="resetEbookVisit()">شروع مراجعه جدید (ریست سهمیه ۱۵ صفحه)</button>
      </div>
      <div id="ebookReaderBox" class="ebook-reader">${ebook.pages[0] || ""}</div>
    </div>
    <div class="card">
      <h3>🖨️ شبیه‌سازی پرینت (حداکثر ${ebook.max_print_pages_per_visit} صفحه در هر مراجعه)</h3>
      <div class="row">
        <div class="col">
          <label>انتخاب صفحات (پراکنده یا پشت‌سرهم؛ مثلاً 1,3,5-10):</label>
          <input id="printSelection" type="text" value="1,3,5-8" />
        </div>
        <div><button onclick="simulatePrint()">شبیه‌سازی پرینت</button></div>
      </div>
      <div id="printOutput" style="margin-top:12px"></div>
    </div>`;
}

window.moveEbookPage = function (delta) {
  const eb = window.__currentEbook;
  if (!eb) return;
  window.__currentPageIdx = Math.max(0, Math.min(eb.total_pages - 1, window.__currentPageIdx + delta));
  document.getElementById("ebookPageIndicator").textContent = `صفحه ${window.__currentPageIdx + 1} از ${eb.total_pages}`;
  document.getElementById("ebookReaderBox").textContent = eb.pages[window.__currentPageIdx];
};

window.resetEbookVisit = function () {
  state.ebookVisitId = `visit_${Date.now()}`;
  showToast("مراجعه جدید ثبت شد؛ سهمیه پرینت ۱۵ صفحه مجدداً فعال است.");
};

window.simulatePrint = async function () {
  const sel = document.getElementById("printSelection").value.trim();
  const out = document.getElementById("printOutput");
  try {
    const res = await apiCall("POST", "/api/ebooks/print", {
      book_id: "bk_005",
      visit_session_id: state.ebookVisitId,
      page_selection: sel
    });
    out.innerHTML = `
      <div class="badge ok">پرینت شبیه‌سازی شد! صفحات: ${res.printed_pages.join(", ")} | جمع این مراجعه: ${res.total_printed_this_visit} | باقی‌مانده: ${res.remaining_pages_this_visit}</div>
      <div class="ebook-reader" style="margin-top:8px">${res.contents.map((c) => `--- صفحه ${c.page} ---\n${c.text}`).join("\n\n")}</div>`;
  } catch (err) {
    out.innerHTML = `<span class="badge err">${err.message}</span>`;
  }
};

// --- ۷. اعضا ---
async function renderMembers(el) {
  const { items } = await apiCall("GET", "/api/members");
  el.innerHTML = `
    <div class="card">
      <h3>ثبت‌نام عضو جدید</h3>
      <div class="row">
        <div class="col"><label>نام کامل (فقط حروف الفبا)</label><input id="mName" type="text" maxlength="100" /></div>
        <div class="col"><label>کدملی (۱۰ رقم متنی)</label><input id="mNid" type="text" maxlength="10" placeholder="0012345678" /></div>
        <div class="col"><label>تلفن</label><input id="mPhone" type="text" maxlength="13" placeholder="09121234567" /></div>
        <div class="col"><label>ایمیل (اختیاری)</label><input id="mEmail" type="text" maxlength="150" placeholder="user@example.com" /></div>
        <div><button onclick="addMember()">ثبت عضو</button></div>
      </div>
    </div>
    <div class="card table-wrap">
      <table><thead><tr><th>شناسه</th><th>کد عضویت</th><th>نام</th><th>کدملی</th><th>تلفن</th><th>اعتبار تا</th></tr></thead>
      <tbody>${items.map((m) => `<tr><td>${escapeHtml(m.id)}</td><td>${escapeHtml(m.member_code)}</td><td>${escapeHtml(m.full_name)}</td><td>${escapeHtml(m.national_id)}</td><td>${escapeHtml(m.phone)}</td><td>${escapeHtml((m.membership_expires_at || "").slice(0, 10))}</td></tr>`).join("")}</tbody></table>
    </div>`;
}

window.addMember = async function () {
  try {
    await apiCall("POST", "/api/members", {
      full_name: document.getElementById("mName").value,
      national_id: document.getElementById("mNid").value,
      phone: document.getElementById("mPhone").value,
      email: document.getElementById("mEmail").value
    });
    showToast("عضو جدید ثبت شد و هزینه ثبت‌نام در پرونده مالی درج گردید.");
    switchTab("members");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۸. امور مالی ---
async function renderFinance(el) {
  const { items } = await apiCall("GET", "/api/finance");
  const canPay = ["finance", "manager"].includes(state.user.role);
  el.innerHTML = `
    <div class="card table-wrap">
      <h3>پرونده‌های مالی، هزینه‌ها و جریمه‌ها</h3>
      <table><thead><tr><th>شناسه</th><th>عضو</th><th>نوع</th><th>مبلغ (تومان)</th><th>وضعیت</th><th>توضیحات</th><th>عملیات</th></tr></thead>
      <tbody>${items.map((f) => `
        <tr>
          <td>${f.id}</td><td>${f.member_id}</td><td>${f.record_type}</td><td>${Number(f.amount).toLocaleString()}</td>
          <td><span class="badge ${f.is_paid ? "ok" : "warn"}">${f.is_paid ? "پرداخت شده" : "بدهکار"}</span></td>
          <td>${f.description}</td>
          <td>${canPay && !f.is_paid ? `<button class="success" onclick="payFinance('${f.id}')">تسویه</button>` : "-"}</td>
        </tr>`).join("")}</tbody></table>
    </div>`;
}

window.payFinance = async function (id) {
  try {
    await apiCall("POST", "/api/finance/pay", { record_id: id });
    showToast("پرونده مالی تسویه شد.");
    switchTab("finance");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

// --- ۹. گزارش‌گیری و خروجی اکسل (.xls) و CSV بدون کتابخانه خارجی ---
async function renderReports(el) {
  el.innerHTML = `
    <div class="card">
      <h3>📥 خروجی گزارش اکسل (.xls) و CSV (بدون کتابخانه خارجی)</h3>
      <p style="color:var(--muted)">فایل‌های خروجی اکسل با فرمت استاندارد SpreadsheetML XML و شیت راست‌چین تولید می‌شوند و مستقیماً در Microsoft Excel باز می‌شوند.</p>
      <div class="row">
        <div class="col">
          <label>نوع گزارش</label>
          <select id="repType">
            <option value="books">گزارش کتاب‌ها و موجودی</option>
            <option value="members">گزارش اعضا و وضعیت محدودیت</option>
            <option value="loans">گزارش کتاب‌های امانت‌رفته</option>
            <option value="finance">گزارش پرونده‌های مالی و جریمه‌ها</option>
          </select>
        </div>
        <div class="col">
          <label>فرمت خروجی</label>
          <select id="repFormat">
            <option value="xls">فایل اکسل (.xls) راست‌چین</option>
            <option value="csv">فایل CSV سازگار با اکسل فارسی (.csv)</option>
          </select>
        </div>
        <div><button class="success" onclick="downloadReport()">دانلود گزارش</button></div>
      </div>
    </div>`;
}

window.downloadReport = async function () {
  const report = document.getElementById("repType").value;
  const format = document.getElementById("repFormat").value;
  try {
    const data = await apiCall("GET", "/api/reports/export", {}, { report, format });
    const binary = atob(data.content_base64);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const blob = new Blob([bytes], { type: data.mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = data.filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`گزارش ${data.filename} با موفقیت آماده و دانلود شد.`, "success");
  } catch (err) {
    showToast(`خطا: ${err.message}`, "error");
  }
};

// --- ۱۰. مدیریت قوانین کتابخانه (مدیر) ---
async function renderRules(el) {
  const { rules } = await apiCall("GET", "/api/rules");
  const labels = {
    max_books_per_member: "سقف کتاب/جلد مجاز هر عضو",
    loan_duration_days: "مدت امانت (روز)",
    registration_fee: "هزینه ثبت‌نام (تومان)",
    daily_late_fine: "جریمه روزانه تأخیر (تومان)",
    annual_renewal_fee: "هزینه تمدید سالانه (تومان)",
    reservation_fee: "هزینه رزرو کتاب (تومان)",
    damage_minor_percent: "درصد خسارت جزئی",
    damage_moderate_percent: "درصد خسارت متوسط",
    damage_severe_percent: "درصد خسارت شدید",
    damage_lost_percent: "درصد خسارت مفقودی",
    manuscript_damage_base_fee: "تعرفه پایه خسارت خطی/نایاب",
    manuscript_damage_multiplier: "ضریب خسارت خطی/نایاب",
    ebook_max_print_pages_per_visit: "سقف پرینت کتاب الکترونیکی در هر مراجعه"
  };
  el.innerHTML = `
    <div class="card">
      <h3>تنظیمات قوانین و تعرفه‌های کتابخانه</h3>
      <div class="row">
        ${Object.entries(labels).map(([k, lbl]) => `
          <div class="col"><label>${lbl}</label><input data-rule="${k}" type="number" value="${rules[k]}" /></div>
        `).join("")}
      </div>
      <div style="margin-top:12px"><button onclick="saveRules()">ذخیره قوانین</button></div>
    </div>`;
}

window.saveRules = async function () {
  const payload = {};
  document.querySelectorAll("[data-rule]").forEach((inp) => { payload[inp.dataset.rule] = Number(inp.value); });
  try {
    await apiCall("POST", "/api/rules", payload);
    showToast("قوانین کتابخانه با موفقیت ذخیره شد.");
  } catch (err) { showToast(`خطا: ${err.message}`); }
};

document.addEventListener("DOMContentLoaded", () => {
  initPreferences();
  document.getElementById("loginBtn").addEventListener("click", doLogin);
  document.getElementById("logoutBtn").addEventListener("click", doLogout);
  document.getElementById("changePassBtn").addEventListener("click", doChangePassword);
});
