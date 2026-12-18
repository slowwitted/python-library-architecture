/**
 * موتور ذخیره‌سازی سمت مرورگر برای نسخه وب:
 * پشتیبانی کامل از LocalStorage و IndexedDB با همان قرارداد API بک‌اند پایتون.
 */
(function (global) {
  const LS_KEY = "library_web_localstorage_v1";
  const IDB_NAME = "LibraryWebIndexedDB_v1";
  const IDB_STORE = "state";

  const HARDCODED_USERS = [
    { id: "usr_manager", username: "manager", password: "123", full_name: "دکتر سارا کریمی (مدیر کتابخانه)", role: "manager", member_id: null, can_change_password: false },
    { id: "usr_librarian", username: "librarian", password: "123", full_name: "رضا محمدی (متصدی کتابخانه)", role: "librarian", member_id: null, can_change_password: false },
    { id: "usr_finance", username: "finance", password: "123", full_name: "مریم حسینی (مسئول امور مالی)", role: "finance", member_id: null, can_change_password: false },
    { id: "usr_member", username: "member", password: "123", full_name: "علی رضایی (عضو کتابخانه)", role: "member", member_id: "mem_001", can_change_password: false }
  ];

  function nowIso() {
    return new Date().toISOString().slice(0, 19);
  }

  function addDaysIso(days) {
    const d = new Date();
    d.setDate(d.getDate() + days);
    return d.toISOString().slice(0, 19);
  }

  const NAME_RE = /^[A-Za-z\u0600-\u06FF\u200c\s]{2,100}$/;
  const NID_RE = /^\d{10}$/;
  const PHONE_RE = /^(?:09\d{9}|\+989\d{9}|0\d{10})$/;
  const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}$/;
  const XSS_RE = /(<\s*script|<\s*iframe|javascript\s*:|on\w+\s*=)/i;

  function assertSafeText(val, field) {
    const s = String(val ?? "").trim();
    if (XSS_RE.test(s)) throw new Error(`ورودی فیلد '${field}' حاوی کد غیرمجاز است.`);
    return s;
  }

  function newId(prefix) {
    return `${prefix}_${Math.random().toString(16).slice(2, 10)}`;
  }

  function buildSeedState() {
    const ebookPages = Array.from({ length: 30 }, (_, i) =>
      `صفحه ${i + 1} از کتاب «معماری نرم‌افزار با پایتون مدرن»\n\n` +
      `مبحث بخش ${i + 1}: اصول طراحی ماژولار، جداسازی هسته مشترک (Core) و ذخیره‌سازی مرورگر.\n` +
      `این متن فقط‌خواندنی است و در هر مراجعه حداکثر ۱۵ صفحه قابل پرینت شبیه‌سازی‌شده می‌باشد.`
    );
    return {
      rules: {
        max_books_per_member: 5,
        loan_duration_days: 14,
        registration_fee: 200000,
        daily_late_fine: 10000,
        annual_renewal_fee: 150000,
        reservation_fee: 25000,
        damage_minor_percent: 15,
        damage_moderate_percent: 40,
        damage_severe_percent: 75,
        damage_lost_percent: 120,
        manuscript_damage_base_fee: 5000000,
        manuscript_damage_multiplier: 3,
        ebook_max_print_pages_per_visit: 15
      },
      members: [
        { id: "mem_001", member_code: "LIB-1001", full_name: "علی رضایی", national_id: "0012345678", phone: "09121112233", email: "ali@example.com", registered_at: nowIso(), membership_expires_at: addDaysIso(365), is_active: true },
        { id: "mem_002", member_code: "LIB-1002", full_name: "زهرا احمدی", national_id: "0023456789", phone: "09123334455", email: "zahra@example.com", registered_at: nowIso(), membership_expires_at: addDaysIso(365), is_active: true },
        { id: "mem_003", member_code: "LIB-1003", full_name: "حسین مرادی", national_id: "0034567890", phone: "09125556677", email: "hossein@example.com", registered_at: nowIso(), membership_expires_at: addDaysIso(365), is_active: true }
      ],
      books: [
        { id: "bk_001", isbn: "978-600-111-001", title: "کلیدر (تک‌جلدی گزیده)", author: "محمود دولت‌آبادی", publisher: "نشر چشمه", year: 1398, category: "ادبیات فارسی", book_type: "standard", price: 450000, total_copies: 4, available_copies: 3, volumes: {}, is_rare: false, ebook_pages: [], shelf_location: "A-12", description: "گزیده رمان کلاسیک" },
        { id: "bk_002", isbn: "978-600-111-002", title: "طراحی الگوریتم‌ها", author: "توماس کورمن", publisher: "انتشارات دانشگاهی", year: 1401, category: "علوم کامپیوتر", book_type: "standard", price: 650000, total_copies: 3, available_copies: 3, volumes: {}, is_rare: false, ebook_pages: [], shelf_location: "C-04", description: "مرجع الگوریتم" },
        { id: "bk_003", isbn: "978-600-111-003", title: "تاریخ تمدن (دوره ۱۲ جلدی)", author: "ویل دورانت", publisher: "علمی و فرهنگی", year: 1395, category: "تاریخ", book_type: "multi_volume", price: 350000, total_copies: 14, available_copies: 14, volumes: { "1": { total: 3, available: 3 }, "2": { total: 2, available: 2 }, "3": { total: 4, available: 4 }, "4": { total: 3, available: 3 }, "12": { total: 2, available: 2 } }, is_rare: false, ebook_pages: [], shelf_location: "H-01", description: "دوره چندجلدی" },
        { id: "bk_004", isbn: "978-600-111-004", title: "شاهنامه بایسنقری (نسخه خطی نایاب)", author: "ابوالقاسم فردوسی", publisher: "خزانه نسخ خطی", year: 833, category: "نسخ خطی", book_type: "manuscript", price: 50000000, total_copies: 1, available_copies: 1, volumes: {}, is_rare: true, ebook_pages: [], shelf_location: "M-VAULT-01", description: "فقط در سالن مخصوص با وقت قبلی" },
        { id: "bk_005", isbn: "978-600-111-005", title: "معماری نرم‌افزار با پایتون مدرن (الکترونیکی)", author: "دکتر آرش راد", publisher: "نشر دیجیتال", year: 1403, category: "برنامه‌نویسی", book_type: "ebook", price: 280000, total_copies: 999, available_copies: 999, volumes: {}, is_rare: false, ebook_pages: ebookPages, shelf_location: "E-DIGITAL", description: "کتاب الکترونیکی فقط‌خواندنی" }
      ],
      loans: [
        { id: "ln_001", member_id: "mem_001", book_id: "bk_001", volume_number: null, borrowed_at: nowIso(), due_date: addDaysIso(10), returned_at: null, status: "active", damage_level: "none", late_fine: 0, damage_fee: 0, issued_by: "usr_librarian" }
      ],
      reservations: [],
      manuscript_requests: [
        { id: "ms_001", member_id: "mem_002", book_id: "bk_004", requested_at: nowIso(), queue_position: 1, status: "waiting_queue", permission_code: null, appointment_date: null, appointment_slot: null, reading_hall: "سالن مطالعه نسخ خطی (طبقه ۲)", notes: "مطالعه پژوهشی" }
      ],
      financial_records: [
        { id: "fin_001", member_id: "mem_001", record_type: "registration", amount: 200000, created_at: nowIso(), is_paid: true, paid_at: nowIso(), description: "هزینه ثبت‌نام اولیه", recorded_by: "usr_finance" },
        { id: "fin_002", member_id: "mem_002", record_type: "registration", amount: 200000, created_at: nowIso(), is_paid: false, paid_at: null, description: "هزینه ثبت‌نام (بدهکار)", recorded_by: "usr_finance" }
      ],
      ebook_print_logs: []
    };
  }

  function openIdb() {
    return new Promise((resolve, reject) => {
      const req = indexedDB.open(IDB_NAME, 1);
      req.onupgradeneeded = () => {
        if (!req.result.objectStoreNames.contains(IDB_STORE)) {
          req.result.createObjectStore(IDB_STORE);
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function loadState(mode) {
    if (mode === "localstorage") {
      const raw = localStorage.getItem(LS_KEY);
      if (!raw) {
        const seed = buildSeedState();
        localStorage.setItem(LS_KEY, JSON.stringify(seed));
        return seed;
      }
      return JSON.parse(raw);
    }
    const db = await openIdb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      const store = tx.objectStore(IDB_STORE);
      const getReq = store.get("root");
      getReq.onsuccess = () => {
        if (getReq.result) {
          resolve(getReq.result);
        } else {
          const seed = buildSeedState();
          store.put(seed, "root");
          resolve(seed);
        }
      };
      getReq.onerror = () => reject(getReq.error);
    });
  }

  async function saveState(mode, state) {
    if (mode === "localstorage") {
      localStorage.setItem(LS_KEY, JSON.stringify(state));
      return;
    }
    const db = await openIdb();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      tx.objectStore(IDB_STORE).put(state, "root");
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  }

  function parsePages(selection, total) {
    const pages = new Set();
    for (const part of String(selection || "").replace(/،/g, ",").split(",")) {
      const t = part.trim();
      if (!t) continue;
      if (t.includes("-")) {
        const [a, b] = t.split("-").map((x) => Number(x.trim()));
        if (!Number.isInteger(a) || !Number.isInteger(b) || a > b || a < 1 || b > total) {
          throw new Error(`بازه صفحه نامعتبر: ${t}`);
        }
        for (let p = a; p <= b; p++) pages.add(p);
      } else {
        const p = Number(t);
        if (!Number.isInteger(p) || p < 1 || p > total) throw new Error(`صفحه نامعتبر: ${t}`);
        pages.add(p);
      }
    }
    return Array.from(pages).sort((x, y) => x - y);
  }

  function calcDamage(book, level, rules) {
    if (level === "none") return 0;
    const pctMap = { minor: rules.damage_minor_percent, moderate: rules.damage_moderate_percent, severe: rules.damage_severe_percent, lost: rules.damage_lost_percent };
    const base = book.price * ((pctMap[level] || 0) / 100);
    if (book.is_rare || book.book_type === "manuscript") {
      return Math.round(rules.manuscript_damage_base_fee + base * rules.manuscript_damage_multiplier);
    }
    return Math.round(base);
  }

  class ClientStorageAdapter {
    constructor(mode) {
      this.mode = mode; // "localstorage" | "indexeddb"
      this.currentUser = null;
    }

    async request(method, path, body = {}, query = {}) {
      if (method === "POST" && path === "/api/login") {
        const u = HARDCODED_USERS.find((x) => x.username === body.username && x.password === body.password);
        if (!u) throw new Error("نام کاربری یا رمز عبور نادرست است.");
        this.currentUser = { ...u };
        await loadState(this.mode);
        return { token: "client_token", storage: this.mode, supports_password_change: false, user: this.currentUser };
      }
      const user = this.currentUser;
      if (!user) throw new Error("لطفاً ابتدا وارد شوید.");
      const state = await loadState(this.mode);

      if (method === "GET" && path === "/api/books") {
        let items = state.books;
        if (query.only_available === "true") items = items.filter((b) => b.book_type === "ebook" || b.available_copies > 0);
        if (query.q) items = items.filter((b) => `${b.title} ${b.author} ${b.isbn} ${b.category}`.toLowerCase().includes(query.q.toLowerCase()));
        if (query.author) items = items.filter((b) => b.author.toLowerCase().includes(query.author.toLowerCase()));
        if (query.book_type) items = items.filter((b) => b.book_type === query.book_type);
        return { items };
      }

      if (method === "POST" && path === "/api/books") {
        if (!["librarian", "manager"].includes(user.role)) throw new Error("عدم دسترسی");
        const book = {
          id: newId("bk"),
          isbn: body.isbn,
          title: body.title,
          author: body.author,
          publisher: body.publisher || "",
          year: Number(body.year || 1403),
          category: body.category || "عمومی",
          book_type: body.book_type || "standard",
          price: Number(body.price || 300000),
          total_copies: Number(body.total_copies || 1),
          available_copies: Number(body.total_copies || 1),
          volumes: {},
          is_rare: body.book_type === "manuscript",
          ebook_pages: body.book_type === "ebook" ? Array.from({ length: 20 }, (_, i) => `صفحه ${i + 1} از ${body.title}`) : [],
          shelf_location: "A-01",
          description: body.description || ""
        };
        if (book.book_type === "multi_volume" && body.volumes) {
          let tot = 0;
          for (const [k, v] of Object.entries(body.volumes)) {
            book.volumes[String(k)] = { total: Number(v), available: Number(v) };
            tot += Number(v);
          }
          book.total_copies = tot;
          book.available_copies = tot;
        }
        state.books.push(book);
        await saveState(this.mode, state);
        return { item: book };
      }

      if (method === "GET" && path === "/api/members") {
        let items = user.role === "member" ? state.members.filter((m) => m.id === user.member_id) : state.members;
        if (query.q) items = items.filter((m) => `${m.full_name} ${m.member_code} ${m.national_id} ${m.phone}`.toLowerCase().includes(query.q.toLowerCase()));
        return { items };
      }

      if (method === "POST" && path === "/api/members") {
        const fullName = assertSafeText(body.full_name, "نام کامل");
        if (!NAME_RE.test(fullName)) throw new Error("نام فقط باید شامل حروف الفبا (فارسی/انگلیسی) باشد.");
        const nid = String(body.national_id ?? "").trim();
        if (!NID_RE.test(nid)) throw new Error("کدملی باید رشته ۱۰ رقمی عددی باشد (مثال: 0012345678).");
        const phone = String(body.phone ?? "").trim();
        if (!PHONE_RE.test(phone)) throw new Error("فرمت شماره تلفن نامعتبر است.");
        const email = String(body.email ?? "").trim();
        if (email && !EMAIL_RE.test(email)) throw new Error("فرمت ایمیل نامعتبر است.");
        const mem = {
          id: newId("mem"),
          member_code: `LIB-${1001 + state.members.length}`,
          full_name: fullName,
          national_id: nid,
          phone,
          email,
          registered_at: nowIso(),
          membership_expires_at: addDaysIso(365),
          is_active: true
        };
        state.members.push(mem);
        const fin = { id: newId("fin"), member_id: mem.id, record_type: "registration", amount: state.rules.registration_fee, created_at: nowIso(), is_paid: !!body.paid_immediately, paid_at: body.paid_immediately ? nowIso() : null, description: `ثبت‌نام ${mem.full_name}`, recorded_by: user.id };
        state.financial_records.push(fin);
        await saveState(this.mode, state);
        return { member: mem, financial_record: fin };
      }

      if (method === "GET" && path === "/api/loans") {
        let items = user.role === "member" ? state.loans.filter((l) => l.member_id === user.member_id) : state.loans;
        if (query.status) items = items.filter((l) => l.status === query.status);
        if (query.q) items = items.filter((l) => `${l.id} ${l.member_id} ${l.book_id}`.toLowerCase().includes(query.q.toLowerCase()));
        return { items };
      }

      if (method === "POST" && path === "/api/loans/borrow") {
        const mid = user.role === "member" ? user.member_id : body.member_id;
        const book = state.books.find((b) => b.id === body.book_id);
        if (!book) throw new Error("کتاب یافت نشد.");
        if (book.book_type === "manuscript") throw new Error("کتاب خطی فقط با صف انتظار و نوبت سالن مخصوص قابل مطالعه است.");
        if (book.book_type === "ebook") throw new Error("کتاب الکترونیکی فقط‌خواندنی است.");
        const active = state.loans.filter((l) => l.member_id === mid && l.status === "active");
        if (active.length >= state.rules.max_books_per_member) throw new Error("سقف مجاز امانت عضو تکمیل است.");
        let vol = null;
        if (book.book_type === "multi_volume") {
          vol = Number(body.volume_number);
          const vObj = book.volumes[String(vol)];
          if (!vObj) throw new Error("شماره جلد نامعتبر است.");
          if (active.some((l) => l.book_id === book.id && l.volume_number === vol)) throw new Error("نمی‌توان بیش از ۱ نسخه از یک جلد امانت گرفت.");
          if (vObj.available <= 0) throw new Error("موجودی این جلد تمام شده است.");
          vObj.available -= 1;
          book.available_copies -= 1;
        } else {
          if (active.some((l) => l.book_id === book.id)) throw new Error("نمی‌توان بیش از ۱ نسخه از یک کتاب امانت گرفت.");
          if (book.available_copies <= 0) throw new Error("موجودی کتاب تمام شده است.");
          book.available_copies -= 1;
        }
        const loan = { id: newId("ln"), member_id: mid, book_id: book.id, volume_number: vol, borrowed_at: nowIso(), due_date: addDaysIso(state.rules.loan_duration_days), returned_at: null, status: "active", damage_level: "none", late_fine: 0, damage_fee: 0, issued_by: user.id };
        state.loans.push(loan);
        await saveState(this.mode, state);
        return { item: loan };
      }

      if (method === "POST" && path === "/api/loans/return") {
        if (!["librarian", "manager"].includes(user.role)) throw new Error("عدم دسترسی");
        const loan = state.loans.find((l) => l.id === body.loan_id);
        if (!loan || loan.status === "returned") throw new Error("امانت فعال یافت نشد.");
        const book = state.books.find((b) => b.id === loan.book_id);
        const dmg = body.damage_level || "none";
        const dmgFee = calcDamage(book, dmg, state.rules);
        if (dmg !== "lost") {
          if (book.book_type === "multi_volume" && loan.volume_number) book.volumes[String(loan.volume_number)].available += 1;
          book.available_copies += 1;
        }
        loan.status = "returned";
        loan.returned_at = nowIso();
        loan.damage_level = dmg;
        loan.damage_fee = dmgFee;
        if (dmgFee > 0) {
          state.financial_records.push({ id: newId("fin"), member_id: loan.member_id, record_type: "damage_fee", amount: dmgFee, created_at: nowIso(), is_paid: false, description: `خسارت (${dmg}) کتاب ${book.title}`, recorded_by: user.id });
        }
        await saveState(this.mode, state);
        return { loan, overdue_days: 0, late_fine: 0, damage_fee: dmgFee };
      }

      if (method === "GET" && path === "/api/manuscripts") {
        const items = user.role === "member" ? state.manuscript_requests.filter((m) => m.member_id === user.member_id) : state.manuscript_requests;
        return { items };
      }

      if (method === "POST" && path === "/api/manuscripts/request") {
        const mid = user.role === "member" ? user.member_id : body.member_id;
        const qCount = state.manuscript_requests.filter((x) => x.book_id === body.book_id && x.status !== "completed").length;
        const req = { id: newId("ms"), member_id: mid, book_id: body.book_id, requested_at: nowIso(), queue_position: qCount + 1, status: "waiting_queue", permission_code: null, appointment_date: null, appointment_slot: null, reading_hall: "سالن مطالعه نسخ خطی (طبقه ۲)", notes: body.notes || "" };
        state.manuscript_requests.push(req);
        await saveState(this.mode, state);
        return { item: req };
      }

      if (method === "POST" && path === "/api/manuscripts/schedule") {
        const req = state.manuscript_requests.find((x) => x.id === body.request_id);
        if (!req) throw new Error("درخواست یافت نشد.");
        req.status = "scheduled";
        req.permission_code = `PERM-${req.id.slice(-5).toUpperCase()}`;
        req.appointment_date = body.appointment_date;
        req.appointment_slot = body.appointment_slot;
        await saveState(this.mode, state);
        return { item: req };
      }

      if (method === "GET" && path.startsWith("/api/ebooks/")) {
        const bid = path.split("/api/ebooks/")[1];
        const book = state.books.find((b) => b.id === bid && b.book_type === "ebook");
        if (!book) throw new Error("کتاب الکترونیکی یافت نشد.");
        return { book_id: book.id, title: book.title, author: book.author, total_pages: book.ebook_pages.length, pages: book.ebook_pages, max_print_pages_per_visit: state.rules.ebook_max_print_pages_per_visit };
      }

      if (method === "POST" && path === "/api/ebooks/print") {
        const book = state.books.find((b) => b.id === body.book_id && b.book_type === "ebook");
        if (!book) throw new Error("کتاب الکترونیکی یافت نشد.");
        const reqPages = parsePages(body.page_selection, book.ebook_pages.length);
        if (!reqPages.length) throw new Error("حداقل یک صفحه انتخاب کنید.");
        const printedSet = new Set();
        state.ebook_print_logs
          .filter((l) => l.user_id === user.id && l.book_id === book.id && l.visit_session_id === body.visit_session_id)
          .forEach((l) => l.pages.forEach((p) => printedSet.add(p)));
        const combined = new Set([...printedSet, ...reqPages]);
        const maxP = state.rules.ebook_max_print_pages_per_visit;
        if (combined.size > maxP) throw new Error(`سقف پرینت در هر مراجعه ${maxP} صفحه است (باقی‌مانده: ${Math.max(0, maxP - printedSet.size)}).`);
        state.ebook_print_logs.push({ id: newId("prn"), user_id: user.id, book_id: book.id, visit_session_id: body.visit_session_id, pages: reqPages, created_at: nowIso() });
        await saveState(this.mode, state);
        return { printed_pages: reqPages, total_printed_this_visit: combined.size, remaining_pages_this_visit: maxP - combined.size, contents: reqPages.map((p) => ({ page: p, text: book.ebook_pages[p - 1] })) };
      }

      if (method === "GET" && path === "/api/finance") {
        let items = user.role === "member" ? state.financial_records.filter((f) => f.member_id === user.member_id) : state.financial_records;
        if (query.is_paid === "true") items = items.filter((f) => f.is_paid);
        if (query.is_paid === "false") items = items.filter((f) => !f.is_paid);
        if (query.q) items = items.filter((f) => `${f.description} ${f.record_type}`.toLowerCase().includes(query.q.toLowerCase()));
        return { items };
      }

      if (method === "POST" && path === "/api/finance/pay") {
        const rec = state.financial_records.find((f) => f.id === body.record_id);
        if (!rec) throw new Error("پرونده مالی یافت نشد.");
        if (rec.is_paid) throw new Error("این پرونده مالی قبلاً تسویه و پرداخت شده است.");
        rec.is_paid = true;
        rec.paid_at = nowIso();
        await saveState(this.mode, state);
        return { item: rec };
      }

      if (method === "GET" && path === "/api/rules") return { rules: state.rules };
      if (method === "POST" && path === "/api/rules") {
        if (user.role !== "manager") throw new Error("فقط مدیر کتابخانه مجاز است.");
        for (const [k, v] of Object.entries(body)) {
          if (k in state.rules) state.rules[k] = Number(v);
        }
        await saveState(this.mode, state);
        return { rules: state.rules };
      }

      if (method === "POST" && path === "/api/members/restrict") {
        if (user.role !== "manager") throw new Error("فقط مدیر کتابخانه مجاز است.");
        const m = state.members.find((x) => x.id === body.member_id);
        if (!m) throw new Error("عضو یافت نشد.");
        m.status = body.status || "active";
        m.is_auto_restricted = false;
        m.is_active = m.status !== "blocked";
        m.restriction_reason = m.status === "active" ? "" : assertSafeText(body.reason || "مسدودیت مدیریتی", "دلیل");
        if (m.status === "active" && body.reset_violations) m.violation_count = 0;
        await saveState(this.mode, state);
        return { member: m };
      }

      if (method === "POST" && path === "/api/members/auto-audit") {
        if (user.role !== "manager") throw new Error("فقط مدیر کتابخانه مجاز است.");
        const now = new Date();
        state.members.forEach((m) => {
          if (m.status && m.status !== "active" && !m.is_auto_restricted) return;
          const unpaid = state.financial_records.filter((f) => f.member_id === m.id && !f.is_paid).reduce((s, f) => s + f.amount, 0);
          const expired = m.membership_expires_at && now > new Date(m.membership_expires_at);
          if (expired) { m.status = "blocked"; m.is_active = false; m.is_auto_restricted = true; m.restriction_reason = "انقضای اعتبار عضویت سالانه"; }
          else if (unpaid >= (state.rules.auto_restrict_unpaid_threshold || 500000)) { m.status = "restricted"; m.is_active = true; m.is_auto_restricted = true; m.restriction_reason = `بدهی مالی تسویه‌نشده (${unpaid.toLocaleString()})`; }
          else if (m.is_auto_restricted) { m.status = "active"; m.is_active = true; m.is_auto_restricted = false; m.restriction_reason = ""; }
        });
        await saveState(this.mode, state);
        return { items: state.members };
      }

      if (method === "GET" && path === "/api/reports/export") {
        if (user.role === "member") throw new Error("عدم دسترسی به خروجی گزارش");
        const rep = query.report || "books";
        const fmt = query.format || "xls";
        let headers = [];
        let rows = [];
        if (rep === "books") {
          headers = ["شناسه", "شابک", "عنوان", "نویسنده", "نوع", "موجود", "کل", "قیمت"];
          rows = state.books.map((b) => [b.id, b.isbn, b.title, b.author, b.book_type, b.available_copies, b.total_copies, b.price]);
        } else if (rep === "members") {
          headers = ["شناسه", "کد عضویت", "نام کامل", "کدملی", "تلفن", "وضعیت"];
          rows = state.members.map((m) => [m.id, m.member_code, m.full_name, m.national_id, m.phone, m.status || "active"]);
        } else if (rep === "loans") {
          headers = ["شناسه", "عضو", "کتاب", "جلد", "وضعیت", "موعد"];
          rows = state.loans.map((l) => [l.id, l.member_id, l.book_id, l.volume_number || "-", l.status, (l.due_date || "").slice(0, 10)]);
        } else {
          headers = ["شناسه", "عضو", "نوع", "مبلغ", "وضعیت", "توضیحات"];
          rows = state.financial_records.map((f) => [f.id, f.member_id, f.record_type, f.amount, f.is_paid ? "پرداخت شده" : "بدهکار", f.description]);
        }
        const escXml = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        let textContent = "";
        let mime = "text/csv; charset=utf-8";
        if (fmt === "csv") {
          textContent = "\ufeff" + [headers, ...rows].map((r) => r.map((c) => `"${String(c ?? "").replace(/"/g, '""')}"`).join(",")).join("\r\n");
        } else {
          mime = "application/vnd.ms-excel; charset=utf-8";
          const xmlRows = [headers, ...rows].map((r) => `<Row>${r.map((c) => `<Cell><Data ss:Type="String">${escXml(c)}</Data></Cell>`).join("")}</Row>`).join("");
          textContent = `<?xml version="1.0" encoding="UTF-8"?><?mso-application progid="Excel.Sheet"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="Report" ss:RightToLeft="1"><Table>${xmlRows}</Table></Worksheet></Workbook>`;
        }
        const b64 = btoa(unescape(encodeURIComponent(textContent)));
        return { filename: `library_${rep}.${fmt}`, mime, content_base64: b64 };
      }

      if (method === "GET" && path === "/api/dashboard") {
        const byType = {};
        state.books.forEach((b) => { byType[b.book_type] = (byType[b.book_type] || 0) + 1; });
        return {
          stats: {
            storage_backend: this.mode,
            total_titles: state.books.length,
            total_members: state.members.length,
            active_members: state.members.filter((m) => (m.status || "active") === "active" && m.is_active).length,
            restricted_members: state.members.filter((m) => m.status === "restricted").length,
            blocked_members: state.members.filter((m) => m.status === "blocked" || !m.is_active).length,
            member_statuses: state.members.map((m) => ({
              id: m.id, member_code: m.member_code, full_name: m.full_name,
              status: m.status || "active", is_auto_restricted: !!m.is_auto_restricted,
              restriction_reason: m.restriction_reason || "", violation_count: m.violation_count || 0
            })),
            active_loans: state.loans.filter((l) => l.status === "active").length,
            total_paid_revenue: state.financial_records.filter((f) => f.is_paid).reduce((s, f) => s + f.amount, 0),
            total_unpaid_dues: state.financial_records.filter((f) => !f.is_paid).reduce((s, f) => s + f.amount, 0),
            books_by_type: byType,
            ebook_print_requests: state.ebook_print_logs.length
          }
        };
      }

      throw new Error("مسیر پشتیبانی نمی‌شود.");
    }
  }

  global.ClientStorageAdapter = ClientStorageAdapter;
})(window);
