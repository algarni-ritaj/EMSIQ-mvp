import { api } from "./api.js";
import { dateLabel, html, on, render, time, toast } from "./dom.js";
import { go } from "./state.js";

const ACTIONS = {
  record_lookup: "Looked up records",
  case_started_unidentified: "Started unidentified case",
  identity_confirmed: "Confirmed identity",
  identity_rejected: "Rejected identity match",
  assessment_updated: "Updated assessment",
  vitals_recorded: "Recorded vital signs",
  medicine_checked: "Checked a medicine",
  medicine_given: "Recorded a medicine",
  procedure_done: "Recorded a procedure",
  alert_acknowledged: "Acknowledged an alert",
  handover_sent: "Sent handover",
  handover_received: "Hospital confirmed handover",
  case_closed: "Closed case, access ended",
  review_opened: "Opened case for review",
  review_saved: "Saved review",
};

const STATUS = { verify: "Checking identity", active: "Active", handed_over: "Handed over", closed: "Closed" };

function subnav(current) {
  return html`<nav class="subnav">
    <a href="#/review" aria-current="${current === "cases" ? "page" : "false"}">Cases</a>
    <a href="#/audit" aria-current="${current === "audit" ? "page" : "false"}">Audit log</a>
  </nav>`;
}

function detailText(detail) {
  if (!detail) return "";
  const bits = [];
  if (detail.reason) bits.push(`Reason: ${detail.reason.replace(/_/g, " ")}`);
  if (detail.providers) bits.push(Object.entries(detail.providers).map(([k, v]) => `${k} ${v.replace("_", " ")}`).join(", "));
  if (detail.item) bits.push(`${detail.item}${detail.dose ? ` ${detail.dose}` : ""}`);
  if (detail.drug) bits.push(detail.drug);
  if (detail.override) bits.push("given despite critical alert");
  if (detail.alert) bits.push(detail.alert);
  if (detail.hospital) bits.push(detail.hospital);
  if (detail.outcome) bits.push(detail.outcome.replace("_", " "));
  return bits.join(" · ");
}

export async function renderReviewList(view) {
  const { cases } = await api("/review/cases");
  render(
    view,
    html`
      <div class="stack">
        <div class="row"><h1>Post-event review</h1><span class="spacer"></span>${subnav("cases")}</div>
        <div class="card">
          ${cases.length
            ? html`<table class="data">
                <thead><tr><th>Started</th><th>Case</th><th>Crew</th><th>Reason</th><th>Patient</th><th>Status</th><th>Overrides</th><th>Review</th></tr></thead>
                <tbody>
                  ${cases.map(
                    (c) => html`<tr class="clickable" data-case="${c.id}" tabindex="0">
                      <td>${dateLabel(c.created_at)} ${time(c.created_at)}</td>
                      <td><strong>${c.id}</strong></td>
                      <td>${c.unit}<div class="muted small">${c.paramedic}</div></td>
                      <td>${c.reason}</td>
                      <td>${c.patient}${c.identified ? "" : html`<div class="muted small">not identified</div>`}</td>
                      <td>${STATUS[c.status]}</td>
                      <td>${c.overrides ? html`<span class="flag">${c.overrides}</span>` : "0"}</td>
                      <td>${c.review ? c.review.outcome_label : html`<span class="muted">Not reviewed</span>`}</td>
                    </tr>`
                  )}
                </tbody>
              </table>`
            : html`<p class="empty">No cases yet.</p>`}
        </div>
      </div>
    `
  );
  view.querySelectorAll("[data-case]").forEach((row) => {
    const open = () => go(`#/review/${row.dataset.case}`);
    row.addEventListener("click", open);
    row.addEventListener("keydown", (e) => e.key === "Enter" && open());
  });
}

export async function renderReview(view, caseId) {
  const data = await api(`/review/cases/${caseId}`);
  const c = data.case;
  const review = data.review;
  const pick = { outcome: review?.outcome || null };

  render(
    view,
    html`
      <div class="stack">
        <div class="row">
          <button class="btn ghost small" data-action="back">← All cases</button>
          <h1>${c.id}</h1>
          <span class="spacer"></span>${subnav("cases")}
        </div>
        <div class="grid-2">
          <div class="card">
            <h3>Access</h3>
            <dl class="kv">
              <dt>Crew</dt><dd>${c.unit} · ${c.paramedic}</dd>
              <dt>Reason</dt><dd>${c.reason}${c.reason_note ? html`<div class="muted small">${c.reason_note}</div>` : ""}</dd>
              <dt>Patient</dt><dd>${c.patient}${c.identity ? html`<div class="muted small">${c.identity.full_name}, ${c.identity.age}</div>` : ""}</dd>
              <dt>Identity</dt><dd>${c.identity ? "Confirmed by paramedic" : "Not identified"}</dd>
              <dt>Started</dt><dd>${dateLabel(c.created_at)} ${time(c.created_at)}</dd>
              <dt>Access ended</dt><dd>${c.closed_at ? `${time(c.closed_at)} (case closed)` : html`<span style="color:var(--warning)">Case still open</span>`}</dd>
              <dt>Time to history</dt><dd>${c.time_to_history_s != null ? `${c.time_to_history_s} s from case start (records returned in ${(c.lookup_ms / 1000).toFixed(1)} s)` : "No history used"}</dd>
              <dt>Records</dt><dd>${c.providers.length ? c.providers.map((p) => `${p.provider}: ${p.status.replace("_", " ")}`).join(" · ") : "None requested"}</dd>
              <dt>Handover</dt><dd>${c.handover ? `${c.handover.hospital}, sent ${time(c.handover.sent_at)}${c.handover.received_at ? `, received ${time(c.handover.received_at)}` : ""}` : "Not sent"}</dd>
            </dl>
          </div>
          <div class="card">
            <h3>Medicines and procedures</h3>
            ${c.interventions.length
              ? html`<ul class="timeline">${c.interventions.map(
                  (t) => html`<li><time>${time(t.at)}</time><div><strong>${t.name}</strong> ${t.dose}
                    ${t.override ? html` <span class="flag">given despite alert</span>` : ""}
                    ${t.alerts_shown.length ? html`<div class="muted small">Alerts shown: ${t.alerts_shown.map((a) => a.title).join("; ")}</div>` : ""}
                    ${t.note ? html`<div class="muted small">Note: ${t.note}</div>` : ""}</div></li>`
                )}</ul>`
              : html`<p class="empty">None recorded.</p>`}
            <h3 style="margin-top:18px">Alerts on the case</h3>
            ${c.alerts.length
              ? html`<ul class="timeline">${c.alerts.map(
                  (a) => html`<li><span class="sev ${a.severity === "critical" ? "severe" : "moderate"}" style="margin:0">${a.severity}</span><div>${a.title}<div class="muted small">${a.acknowledged ? "Acknowledged" : "Not acknowledged"}</div></div></li>`
                )}</ul>`
              : html`<p class="empty">None.</p>`}
          </div>
        </div>
        <div class="card">
          <h3>Access log for this case</h3>
          <table class="data">
            <thead><tr><th>Time</th><th>Who</th><th>Action</th><th>Details</th></tr></thead>
            <tbody>${data.audit.map(
              (e) => html`<tr><td>${time(e.at)}</td><td>${e.role}</td><td>${ACTIONS[e.action] || e.action}</td><td class="muted">${detailText(e.detail)}</td></tr>`
            )}</tbody>
          </table>
        </div>
        <div class="card stack">
          <h3>Review</h3>
          <div class="choice-cards">
            <button type="button" data-outcome="appropriate" aria-pressed="${pick.outcome === "appropriate"}">Access appropriate</button>
            <button type="button" data-outcome="follow_up" aria-pressed="${pick.outcome === "follow_up"}">Needs follow-up</button>
          </div>
          <label class="field">Note <span class="unit">(optional)</span><textarea id="review-note">${review?.note || ""}</textarea></label>
          <div class="row">
            ${review ? html`<span class="muted small">Last saved ${dateLabel(review.reviewed_at)} ${time(review.reviewed_at)}</span>` : ""}
            <span class="spacer"></span>
            <button class="btn primary" data-action="save" ${pick.outcome ? "" : "disabled"}>Save review</button>
          </div>
        </div>
      </div>
    `
  );
  on(view, "[data-action=back]", "click", () => go("#/review"));
  const save = view.querySelector("[data-action=save]");
  on(view, "[data-outcome]", "click", (_e, b) => {
    pick.outcome = b.dataset.outcome;
    view.querySelectorAll("[data-outcome]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    save.disabled = false;
  });
  save.addEventListener("click", async () => {
    await api(`/review/cases/${caseId}`, {
      method: "POST",
      body: { outcome: pick.outcome, note: view.querySelector("#review-note").value },
    });
    toast("Review saved");
    go("#/review");
  });
}

export async function renderAudit(view) {
  const { entries } = await api("/review/audit");
  render(
    view,
    html`
      <div class="stack">
        <div class="row"><h1>Audit log</h1><span class="spacer"></span>${subnav("audit")}</div>
        <div class="card">
          <p class="muted small" style="margin-bottom:10px">Every record lookup, change and handover is logged with who, when and why. Newest first.</p>
          <table class="data">
            <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Case</th><th>Patient</th><th>Details</th></tr></thead>
            <tbody>${entries.map(
              (e) => html`<tr>
                <td>${dateLabel(e.at)} ${time(e.at)}</td>
                <td>${e.user_name}<div class="muted small">${e.role}</div></td>
                <td>${ACTIONS[e.action] || e.action}</td>
                <td>${e.case_id ? html`<a href="#/review/${e.case_id}">${e.case_id}</a>` : ""}</td>
                <td>${e.patient_ref || ""}</td>
                <td class="muted">${detailText(e.detail)}</td>
              </tr>`
            )}</tbody>
          </table>
        </div>
      </div>
    `
  );
}
