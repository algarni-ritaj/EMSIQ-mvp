import { api } from "./api.js";
import { handoverDoc } from "./clinical.js";
import { html, on, render, time, toast } from "./dom.js";
import { every } from "./state.js";

function who(p) {
  if (p.identified) return `${p.name}, ${p.age} · ${p.sex}`;
  return `Unidentified${p.age ? `, about ${p.age}` : ""}${p.sex ? ` · ${p.sex}` : ""}`;
}

export async function renderEd(view, selectedId) {
  let data = await api("/handovers");
  let selected = selectedId || data.handovers[0]?.id || null;
  let snapshot = JSON.stringify(data);

  function paint() {
    const current = data.handovers.find((h) => h.id === selected);
    render(
      view,
      html`
        <div class="stack">
          <div class="row">
            <div>
              <h1>Incoming handovers</h1>
              <p class="muted">${data.hospital.name}</p>
            </div>
            <span class="spacer"></span>
            <span class="muted small">Updates every 5 seconds</span>
          </div>
          ${data.handovers.length
            ? html`<div class="split">
                <div class="inbox">
                  ${data.handovers.map((h) => {
                    const critical = h.content.alerts.filter((a) => a.severity === "critical").length;
                    return html`<button data-id="${h.id}" aria-current="${h.id === selected}">
                      <strong>${h.received_at ? "" : html`<span class="new-dot" aria-label="New"></span>`}${who(h.content.patient)}</strong>
                      <span class="muted small">${h.content.unit} · sent ${time(h.sent_at)}${h.eta_minutes ? ` · ETA ${h.eta_minutes} min` : ""}</span>
                      ${critical ? html`<span class="crit">${critical} critical ${critical === 1 ? "alert" : "alerts"}</span>` : ""}
                    </button>`;
                  })}
                </div>
                <div class="stack">
                  ${current
                    ? html`
                        <div class="card sent-state ${current.received_at ? "received" : ""} no-print">
                          <span class="dot"></span>
                          <div>
                            <strong>${current.received_at ? `Received at ${time(current.received_at)}` : "Not yet confirmed"}</strong>
                            <div class="muted small">Case ${current.case_id}</div>
                          </div>
                          <span class="spacer"></span>
                          <button class="btn" data-action="print">Print / PDF</button>
                          ${current.received_at ? "" : html`<button class="btn primary" data-action="receive">Confirm received</button>`}
                        </div>
                        <div class="card printable">${handoverDoc(current.content, { sentAt: current.sent_at, eta: current.eta_minutes })}</div>`
                    : ""}
                </div>
              </div>`
            : html`<div class="card"><p class="empty">No handovers yet. They appear here as soon as an ambulance sends one.</p></div>`}
        </div>
      `
    );
    on(view, "[data-id]", "click", (_e, b) => {
      selected = b.dataset.id;
      history.replaceState(null, "", `#/ed/${selected}`);
      paint();
    });
    on(view, "[data-action=print]", "click", () => window.print());
    on(view, "[data-action=receive]", "click", async () => {
      await api(`/handovers/${selected}/receive`, { method: "POST" });
      data = await api("/handovers");
      snapshot = JSON.stringify(data);
      paint();
      toast("Receipt confirmed. The ambulance can see it.");
    });
  }

  paint();
  every(5000, async () => {
    const fresh = await api("/handovers");
    const next = JSON.stringify(fresh);
    if (next === snapshot) return;
    const known = new Set(data.handovers.map((h) => h.id));
    const arrived = fresh.handovers.filter((h) => !known.has(h.id));
    data = fresh;
    snapshot = next;
    if (!selected && data.handovers.length) selected = data.handovers[0].id;
    paint();
    if (arrived.length) toast("New handover received");
  });
}
