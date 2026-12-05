import { dateLabel, html, monthLabel, time } from "./dom.js";

export function vitalsLine(v) {
  if (!v) return "No vital signs recorded";
  const bits = [];
  if (v.gcs != null) bits.push(`GCS ${v.gcs}`);
  if (v.avpu) bits.push(`AVPU ${v.avpu}`);
  if (v.sbp != null) bits.push(`BP ${v.sbp}${v.dbp != null ? "/" + v.dbp : ""}`);
  if (v.hr != null) bits.push(`HR ${v.hr}`);
  if (v.rr != null) bits.push(`RR ${v.rr}`);
  if (v.spo2 != null) bits.push(`SpO2 ${v.spo2}%${v.on_oxygen ? " on O2" : ""}`);
  if (v.temp != null) bits.push(`Temp ${v.temp}°C`);
  if (v.glucose != null) bits.push(`Glucose ${v.glucose} mmol/L`);
  if (v.pain != null) bits.push(`Pain ${v.pain}/10`);
  return bits.join(" · ");
}

export function sourceLine(sources, { dates = true } = {}) {
  if (!sources?.length) return "";
  return html`${sources.map((s, i) => {
    let when = s.stale
      ? `Old record · ${monthLabel(s.recorded || s.record_updated)}`
      : dateLabel(s.recorded || s.record_updated);
    if (!dates && !s.stale) when = "";
    const sep = i ? html`<span class="source"> &nbsp;|&nbsp; </span>` : "";
    return html`${sep}<span class="source ${s.stale ? "stale" : ""}">${s.provider}${when ? ` · ${when}` : ""}</span>`;
  })}`;
}

export function news2Badge(n) {
  if (!n) return "";
  const label = { high: "High risk", medium: "Medium risk", "low-medium": "Low–medium risk", low: "Low risk" }[n.risk];
  return html`<span class="news2 ${n.risk}">NEWS2 ${n.score} <span class="small">${label}${n.complete ? "" : " · incomplete"}</span></span>`;
}

function patientLine(p) {
  if (p.identified) return html`${p.name} · ${p.age} · ${p.sex}`;
  const age = p.age ? `about ${p.age}` : "age unknown";
  return html`Unidentified patient · ${age} · ${p.sex || "sex unknown"}`;
}

function listOrEmpty(items, fn, empty) {
  if (!items?.length) return html`<p class="empty">${empty}</p>`;
  return html`<ul>${items.map(fn)}</ul>`;
}

export function handoverDoc(h, { sentAt, eta, hospital } = {}) {
  const a = h.atmist;
  const hist = h.history;
  const highRisk = hist.available ? hist.medications.filter((m) => m.high_risk) : [];
  const otherMeds = hist.available ? hist.medications.filter((m) => !m.high_risk) : [];
  const medItem = (m) =>
    m.conflict
      ? html`<li><strong>${m.name}</strong> — records differ: ${m.variants.map((v, i) => html`${i ? "; " : ""}${v.provider} ${v.dose}`)}</li>`
      : html`<li><strong>${m.name}</strong> ${m.dose || ""}${m.class_label ? html` <span class="muted">(${m.class_label})</span>` : ""}</li>`;

  return html`
    <article class="handover-doc">
      <div class="hd-head">
        <div>
          <div class="hd-patient">${patientLine(h.patient)}</div>
          <div class="muted small">
            ${h.patient.national_id_masked ? html`ID ${h.patient.national_id_masked} · ` : ""}${h.patient.blood_type ? html`Blood type ${h.patient.blood_type} · ` : ""}Case ${h.case_id}
          </div>
        </div>
        <div class="muted small" style="text-align:right">
          <div><strong>${h.unit || ""}</strong> · ${h.paramedic}</div>
          ${hospital ? html`<div>To ${hospital}</div>` : ""}
          ${sentAt ? html`<div>Sent ${time(sentAt)}${eta ? html` · ETA ${eta} min` : ""}</div>` : ""}
        </div>
      </div>

      ${h.alerts.length
        ? html`<div class="hd-alerts">${h.alerts.map((x) => html`<div class="hd-alert ${x.severity}">${x.title}</div>`)}</div>`
        : ""}

      <div class="atmist">
        <div class="k">A</div>
        <div class="v"><div class="label">Age / sex</div>${h.patient.age ?? "Unknown"}${h.patient.age_estimated && h.patient.age ? " (estimated)" : ""}, ${h.patient.sex || "unknown"}</div>
        <div class="k">T</div>
        <div class="v"><div class="label">Time</div>Case started ${time(a.time)}</div>
        <div class="k">M</div>
        <div class="v"><div class="label">Mechanism / complaint</div>${a.mechanism.length ? a.mechanism.join(", ") : "Not recorded"}</div>
        <div class="k">I</div>
        <div class="v"><div class="label">Injuries / findings</div>${a.findings || "None recorded"}</div>
        <div class="k">S</div>
        <div class="v">
          <div class="label">Signs${a.signs ? ` · ${time(a.signs.at)}` : ""}</div>
          ${vitalsLine(a.signs)} ${a.news2 ? html`<div style="margin-top:6px">${news2Badge(a.news2)}</div>` : ""}
          ${a.signs_count > 1 ? html`<div class="muted small">${a.signs_count} sets recorded</div>` : ""}
        </div>
        <div class="k">T</div>
        <div class="v">
          <div class="label">Treatment</div>
          ${a.treatment.length
            ? html`<ul style="margin:0;padding-left:18px">${a.treatment.map(
                (t) => html`<li>${time(t.at)} — ${t.name}${t.dose ? ` ${t.dose}` : ""}${t.override ? html` <span class="flag">given despite alert</span>` : ""}</li>`
              )}</ul>`
            : "None recorded"}
        </div>
      </div>

      ${hist.available
        ? html`
            <div class="grid-2">
              <div class="hd-section">
                <h4>Allergies</h4>
                ${listOrEmpty(hist.allergies, (x) => html`<li><strong>${x.substance}</strong> — ${x.reaction || "reaction not recorded"} (${x.severity})</li>`, "None in available records")}
              </div>
              <div class="hd-section">
                <h4>High-risk medicines</h4>
                ${listOrEmpty(highRisk, medItem, "None in available records")}
              </div>
              <div class="hd-section">
                <h4>Conditions</h4>
                ${listOrEmpty(hist.conditions, (x) => html`<li>${x.name}</li>`, "None in available records")}
              </div>
              <div class="hd-section">
                <h4>Procedures and devices</h4>
                ${listOrEmpty(hist.procedures, (x) => html`<li>${x.name}${x.date ? ` (${monthLabel(x.date)})` : ""}</li>`, "None in available records")}
              </div>
              ${otherMeds.length
                ? html`<div class="hd-section"><h4>Other medicines</h4>${listOrEmpty(otherMeds, medItem, "")}</div>`
                : ""}
            </div>`
        : html`<p class="banner neutral">No medical history was available. Assessment-based handover only.</p>`}

      <div class="hd-section">
        <h4>Records used</h4>
        <div class="records-line">
          ${h.records.providers.length
            ? h.records.providers.map(
                (p) => html`<span class="${p.status === "ok" ? "ok" : p.status === "unavailable" ? "bad" : "none"}">${p.provider}: ${p.status === "ok" ? `updated ${dateLabel(p.last_updated)}` : p.status === "unavailable" ? "unavailable" : "no record"}</span>`
              )
            : html`<span class="none">No records requested (unidentified patient)</span>`}
        </div>
        ${h.records.has_stale ? html`<p class="small" style="color:var(--warning);margin-top:6px">Some information comes from records over 12 months old.</p>` : ""}
      </div>
    </article>
  `;
}
