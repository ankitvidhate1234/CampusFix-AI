/**
 * CampusFix AI Frontend Application
 * Multi-tenant SaaS UI supporting 5 roles, live AI triage, Chart.js analytics, and PWA.
 */

const state = {
  user: Api.getStoredUser(),
  view: "landing", // landing | login | register | register-college | dashboard | submit | complaints | detail | analytics | manage | super-colleges | profile
  selectedComplaintId: null,
  demoInfo: null,
  charts: [],
  unreadNotifications: 0,
  notificationsOpen: false,
  assistantOpen: false,
  mobileMenuOpen: false,
};

function esc(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 3400);
}

function formatDate(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function priorityBadge(priority) {
  const p = (priority || "Medium").toLowerCase();
  return `<span class="badge badge-${esc(p)}">${esc(priority || "Medium")}</span>`;
}

function statusBadge(status) {
  if (status === "Resolved" || status === "Closed") {
    return `<span class="badge badge-resolved">${esc(status)}</span>`;
  }
  if (status === "Rejected" || status === "Reopened") {
    return `<span class="badge badge-rejected">${esc(status)}</span>`;
  }
  if (status === "Submitted" || status === "Under Review") {
    return `<span class="badge badge-warning">${esc(status)}</span>`;
  }
  return `<span class="badge badge-status">${esc(status)}</span>`;
}

function destroyCharts() {
  for (const ch of state.charts) {
    try { ch.destroy(); } catch {}
  }
  state.charts = [];
}

function renderChart(canvasId, type, labels, values, titleLabel) {
  if (typeof Chart === "undefined") return;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;
  if (!labels.length) return;
  const palette = ["#06B6D4", "#0B132B", "#14B8A6", "#F59E0B", "#EF4444", "#6366F1", "#8B5CF6", "#64748B"];
  const chart = new Chart(ctx, {
    type,
    data: {
      labels,
      datasets: [{
        label: titleLabel,
        data: values,
        backgroundColor: type === "line" ? "rgba(6, 182, 212, 0.18)" : palette,
        borderColor: type === "line" ? "#0891B2" : "#FFFFFF",
        borderWidth: type === "line" ? 2 : 1,
        fill: type === "line",
        tension: 0.3,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: type === "doughnut", position: "bottom" },
      },
      scales: type === "doughnut" ? {} : { y: { beginAtZero: true, ticks: { precision: 0 } } },
    },
  });
  state.charts.push(chart);
}

function navigate(view, opts = {}) {
  if (opts.complaintId !== undefined) state.selectedComplaintId = opts.complaintId;
  state.view = view;
  state.mobileMenuOpen = false;
  state.notificationsOpen = false;
  render();
}

function logout() {
  Api.clearSession();
  state.user = null;
  state.assistantOpen = false;
  document.getElementById("assistant-drawer")?.classList.add("hidden");
  navigate("landing");
  showToast("Signed out safely.");
}

async function refreshCurrentUser() {
  if (!Api.getToken()) return false;
  try {
    const user = await Api.get("/api/auth/me");
    state.user = user;
    Api.setSession(Api.getToken(), user);
    return true;
  } catch {
    Api.clearSession();
    state.user = null;
    return false;
  }
}

/* ==================== PUBLIC VIEWS ==================== */

function renderPublicNav() {
  return `
    <header class="public-nav">
      <div class="public-nav-inner">
        <div class="brand" data-nav="landing">
          <span class="brand-mark">CF</span>
          <span>CampusFix AI</span>
        </div>
        <div class="nav-actions">
          <button class="btn btn-outline btn-sm" data-nav="register-college">Register College</button>
          <button class="btn btn-outline btn-sm" data-nav="register">Student / Faculty Sign Up</button>
          <button class="btn btn-primary btn-sm" data-nav="login">Sign In</button>
        </div>
      </div>
    </header>
  `;
}

function renderLanding() {
  const demoBanner = state.demoInfo && state.demoInfo.demo_mode ? `
    <div class="alert alert-info" style="margin-top:1.5rem;">
      <strong>Hackathon Demo Mode Active:</strong> Two isolated campus workspaces are pre-loaded:
      <code>HIT01</code> (Horizon Institute of Technology) and <code>SCE02</code> (Sahyadri College of Engineering).
      Check <code>README.md</code> for demo role accounts or register your own new college workspace above.
    </div>
  ` : "";

  return `
    ${renderPublicNav()}
    <section class="hero">
      <div class="hero-inner">
        <div>
          <span class="hero-pill">Open Innovation Challenge • Smart Campus SaaS</span>
          <h1>One Platform. Every Campus. Smarter Solutions.</h1>
          <p>
            CampusFix AI unifies infrastructure reporting, AI-assisted triage, duplicate detection,
            multilingual intake (English, Hindi, Marathi), and multi-college tenant isolation into one
            transparent resolution workflow.
          </p>
          <div class="hero-cta">
            <button class="btn btn-primary" data-nav="register-college">Launch Your College Campus</button>
            <button class="btn btn-teal" data-nav="register">Join Existing College</button>
            <button class="btn btn-outline" data-nav="login">Sign In to Workspace</button>
          </div>
          ${demoBanner}
        </div>
        <div class="hero-panel">
          <h3>Report. Track. Resolve. Improve.</h3>
          <ul class="workflow-list">
            <li><span class="step-dot">1</span>Student or faculty reports issue with photo &amp; room</li>
            <li><span class="step-dot">2</span>AI classifies category, priority &amp; flags safety hazards</li>
            <li><span class="step-dot">3</span>Duplicate detector links similar room complaints safely</li>
            <li><span class="step-dot">4</span>College Admin assigns verified maintenance technician</li>
            <li><span class="step-dot">5</span>Staff uploads completion evidence &amp; closes lifecycle</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="landing-section">
      <h2 class="section-title">Built for Multi-College Scale &amp; Real Accountability</h2>
      <p class="section-sub">Strict backend tenant isolation ensures every college operates independently.</p>
      <div class="feature-grid">
        <div class="feature-card">
          <h4>Multi-Tenant Campus Isolation</h4>
          <p>Every department, building, location, user, and complaint is bound to a unique <code>college_id</code> enforced on the backend.</p>
        </div>
        <div class="feature-card">
          <h4>AI Triage &amp; Safety Guardrails</h4>
          <p>Gemini API (with local NLP fallback) suggests categories, priorities, and escalates fire/electrical hazards for human review.</p>
        </div>
        <div class="feature-card">
          <h4>5 Role-Based Dashboards</h4>
          <p>Purpose-built workspaces for Students, Faculty, College Administrators, Maintenance Staff, and Platform Super Admins.</p>
        </div>
        <div class="feature-card">
          <h4>Real-Time Analytics &amp; Predictions</h4>
          <p>Live Chart.js metrics computed from verified database records plus statistical recurrence insights for preventive maintenance.</p>
        </div>
      </div>
    </section>
  `;
}

function renderLogin() {
  return `
    ${renderPublicNav()}
    <div class="auth-container">
      <div class="card">
        <h2 style="margin-bottom:0.3rem;">Sign In to CampusFix AI</h2>
        <p style="color:var(--text-muted); font-size:0.9rem; margin-bottom:1.25rem;">
          Access your college dashboard using your registered account.
        </p>
        <div id="auth-error" class="alert alert-danger hidden" style="margin-bottom:1rem;"></div>
        <form id="login-form" class="form-grid">
          <div class="form-group">
            <label for="login-email">Email Address</label>
            <input id="login-email" type="email" class="form-control" required placeholder="you@college.edu" />
          </div>
          <div class="form-group">
            <label for="login-password">Password</label>
            <input id="login-password" type="password" class="form-control" required placeholder="Enter your password" />
          </div>
          <button type="submit" class="btn btn-primary">Sign In</button>
        </form>
        <div style="margin-top:1.1rem; font-size:0.88rem; color:var(--text-muted); display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
          <a href="#" data-nav="register">New student or faculty? Sign up</a>
          <a href="#" data-nav="register-college">Register a new college</a>
        </div>
      </div>
    </div>
  `;
}

function renderRegisterUser() {
  return `
    ${renderPublicNav()}
    <div class="auth-container">
      <div class="card">
        <h2 style="margin-bottom:0.3rem;">Join Your College Workspace</h2>
        <p style="color:var(--text-muted); font-size:0.9rem; margin-bottom:1.25rem;">
          Students and faculty can register using their college code.
        </p>
        <div id="reg-error" class="alert alert-danger hidden" style="margin-bottom:1rem;"></div>
        <form id="register-user-form" class="form-grid">
          <div class="form-group">
            <label for="reg-college-code">College Code</label>
            <div style="display:flex; gap:0.5rem;">
              <input id="reg-college-code" type="text" class="form-control" required placeholder="e.g. HIT01" />
              <button type="button" id="lookup-college-btn" class="btn btn-outline btn-sm">Verify</button>
            </div>
            <div id="college-lookup-status" style="font-size:0.82rem; color:var(--text-muted); margin-top:0.3rem;"></div>
          </div>
          <div class="form-row-2">
            <div class="form-group">
              <label for="reg-name">Full Name</label>
              <input id="reg-name" type="text" class="form-control" required placeholder="Full name" />
            </div>
            <div class="form-group">
              <label for="reg-role">Role</label>
              <select id="reg-role" class="form-control">
                <option value="student">Student</option>
                <option value="faculty">Faculty</option>
              </select>
            </div>
          </div>
          <div class="form-row-2">
            <div class="form-group">
              <label for="reg-email">Email Address</label>
              <input id="reg-email" type="email" class="form-control" required placeholder="name@college.edu" />
            </div>
            <div class="form-group">
              <label for="reg-dept">Department (Optional)</label>
              <select id="reg-dept" class="form-control">
                <option value="">Verify college code first</option>
              </select>
            </div>
          </div>
          <div class="form-row-2">
            <div class="form-group">
              <label for="reg-password">Password (min 8 chars)</label>
              <input id="reg-password" type="password" class="form-control" minlength="8" required />
            </div>
            <div class="form-group">
              <label for="reg-lang">Preferred Language</label>
              <select id="reg-lang" class="form-control">
                <option value="en">English</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="mr">Marathi (मराठी)</option>
              </select>
            </div>
          </div>
          <button type="submit" class="btn btn-primary">Create Account</button>
        </form>
      </div>
    </div>
  `;
}

function renderRegisterCollege() {
  return `
    ${renderPublicNav()}
    <div class="auth-container" style="max-width:650px;">
      <div class="card">
        <h2 style="margin-bottom:0.3rem;">Register a New College Campus</h2>
        <p style="color:var(--text-muted); font-size:0.9rem; margin-bottom:1.25rem;">
          Create an isolated multi-tenant workspace with default maintenance departments and an Administrator account.
        </p>
        <div id="creg-error" class="alert alert-danger hidden" style="margin-bottom:1rem;"></div>
        <form id="register-college-form" class="form-grid">
          <div class="form-row-2">
            <div class="form-group">
              <label for="c-name">College Name</label>
              <input id="c-name" type="text" class="form-control" required placeholder="e.g. Apex Institute of Technology" />
            </div>
            <div class="form-group">
              <label for="c-code">Unique College Code</label>
              <input id="c-code" type="text" class="form-control" required placeholder="e.g. APEX01" />
            </div>
          </div>
          <div class="form-row-2">
            <div class="form-group">
              <label for="c-city">City</label>
              <input id="c-city" type="text" class="form-control" placeholder="Pune" />
            </div>
            <div class="form-group">
              <label for="c-state">State</label>
              <input id="c-state" type="text" class="form-control" placeholder="Maharashtra" />
            </div>
          </div>
          <div class="form-group">
            <label for="c-email">Official Campus Contact Email</label>
            <input id="c-email" type="email" class="form-control" required placeholder="facilities@college.edu" />
          </div>
          <hr style="border:none; border-top:1px solid var(--border-color);" />
          <h4 style="color:var(--navy-900);">Initial College Administrator</h4>
          <div class="form-row-2">
            <div class="form-group">
              <label for="ca-name">Admin Full Name</label>
              <input id="ca-name" type="text" class="form-control" required />
            </div>
            <div class="form-group">
              <label for="ca-email">Admin Email</label>
              <input id="ca-email" type="email" class="form-control" required />
            </div>
          </div>
          <div class="form-group">
            <label for="ca-password">Admin Password (min 8 chars)</label>
            <input id="ca-password" type="password" class="form-control" minlength="8" required />
          </div>
          <button type="submit" class="btn btn-primary">Create College Workspace</button>
        </form>
      </div>
    </div>
  `;
}

/* ==================== AUTHENTICATED SHELL ==================== */

function getNavItemsForRole(role) {
  if (role === "super_admin") {
    return [
      { id: "dashboard", label: "Platform Overview" },
      { id: "super-colleges", label: "Manage Colleges" },
      { id: "profile", label: "Profile & Security" },
    ];
  }
  const items = [{ id: "dashboard", label: "Dashboard" }];
  if (role === "student" || role === "faculty" || role === "college_admin") {
    items.push({ id: "submit", label: "Submit Complaint" });
  }
  items.push({ id: "complaints", label: role === "maintenance" ? "My Assignments" : "Complaints & Tracking" });
  if (role === "college_admin" || role === "faculty") {
    items.push({ id: "analytics", label: "Analytics & AI Reports" });
  }
  if (role === "college_admin") {
    items.push({ id: "manage", label: "Campus Setup & Staff" });
  }
  items.push({ id: "profile", label: "Profile & Settings" });
  return items;
}

function renderShell(innerHtml) {
  const u = state.user;
  const navItems = getNavItemsForRole(u.role);
  const roleLabel = u.role.replace("_", " ").toUpperCase();
  const tenantText = u.college_code ? `${u.college_code} • ${u.college_name}` : "Platform Super Admin";

  return `
    <div class="app-shell">
      <aside class="sidebar ${state.mobileMenuOpen ? "open" : ""}" id="sidebar">
        <div class="sidebar-header">
          <div class="brand" data-nav="dashboard">
            <span class="brand-mark">CF</span>
            <span>CampusFix AI</span>
          </div>
          <button type="button" class="mobile-menu-btn" id="close-sidebar-btn" style="background:transparent; color:#fff; border-color:rgba(255,255,255,0.2);">✕</button>
        </div>
        <nav class="sidebar-nav">
          ${navItems.map((it) => `
            <button class="nav-item ${state.view === it.id ? "active" : ""}" data-nav="${it.id}">
              <span>${esc(it.label)}</span>
            </button>
          `).join("")}
        </nav>
        <div class="sidebar-footer">
          <div style="font-weight:600; color:#e2e8f0;">${esc(u.full_name)}</div>
          <div>${esc(roleLabel)}</div>
          <button class="btn btn-outline btn-sm" id="logout-btn" style="margin-top:0.75rem; width:100%;">Sign Out</button>
        </div>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div class="topbar-left">
            <button class="mobile-menu-btn" id="open-sidebar-btn" aria-label="Menu">☰</button>
            <span class="tenant-badge">${esc(tenantText)}</span>
          </div>
          <div class="topbar-right">
            <button class="btn btn-teal btn-sm" id="toggle-assistant-btn">AI Assistant</button>
            <button class="btn btn-outline btn-sm" id="toggle-notif-btn">
              Notifications <span id="notif-badge" class="badge badge-critical ${state.unreadNotifications ? "" : "hidden"}">${state.unreadNotifications}</span>
            </button>
            <div id="notif-popover" class="popover ${state.notificationsOpen ? "" : "hidden"}">
              <div style="padding:0.75rem 1rem; border-bottom:1px solid var(--border-color); display:flex; justify-content:space-between; align-items:center;">
                <strong>Notifications</strong>
                <button class="btn btn-sm btn-outline" id="mark-all-read-btn">Mark all read</button>
              </div>
              <div id="notif-list"><div class="empty-state" style="padding:1.25rem;">Loading...</div></div>
            </div>
          </div>
        </header>
        <main class="content-body" id="main-content">
          ${innerHtml}
        </main>
      </div>
    </div>
  `;
}

/* ==================== WORKSPACE VIEWS ==================== */

async function loadDashboard() {
  const container = document.getElementById("main-content");
  if (!container) return;
  const u = state.user;

  if (u.role === "super_admin") {
    const [overview, colleges, logs] = await Promise.all([
      Api.get("/api/super-admin/overview"),
      Api.get("/api/super-admin/colleges"),
      Api.get("/api/super-admin/audit-logs?limit=15"),
    ]);
    container.innerHTML = `
      <div class="card-header">
        <div>
          <h2>Platform Super Admin Console</h2>
          <p style="color:var(--text-muted); font-size:0.9rem;">Multi-college health &amp; governance (private college complaint text stays isolated).</p>
        </div>
        <button class="btn btn-primary btn-sm" data-nav="super-colleges">Manage Colleges</button>
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Total Colleges</div><div class="kpi-value">${overview.total_colleges}</div></div>
        <div class="kpi-card"><div class="kpi-label">Active Colleges</div><div class="kpi-value">${overview.active_colleges}</div></div>
        <div class="kpi-card"><div class="kpi-label">Total Users</div><div class="kpi-value">${overview.total_users}</div></div>
        <div class="kpi-card"><div class="kpi-label">Platform Complaints</div><div class="kpi-value">${overview.total_complaints_count}</div></div>
      </div>
      <div class="card">
        <div class="card-header"><h3>Registered Colleges</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Code</th><th>College</th><th>Location</th><th>Users</th><th>Complaints</th><th>Status</th></tr></thead>
            <tbody>
              ${colleges.map((c) => `
                <tr>
                  <td><strong>${esc(c.code)}</strong></td>
                  <td>${esc(c.name)}</td>
                  <td>${esc([c.city, c.state].filter(Boolean).join(", ") || "—")}</td>
                  <td>${c.users_count}</td>
                  <td>${c.complaints_count}</td>
                  <td>${statusBadge(c.status)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
      <div class="card">
        <div class="card-header"><h3>Recent Platform Audit Events</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Action</th><th>Resource</th><th>College ID</th><th>Timestamp</th></tr></thead>
            <tbody>
              ${logs.length ? logs.map((l) => `
                <tr>
                  <td><code>${esc(l.action)}</code></td>
                  <td>${esc(l.resource_type)} #${esc(l.resource_id || "")}</td>
                  <td>${esc(l.college_id ?? "Platform")}</td>
                  <td>${formatDate(l.created_at)}</td>
                </tr>
              `).join("") : `<tr><td colspan="4" class="empty-state">No audit logs yet.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>
    `;
    return;
  }

  const [analytics, complaints] = await Promise.all([
    Api.get("/api/analytics/dashboard"),
    Api.get("/api/complaints"),
  ]);
  const s = analytics.summary;
  const criticalReviewList = complaints.filter((c) => c.needs_human_safety_review && !c.ai_reviewed);

  container.innerHTML = `
    <div class="card-header">
      <div>
        <h2>Welcome, ${esc(u.full_name)}</h2>
        <p style="color:var(--text-muted); font-size:0.9rem;">
          ${esc(u.college_name)} • Role: <strong>${esc(u.role.replace("_", " "))}</strong>
        </p>
      </div>
      <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
        ${u.role !== "maintenance" ? `<button class="btn btn-primary" data-nav="submit">+ Report Issue</button>` : ""}
        <button class="btn btn-outline" data-nav="complaints">View All</button>
      </div>
    </div>

    ${(u.role === "college_admin" && criticalReviewList.length > 0) ? `
      <div class="alert alert-danger">
        <strong>Immediate Human Safety Review Required:</strong>
        ${criticalReviewList.length} complaint(s) flagged with potential safety hazards:
        ${criticalReviewList.map((c) => `<a href="#" data-open-complaint="${c.id}" style="font-weight:700; color:#991b1b; margin-left:0.5rem;">${esc(c.tracking_id)}</a>`).join(", ")}
      </div>
    ` : ""}

    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-label">Total Complaints</div><div class="kpi-value">${s.total}</div></div>
      <div class="kpi-card"><div class="kpi-label">Pending / Active</div><div class="kpi-value">${s.pending}</div></div>
      <div class="kpi-card"><div class="kpi-label">Resolved / Closed</div><div class="kpi-value">${s.resolved}</div></div>
      ${u.role === "college_admin" ? `
        <div class="kpi-card"><div class="kpi-label">Critical Open</div><div class="kpi-value" style="color:var(--danger);">${s.critical_open}</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg Resolution (hrs)</div><div class="kpi-value">${s.average_resolution_hours ?? "—"}</div></div>
      ` : ""}
    </div>

    ${(u.role === "college_admin" || u.role === "faculty") ? `
      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h4>Status Distribution</h4></div>
          <div class="chart-box">${Object.keys(analytics.status_distribution).length ? `<canvas id="dash-status-chart"></canvas>` : `<div class="empty-state">No complaint records yet.</div>`}</div>
        </div>
        <div class="card">
          <div class="card-header"><h4>Category Breakdown</h4></div>
          <div class="chart-box">${Object.keys(analytics.category_distribution).length ? `<canvas id="dash-cat-chart"></canvas>` : `<div class="empty-state">No complaint records yet.</div>`}</div>
        </div>
      </div>
    ` : ""}

    <div class="card">
      <div class="card-header">
        <h3>${u.role === "maintenance" ? "Assigned Maintenance Queue" : "Recent Complaints"}</h3>
        <form id="quick-track-form" style="display:flex; gap:0.45rem;">
          <input type="text" id="quick-track-input" class="form-control" style="width:190px; padding:0.4rem 0.65rem;" placeholder="Track ID (CMP-...)" />
          <button type="submit" class="btn btn-navy btn-sm">Track</button>
        </form>
      </div>
      ${complaints.length ? `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Tracking ID</th><th>Title</th><th>Category</th><th>Priority</th><th>Status</th><th>Location</th><th>Action</th></tr></thead>
            <tbody>
              ${complaints.slice(0, 8).map((c) => `
                <tr>
                  <td><code>${esc(c.tracking_id)}</code></td>
                  <td><strong>${esc(c.title)}</strong></td>
                  <td>${esc(c.category)}</td>
                  <td>${priorityBadge(c.priority)}</td>
                  <td>${statusBadge(c.status)}</td>
                  <td>${esc(c.location_text)}</td>
                  <td><button class="btn btn-outline btn-sm" data-open-complaint="${c.id}">Open</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      ` : `<div class="empty-state">No complaints found in your view yet.</div>`}
    </div>
  `;

  if (u.role === "college_admin" || u.role === "faculty") {
    const stEntries = Object.entries(analytics.status_distribution);
    renderChart("dash-status-chart", "doughnut", stEntries.map((x) => x[0]), stEntries.map((x) => x[1]), "Status");
    const catEntries = Object.entries(analytics.category_distribution);
    renderChart("dash-cat-chart", "bar", catEntries.map((x) => x[0]), catEntries.map((x) => x[1]), "Complaints");
  }

  document.getElementById("quick-track-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = document.getElementById("quick-track-input").value.trim();
    if (!code) return;
    try {
      const comp = await Api.get(`/api/complaints/track/${encodeURIComponent(code)}`);
      navigate("detail", { complaintId: comp.id });
    } catch (err) {
      showToast(err.message);
    }
  });
}

async function loadSubmitComplaint() {
  const container = document.getElementById("main-content");
  const [depts, buildings, locations] = await Promise.all([
    Api.get("/api/college/departments"),
    Api.get("/api/college/buildings"),
    Api.get("/api/college/locations"),
  ]);

  container.innerHTML = `
    <div class="card" style="max-width:860px;">
      <div class="card-header">
        <div>
          <h2>Submit a Campus Complaint</h2>
          <p style="color:var(--text-muted); font-size:0.9rem;">Supports English, Hindi (हिन्दी), and Marathi (मराठी) with AI triage &amp; duplicate detection.</p>
        </div>
      </div>
      <div id="submit-error" class="alert alert-danger hidden" style="margin-bottom:1rem;"></div>
      <form id="submit-complaint-form" class="form-grid">
        <div class="form-row-2">
          <div class="form-group">
            <label for="cmp-lang">Language</label>
            <select id="cmp-lang" class="form-control">
              <option value="en" ${state.user.preferred_language === "en" ? "selected" : ""}>English</option>
              <option value="hi" ${state.user.preferred_language === "hi" ? "selected" : ""}>Hindi (हिन्दी)</option>
              <option value="mr" ${state.user.preferred_language === "mr" ? "selected" : ""}>Marathi (मराठी)</option>
            </select>
          </div>
          <div class="form-group">
            <label for="cmp-category">Category (Optional — AI will suggest)</label>
            <select id="cmp-category" class="form-control">
              <option value="">Auto-detect via AI</option>
              <option>Electrical</option>
              <option>Plumbing</option>
              <option>IT &amp; Network</option>
              <option>Civil &amp; Furniture</option>
              <option>Housekeeping</option>
              <option>Lab Equipment</option>
              <option>Campus Safety</option>
              <option>General Maintenance</option>
            </select>
          </div>
        </div>

        <div class="form-row-2">
          <div class="form-group">
            <label for="cmp-building">Building</label>
            <select id="cmp-building" class="form-control">
              <option value="">Select building</option>
              ${buildings.map((b) => `<option value="${b.id}">${esc(b.name)} (${esc(b.code)})</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label for="cmp-location">Floor &amp; Room</label>
            <select id="cmp-location" class="form-control">
              <option value="">Select room (optional)</option>
              ${locations.map((l) => `<option value="${l.id}" data-building="${l.building_id}">${esc(l.building_name)} • ${esc(l.floor)} • ${esc(l.room_type)} ${esc(l.room_number)}</option>`).join("")}
            </select>
          </div>
        </div>

        <div class="form-row-2">
          <div class="form-group">
            <label for="cmp-loc-text">Specific Location Notes</label>
            <input id="cmp-loc-text" type="text" class="form-control" placeholder="e.g. Near back projector, Classroom 204" />
          </div>
          <div class="form-group">
            <label for="cmp-dept">Department (Optional — AI will route)</label>
            <select id="cmp-dept" class="form-control">
              <option value="">Auto-route via AI</option>
              ${depts.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}
            </select>
          </div>
        </div>

        <div class="form-group">
          <label for="cmp-title">Complaint Title</label>
          <input id="cmp-title" type="text" class="form-control" required minlength="4" placeholder="e.g. Water leaking from ceiling in Classroom 204" />
        </div>

        <div class="form-group">
          <label for="cmp-desc">Detailed Description</label>
          <textarea id="cmp-desc" class="form-control" required minlength="10" placeholder="Describe the problem, urgency, and exact spot..."></textarea>
        </div>

        <div class="form-group">
          <label for="cmp-photo">Upload Photo Evidence (JPG, PNG, WEBP — max 5 MB)</label>
          <input id="cmp-photo" type="file" class="form-control" accept=".jpg,.jpeg,.png,.webp" />
        </div>

        <div style="display:flex; gap:0.75rem; flex-wrap:wrap;">
          <button type="button" id="ai-preview-btn" class="btn btn-teal">Analyze with AI Preview</button>
          <button type="submit" class="btn btn-primary">Submit Complaint</button>
        </div>
      </form>

      <div id="ai-preview-box" class="hidden" style="margin-top:1.25rem; border-top:1px solid var(--border-color); padding-top:1.1rem;"></div>
    </div>
  `;

  const bldSelect = document.getElementById("cmp-building");
  const locSelect = document.getElementById("cmp-location");
  bldSelect?.addEventListener("change", () => {
    const bid = bldSelect.value;
    Array.from(locSelect.options).forEach((opt) => {
      if (!opt.value) return;
      opt.hidden = Boolean(bid && opt.dataset.building !== bid);
    });
    locSelect.value = "";
  });

  document.getElementById("ai-preview-btn")?.addEventListener("click", async () => {
    const title = document.getElementById("cmp-title").value.trim();
    const description = document.getElementById("cmp-desc").value.trim();
    const language = document.getElementById("cmp-lang").value;
    const locText = document.getElementById("cmp-loc-text").value.trim();
    if (description.length < 5) {
      showToast("Enter a description first so AI can analyze it.");
      return;
    }
    try {
      const res = await Api.post("/api/ai/analyze-preview", { title, description, location_text: locText, language });
      const box = document.getElementById("ai-preview-box");
      box.classList.remove("hidden");
      box.innerHTML = `
        <div class="alert ${res.needs_human_safety_review ? "alert-danger" : "alert-info"}">
          <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
            <strong>AI Triage Preview (${esc(res.ai_mode)})</strong>
            <span>${priorityBadge(res.suggested_priority)}</span>
          </div>
          <p style="margin-top:0.5rem;">
            <strong>Category:</strong> ${esc(res.suggested_category)} •
            <strong>Department:</strong> ${esc(res.suggested_department)} •
            <strong>Language:</strong> ${esc(res.detected_language.toUpperCase())}
          </p>
          <p style="margin-top:0.35rem;"><strong>Summary:</strong> ${esc(res.summary)}</p>
          ${res.normalized_description !== description ? `<p style="margin-top:0.35rem;"><strong>Normalized English:</strong> ${esc(res.normalized_description)}</p>` : ""}
          <p style="margin-top:0.35rem; font-size:0.82rem;">${esc(res.confidence_note)}</p>
          ${res.suggested_duplicates.length ? `
            <div style="margin-top:0.6rem; padding-top:0.5rem; border-top:1px solid rgba(0,0,0,0.1);">
              <strong>Possible Similar Open Complaints in Your College:</strong>
              <ul style="margin-left:1.2rem; margin-top:0.25rem;">
                ${res.suggested_duplicates.map((d) => `<li><code>${esc(d.tracking_id)}</code> — ${esc(d.title)} (${Math.round(d.similarity * 100)}% match)</li>`).join("")}
              </ul>
            </div>
          ` : ""}
        </div>
      `;
    } catch (err) {
      showToast(err.message);
    }
  });

  document.getElementById("submit-complaint-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("submit-error");
    errBox.classList.add("hidden");
    try {
      const payload = {
        title: document.getElementById("cmp-title").value.trim(),
        description: document.getElementById("cmp-desc").value.trim(),
        language: document.getElementById("cmp-lang").value,
        category: document.getElementById("cmp-category").value || null,
        department_id: document.getElementById("cmp-dept").value ? Number(document.getElementById("cmp-dept").value) : null,
        building_id: document.getElementById("cmp-building").value ? Number(document.getElementById("cmp-building").value) : null,
        location_id: document.getElementById("cmp-location").value ? Number(document.getElementById("cmp-location").value) : null,
        location_text: document.getElementById("cmp-loc-text").value.trim() || null,
      };
      const created = await Api.post("/api/complaints", payload);
      const fileInput = document.getElementById("cmp-photo");
      if (fileInput && fileInput.files && fileInput.files[0]) {
        const fd = new FormData();
        fd.append("image_type", "initial");
        fd.append("file", fileInput.files[0]);
        await Api.post(`/api/complaints/${created.id}/images`, fd);
      }
      showToast(`Complaint submitted! Tracking ID: ${created.tracking_id}`);
      navigate("detail", { complaintId: created.id });
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });
}

async function loadComplaintsList() {
  const container = document.getElementById("main-content");
  container.innerHTML = `
    <div class="card">
      <div class="card-header">
        <h2>Complaints &amp; Tracking</h2>
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
          <input id="filter-search" class="form-control" style="width:210px;" placeholder="Search ID, title, room..." />
          <select id="filter-status" class="form-control" style="width:155px;">
            <option value="">All Statuses</option>
            <option>Submitted</option>
            <option>Under Review</option>
            <option>Assigned</option>
            <option>In Progress</option>
            <option>Resolved</option>
            <option>Closed</option>
            <option>Reopened</option>
            <option>Rejected</option>
          </select>
          <select id="filter-priority" class="form-control" style="width:140px;">
            <option value="">All Priorities</option>
            <option>Critical</option>
            <option>High</option>
            <option>Medium</option>
            <option>Low</option>
          </select>
          <button id="apply-filters-btn" class="btn btn-navy btn-sm">Filter</button>
        </div>
      </div>
      <div id="complaints-table-container"><div class="empty-state">Loading complaints...</div></div>
    </div>
  `;

  async function refreshList() {
    const params = new URLSearchParams();
    const s = document.getElementById("filter-search").value.trim();
    const st = document.getElementById("filter-status").value;
    const pr = document.getElementById("filter-priority").value;
    if (s) params.set("search", s);
    if (st) params.set("status_filter", st);
    if (pr) params.set("priority", pr);

    const rows = await Api.get(`/api/complaints?${params.toString()}`);
    const holder = document.getElementById("complaints-table-container");
    if (!rows.length) {
      holder.innerHTML = `<div class="empty-state">No complaints match your criteria.</div>`;
      return;
    }
    holder.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tracking ID</th><th>Title</th><th>Category</th><th>Priority</th><th>Status</th><th>Assigned To</th><th>Created</th><th>Action</th></tr></thead>
          <tbody>
            ${rows.map((c) => `
              <tr>
                <td><code>${esc(c.tracking_id)}</code></td>
                <td><strong>${esc(c.title)}</strong><div style="font-size:0.78rem; color:var(--text-muted);">${esc(c.location_text)}</div></td>
                <td>${esc(c.category)}</td>
                <td>${priorityBadge(c.priority)}</td>
                <td>${statusBadge(c.status)}</td>
                <td>${esc(c.assigned_to_name || "Unassigned")}</td>
                <td>${formatDate(c.created_at)}</td>
                <td><button class="btn btn-outline btn-sm" data-open-complaint="${c.id}">View</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  document.getElementById("apply-filters-btn")?.addEventListener("click", refreshList);
  await refreshList();
}

async function loadComplaintDetail() {
  const container = document.getElementById("main-content");
  if (!state.selectedComplaintId) {
    navigate("complaints");
    return;
  }

  const u = state.user;
  const c = await Api.get(`/api/complaints/${state.selectedComplaintId}`);

  let staffList = [];
  let depts = [];
  if (u.role === "college_admin") {
    [staffList, depts] = await Promise.all([
      Api.get("/api/college/maintenance-staff"),
      Api.get("/api/college/departments"),
    ]);
  }

  const lifecycle = ["Submitted", "Under Review", "Assigned", "In Progress", "Resolved", "Closed"];
  const currentIdx = lifecycle.indexOf(c.status);

  container.innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.75rem;">
      <div>
        <button class="btn btn-outline btn-sm" data-nav="complaints">← Back to List</button>
        <h2 style="margin-top:0.5rem;"><code>${esc(c.tracking_id)}</code> — ${esc(c.title)}</h2>
      </div>
      <div style="display:flex; gap:0.5rem; align-items:center;">
        ${priorityBadge(c.priority)}
        ${statusBadge(c.status)}
        ${c.escalated ? `<span class="badge badge-critical">Escalated</span>` : ""}
      </div>
    </div>

    ${c.needs_human_safety_review && !c.ai_reviewed ? `
      <div class="alert alert-danger">
        <strong>Safety Hazard Flagged by AI:</strong> Potential critical risk detected. Requires immediate human review before final priority decisions.
      </div>
    ` : ""}

    <div class="card">
      <h4>Complaint Status Lifecycle</h4>
      <div class="stepper">
        ${lifecycle.map((step, idx) => {
          const cls = step === c.status ? "current" : (currentIdx > idx ? "done" : "");
          return `<span class="step-pill ${cls}">${esc(step)}</span>`;
        }).join("")}
        ${(c.status === "Reopened" || c.status === "Rejected") ? `<span class="step-pill current">${esc(c.status)}</span>` : ""}
      </div>

      <div class="grid-2">
        <div>
          <p><strong>Location:</strong> ${esc(c.location_text)}</p>
          <p><strong>Category:</strong> ${esc(c.category)} • <strong>Department:</strong> ${esc(c.department_name || "Unassigned")}</p>
          <p><strong>Reported By:</strong> ${esc(c.reporter_name || "Campus User")} (${esc((c.language || "en").toUpperCase())})</p>
          <p style="margin-top:0.75rem;"><strong>Original Description:</strong></p>
          <p style="background:#f8fafc; padding:0.75rem; border-radius:8px; margin-top:0.3rem;">${esc(c.description)}</p>
          ${c.normalized_description && c.normalized_description !== c.description ? `
            <p style="margin-top:0.65rem;"><strong>English Normalized Text:</strong></p>
            <p style="background:#f0fdfa; padding:0.75rem; border-radius:8px; margin-top:0.3rem;">${esc(c.normalized_description)}</p>
          ` : ""}
        </div>

        <div style="background:#f8fafc; border:1px solid var(--border-color); border-radius:10px; padding:1rem;">
          <h4>AI Triage Insights (${esc(c.ai_mode || "fallback")})</h4>
          <p style="margin-top:0.4rem; font-size:0.88rem;"><strong>Suggested Category:</strong> ${esc(c.ai_suggested_category || "—")}</p>
          <p style="font-size:0.88rem;"><strong>Suggested Dept:</strong> ${esc(c.ai_suggested_department || "—")}</p>
          <p style="font-size:0.88rem;"><strong>Suggested Priority:</strong> ${esc(c.ai_suggested_priority || "—")}</p>
          <p style="font-size:0.88rem; margin-top:0.35rem;"><strong>AI Summary:</strong> ${esc(c.ai_summary || "—")}</p>
          <p style="font-size:0.85rem; margin-top:0.35rem;"><strong>Keywords:</strong> ${(c.ai_keywords || []).map((k) => `<span class="badge badge-low" style="margin-right:0.25rem;">${esc(k)}</span>`).join("") || "—"}</p>
          <p style="font-size:0.8rem; color:var(--text-muted); margin-top:0.45rem;">${esc(c.ai_confidence_note || "")}</p>
        </div>
      </div>
    </div>

    ${(c.suggested_duplicates && c.suggested_duplicates.length) ? `
      <div class="card">
        <h4>Potential Duplicate / Related Complaints (Same College)</h4>
        <div class="table-wrap" style="margin-top:0.6rem;">
          <table>
            <thead><tr><th>Tracking ID</th><th>Title</th><th>Location</th><th>Similarity</th><th>Action</th></tr></thead>
            <tbody>
              ${c.suggested_duplicates.map((d) => `
                <tr>
                  <td><code>${esc(d.tracking_id)}</code></td>
                  <td>${esc(d.title)}</td>
                  <td>${esc(d.location_text)}</td>
                  <td>${Math.round(d.similarity * 100)}%</td>
                  <td>
                    <button class="btn btn-outline btn-sm" data-open-complaint="${d.id}">View</button>
                    ${u.role === "college_admin" ? `<button class="btn btn-navy btn-sm" data-link-dup="${d.id}">Link Related</button>` : ""}
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    ` : ""}

    ${u.role === "college_admin" ? `
      <div class="card">
        <h3>Administrator Controls</h3>
        <div class="grid-2" style="margin-top:0.85rem;">
          <form id="admin-review-form" class="form-grid">
            <h4>Review AI Triage / Update Status</h4>
            <div class="form-row-2">
              <div class="form-group">
                <label>Category</label>
                <input id="rev-cat" class="form-control" value="${esc(c.category)}" />
              </div>
              <div class="form-group">
                <label>Priority</label>
                <select id="rev-prio" class="form-control">
                  ${["Critical", "High", "Medium", "Low"].map((p) => `<option ${c.priority === p ? "selected" : ""}>${p}</option>`).join("")}
                </select>
              </div>
            </div>
            <div class="form-row-2">
              <div class="form-group">
                <label>Department</label>
                <select id="rev-dept" class="form-control">
                  <option value="">Keep current</option>
                  ${depts.map((d) => `<option value="${d.id}" ${c.department_id === d.id ? "selected" : ""}>${esc(d.name)}</option>`).join("")}
                </select>
              </div>
              <div class="form-group">
                <label>Review Status</label>
                <select id="rev-status" class="form-control">
                  <option value="Under Review">Under Review</option>
                  <option value="Rejected">Rejected</option>
                </select>
              </div>
            </div>
            <div class="form-group">
              <label>Review / Rejection Note</label>
              <input id="rev-note" class="form-control" placeholder="Required if rejecting" />
            </div>
            <button type="submit" class="btn btn-navy btn-sm">Save Review</button>
          </form>

          <div class="form-grid">
            <form id="admin-assign-form" class="form-grid">
              <h4>Assign to Maintenance Staff</h4>
              <div class="form-group">
                <label>Select Technician</label>
                <select id="assign-staff" class="form-control" required>
                  <option value="">Choose maintenance staff...</option>
                  ${staffList.map((st) => `<option value="${st.id}">${esc(st.full_name)} (${esc(st.department_name || "General")})</option>`).join("")}
                </select>
              </div>
              <div class="form-group">
                <label>Assignment Note</label>
                <input id="assign-note" class="form-control" placeholder="Instructions for technician..." />
              </div>
              <button type="submit" class="btn btn-primary btn-sm">Assign Complaint</button>
            </form>

            <div style="display:flex; gap:0.5rem; flex-wrap:wrap; border-top:1px solid var(--border-color); padding-top:0.75rem;">
              <button id="escalate-btn" class="btn btn-danger btn-sm">Escalate Critical</button>
              <button id="verify-close-btn" class="btn btn-teal btn-sm">Verify &amp; Close</button>
            </div>
          </div>
        </div>
      </div>
    ` : ""}

    ${u.role === "maintenance" ? `
      <div class="card">
        <h3>Maintenance Technician Actions</h3>
        <div class="form-grid" style="margin-top:0.75rem;">
          <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
            <button id="maint-accept-btn" class="btn btn-primary btn-sm">Accept Assignment</button>
            <button id="maint-reject-btn" class="btn btn-danger btn-sm">Reject with Reason</button>
          </div>
          <div class="form-group">
            <label for="maint-note">Progress / Completion / Rejection Note</label>
            <textarea id="maint-note" class="form-control" placeholder="Describe work done, parts replaced, or rejection reason..."></textarea>
          </div>
          <div class="form-row-2">
            <div class="form-group">
              <label for="maint-photo-type">Upload Evidence Photo Type</label>
              <select id="maint-photo-type" class="form-control">
                <option value="before">Before Repair</option>
                <option value="after">After Repair</option>
              </select>
            </div>
            <div class="form-group">
              <label for="maint-photo-file">Evidence Image</label>
              <div style="display:flex; gap:0.5rem;">
                <input id="maint-photo-file" type="file" class="form-control" accept=".jpg,.jpeg,.png,.webp" />
                <button type="button" id="maint-upload-btn" class="btn btn-outline btn-sm">Upload</button>
              </div>
            </div>
          </div>
          <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
            <button id="maint-progress-btn" class="btn btn-navy btn-sm">Log Progress Note</button>
            <button id="maint-complete-btn" class="btn btn-teal btn-sm">Mark Work Completed</button>
          </div>
        </div>
      </div>
    ` : ""}

    ${(c.status === "Resolved" || c.status === "Closed") ? `
      <div class="card">
        <h3>Resolution Feedback &amp; Reopen</h3>
        ${c.feedback ? `
          <div class="alert alert-success" style="margin-top:0.5rem;">
            <strong>Feedback Submitted (${c.feedback.rating}/5 ★):</strong> ${esc(c.feedback.comment || "No comment")}
          </div>
        ` : (c.reporter_id === u.id ? `
          <form id="feedback-form" class="form-grid" style="margin-top:0.6rem; max-width:520px;">
            <div class="form-group">
              <label for="fb-rating">Rating (1-5)</label>
              <select id="fb-rating" class="form-control">
                <option value="5">5 — Excellent</option>
                <option value="4">4 — Good</option>
                <option value="3">3 — Satisfactory</option>
                <option value="2">2 — Needs Improvement</option>
                <option value="1">1 — Unresolved</option>
              </select>
            </div>
            <div class="form-group">
              <label for="fb-comment">Feedback Comment</label>
              <input id="fb-comment" class="form-control" placeholder="Share how well the issue was resolved..." />
            </div>
            <div style="display:flex; gap:0.5rem;">
              <button type="submit" class="btn btn-primary btn-sm">Submit Feedback</button>
              <button type="button" id="reopen-btn" class="btn btn-danger btn-sm">Reopen Issue</button>
            </div>
          </form>
        ` : `<p style="color:var(--text-muted); margin-top:0.4rem;">Awaiting reporter feedback.</p>`)}
      </div>
    ` : ""}

    <div class="grid-2">
      <div class="card">
        <h4>Uploaded Photographs</h4>
        <div id="complaint-gallery" class="image-gallery" style="margin-top:0.75rem;">
          ${c.images.length ? `<div class="empty-state">Loading secure images...</div>` : `<div class="empty-state">No photos uploaded yet.</div>`}
        </div>
      </div>
      <div class="card">
        <h4>Status History &amp; Audit Trail</h4>
        <div style="margin-top:0.75rem; display:grid; gap:0.65rem;">
          ${c.status_history.map((h) => `
            <div style="border-left:3px solid var(--cyan-600); padding-left:0.75rem;">
              <div style="font-size:0.86rem;"><strong>${esc(h.to_status)}</strong> <span style="color:var(--text-muted);">by ${esc(h.changed_by_name || "User")}</span></div>
              <div style="font-size:0.84rem; color:var(--text-muted);">${esc(h.note || "")}</div>
              <div style="font-size:0.75rem; color:#64748b;">${formatDate(h.created_at)}</div>
            </div>
          `).join("")}
        </div>
      </div>
    </div>
  `;

  // Load authenticated images via Bearer token
  if (c.images.length) {
    const gallery = document.getElementById("complaint-gallery");
    const rendered = await Promise.all(
      c.images.map(async (img) => {
        const objUrl = await Api.fetchAuthenticatedImage(img.url);
        if (!objUrl) return "";
        return `<div class="image-thumb"><img src="${objUrl}" alt="${esc(img.image_type)}" /><span>${esc(img.image_type.toUpperCase())}</span></div>`;
      })
    );
    gallery.innerHTML = rendered.join("") || `<div class="empty-state">Unable to load images.</div>`;
  }

  // Bind Admin Actions
  document.getElementById("admin-review-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const st = document.getElementById("rev-status").value;
      const note = document.getElementById("rev-note").value.trim();
      await Api.patch(`/api/complaints/${c.id}/review`, {
        category: document.getElementById("rev-cat").value.trim(),
        priority: document.getElementById("rev-prio").value,
        department_id: document.getElementById("rev-dept").value ? Number(document.getElementById("rev-dept").value) : null,
        status: st,
        rejection_reason: st === "Rejected" ? note : null,
        note,
      });
      showToast("Review saved.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("admin-assign-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post(`/api/complaints/${c.id}/assign`, {
        assigned_to_id: Number(document.getElementById("assign-staff").value),
        note: document.getElementById("assign-note").value.trim() || null,
      });
      showToast("Complaint assigned to maintenance staff.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("escalate-btn")?.addEventListener("click", async () => {
    const reason = prompt("Enter escalation reason:");
    if (!reason) return;
    try {
      await Api.post(`/api/complaints/${c.id}/escalate`, { reason, priority: "Critical" });
      showToast("Complaint escalated.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("verify-close-btn")?.addEventListener("click", async () => {
    try {
      await Api.post(`/api/complaints/${c.id}/verify`, { action: "close", note: "Verified and closed by administrator." });
      showToast("Complaint verified and closed.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  document.querySelectorAll("[data-link-dup]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await Api.post(`/api/complaints/${c.id}/link-duplicate`, { duplicate_of_id: Number(btn.dataset.linkDup) });
        showToast("Linked related complaint without deleting student record.");
        loadComplaintDetail();
      } catch (err) { showToast(err.message); }
    });
  });

  // Maintenance Actions
  async function sendMaint(action) {
    const note = document.getElementById("maint-note").value.trim();
    try {
      await Api.post(`/api/complaints/${c.id}/maintenance-action`, { action, reason_or_note: note || null });
      showToast(`Action '${action}' recorded.`);
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  }
  document.getElementById("maint-accept-btn")?.addEventListener("click", () => sendMaint("accept"));
  document.getElementById("maint-reject-btn")?.addEventListener("click", () => sendMaint("reject"));
  document.getElementById("maint-progress-btn")?.addEventListener("click", () => sendMaint("progress"));
  document.getElementById("maint-complete-btn")?.addEventListener("click", () => sendMaint("complete"));

  document.getElementById("maint-upload-btn")?.addEventListener("click", async () => {
    const fileInput = document.getElementById("maint-photo-file");
    if (!fileInput.files || !fileInput.files[0]) {
      showToast("Choose an image file first.");
      return;
    }
    try {
      const fd = new FormData();
      fd.append("image_type", document.getElementById("maint-photo-type").value);
      fd.append("file", fileInput.files[0]);
      await Api.post(`/api/complaints/${c.id}/images`, fd);
      showToast("Evidence photo uploaded.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  // Feedback & Reopen
  document.getElementById("feedback-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post(`/api/complaints/${c.id}/feedback`, {
        rating: Number(document.getElementById("fb-rating").value),
        comment: document.getElementById("fb-comment").value.trim() || null,
      });
      showToast("Thank you for your feedback!");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("reopen-btn")?.addEventListener("click", async () => {
    const note = prompt("Reason for reopening this complaint:");
    if (!note) return;
    try {
      await Api.post(`/api/complaints/${c.id}/verify`, { action: "reopen", note });
      showToast("Complaint reopened.");
      loadComplaintDetail();
    } catch (err) { showToast(err.message); }
  });
}

async function loadAnalyticsView() {
  const container = document.getElementById("main-content");
  const [analytics, report, predictive] = await Promise.all([
    Api.get("/api/analytics/dashboard"),
    Api.get("/api/ai/reports"),
    Api.get("/api/ai/predictive-maintenance"),
  ]);

  container.innerHTML = `
    <div class="card-header">
      <div>
        <h2>Real-Time Analytics &amp; AI Reports</h2>
        <p style="color:var(--text-muted); font-size:0.9rem;">All figures are computed directly from your college's database records.</p>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>AI Executive Summary (${esc(report.ai_mode)})</h3>
        <span class="badge badge-status">Live DB Grounded</span>
      </div>
      <p>${esc(report.summary)}</p>
      <ul style="margin-top:0.75rem; margin-left:1.25rem; color:var(--text-muted);">
        ${(report.recommendations || []).map((r) => `<li>${esc(r)}</li>`).join("")}
      </ul>
    </div>

    <div class="grid-2">
      <div class="card">
        <h4>Department-Wise Complaints</h4>
        <div class="chart-box"><canvas id="an-dept-chart"></canvas></div>
      </div>
      <div class="card">
        <h4>Building-Wise Hotspots</h4>
        <div class="chart-box"><canvas id="an-bld-chart"></canvas></div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h4>Monthly Complaint Trends</h4>
        <div class="chart-box"><canvas id="an-trend-chart"></canvas></div>
      </div>
      <div class="card">
        <h4>Predictive Maintenance Insights</h4>
        <p style="font-size:0.84rem; color:var(--text-muted); margin-bottom:0.75rem;">${esc(predictive.disclaimer)}</p>
        ${predictive.patterns.length ? `
          <div style="display:grid; gap:0.6rem;">
            ${predictive.patterns.map((p) => `
              <div style="padding:0.7rem; border:1px solid var(--border-color); border-radius:8px;">
                <div style="display:flex; justify-content:space-between;">
                  <strong>${esc(p.building)} — ${esc(p.category)}</strong>
                  <span class="badge badge-warning">${esc(p.risk_level)} (${p.historical_occurrences}x)</span>
                </div>
                <div style="font-size:0.82rem; color:var(--text-muted); margin-top:0.25rem;">${esc(p.classification)}</div>
                <div style="font-size:0.84rem; margin-top:0.25rem;">${esc(p.suggested_action)}</div>
              </div>
            `).join("")}
          </div>
        ` : `<div class="empty-state">No recurring patterns detected yet (records: ${predictive.current_records}).</div>`}
      </div>
    </div>

    ${analytics.staff_workload.length ? `
      <div class="card">
        <h3>Maintenance Staff Workload &amp; Completion</h3>
        <div class="table-wrap" style="margin-top:0.65rem;">
          <table>
            <thead><tr><th>Technician</th><th>Total Assigned</th><th>Active</th><th>Completed</th><th>Rejected</th></tr></thead>
            <tbody>
              ${analytics.staff_workload.map((w) => `
                <tr>
                  <td><strong>${esc(w.staff_name)}</strong></td>
                  <td>${w.total_assigned}</td>
                  <td>${w.active}</td>
                  <td>${w.completed}</td>
                  <td>${w.rejected}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    ` : ""}
  `;

  const deptEntries = Object.entries(analytics.department_distribution);
  renderChart("an-dept-chart", "bar", deptEntries.map((x) => x[0]), deptEntries.map((x) => x[1]), "By Department");
  const bldEntries = Object.entries(analytics.building_distribution);
  renderChart("an-bld-chart", "bar", bldEntries.map((x) => x[0]), bldEntries.map((x) => x[1]), "By Building");
  renderChart("an-trend-chart", "line", analytics.monthly_trends.map((x) => x.month), analytics.monthly_trends.map((x) => x.count), "Complaints");
}

async function loadCollegeManageView() {
  const container = document.getElementById("main-content");
  const [college, depts, buildings, locations, users] = await Promise.all([
    Api.get("/api/college/me"),
    Api.get("/api/college/departments"),
    Api.get("/api/college/buildings"),
    Api.get("/api/college/locations"),
    Api.get("/api/college/users"),
  ]);

  container.innerHTML = `
    <h2>Campus Workspace Configuration — ${esc(college.name)} (${esc(college.code)})</h2>

    <div class="grid-2">
      <div class="card">
        <h3>Departments</h3>
        <form id="add-dept-form" style="display:flex; gap:0.5rem; margin:0.75rem 0;">
          <input id="dept-name" class="form-control" placeholder="Department name" required />
          <input id="dept-code" class="form-control" style="width:100px;" placeholder="CODE" required />
          <button class="btn btn-primary btn-sm" type="submit">Add</button>
        </form>
        <ul style="list-style:none; display:grid; gap:0.4rem;">
          ${depts.map((d) => `<li style="display:flex; justify-content:space-between; padding:0.35rem 0; border-bottom:1px solid var(--border-color);"><span><strong>${esc(d.code)}</strong> — ${esc(d.name)}</span></li>`).join("")}
        </ul>
      </div>

      <div class="card">
        <h3>Buildings &amp; Rooms</h3>
        <form id="add-bld-form" style="display:flex; gap:0.5rem; margin:0.75rem 0;">
          <input id="bld-name" class="form-control" placeholder="Building name" required />
          <input id="bld-code" class="form-control" style="width:90px;" placeholder="Code" required />
          <button class="btn btn-primary btn-sm" type="submit">Add</button>
        </form>
        <form id="add-loc-form" style="display:flex; gap:0.5rem; margin:0.75rem 0; flex-wrap:wrap;">
          <select id="loc-bld" class="form-control" style="flex:1;" required>
            ${buildings.map((b) => `<option value="${b.id}">${esc(b.name)}</option>`).join("")}
          </select>
          <input id="loc-floor" class="form-control" style="width:110px;" placeholder="Floor" required />
          <input id="loc-room" class="form-control" style="width:100px;" placeholder="Room" required />
          <button class="btn btn-teal btn-sm" type="submit">Add Room</button>
        </form>
        <div style="font-size:0.84rem; color:var(--text-muted); max-height:160px; overflow-y:auto;">
          ${locations.map((l) => `<div>${esc(l.building_name)} • ${esc(l.floor)} • ${esc(l.room_type)} ${esc(l.room_number)}</div>`).join("")}
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><h3>College Users &amp; Maintenance Staff</h3></div>
      <form id="add-user-form" class="form-row-2" style="margin-bottom:1rem; background:#f8fafc; padding:1rem; border-radius:8px;">
        <input id="u-name" class="form-control" placeholder="Full Name" required />
        <input id="u-email" type="email" class="form-control" placeholder="Email Address" required />
        <input id="u-pw" type="password" class="form-control" placeholder="Temp Password (min 8)" minlength="8" required />
        <select id="u-role" class="form-control">
          <option value="maintenance">Maintenance Staff</option>
          <option value="faculty">Faculty</option>
          <option value="student">Student</option>
          <option value="college_admin">College Admin</option>
        </select>
        <select id="u-dept" class="form-control">
          <option value="">No Department</option>
          ${depts.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}
        </select>
        <button class="btn btn-primary" type="submit">Invite / Create User</button>
      </form>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Department</th><th>Status</th><th>Toggle</th></tr></thead>
          <tbody>
            ${users.map((usr) => `
              <tr>
                <td><strong>${esc(usr.full_name)}</strong></td>
                <td>${esc(usr.email)}</td>
                <td>${esc(usr.role)}</td>
                <td>${esc(usr.department_name || "—")}</td>
                <td>${usr.is_active ? `<span class="badge badge-resolved">Active</span>` : `<span class="badge badge-rejected">Disabled</span>`}</td>
                <td>
                  ${usr.id !== state.user.id ? `<button class="btn btn-outline btn-sm" data-toggle-user="${usr.id}" data-active="${usr.is_active}">${usr.is_active ? "Disable" : "Enable"}</button>` : "You"}
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.getElementById("add-dept-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post("/api/college/departments", {
        name: document.getElementById("dept-name").value.trim(),
        code: document.getElementById("dept-code").value.trim(),
      });
      showToast("Department added.");
      loadCollegeManageView();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("add-bld-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post("/api/college/buildings", {
        name: document.getElementById("bld-name").value.trim(),
        code: document.getElementById("bld-code").value.trim(),
      });
      showToast("Building added.");
      loadCollegeManageView();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("add-loc-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post("/api/college/locations", {
        building_id: Number(document.getElementById("loc-bld").value),
        floor: document.getElementById("loc-floor").value.trim(),
        room_number: document.getElementById("loc-room").value.trim(),
      });
      showToast("Location added.");
      loadCollegeManageView();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("add-user-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post("/api/college/users", {
        full_name: document.getElementById("u-name").value.trim(),
        email: document.getElementById("u-email").value.trim(),
        password: document.getElementById("u-pw").value,
        role: document.getElementById("u-role").value,
        department_id: document.getElementById("u-dept").value ? Number(document.getElementById("u-dept").value) : null,
      });
      showToast("User created in your college.");
      loadCollegeManageView();
    } catch (err) { showToast(err.message); }
  });

  document.querySelectorAll("[data-toggle-user]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const uid = Number(btn.dataset.toggleUser);
      const currentlyActive = btn.dataset.active === "true";
      try {
        await Api.patch(`/api/college/users/${uid}`, { is_active: !currentlyActive });
        showToast("User status updated.");
        loadCollegeManageView();
      } catch (err) { showToast(err.message); }
    });
  });
}

async function loadSuperCollegesView() {
  const container = document.getElementById("main-content");
  const colleges = await Api.get("/api/super-admin/colleges");
  container.innerHTML = `
    <div class="card">
      <div class="card-header"><h2>Registered College Accounts</h2></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Code</th><th>Name</th><th>Contact</th><th>Users</th><th>Complaints</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${colleges.map((c) => `
              <tr>
                <td><code>${esc(c.code)}</code></td>
                <td><strong>${esc(c.name)}</strong></td>
                <td>${esc(c.contact_email)}</td>
                <td>${c.users_count}</td>
                <td>${c.complaints_count}</td>
                <td>${statusBadge(c.status)}</td>
                <td style="display:flex; gap:0.4rem;">
                  <button class="btn btn-teal btn-sm" data-college-status="active" data-cid="${c.id}">Activate</button>
                  <button class="btn btn-danger btn-sm" data-college-status="suspended" data-cid="${c.id}">Suspend</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;

  document.querySelectorAll("[data-college-status]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await Api.patch(`/api/super-admin/colleges/${btn.dataset.cid}/status`, {
          status: btn.dataset.collegeStatus,
          reason: `Updated via Platform Super Admin console`,
        });
        showToast("College status updated.");
        loadSuperCollegesView();
      } catch (err) { showToast(err.message); }
    });
  });
}

async function loadProfileView() {
  const container = document.getElementById("main-content");
  const u = state.user;
  container.innerHTML = `
    <div class="grid-2" style="max-width:920px;">
      <div class="card">
        <h3>Profile Settings</h3>
        <form id="profile-form" class="form-grid" style="margin-top:0.85rem;">
          <div class="form-group">
            <label>Full Name</label>
            <input id="prof-name" class="form-control" value="${esc(u.full_name)}" required />
          </div>
          <div class="form-group">
            <label>Phone</label>
            <input id="prof-phone" class="form-control" value="${esc(u.phone || "")}" />
          </div>
          <div class="form-group">
            <label>Preferred Language</label>
            <select id="prof-lang" class="form-control">
              <option value="en" ${u.preferred_language === "en" ? "selected" : ""}>English</option>
              <option value="hi" ${u.preferred_language === "hi" ? "selected" : ""}>Hindi (हिन्दी)</option>
              <option value="mr" ${u.preferred_language === "mr" ? "selected" : ""}>Marathi (मराठी)</option>
            </select>
          </div>
          <button class="btn btn-primary" type="submit">Save Profile</button>
        </form>
      </div>

      <div class="card">
        <h3>Change Password</h3>
        <form id="pw-form" class="form-grid" style="margin-top:0.85rem;">
          <div class="form-group">
            <label>Current Password</label>
            <input id="pw-curr" type="password" class="form-control" required />
          </div>
          <div class="form-group">
            <label>New Password (min 8 chars)</label>
            <input id="pw-new" type="password" class="form-control" minlength="8" required />
          </div>
          <button class="btn btn-navy" type="submit">Update Password</button>
        </form>
      </div>
    </div>
  `;

  document.getElementById("profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const updated = await Api.patch("/api/auth/me", {
        full_name: document.getElementById("prof-name").value.trim(),
        phone: document.getElementById("prof-phone").value.trim(),
        preferred_language: document.getElementById("prof-lang").value,
      });
      state.user = updated;
      Api.setSession(Api.getToken(), updated);
      showToast("Profile updated.");
      render();
    } catch (err) { showToast(err.message); }
  });

  document.getElementById("pw-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await Api.post("/api/auth/change-password", {
        current_password: document.getElementById("pw-curr").value,
        new_password: document.getElementById("pw-new").value,
      });
      showToast("Password updated.");
      e.target.reset();
    } catch (err) { showToast(err.message); }
  });
}

/* ==================== NOTIFICATIONS & ASSISTANT ==================== */

async function refreshNotifications() {
  if (!state.user) return;
  try {
    const data = await Api.get("/api/notifications");
    state.unreadNotifications = data.unread_count;
    const badge = document.getElementById("notif-badge");
    if (badge) {
      badge.textContent = data.unread_count;
      badge.classList.toggle("hidden", data.unread_count === 0);
    }
    const list = document.getElementById("notif-list");
    if (list) {
      list.innerHTML = data.items.length ? data.items.map((n) => `
        <div class="notif-item ${n.is_read ? "" : "unread"}" data-notif-id="${n.id}" data-cid="${n.complaint_id || ""}">
          <div style="font-size:0.86rem; font-weight:600;">${esc(n.title)}</div>
          <div style="font-size:0.82rem; color:var(--text-muted);">${esc(n.message)}</div>
        </div>
      `).join("") : `<div class="empty-state" style="padding:1.25rem;">No notifications yet.</div>`;

      list.querySelectorAll("[data-notif-id]").forEach((el) => {
        el.addEventListener("click", async () => {
          await Api.patch(`/api/notifications/${el.dataset.notifId}/read`, {});
          await refreshNotifications();
          if (el.dataset.cid) {
            navigate("detail", { complaintId: Number(el.dataset.cid) });
          }
        });
      });
    }
  } catch {}
}

/* ==================== MAIN RENDER LOOP ==================== */

async function render() {
  destroyCharts();
  const root = document.getElementById("root");
  if (!root) return;

  if (!state.user) {
    if (state.view === "login") root.innerHTML = renderLogin();
    else if (state.view === "register") root.innerHTML = renderRegisterUser();
    else if (state.view === "register-college") root.innerHTML = renderRegisterCollege();
    else root.innerHTML = renderLanding();
    bindGlobalEvents();
    return;
  }

  root.innerHTML = renderShell(`<div class="empty-state">Loading workspace...</div>`);
  bindGlobalEvents();

  try {
    if (state.view === "submit") await loadSubmitComplaint();
    else if (state.view === "complaints") await loadComplaintsList();
    else if (state.view === "detail") await loadComplaintDetail();
    else if (state.view === "analytics") await loadAnalyticsView();
    else if (state.view === "manage") await loadCollegeManageView();
    else if (state.view === "super-colleges") await loadSuperCollegesView();
    else if (state.view === "profile") await loadProfileView();
    else await loadDashboard();
    await refreshNotifications();
  } catch (err) {
    const mc = document.getElementById("main-content");
    if (mc) mc.innerHTML = `<div class="alert alert-danger">${esc(err.message)}</div>`;
  }
}

function bindGlobalEvents() {
  document.querySelectorAll("[data-nav]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(el.dataset.nav);
    });
  });

  document.getElementById("root")?.addEventListener("click", (e) => {
    const target = e.target.closest("[data-open-complaint]");
    if (target) {
      e.preventDefault();
      navigate("detail", { complaintId: Number(target.dataset.openComplaint) });
    }
  });

  document.getElementById("logout-btn")?.addEventListener("click", logout);

  document.getElementById("open-sidebar-btn")?.addEventListener("click", () => {
    state.mobileMenuOpen = true;
    document.getElementById("sidebar")?.classList.add("open");
  });
  document.getElementById("close-sidebar-btn")?.addEventListener("click", () => {
    state.mobileMenuOpen = false;
    document.getElementById("sidebar")?.classList.remove("open");
  });

  document.getElementById("toggle-notif-btn")?.addEventListener("click", async () => {
    state.notificationsOpen = !state.notificationsOpen;
    document.getElementById("notif-popover")?.classList.toggle("hidden", !state.notificationsOpen);
    if (state.notificationsOpen) await refreshNotifications();
  });

  document.getElementById("mark-all-read-btn")?.addEventListener("click", async () => {
    await Api.post("/api/notifications/read-all", {});
    await refreshNotifications();
  });

  document.getElementById("toggle-assistant-btn")?.addEventListener("click", () => {
    state.assistantOpen = !state.assistantOpen;
    document.getElementById("assistant-drawer")?.classList.toggle("hidden", !state.assistantOpen);
  });

  // Login Form
  document.getElementById("login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("auth-error");
    errBox.classList.add("hidden");
    try {
      const res = await Api.post("/api/auth/login", {
        email: document.getElementById("login-email").value.trim(),
        password: document.getElementById("login-password").value,
      });
      Api.setSession(res.access_token, res.user);
      state.user = res.user;
      showToast(`Welcome back, ${res.user.full_name}!`);
      navigate("dashboard");
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });

  // College Lookup & User Registration
  document.getElementById("lookup-college-btn")?.addEventListener("click", async () => {
    const code = document.getElementById("reg-college-code").value.trim();
    const statusEl = document.getElementById("college-lookup-status");
    const deptSelect = document.getElementById("reg-dept");
    if (!code) return;
    try {
      const data = await Api.get(`/api/colleges/lookup/${encodeURIComponent(code)}`);
      statusEl.textContent = `Verified: ${data.name}`;
      statusEl.style.color = "var(--success)";
      deptSelect.innerHTML = `<option value="">Select department (optional)</option>` +
        data.departments.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("");
    } catch (err) {
      statusEl.textContent = err.message;
      statusEl.style.color = "var(--danger)";
    }
  });

  document.getElementById("register-user-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("reg-error");
    errBox.classList.add("hidden");
    try {
      const res = await Api.post("/api/auth/register", {
        college_code: document.getElementById("reg-college-code").value.trim(),
        full_name: document.getElementById("reg-name").value.trim(),
        role: document.getElementById("reg-role").value,
        email: document.getElementById("reg-email").value.trim(),
        department_id: document.getElementById("reg-dept").value ? Number(document.getElementById("reg-dept").value) : null,
        password: document.getElementById("reg-password").value,
        preferred_language: document.getElementById("reg-lang").value,
      });
      Api.setSession(res.access_token, res.user);
      state.user = res.user;
      showToast("Account created!");
      navigate("dashboard");
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });

  // College Registration
  document.getElementById("register-college-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("creg-error");
    errBox.classList.add("hidden");
    try {
      const res = await Api.post("/api/auth/register-college", {
        college_name: document.getElementById("c-name").value.trim(),
        college_code: document.getElementById("c-code").value.trim(),
        city: document.getElementById("c-city").value.trim() || null,
        state: document.getElementById("c-state").value.trim() || null,
        contact_email: document.getElementById("c-email").value.trim(),
        admin_name: document.getElementById("ca-name").value.trim(),
        admin_email: document.getElementById("ca-email").value.trim(),
        admin_password: document.getElementById("ca-password").value,
      });
      Api.setSession(res.access_token, res.user);
      state.user = res.user;
      showToast(`College ${res.user.college_code} workspace created!`);
      navigate("dashboard");
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  });
}

// Persistent Assistant Drawer bindings
document.addEventListener("DOMContentLoaded", async () => {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  document.getElementById("close-assistant-btn")?.addEventListener("click", () => {
    state.assistantOpen = false;
    document.getElementById("assistant-drawer")?.classList.add("hidden");
  });

  document.getElementById("assistant-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("assistant-input-text");
    const box = document.getElementById("assistant-messages");
    const q = input.value.trim();
    if (!q || !state.user) return;
    box.innerHTML += `<div class="msg-bubble msg-user">${esc(q)}</div>`;
    input.value = "";
    box.scrollTop = box.scrollHeight;
    try {
      const res = await Api.post("/api/ai/assistant", {
        question: q,
        language: state.user.preferred_language || "en",
      });
      box.innerHTML += `<div class="msg-bubble msg-ai">${esc(res.answer)}<div style="font-size:0.72rem; color:#64748b; margin-top:0.25rem;">Mode: ${esc(res.ai_mode)}</div></div>`;
    } catch (err) {
      box.innerHTML += `<div class="msg-bubble msg-ai">Error: ${esc(err.message)}</div>`;
    }
    box.scrollTop = box.scrollHeight;
  });

  try {
    state.demoInfo = await Api.get("/api/demo/info");
  } catch {}

  const ok = await refreshCurrentUser();
  if (ok) {
    state.view = "dashboard";
  }
  await render();
});
