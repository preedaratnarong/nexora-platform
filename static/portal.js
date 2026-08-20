/* NEXORA Portal — shared helpers for login / pricing / dashboard.
   Standalone. Does not touch app.js or the trading console. */
(function (global) {
  "use strict";

  var BASE = "/api/commerce";

  function request(method, path, body) {
    var options = {
      method: method,
      credentials: "same-origin",
      headers: { Accept: "application/json" }
    };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    return fetch(BASE + path, options).then(function (res) {
      return res.json().catch(function () {
        return { ok: false, message: "เซิร์ฟเวอร์ตอบกลับไม่ถูกต้อง (HTTP " + res.status + ")" };
      }).then(function (payload) {
        if (!res.ok || payload.ok === false) {
          var err = new Error(payload.message || "เกิดข้อผิดพลาด (HTTP " + res.status + ")");
          err.status = res.status;
          throw err;
        }
        return payload.data;
      });
    });
  }

  var api = {
    plans: function () { return request("GET", "/plans"); },
    session: function () { return request("GET", "/session"); },
    login: function (email, password) { return request("POST", "/login", { email: email, password: password }); },
    register: function (payload) { return request("POST", "/register", payload); },
    logout: function () { return request("POST", "/logout", {}); },
    checkout: function (planId, cycle) { return request("POST", "/checkout", { plan_id: planId, billing_cycle: cycle }); },
    orders: function () { return request("GET", "/orders"); },
    changePassword: function (current, next) { return request("POST", "/password", { current_password: current, new_password: next }); },
    health: function () {
      return fetch("/api/health", { credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (p) { return p.data || {}; });
    },
    stripe: {
      publishableKey: function () { return request("GET", "/stripe/publishable-key"); },
      checkout: function (planId, cycle) { return request("POST", "/stripe/checkout", { plan_id: planId, billing_cycle: cycle }); },
      verify: function (sessionId) { return request("POST", "/stripe/verify", { session_id: sessionId }); }
    }
  };

  function money(amount, symbol) {
    var value = Number(amount || 0);
    return (symbol || "฿") + value.toLocaleString("th-TH");
  }

  function formatDate(iso) {
    if (!iso) return "-";
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "-";
    return d.toLocaleDateString("th-TH", { year: "numeric", month: "short", day: "numeric" });
  }

  function esc(value) {
    return String(value === undefined || value === null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function el(id) { return document.getElementById(id); }

  function setNotice(node, message, kind) {
    if (!node) return;
    if (!message) {
      node.className = "notice hidden";
      node.textContent = "";
      return;
    }
    node.className = "notice " + (kind || "");
    node.textContent = message;
  }

  function statusChip(entitlement) {
    var status = (entitlement && entitlement.status) || "expired";
    if (status === "active") return { cls: "ok", text: "ใช้งานได้" };
    if (status === "trial") return { cls: "warn", text: "ช่วงทดลองใช้" };
    return { cls: "danger", text: "หมดอายุ" };
  }

  global.NexoraPortal = {
    api: api,
    money: money,
    formatDate: formatDate,
    esc: esc,
    el: el,
    setNotice: setNotice,
    statusChip: statusChip
  };
})(window);
