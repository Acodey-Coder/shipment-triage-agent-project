(() => {
  const $ = (id) => document.getElementById(id);
  let pausedThread = null;
  let activeDemo = null;

  function pretty(v) {
    try {
      return typeof v === "string" ? v : JSON.stringify(v, null, 2);
    } catch {
      return String(v);
    }
  }

  async function api(path, opts = {}) {
    const headers = { ...(opts.headers || {}) };
    if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    const res = await fetch(path, { ...opts, headers });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data.detail || data;
      throw new Error(typeof detail === "string" ? detail : pretty(detail));
    }
    return data;
  }

  function mcpHeaders() {
    const token = $("mcpToken").value.trim();
    return { Authorization: `Bearer ${token}` };
  }

  function setFlow(mode) {
    const nodes = document.querySelectorAll("#flowStrip [data-node]");
    nodes.forEach((n) => n.classList.remove("lit", "done"));
    if (mode === "running") {
      document.querySelector('[data-node="route"]').classList.add("lit");
      document.querySelector('[data-node="specialist"]').classList.add("lit");
    } else if (mode === "paused") {
      document.querySelector('[data-node="route"]').classList.add("done");
      document.querySelector('[data-node="specialist"]').classList.add("done");
      document.querySelector('[data-node="hitl"]').classList.add("lit");
    } else if (mode === "done") {
      nodes.forEach((n) => n.classList.add("done"));
    }
  }

  function showResult(data) {
    $("triageOut").textContent = pretty(data.triage_result || data.interrupt || "—");
    $("findingsOut").textContent = pretty(data.carrier_findings || []);

    if (data.status === "paused") {
      pausedThread = data.thread_id;
      $("hitlBanner").classList.remove("hidden");
      $("hitlThread").textContent = `thread_id: ${data.thread_id}`;
      const payload = (data.interrupt && data.interrupt[0]) || {};
      $("hitlMsg").textContent =
        payload.message || "recommend_reroute is waiting on your decision.";
      setFlow("paused");
    } else {
      pausedThread = null;
      $("hitlBanner").classList.add("hidden");
      setFlow("done");
    }
  }

  async function runDemo(id) {
    activeDemo = id;
    document.querySelectorAll(".demo-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.id === id);
    });
    const meta = window.__demos.find((d) => d.id === id);
    if (meta) {
      $("stageTitle").textContent = meta.label;
      $("stageBlurb").textContent = meta.blurb;
    }
    $("triageOut").textContent = "Running…";
    $("findingsOut").textContent = "—";
    setFlow("running");
    try {
      const data = await api("/api/langgraph/run", {
        method: "POST",
        body: JSON.stringify({ demo: id }),
      });
      showResult(data);
    } catch (err) {
      $("triageOut").textContent = String(err.message || err);
      setFlow("done");
    }
  }

  async function resume(decision) {
    if (!pausedThread) return;
    $("triageOut").textContent = `Resuming (${decision})…`;
    try {
      const data = await api("/api/langgraph/resume", {
        method: "POST",
        body: JSON.stringify({ thread_id: pausedThread, decision }),
      });
      showResult(data);
    } catch (err) {
      $("triageOut").textContent = String(err.message || err);
    }
  }

  function renderDemos(demos) {
    window.__demos = demos;
    const root = $("demoList");
    root.innerHTML = "";
    demos.forEach((d) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "demo-btn";
      btn.dataset.id = d.id;
      btn.innerHTML = `<strong>${d.label}</strong><span>${d.blurb}</span><div class="meta">${d.carrier} · ${d.event_code} · ${d.shipment_id}</div>`;
      btn.addEventListener("click", () => runDemo(d.id));
      root.appendChild(btn);
    });
  }

  async function loadMcp() {
    try {
      const auth = await api("/api/mcp/auth");
      $("mcpAuthMeta").textContent = `issuer: ${auth.issuer || auth.iss || "—"} · demo token ready`;
    } catch {
      $("mcpAuthMeta").textContent = "auth metadata unavailable";
    }

    try {
      const tools = await api("/api/mcp/tools", { headers: mcpHeaders() });
      $("mcpSchemas").textContent = pretty(tools.tools);
    } catch (err) {
      $("mcpSchemas").textContent = String(err.message || err);
    }

    try {
      const res = await api("/api/mcp/resources", { headers: mcpHeaders() });
      const root = $("resourceList");
      root.innerHTML = "";
      (res.resources || []).forEach((r) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "resource-btn";
        btn.textContent = r.uri;
        btn.title = r.description || r.name;
        btn.addEventListener("click", async () => {
          $("mcpOutTitle").textContent = r.uri;
          try {
            const out = await api(
              `/api/mcp/resources/read?uri=${encodeURIComponent(r.uri)}`,
              { headers: mcpHeaders() }
            );
            $("mcpOut").textContent = pretty(out.text ? JSON.parse(out.text) : out);
          } catch (err) {
            $("mcpOut").textContent = String(err.message || err);
          }
        });
        root.appendChild(btn);
      });
    } catch (err) {
      $("resourceList").innerHTML = `<p class="hint">${err.message}</p>`;
    }

    try {
      const ships = await api("/api/shipments");
      const sel = $("mcpShipment");
      sel.innerHTML = "";
      (ships.shipments || []).forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s.shipment_id;
        opt.textContent = `${s.shipment_id} (${s.carrier})`;
        sel.appendChild(opt);
      });
    } catch {
      /* ignore */
    }
  }

  function syncToolArgs() {
    const tool = $("mcpTool").value;
    $("argsHistory").classList.toggle("hidden", tool !== "get_shipment_history");
    $("argsCalendar").classList.toggle("hidden", tool !== "check_customs_calendar");
  }

  async function callTool() {
    const name = $("mcpTool").value;
    let arguments_ = {};
    if (name === "get_shipment_history") {
      arguments_ = { shipment_id: $("mcpShipment").value };
    } else {
      arguments_ = {
        country_code: $("mcpCountry").value.trim().toUpperCase(),
        date: $("mcpDate").value,
      };
    }
    $("mcpOutTitle").textContent = name;
    $("mcpOut").textContent = "Calling…";
    try {
      const out = await api("/api/mcp/call", {
        method: "POST",
        headers: mcpHeaders(),
        body: JSON.stringify({ name, arguments: arguments_ }),
      });
      $("mcpOut").textContent = pretty(out);
    } catch (err) {
      $("mcpOut").textContent = String(err.message || err);
    }
  }

  // Tabs
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => {
        t.classList.toggle("active", t === tab);
        t.setAttribute("aria-selected", t === tab ? "true" : "false");
      });
      document.querySelectorAll(".panel").forEach((p) => {
        const on = p.id === `panel-${tab.dataset.tab}`;
        p.classList.toggle("active", on);
        p.hidden = !on;
      });
      if (tab.dataset.tab === "mcp") loadMcp();
    });
  });

  $("btnApprove").addEventListener("click", () => resume("approved"));
  $("btnReject").addEventListener("click", () => resume("rejected"));
  $("runCustom").addEventListener("click", async () => {
    $("stageTitle").textContent = "Custom event";
    $("stageBlurb").textContent = "Ad-hoc exception through the same LangGraph.";
    setFlow("running");
    try {
      const data = await api("/api/langgraph/custom", {
        method: "POST",
        body: JSON.stringify({
          shipment_id: $("customShip").value.trim(),
          carrier: $("customCarrier").value,
          event_code: $("customCode").value.trim(),
          raw_payload: { source: "ui" },
        }),
      });
      showResult(data);
    } catch (err) {
      $("triageOut").textContent = String(err.message || err);
    }
  });

  $("mcpTool").addEventListener("change", syncToolArgs);
  $("btnCallTool").addEventListener("click", callTool);
  $("btnShowToken").addEventListener("click", () => {
    const el = $("mcpToken");
    el.type = el.type === "password" ? "text" : "password";
  });

  // Boot
  (async () => {
    try {
      const h = await api("/api/health");
      const chip = $("healthChip");
      chip.textContent = `online · ${h.checkpointer} · llm=${h.llm}`;
      chip.classList.add("ok");
    } catch {
      $("healthChip").textContent = "offline";
    }
    try {
      const d = await api("/api/langgraph/demos");
      renderDemos(d.demos || []);
    } catch (err) {
      $("demoList").innerHTML = `<p class="hint">${err.message}</p>`;
    }
    syncToolArgs();
  })();
})();
