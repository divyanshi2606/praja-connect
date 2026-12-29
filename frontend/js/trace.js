// Live Agent Trace drawer manager
window.AgentTrace = {
  entries: [],
  addBatch(moduleName, steps) {
    if (!steps || !steps.length) return;
    const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    steps.forEach((s) => {
      this.entries.unshift({ module: moduleName, time: ts, ...s });
    });
    this.entries = this.entries.slice(0, 40);
    this.render();
  },
  render() {
    const el = document.getElementById("traceList");
    if (!el) return;
    if (!this.entries.length) {
      el.innerHTML = `<p class="muted">No actions yet.</p>`;
      return;
    }
    el.innerHTML = this.entries
      .map(
        (e) => `
      <div class="trace-step ${e.status === "warn" ? "warn" : ""}">
        <div class="t-head">
          <span>[${escapeHtml(e.module)}] ${escapeHtml(e.step)}</span>
          <span class="muted">${escapeHtml(e.time)}</span>
        </div>
        <div class="t-detail">${escapeHtml(e.detail || "")}</div>
      </div>`
      )
      .join("");
  },
};

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
window.escapeHtml = escapeHtml;
