/* ==========================================================================
   Smart Faculty Attendance System - front-end behaviour
   ========================================================================== */
(function () {
  "use strict";

  /* --- Mobile sidebar toggle --------------------------------------------- */
  var toggle = document.getElementById("sidebarToggle");
  var sidebar = document.getElementById("appSidebar");
  if (toggle && sidebar) {
    toggle.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });
    document.addEventListener("click", function (event) {
      if (window.innerWidth <= 768 &&
          sidebar.classList.contains("open") &&
          !sidebar.contains(event.target) &&
          !toggle.contains(event.target)) {
        sidebar.classList.remove("open");
      }
    });
  }

  /* --- Auto-dismiss flash messages --------------------------------------- */
  setTimeout(function () {
    document.querySelectorAll(".messages-stack .alert").forEach(function (alert) {
      alert.classList.remove("show");
      setTimeout(function () { alert.remove(); }, 350);
    });
  }, 6000);

  /* --- Animate dashboard distribution bars ------------------------------- */
  document.querySelectorAll(".dist-fill").forEach(function (bar) {
    var value = parseFloat(bar.dataset.value || "0");
    var total = parseFloat(bar.dataset.total || "0");
    var pct = total > 0 ? Math.min(100, (value / total) * 100) : 0;
    requestAnimationFrame(function () { bar.style.width = pct + "%"; });
  });

  /* --- Live dashboard refresh -------------------------------------------- */
  /* When the dashboard is open, poll the read-only stats API so headline
     numbers stay current without a full page reload. The endpoint requires
     an authenticated session (same cookie the page already uses).        */
  var statEls = {
    present: document.querySelector(".metric-green .metric-value"),
    late: document.querySelector(".metric-amber .metric-value"),
    absent: document.querySelector(".metric-red .metric-value"),
    rate: document.querySelector(".metric-violet .metric-value")
  };

  function refreshStats() {
    if (!statEls.present) { return; }
    fetch("/api/v1/dashboard/stats/", { headers: { "Accept": "application/json" } })
      .then(function (response) {
        if (!response.ok) { throw new Error("stats unavailable"); }
        return response.json();
      })
      .then(function (data) {
        if (statEls.present) { statEls.present.textContent = data.present; }
        if (statEls.late) { statEls.late.textContent = data.late; }
        if (statEls.absent) { statEls.absent.textContent = data.absent; }
        if (statEls.rate) { statEls.rate.textContent = data.attendance_rate + "%"; }
      })
      .catch(function () { /* silent: keep last rendered values */ });
  }

  if (statEls.present) {
    setInterval(refreshStats, 60000);  // refresh once a minute
  }
})();
