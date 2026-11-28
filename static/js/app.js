(function () {
  "use strict";

  // Menu latéral (mobile)
  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-toggle-sidebar]")) document.body.classList.toggle("sidebar-open");
    else if (e.target.classList.contains("sidebar-backdrop")) document.body.classList.remove("sidebar-open");
  });

  // Confirmation avant les actions destructrices : <form data-confirm="Message">
  document.addEventListener("submit", function (e) {
    var form = e.target;
    var msg = form.getAttribute("data-confirm");
    if (msg && !window.confirm(msg)) {
      e.preventDefault();
      return;
    }
    // État de chargement + protection contre le double envoi
    var btn = form.querySelector("button[type=submit]:not([data-no-loading])");
    if (btn && form.method.toLowerCase() === "post") {
      setTimeout(function () {
        btn.dataset.label = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" aria-hidden="true"></span>Envoi…';
      }, 0);
    }
  });
  window.addEventListener("pageshow", function () {
    document.querySelectorAll("button[type=submit][data-label]").forEach(function (b) {
      b.disabled = false;
      b.innerHTML = b.dataset.label;
    });
  });

  // Les messages de succès disparaissent seuls
  document.querySelectorAll(".alert-success").forEach(function (el) {
    setTimeout(function () {
      if (window.bootstrap) bootstrap.Alert.getOrCreateInstance(el).close();
    }, 6000);
  });

  // Graphiques Chart.js alimentés par des données JSON issues de la base (json_script)
  var PALETTE = ["#0F7B8A", "#F2A93B", "#2F5D8C", "#6C5B9E", "#3E7C59", "#B26B2C", "#9B4A5C"];
  function renderCharts() {
    if (!window.Chart) return;
    Chart.defaults.font.family = "Figtree, system-ui, sans-serif";
    Chart.defaults.color = "#5B6B78";
    document.querySelectorAll("canvas[data-chart]").forEach(function (canvas) {
      var node = document.getElementById(canvas.dataset.chart);
      if (!node) return;
      var cfg = JSON.parse(node.textContent);
      var round = cfg.type === "doughnut";
      var percent = cfg.series.some(function (s) { return /%/.test(s.label); });
      var datasets = cfg.series.map(function (s, i) {
        var base = round ? PALETTE.slice(0, s.data.length) : PALETTE[i % PALETTE.length];
        return {
          label: s.label, data: s.data, backgroundColor: base, borderColor: round ? "#fff" : base,
          borderWidth: round ? 2 : (cfg.type === "line" ? 2.5 : 0), borderRadius: cfg.type === "bar" ? 6 : 0,
          tension: .3, fill: false, maxBarThickness: 38
        };
      });
      var options = { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: round || datasets.length > 1, position: "bottom" } } };
      if (!round) {
        options.scales = { y: { beginAtZero: true, grid: { color: "#EEF2F4" }, ticks: { precision: 0 } }, x: { grid: { display: false } } };
        if (percent) options.scales.y.max = 100;
      }
      new Chart(canvas, { type: cfg.type, data: { labels: cfg.labels, datasets: datasets }, options: options });
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", renderCharts);
  else renderCharts();
})();
