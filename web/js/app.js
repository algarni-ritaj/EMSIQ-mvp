import { api, getSession, setSession } from "./api.js";
import { LOGO, html, on, render } from "./dom.js";
import { renderEd } from "./ed.js";
import { renderCase, renderIdentify, renderParamedicHome } from "./paramedic.js";
import { clearTimers, ctx, ensureMeta, go } from "./state.js";
import { renderAudit, renderReview, renderReviewList } from "./supervisor.js";

const app = document.getElementById("app");

function homeFor(user) {
  if (!user) return "#/login";
  if (user.role === "paramedic") return "#/paramedic";
  if (user.role === "hospital") return "#/ed";
  return "#/review";
}

function shell(content) {
  const user = ctx.user;
  render(
    app,
    html`
      <header class="topbar no-print">
        <a class="brand" href="${homeFor(user)}" style="text-decoration:none">${LOGO}<span class="wordmark">EMS<span class="iq">IQ</span></span></a>
        <span class="synthetic-tag">Synthetic data · Prototype</span>
        ${user
          ? html`<div class="who">
                <div><strong>${user.name}</strong></div>
                <div class="muted small">${user.unit || user.hospital_name || roleName(user.role)}</div>
              </div>
              <button class="btn small" data-action="logout">Sign out</button>`
          : ""}
      </header>
      <main id="view">${content}</main>
    `
  );
  on(app, "[data-action=logout]", "click", () => {
    setSession(null);
    ctx.user = null;
    go("#/login");
  });
  return document.getElementById("view");
}

function roleName(role) {
  return { paramedic: "Paramedic", hospital: "Hospital ED", supervisor: "Supervisor" }[role] || role;
}

async function renderLogin() {
  const view = shell(html`<div class="loading">Loading…</div>`);
  const { users } = await api("/auth/users");
  const by = (role) => users.filter((u) => u.role === role);
  const hospitals = { central: "Central Hospital ED", north: "North Hospital ED" };
  render(
    view,
    html`
      <section class="login">
        <div class="intro">
          <h1 class="wordmark big-mark">EMS<span class="iq">IQ</span></h1>
          <p class="tagline">Emergency Clinical Intelligence &amp; Decision Support</p>
          <p class="muted">Every second counts. Every insight matters.</p>
        </div>
        <div class="role-grid">
          <div class="card role-card">
            <span class="role-name">Paramedic</span>
            <span class="muted small">Find records, assess, treat and hand over.</span>
            <div class="role-options">
              ${by("paramedic").map(
                (u) => html`<button class="btn ${u.id === "paramedic-1" ? "primary" : ""}" data-user="${u.id}">${u.unit}</button>`
              )}
            </div>
          </div>
          <div class="card role-card">
            <span class="role-name">Hospital ED</span>
            <span class="muted small">Receive handovers before arrival.</span>
            <div class="role-options">
              ${by("hospital").map((u) => html`<button class="btn" data-user="${u.id}">${hospitals[u.hospital_id]}</button>`)}
            </div>
          </div>
          <div class="card role-card">
            <span class="role-name">Supervisor</span>
            <span class="muted small">Review access and the audit log.</span>
            <div class="role-options">
              ${by("supervisor").map((u) => html`<button class="btn" data-user="${u.id}">Open review</button>`)}
            </div>
          </div>
        </div>
        <p class="notice" style="margin-top:24px">
          Prototype with synthetic patients and simulated provider systems (NGHA and MOH are simulated). Not for real
          patients or clinical use. Demo sign-in only.
        </p>
      </section>
    `
  );
  on(view, "[data-user]", "click", async (_e, el) => {
    const result = await api("/auth/login", { method: "POST", body: { user_id: el.dataset.user } });
    setSession({ token: result.token });
    ctx.user = decorate(result.user);
    ctx.meta = null;
    go(homeFor(ctx.user));
  });
}

function decorate(user) {
  const names = { central: "Central Hospital ED (simulated)", north: "North Hospital ED (simulated)" };
  return user.hospital_id ? { ...user, hospital_name: names[user.hospital_id] } : user;
}

async function ensureUser() {
  if (ctx.user) return ctx.user;
  if (!getSession()) return null;
  try {
    const { user } = await api("/auth/me");
    ctx.user = decorate(user);
  } catch {
    setSession(null);
  }
  return ctx.user;
}

async function route() {
  clearTimers();
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const user = await ensureUser();
  if (!user || parts[0] === "login" || parts.length === 0) {
    if (user && parts[0] !== "login") return go(homeFor(user));
    if (!user) return renderLogin();
    return go(homeFor(user));
  }
  const allowed = {
    paramedic: ["paramedic", "new", "case"],
    hospital: ["ed"],
    supervisor: ["review", "audit"],
  }[user.role];
  if (!allowed.includes(parts[0])) return go(homeFor(user));

  const view = shell(html`<div class="loading">Loading…</div>`);
  try {
    await ensureMeta();
    if (parts[0] === "paramedic") return await renderParamedicHome(view);
    if (parts[0] === "new") return await renderIdentify(view);
    if (parts[0] === "case") return await renderCase(view, parts[1], parts[2] || "summary");
    if (parts[0] === "ed") return await renderEd(view, parts[1]);
    if (parts[0] === "review" && parts[1]) return await renderReview(view, parts[1]);
    if (parts[0] === "review") return await renderReviewList(view);
    if (parts[0] === "audit") return await renderAudit(view);
  } catch (error) {
    if (error.status === 401) {
      setSession(null);
      ctx.user = null;
      return go("#/login");
    }
    render(view, html`<div class="card"><p class="error-text">${error.message}</p></div>`);
  }
}

window.addEventListener("hashchange", route);
route();
