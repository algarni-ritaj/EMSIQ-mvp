import { api } from "./api.js";
import { handoverDoc, news2Badge, sourceLine, vitalsLine } from "./clinical.js";
import { dateLabel, html, minutesSince, on, render, time, toast } from "./dom.js";
import { ctx, every, go } from "./state.js";

const STATUS = {
  verify: ["Checking identity", ""],
  active: ["Active", "active"],
  handed_over: ["Handed over", "sent"],
  closed: ["Closed", ""],
};

const TABS = [
  ["summary", "Summary"],
  ["assess", "Assess"],
  ["treat", "Treat"],
  ["handover", "Handover"],
];

/* ---------- Home ---------- */

export async function renderParamedicHome(view) {
  const { cases } = await api("/cases");
  render(
    view,
    html`
      <div class="stack">
        <div class="card home-hero">
          <div>
            <h1>Ready for the next call</h1>
            <p class="muted">${ctx.user.unit}</p>
          </div>
          <button class="btn primary big" data-action="new">New patient</button>
        </div>
        <div class="card">
          <h3>Recent cases</h3>
          ${cases.length
            ? html`<div class="case-list">
                ${cases.map(
                  (c) => html`<a href="#/case/${c.id}">
                    <span class="muted small" style="min-width:56px">${time(c.created_at)}</span>
                    <strong>${c.label}</strong>
                    <span class="spacer"></span>
                    <span class="muted small">${c.id}</span>
                    <span class="status-pill ${STATUS[c.status][1]}">${STATUS[c.status][0]}</span>
                  </a>`
                )}
              </div>`
            : html`<p class="empty">No cases yet.</p>`}
        </div>
      </div>
    `
  );
  on(view, "[data-action=new]", "click", () => go("#/new"));
}

/* ---------- Identify ---------- */

export async function renderIdentify(view) {
  const meta = ctx.meta;
  const form = { id: "", reason: null, busy: false };

  render(
    view,
    html`
      <div class="identify stack">
        <div><button class="btn ghost small" data-action="back">← Cases</button></div>
        <h1>New patient</h1>
        <div class="card stack">
          <div>
            <label class="step-title" for="pid">1. Patient ID</label>
            <input id="pid" class="id-input" type="text" inputmode="numeric" maxlength="10" autocomplete="off"
              placeholder="0000000000" aria-describedby="pid-help" />
            <p id="pid-help" class="muted small" style="margin-top:6px">National ID (starts with 1) or Iqama (starts with 2).</p>
          </div>
          <div>
            <div class="step-title">2. Reason for emergency access</div>
            <div class="chips" role="group" aria-label="Reason">
              ${meta.access_reasons.map(
                (r) => html`<button class="chip" type="button" aria-pressed="false" data-reason="${r.id}">${r.label}</button>`
              )}
            </div>
          </div>
          <p class="error-text hidden" id="err" role="alert"></p>
          <button class="btn primary big block" id="find" disabled>Find records</button>
          <div class="divider">or</div>
          <button class="btn block" id="unid">Start care now, find records later</button>
          <p class="muted small" id="hint" style="text-align:center"></p>
        </div>
        <details class="card demo-ids">
          <summary>Demo patient IDs</summary>
          <ul>
            ${meta.demo_patients.map(
              (p) => html`<li><button type="button" data-demo="${p.national_id}"><code>${p.national_id}</code><span class="muted">${p.hint}</span></button></li>`
            )}
          </ul>
        </details>
      </div>
    `
  );

  const input = view.querySelector("#pid");
  const find = view.querySelector("#find");
  const unid = view.querySelector("#unid");
  const hint = view.querySelector("#hint");
  const err = view.querySelector("#err");

  function update() {
    const validId = /^[12]\d{9}$/.test(form.id);
    find.disabled = form.busy || !validId || !form.reason;
    unid.disabled = form.busy;
    if (form.busy) hint.textContent = "Checking NGHA and MOH…";
    else if (!form.reason && !validId) hint.textContent = "Record access never delays care. You can look up records later.";
    else if (!form.reason) hint.textContent = "Choose a reason for emergency access.";
    else if (!validId) hint.textContent = form.id ? "The ID needs 10 digits." : "Enter the ID to find records.";
    else hint.textContent = "Access will be logged with your reason.";
  }

  input.addEventListener("input", () => {
    input.value = input.value.replace(/\D/g, "").slice(0, 10);
    form.id = input.value;
    update();
  });
  on(view, "[data-reason]", "click", (_e, el) => {
    form.reason = el.dataset.reason;
    view.querySelectorAll("[data-reason]").forEach((b) => b.setAttribute("aria-pressed", String(b === el)));
    update();
  });
  on(view, "[data-demo]", "click", (_e, el) => {
    input.value = form.id = el.dataset.demo;
    view.querySelector("details.demo-ids").open = false;
    update();
    input.focus();
  });
  on(view, "[data-action=back]", "click", () => go("#/paramedic"));

  async function start(body) {
    form.busy = true;
    err.classList.add("hidden");
    find.textContent = body.unidentified ? "Find records" : "Checking records…";
    update();
    try {
      const { case: created } = await api("/cases", {
        method: "POST",
        body: body.unidentified ? body : { ...body, reason: form.reason },
      });
      go(`#/case/${created.id}`);
    } catch (error) {
      form.busy = false;
      find.textContent = "Find records";
      err.textContent = error.message;
      err.classList.remove("hidden");
      update();
    }
  }
  find.addEventListener("click", () => start({ national_id: form.id }));
  unid.addEventListener("click", () => start({ unidentified: true }));
  update();
  input.focus();
}

/* ---------- Case ---------- */

const cur = { case: null, tab: "summary", view: null, showAcked: false, showNotes: false, openWhy: new Set() };

export async function renderCase(view, caseId, tab) {
  const { case: c } = await api(`/cases/${caseId}`);
  Object.assign(cur, { case: c, view, tab: TABS.some(([t]) => t === tab) ? tab : "summary" });
  cur.openWhy = new Set();

  if (c.status === "verify") return renderVerify();
  if (c.status === "closed") return renderClosed();

  render(
    view,
    html`
      <div class="stack">
        <section class="case-head" id="case-head"></section>
        <section class="alerts" id="alerts" aria-live="polite"></section>
        <nav class="tabs no-print" role="tablist" id="tabs"></nav>
        <section id="tab-body"></section>
      </div>
    `
  );
  paintHead();
  paintAlerts();
  paintTabs();
  paintBody();
  every(30000, () => {
    const el = document.getElementById("case-timer");
    if (el) el.textContent = `${minutesSince(cur.case.created_at)} min`;
  });
  every(5000, async () => {
    if (cur.case.status !== "handed_over" || cur.case.handover?.received_at) return;
    const { case: fresh } = await api(`/cases/${cur.case.id}`);
    if (fresh.handover?.received_at) {
      cur.case = fresh;
      if (cur.tab === "handover") paintBody();
      toast("Hospital confirmed the handover");
    }
  });
}

function setCase(c) {
  cur.case = c;
}

function renderVerify() {
  const c = cur.case;
  const p = c.identity;
  const mismatch = c.identity_mismatch || [];
  render(
    cur.view,
    html`
      <div class="identify stack">
        <div class="card verify-card stack">
          <p class="muted">Is this the patient?</p>
          <div class="name">${p.full_name}</div>
          <div class="facts">
            <span>Age <strong>${p.age}</strong></span>
            <span>Sex <strong>${p.sex}</strong></span>
            <span>Born <strong>${dateLabel(p.date_of_birth)}</strong></span>
            <span>ID <strong>${p.national_id_masked}</strong></span>
          </div>
          ${providerLine(c.providers, true)}
          ${mismatch.length
            ? html`<p class="banner" style="background:var(--critical-soft);color:var(--critical);border-color:#f2c7c3">
                  Providers disagree on this patient's identity (${mismatch.map((m) => `${m.provider}: ${m.field.replace(/_/g, " ")} ${m.value}`).join("; ")}).
                  The records cannot be used. Continue care without them.
                </p>
                <button class="btn primary big" data-confirm="no">Continue without records</button>`
            : html`<div class="grid-2" style="margin-top:8px">
                  <button class="btn big" data-confirm="no">No, not this patient</button>
                  <button class="btn primary big" data-confirm="yes">Yes, this is the patient</button>
                </div>
                <p class="muted small">Check against an ID card, a wristband or someone with the patient.</p>`}
        </div>
      </div>
    `
  );
  on(cur.view, "[data-confirm]", "click", async (_e, el) => {
    const confirmed = el.dataset.confirm === "yes";
    const { case: c2 } = await api(`/cases/${c.id}/confirm`, { method: "POST", body: { confirmed } });
    if (!confirmed) toast("Records discarded. Continuing as unidentified.");
    renderCase(cur.view, c2.id, "summary");
  });
}

function renderClosed() {
  const c = cur.case;
  render(
    cur.view,
    html`
      <div class="identify stack">
        <div class="card stack">
          <h2>Case ${c.id} is closed</h2>
          <p>${c.message}</p>
          ${c.handover
            ? html`<p class="muted">Handover sent to ${c.handover.hospital} at ${time(c.handover.sent_at)}${c.handover.received_at ? `, received at ${time(c.handover.received_at)}` : ""}.</p>`
            : ""}
          <div><button class="btn primary" data-action="home">Back to cases</button></div>
        </div>
      </div>
    `
  );
  on(cur.view, "[data-action=home]", "click", () => go("#/paramedic"));
}

function patientTitle(c) {
  const identity = c.summary?.identity;
  if (c.identified && identity) return identity.full_name;
  if (c.summary && !c.summary.found) return "No records found";
  return "Unidentified patient";
}

function paintHead() {
  const c = cur.case;
  const identity = c.identified ? c.summary?.identity : null;
  const est = c.estimate || {};
  const latest = c.vitals?.[c.vitals.length - 1];
  const meta = identity
    ? `${identity.age} · ${identity.sex} · ID ${identity.national_id_masked}`
    : [est.age ? `about ${est.age}` : null, est.sex].filter(Boolean).join(" · ") || "Age and sex not recorded";
  render(
    document.getElementById("case-head"),
    html`
      <button class="btn ghost small no-print" data-action="home" aria-label="Back to cases">←</button>
      <div>
        <div class="patient-name">${patientTitle(c)}</div>
        <div class="patient-meta">${meta}</div>
      </div>
      ${identity?.blood_type ? html`<span class="blood" title="From ${identity.blood_type.provider}">${identity.blood_type.value}</span>` : ""}
      <span class="spacer"></span>
      ${latest ? html`<div class="vitals-strip" title="Latest vital signs, ${time(latest.at)}">
            ${[["HR", latest.hr], ["BP", latest.sbp != null ? `${latest.sbp}${latest.dbp != null ? "/" + latest.dbp : ""}` : null], ["SpO2", latest.spo2 != null ? `${latest.spo2}%` : null], ["GCS", latest.gcs]]
              .filter(([, v]) => v != null)
              .map(([k, v]) => html`<span><small>${k}</small><strong>${v}</strong></span>`)}
          </div>` : ""}
      ${c.status === "handed_over" ? html`<span class="status-pill sent">Handed over</span>` : ""}
      <div class="timer">
        <strong id="case-timer">${minutesSince(c.created_at)} min</strong>
        <span class="muted small">${c.id}</span>
      </div>
    `
  );
  on(document.getElementById("case-head"), "[data-action=home]", "click", () => go("#/paramedic"));
}

function alertRow(a, { ackable }) {
  const open = cur.openWhy.has(a.id);
  return html`
    <div class="alert ${a.severity}">
      <div class="body">
        <div class="title">${a.title}</div>
        <div class="consider">${a.consider}</div>
        ${open
          ? html`<div class="evidence">${a.evidence.map((e, i) => html`${i ? " · " : ""}${e.text} <span>(${e.source})</span>`)}</div>
              <div class="protocol">${a.protocol}</div>`
          : ""}
      </div>
      <div class="row" style="gap:6px">
        <button class="btn ghost small" data-why="${a.id}" aria-expanded="${open}">${open ? "Hide" : "Why?"}</button>
        ${ackable ? html`<button class="btn small" data-ack="${a.id}">Got it</button>` : ""}
      </div>
    </div>
  `;
}

function paintAlerts() {
  const el = document.getElementById("alerts");
  const alerts = cur.case.alerts || [];
  const locked = cur.case.status !== "active";
  const pending = alerts.filter((a) => a.severity !== "info" && !a.acknowledged);
  const acked = alerts.filter((a) => a.severity !== "info" && a.acknowledged);
  const notes = alerts.filter((a) => a.severity === "info");

  render(
    el,
    html`
      ${pending.map((a) => alertRow(a, { ackable: !locked }))}
      ${cur.showAcked ? acked.map((a) => alertRow(a, { ackable: false })) : ""}
      ${cur.showNotes ? notes.map((a) => alertRow(a, { ackable: false })) : ""}
      ${acked.length || notes.length
        ? html`<div class="alerts-collapsed">
            ${acked.length
              ? html`<button class="link" data-toggle="acked">${cur.showAcked ? "Hide" : "Show"} ${acked.length} acknowledged</button>`
              : ""}
            ${notes.length
              ? html`<button class="link" data-toggle="notes">${cur.showNotes ? "Hide" : "Show"} ${notes.length} ${notes.length === 1 ? "note" : "notes"}</button>`
              : ""}
          </div>`
        : ""}
    `
  );
  on(el, "[data-why]", "click", (_e, b) => {
    const id = b.dataset.why;
    cur.openWhy.has(id) ? cur.openWhy.delete(id) : cur.openWhy.add(id);
    paintAlerts();
  });
  on(el, "[data-ack]", "click", async (_e, b) => {
    b.disabled = true;
    const { case: c } = await api(`/cases/${cur.case.id}/alerts/${b.dataset.ack}/ack`, { method: "POST" });
    setCase(c);
    paintAlerts();
  });
  on(el, "[data-toggle]", "click", (_e, b) => {
    if (b.dataset.toggle === "acked") cur.showAcked = !cur.showAcked;
    else cur.showNotes = !cur.showNotes;
    paintAlerts();
  });
}

function paintTabs() {
  const el = document.getElementById("tabs");
  const c = cur.case;
  const badges = {
    assess: c.news2 ? `NEWS2 ${c.news2.score}` : null,
    treat: c.interventions.length || null,
  };
  render(
    el,
    html`${TABS.map(
      ([id, label]) =>
        html`<button role="tab" aria-selected="${cur.tab === id}" data-tab="${id}">${label}${badges[id] ? html`<span class="badge">${badges[id]}</span>` : ""}</button>`
    )}`
  );
  on(el, "[data-tab]", "click", (_e, b) => {
    cur.tab = b.dataset.tab;
    history.replaceState(null, "", `#/case/${cur.case.id}/${cur.tab}`);
    paintTabs();
    paintBody();
    window.scrollTo({ top: 0 });
  });
}

function refreshAll(c) {
  setCase(c);
  paintHead();
  paintAlerts();
  paintTabs();
}

function paintBody() {
  const body = document.getElementById("tab-body");
  ({ summary: paintSummary, assess: paintAssess, treat: paintTreat, handover: paintHandover })[cur.tab](body);
}

/* ---------- Summary tab ---------- */

function providerLine(providers, centered = false) {
  if (!providers?.length) return "";
  return html`<div class="records-line" style="${centered ? "justify-content:center" : ""}">
    ${providers.map((p) => {
      if (p.status === "ok") return html`<span class="ok">${p.provider} · updated ${dateLabel(p.last_updated)}</span>`;
      if (p.status === "unavailable") return html`<span class="bad">${p.provider} · unavailable</span>`;
      return html`<span class="none">${p.provider} · no record</span>`;
    })}
  </div>`;
}

function paintSummary(body) {
  const c = cur.case;
  const s = c.identified ? c.summary : null;
  const unavailable = c.summary?.completeness?.unavailable || [];
  const locked = c.status !== "active";

  let history;
  if (s && s.found) {
    const highRisk = s.medications.filter((m) => m.high_risk);
    const other = s.medications.filter((m) => !m.high_risk);
    const severe = s.allergies.some((a) => a.severity === "severe");
    history = html`
      <div class="grid-2">
        <div class="card allergy-card ${severe ? "has-severe" : ""}">
          <h3>Allergies <span class="count">${s.allergies.length || ""}</span></h3>
          ${s.allergies.length
            ? html`<div class="items">${s.allergies.map(
                (a) => html`<div class="item">
                  <div class="name">${a.substance}<span class="sev ${a.severity}">${a.severity}</span></div>
                  <div class="sub">${a.reaction || "Reaction not recorded"}</div>
                  <div>${sourceLine(a.sources)}</div>
                </div>`
              )}</div>`
            : html`<p class="empty">${unavailable.length ? "None in the records received. Some records were unavailable." : "No allergies in available records."}</p>`}
        </div>
        <div class="card">
          <h3>High-risk medicines <span class="count">${highRisk.length || ""}</span></h3>
          ${highRisk.length ? html`<div class="items">${highRisk.map(medItem)}</div>` : html`<p class="empty">None in available records.</p>`}
        </div>
        <div class="card">
          <h3>Conditions <span class="count">${s.conditions.length || ""}</span></h3>
          ${s.conditions.length
            ? html`<div class="items">${s.conditions.map(
                (x) => html`<div class="item"><div class="name">${x.name}</div><div>${x.since ? html`<span class="source">Since ${x.since} · </span>` : ""}${sourceLine(x.sources, { dates: false })}</div></div>`
              )}</div>`
            : html`<p class="empty">None in available records.</p>`}
        </div>
        <div class="card">
          <h3>Procedures and devices <span class="count">${s.procedures.length || ""}</span></h3>
          ${s.procedures.length
            ? html`<div class="items">${s.procedures.map(
                (x) => html`<div class="item"><div class="name">${x.name}</div><div>${sourceLine(x.sources)}</div></div>`
              )}</div>`
            : html`<p class="empty">None in available records.</p>`}
        </div>
      </div>
      ${other.length
        ? html`<details class="card more"><summary>Other medicines (${other.length})</summary><div class="items">${other.map(medItem)}</div></details>`
        : ""}
    `;
  } else if (c.summary && !c.summary.found && c.identified === false && c.providers.length) {
    history = html`
      <p class="banner neutral">No records found at participating providers for this ID. Decisions are based on your assessment.</p>
      ${locked ? "" : findRecordsCard()}
      ${estimateCard(c, locked)}
    `;
  } else {
    history = html`
      <p class="banner neutral">Unidentified patient. No medical history available. Decisions are based on your assessment.</p>
      ${locked ? "" : findRecordsCard()}
      ${estimateCard(c, locked)}
    `;
  }

  render(
    body,
    html`
      <div class="stack">
        ${c.providers?.length ? providerLine(c.providers) : ""}
        ${unavailable.length
          ? html`<p class="banner">${unavailable.join(", ")} records unavailable. Information may be missing. Do not assume there are no allergies.</p>`
          : ""}
        ${c.overview && (s?.found || c.complaints.length || c.vitals.length)
          ? html`<div class="card overview">
              <h3>Overview <span class="method-tag">${c.overview.method === "ai" ? "AI-worded · checked against facts" : "From recorded facts"}</span></h3>
              <p class="text">${c.overview.text}</p>
            </div>`
          : ""}
        ${history}
      </div>
    `
  );
  bindEstimate(body);
  bindFindRecords(body);
}

function findRecordsCard() {
  return html`
    <div class="card stack" id="find-card">
      <h3 style="margin:0">Find records</h3>
      <div class="row" style="align-items:flex-end">
        <label class="field" style="flex:1;min-width:220px">Patient ID
          <input id="later-id" type="text" inputmode="numeric" maxlength="10" autocomplete="off" placeholder="10 digits" />
        </label>
        <button class="btn primary big" id="later-find" disabled>Find records</button>
      </div>
      <div class="chips" role="group" aria-label="Reason">
        ${ctx.meta.access_reasons.map(
          (r) => html`<button class="chip" type="button" aria-pressed="false" data-later-reason="${r.id}">${r.label}</button>`
        )}
      </div>
      <p class="error-text hidden" id="later-err" role="alert"></p>
    </div>
  `;
}

function bindFindRecords(body) {
  const card = body.querySelector("#find-card");
  if (!card) return;
  const input = card.querySelector("#later-id");
  const button = card.querySelector("#later-find");
  const err = card.querySelector("#later-err");
  let reason = null;
  const update = () => (button.disabled = !(/^[12]\d{9}$/.test(input.value) && reason));
  input.addEventListener("input", () => {
    input.value = input.value.replace(/\D/g, "").slice(0, 10);
    update();
  });
  on(card, "[data-later-reason]", "click", (_e, b) => {
    reason = b.dataset.laterReason;
    card.querySelectorAll("[data-later-reason]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    update();
  });
  button.addEventListener("click", async () => {
    button.disabled = true;
    button.textContent = "Checking records…";
    try {
      const { case: c } = await api(`/cases/${cur.case.id}/lookup`, {
        method: "POST",
        body: { national_id: input.value, reason },
      });
      renderCase(cur.view, c.id, "summary");
    } catch (error) {
      err.textContent = error.message;
      err.classList.remove("hidden");
      button.textContent = "Find records";
      update();
    }
  });
}

function medItem(m) {
  if (m.conflict) {
    return html`<div class="item">
      <div class="name">${m.name}${m.class_label ? html`<span class="class-label">${m.class_label}</span>` : ""}</div>
      <div class="conflict"><strong>Records differ.</strong>
        ${m.variants.map((v) => html`<div>${v.dose} — ${sourceLine([v])}</div>`)}
      </div>
    </div>`;
  }
  return html`<div class="item">
    <div class="name">${m.name}${m.class_label ? html`<span class="class-label">${m.class_label}</span>` : ""}</div>
    <div class="sub">${m.dose}</div>
    <div>${sourceLine(m.sources)}</div>
  </div>`;
}

function estimateCard(c, locked) {
  const est = c.estimate || {};
  return html`
    <div class="card">
      <h3>Estimated age and sex</h3>
      <div class="row">
        <label class="field" style="width:160px">Age <span class="unit">(years)</span>
          <input id="est-age" type="number" inputmode="numeric" min="1" max="119" value="${est.age ?? ""}" ${locked ? "disabled" : ""} />
        </label>
        <div>
          <div class="field" style="margin-bottom:6px">Sex</div>
          <div class="seg" data-seg="sex">
            ${["male", "female"].map(
              (x) => html`<button type="button" data-sex="${x}" aria-pressed="${est.sex === x}" ${locked ? "disabled" : ""}>${x[0].toUpperCase() + x.slice(1)}</button>`
            )}
          </div>
        </div>
      </div>
    </div>
  `;
}

function bindEstimate(body) {
  const save = async (patch) => {
    const estimate = { ...(cur.case.estimate || {}), ...patch };
    const { case: c } = await api(`/cases/${cur.case.id}/assessment`, { method: "PUT", body: { estimate } });
    refreshAll(c);
  };
  const age = body.querySelector("#est-age");
  if (age) age.addEventListener("change", () => save({ age: age.value }));
  on(body, "[data-sex]", "click", (_e, b) => {
    body.querySelectorAll("[data-sex]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    save({ sex: b.dataset.sex });
  });
}

/* ---------- Assess tab ---------- */

const VITAL_FIELDS = [
  ["sbp", "BP systolic", "mmHg"],
  ["dbp", "BP diastolic", "mmHg"],
  ["hr", "Heart rate", "/min"],
  ["rr", "Resp. rate", "/min"],
  ["spo2", "SpO2", "%"],
  ["temp", "Temperature", "°C"],
  ["glucose", "Glucose", "mmol/L"],
  ["gcs", "GCS", "3–15"],
];

const AVPU = [
  ["A", "Alert"],
  ["C", "New confusion"],
  ["V", "Responds to voice"],
  ["P", "Responds to pain"],
  ["U", "Unresponsive"],
];

function paintAssess(body) {
  const c = cur.case;
  const locked = c.status !== "active";

  render(
    body,
    html`
      <div class="stack">
        <div class="card">
          <h3>What happened?</h3>
          <div class="chips" role="group" aria-label="Complaint">
            ${ctx.meta.complaints.map(
              (x) => html`<button class="chip" type="button" data-complaint="${x.id}" aria-pressed="${c.complaints.includes(x.id)}" ${locked ? "disabled" : ""}>${x.label}</button>`
            )}
          </div>
          <label class="field" style="margin-top:16px">Findings <span class="unit">(optional)</span>
            <textarea id="findings" placeholder="Injuries and other observations" ${locked ? "disabled" : ""}>${c.findings}</textarea>
          </label>
        </div>

        <div class="card">
          <div class="row" style="margin-bottom:12px">
            <h3 style="margin:0">Vital signs</h3>
            <span class="spacer"></span>
            ${news2Badge(c.news2)}
          </div>
          ${locked
            ? html`<p class="muted">Case handed over. Vital signs are locked.</p>`
            : html`<form id="vitals-form" novalidate>
                <div class="vitals-grid">
                  ${VITAL_FIELDS.map(
                    ([key, label, unit]) => html`<label class="field">${label} <span class="unit">${unit}</span>
                      <input name="${key}" type="text" inputmode="decimal" autocomplete="off" /></label>`
                  )}
                </div>
                <div class="row" style="margin-top:16px;align-items:flex-end">
                  <div>
                    <div class="field" style="margin-bottom:6px">Consciousness (AVPU)</div>
                    <div class="seg" data-seg="avpu">
                      ${AVPU.map(([k, t]) => html`<button type="button" data-avpu="${k}" title="${t}" aria-label="${t}" aria-pressed="false">${k}</button>`)}
                    </div>
                  </div>
                  <div>
                    <div class="field" style="margin-bottom:6px">On oxygen</div>
                    <div class="seg">
                      <button type="button" data-oxygen="false" aria-pressed="false">No</button>
                      <button type="button" data-oxygen="true" aria-pressed="false">Yes</button>
                    </div>
                  </div>
                  <label class="field" style="width:120px">Pain <span class="unit">0–10</span>
                    <input name="pain" type="text" inputmode="numeric" autocomplete="off" /></label>
                  <span class="spacer"></span>
                  <button class="btn primary big" type="submit">Save vitals</button>
                </div>
                <p class="error-text hidden" id="vitals-err" role="alert" style="margin-top:10px"></p>
                <p class="muted small" style="margin-top:8px">Fill in what you have. A: alert · C: new confusion · V: voice · P: pain · U: unresponsive</p>
              </form>`}
          ${c.vitals.length
            ? html`<table class="vitals-history" style="margin-top:18px">
                <thead><tr><th>Time</th><th>Readings</th></tr></thead>
                <tbody>${[...c.vitals].reverse().map((v) => html`<tr><td>${time(v.at)}</td><td>${vitalsLine(v)}</td></tr>`)}</tbody>
              </table>`
            : html`<p class="muted small" style="margin-top:12px">No readings yet.</p>`}
        </div>
      </div>
    `
  );
  if (locked) return;

  on(body, "[data-complaint]", "click", async (_e, b) => {
    const on_ = b.getAttribute("aria-pressed") !== "true";
    b.setAttribute("aria-pressed", String(on_));
    const complaints = [...body.querySelectorAll("[data-complaint][aria-pressed=true]")].map((x) => x.dataset.complaint);
    const { case: c2 } = await api(`/cases/${cur.case.id}/assessment`, { method: "PUT", body: { complaints } });
    refreshAll(c2);
  });
  const findings = body.querySelector("#findings");
  findings.addEventListener("change", async () => {
    const { case: c2 } = await api(`/cases/${cur.case.id}/assessment`, { method: "PUT", body: { findings: findings.value } });
    refreshAll(c2);
    toast("Findings saved");
  });

  const form = body.querySelector("#vitals-form");
  const picks = { avpu: null, on_oxygen: null };
  on(form, "[data-avpu]", "click", (_e, b) => {
    picks.avpu = b.dataset.avpu;
    form.querySelectorAll("[data-avpu]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
  on(form, "[data-oxygen]", "click", (_e, b) => {
    picks.on_oxygen = b.dataset.oxygen === "true";
    form.querySelectorAll("[data-oxygen]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {};
    new FormData(form).forEach((value, key) => {
      if (String(value).trim() !== "") payload[key] = String(value).trim();
    });
    if (picks.avpu) payload.avpu = picks.avpu;
    if (picks.on_oxygen !== null) payload.on_oxygen = picks.on_oxygen;
    const err = form.querySelector("#vitals-err");
    try {
      const { case: c2 } = await api(`/cases/${cur.case.id}/vitals`, { method: "POST", body: payload });
      refreshAll(c2);
      paintBody();
      toast("Vitals saved");
    } catch (error) {
      err.textContent = error.message;
      err.classList.remove("hidden");
    }
  });
}

/* ---------- Treat tab ---------- */

function paintTreat(body) {
  const c = cur.case;
  const locked = c.status !== "active";
  render(
    body,
    html`
      <div class="stack">
        ${locked
          ? html`<p class="banner neutral">Case handed over. Treatment is locked.</p>`
          : html`
              <div class="card">
                <h3>Medicines</h3>
                <div class="treat-grid">${ctx.meta.drugs.map((d) => html`<button type="button" data-drug="${d.id}">${d.name}</button>`)}</div>
              </div>
              <div class="card">
                <h3>Procedures</h3>
                <div class="treat-grid">${ctx.meta.procedures.map((p) => html`<button type="button" data-proc="${p.id}">${p.name}</button>`)}</div>
              </div>`}
        <div class="card">
          <h3>Given so far</h3>
          ${c.interventions.length
            ? html`<ul class="timeline">${[...c.interventions].reverse().map(
                (t) => html`<li><time>${time(t.at)}</time><div><strong>${t.name}</strong> ${t.dose}
                  ${t.override ? html` <span class="flag">given despite alert</span>` : ""}
                  ${t.note ? html`<div class="muted small">${t.note}</div>` : ""}</div></li>`
              )}</ul>`
            : html`<p class="empty">Nothing recorded yet.</p>`}
        </div>
      </div>
    `
  );
  on(body, "[data-drug]", "click", (_e, b) => openDrugSheet(ctx.meta.drugs.find((d) => d.id === b.dataset.drug)));
  on(body, "[data-proc]", "click", (_e, b) => openProcedureSheet(ctx.meta.procedures.find((p) => p.id === b.dataset.proc)));
}

function sheet(content) {
  const backdrop = document.createElement("div");
  backdrop.className = "sheet-backdrop";
  backdrop.innerHTML = String(html`<div class="sheet" role="dialog" aria-modal="true">${content}</div>`);
  document.body.appendChild(backdrop);
  const close = () => backdrop.remove();
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) close();
  });
  backdrop.addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
  });
  return { el: backdrop, close };
}

async function openDrugSheet(drug) {
  const loading = sheet(html`<h2>${drug.name}</h2><p class="muted">Checking allergies and interactions…</p>`);
  let alerts;
  try {
    ({ alerts } = await api(`/cases/${cur.case.id}/medication-check`, { method: "POST", body: { drug_id: drug.id } }));
  } catch (error) {
    loading.close();
    toast(error.message);
    return;
  }
  loading.close();
  const critical = alerts.filter((a) => a.severity === "critical");
  const s = sheet(html`
    <h2>${drug.name}</h2>
    ${alerts.length
      ? html`<div class="alerts">${alerts.map(
          (a) => html`<div class="alert ${a.severity}">
            <div class="body">
              <div class="title">${a.title}</div>
              <div class="consider">${a.consider}</div>
              <div class="evidence">${a.evidence.map((e, i) => html`${i ? " · " : ""}${e.text} (${e.source})`)}</div>
              ${a.severity === "critical"
                ? html`<label class="review-check"><input type="checkbox" data-review="${a.id}" /> I have reviewed this</label>`
                : ""}
            </div>
            <span></span>
          </div>`
        )}</div>`
      : html`<p class="banner neutral">No allergy or interaction alerts for this medicine in the available records.</p>`}
    <div class="grid-2">
      <label class="field">Dose <input id="dose" type="text" value="${drug.default_dose}" /></label>
      <label class="field">Note <span class="unit">(optional)</span><input id="note" type="text" /></label>
    </div>
    <div class="grid-2">
      <button class="btn big" data-action="cancel">Cancel</button>
      <button class="btn primary big" data-action="record" ${critical.length ? "disabled" : ""}>${critical.length ? "Give anyway and record" : "Record as given"}</button>
    </div>
    <p class="muted small">The decision is yours. Recording saves the time and the alerts shown.</p>
  `);
  const record = s.el.querySelector("[data-action=record]");
  const boxes = [...s.el.querySelectorAll("[data-review]")];
  boxes.forEach((b) => b.addEventListener("change", () => (record.disabled = !boxes.every((x) => x.checked))));
  s.el.querySelector("[data-action=cancel]").addEventListener("click", s.close);
  record.addEventListener("click", async () => {
    record.disabled = true;
    try {
      const { case: c } = await api(`/cases/${cur.case.id}/interventions`, {
        method: "POST",
        body: {
          kind: "drug",
          item_id: drug.id,
          dose: s.el.querySelector("#dose").value,
          note: s.el.querySelector("#note").value,
          reviewed_alert_ids: boxes.filter((b) => b.checked).map((b) => b.dataset.review),
        },
      });
      s.close();
      refreshAll(c);
      paintBody();
      toast(`${drug.name} recorded`);
    } catch (error) {
      record.disabled = false;
      toast(error.message);
    }
  });
  (boxes[0] || s.el.querySelector("#dose")).focus();
}

function openProcedureSheet(proc) {
  const s = sheet(html`
    <h2>${proc.name}</h2>
    <label class="field">Note <span class="unit">(optional)</span><input id="note" type="text" /></label>
    <div class="grid-2">
      <button class="btn big" data-action="cancel">Cancel</button>
      <button class="btn primary big" data-action="record">Record</button>
    </div>
  `);
  s.el.querySelector("[data-action=cancel]").addEventListener("click", s.close);
  s.el.querySelector("[data-action=record]").addEventListener("click", async () => {
    const { case: c } = await api(`/cases/${cur.case.id}/interventions`, {
      method: "POST",
      body: { kind: "procedure", item_id: proc.id, note: s.el.querySelector("#note").value },
    });
    s.close();
    refreshAll(c);
    paintBody();
    toast(`${proc.name} recorded`);
  });
}

/* ---------- Handover tab ---------- */

async function paintHandover(body) {
  const c = cur.case;
  render(body, html`<div class="loading">Preparing handover…</div>`);
  const { handover } = await api(`/cases/${c.id}/handover`);
  if (cur.tab !== "handover") return;

  if (c.status === "handed_over") {
    const h = c.handover;
    render(
      body,
      html`
        <div class="stack">
          <div class="card sent-state ${h.received_at ? "received" : ""} no-print">
            <span class="dot"></span>
            <div>
              <strong>Sent to ${h.hospital} at ${time(h.sent_at)}</strong>
              <div class="muted">${h.received_at ? `Received by the hospital at ${time(h.received_at)}` : "Waiting for the hospital to confirm."}</div>
            </div>
            <span class="spacer"></span>
            <button class="btn" data-action="print">Print / PDF</button>
            <button class="btn primary" data-action="close">Close case</button>
          </div>
          <div class="card printable">${handoverDoc(handover, { sentAt: h.sent_at, eta: h.eta_minutes, hospital: h.hospital })}</div>
        </div>
      `
    );
    on(body, "[data-action=print]", "click", () => window.print());
    on(body, "[data-action=close]", "click", confirmClose);
    return;
  }

  const pick = { hospital: null, eta: null };
  render(
    body,
    html`
      <div class="stack">
        <div class="card printable">${handoverDoc(handover)}</div>
        <div class="card stack no-print">
          <div>
            <div class="step-title">Send to</div>
            <div class="choice-cards">${ctx.meta.hospitals.map(
              (h) => html`<button type="button" data-hospital="${h.id}" aria-pressed="false">${h.name}</button>`
            )}</div>
          </div>
          <div>
            <div class="step-title">Arriving in</div>
            <div class="chips">${[5, 10, 15, 20, 30].map(
              (m) => html`<button class="chip" type="button" data-eta="${m}" aria-pressed="false">${m} min</button>`
            )}</div>
          </div>
          <div class="row">
            <button class="btn" data-action="print">Print / PDF</button>
            <span class="spacer"></span>
            <button class="btn primary big" data-action="send" disabled>Send handover</button>
          </div>
        </div>
      </div>
    `
  );
  const send = body.querySelector("[data-action=send]");
  on(body, "[data-hospital]", "click", (_e, b) => {
    pick.hospital = b.dataset.hospital;
    body.querySelectorAll("[data-hospital]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    send.disabled = false;
  });
  on(body, "[data-eta]", "click", (_e, b) => {
    pick.eta = Number(b.dataset.eta);
    body.querySelectorAll("[data-eta]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  });
  on(body, "[data-action=print]", "click", () => window.print());
  send.addEventListener("click", async () => {
    send.disabled = true;
    const { case: c2 } = await api(`/cases/${c.id}/handover`, {
      method: "POST",
      body: { hospital_id: pick.hospital, eta_minutes: pick.eta },
    });
    refreshAll(c2);
    paintBody();
    toast("Handover sent");
  });
}

function confirmClose() {
  const s = sheet(html`
    <h2>Close this case?</h2>
    <p>Your access to this patient's record ends. The hospital keeps the handover, and the access log stays for review.</p>
    <div class="grid-2">
      <button class="btn big" data-action="cancel">Cancel</button>
      <button class="btn primary big" data-action="confirm">Close case</button>
    </div>
  `);
  s.el.querySelector("[data-action=cancel]").addEventListener("click", s.close);
  s.el.querySelector("[data-action=confirm]").addEventListener("click", async () => {
    await api(`/cases/${cur.case.id}/close`, { method: "POST" });
    s.close();
    toast("Case closed");
    go("#/paramedic");
  });
}
