const historyPoints = [];
const MAX_POINTS = 25;

async function refreshDashboard() {
  try {
    const [overviewRes, metricsRes] = await Promise.all([
      fetch("/api/overview"),
      fetch("/metrics"),
    ]);
    const data = await overviewRes.json();
    const metricsText = await metricsRes.text();

    document.getElementById("kpi-requests").textContent = data.requests_total;
    document.getElementById("kpi-error-rate").textContent = `${data.error_rate_pct}%`;
    document.getElementById("kpi-errors-count").textContent = `${data.errors_total} errors (Alert > 5%)`;
    document.getElementById("kpi-ns-count").textContent = data.namespaces.length;
    document.getElementById("uptime-badge").textContent = `Uptime: ${Math.floor(data.uptime_seconds)}s`;

    const healthBadge = document.getElementById("health-badge");
    if (data.error_rate_pct > 5) {
      healthBadge.textContent = "Alert: High Error Rate";
      healthBadge.className = "badge badge-warn";
    } else {
      healthBadge.textContent = "Cluster Healthy";
      healthBadge.className = "badge badge-ok";
    }

    renderEnvironments(data.environments);
    renderNamespaces(data.namespaces);
    document.getElementById("metrics-raw").textContent = metricsText.trim();

    historyPoints.push({ reqs: data.requests_total, errs: data.errors_total });
    if (historyPoints.length > MAX_POINTS) historyPoints.shift();
    drawChart();
  } catch (err) {
    console.error("Failed to refresh dashboard:", err);
  }
}

function renderEnvironments(envs) {
  const container = document.getElementById("env-list");
  container.innerHTML = Object.entries(envs)
    .map(
      ([name, info]) => `
      <div class="env-item">
        <div>
          <strong>kubeops-${name}</strong>
          <div class="env-meta">Version: <code>${info.version}</code> • Replicas: ${info.ready}/${info.replicas}</div>
        </div>
        <span class="badge badge-ok">${info.sync} • ${info.health}</span>
      </div>`
    )
    .join("");
}

function renderNamespaces(namespaces) {
  const tbody = document.getElementById("ns-table-body");
  tbody.innerHTML = namespaces
    .map(
      (ns) => `
      <tr>
        <td><code>${ns.name}</code></td>
        <td>${ns.team}</td>
        <td class="tag-ok">${ns.pss}</td>
        <td class="tag-ok">${ns.rbac}</td>
        <td class="tag-ok">${ns.netpol}</td>
      </tr>`
    )
    .join("");
}

function drawChart() {
  const canvas = document.getElementById("metrics-chart");
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (historyPoints.length < 2) return;
  const maxVal = Math.max(...historyPoints.map((p) => p.reqs), 10);

  ctx.strokeStyle = "#38bdf8";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  historyPoints.forEach((p, i) => {
    const x = (i / (MAX_POINTS - 1)) * (w - 20) + 10;
    const y = h - 15 - (p.reqs / maxVal) * (h - 30);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  ctx.strokeStyle = "#ef4444";
  ctx.lineWidth = 2;
  ctx.beginPath();
  historyPoints.forEach((p, i) => {
    const x = (i / (MAX_POINTS - 1)) * (w - 20) + 10;
    const y = h - 15 - (p.errs / maxVal) * (h - 30);
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

document.getElementById("deploy-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const environment = document.getElementById("deploy-env").value;
  const version = document.getElementById("deploy-version").value.trim();
  const res = await fetch("/api/deploy", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ environment, version }),
  });
  const body = await res.json();
  document.getElementById("deploy-status").textContent = body.message || body.error;
  await refreshDashboard();
});

document.getElementById("btn-probe-ok").addEventListener("click", async () => {
  await fetch("/healthz");
  await refreshDashboard();
});

document.getElementById("btn-probe-err").addEventListener("click", async () => {
  await fetch("/non-existent-endpoint");
  await refreshDashboard();
});

refreshDashboard();
setInterval(refreshDashboard, 2000);
