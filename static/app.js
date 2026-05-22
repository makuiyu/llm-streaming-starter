// llm-streaming-starter — vanilla JS SSE client
// No build step, no framework. Uses fetch + ReadableStream to consume
// `data: <token>\n\n` events, terminated by `data: [DONE]\n\n`.

(() => {
  const $ = (sel) => document.querySelector(sel);
  const output = $("#output");
  const statusEl = $("#status");
  const copyBtn = $("#copy-btn");
  const modelBadge = $("#model-badge");

  // --- Tab switching -------------------------------------------------------
  const tabs = document.querySelectorAll(".tab");
  const panels = document.querySelectorAll(".panel");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => {
        t.classList.toggle("active", t === tab);
        t.setAttribute("aria-selected", t === tab ? "true" : "false");
      });
      panels.forEach((p) => {
        p.classList.toggle("active", p.dataset.panel === tab.dataset.tab);
      });
    });
  });

  // --- Health badge --------------------------------------------------------
  fetch("/api/health")
    .then((r) => r.json())
    .then((d) => {
      modelBadge.textContent = `model: ${d.model}${d.cache_enabled ? " (cache on)" : ""}`;
    })
    .catch(() => {
      modelBadge.textContent = "model: unknown";
    });

  // --- Copy ----------------------------------------------------------------
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(output.textContent || "");
      const original = copyBtn.textContent;
      copyBtn.textContent = "Copied";
      setTimeout(() => (copyBtn.textContent = original), 1200);
    } catch {
      // clipboard may be unavailable on http://; ignore silently
    }
  });

  // --- Streaming core ------------------------------------------------------
  // Reads the SSE response with fetch (instead of EventSource — EventSource
  // doesn't support POST) and dispatches `data:` lines until `[DONE]`.
  async function streamPost(url, body, button) {
    const buttons = document.querySelectorAll("button.primary");
    buttons.forEach((b) => (b.disabled = true));
    copyBtn.disabled = true;
    output.textContent = "";
    setStatus("streaming…", "streaming");

    let response;
    try {
      response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify(body),
      });
    } catch (err) {
      setStatus(`network error: ${err.message}`, "error");
      buttons.forEach((b) => (b.disabled = false));
      return;
    }

    if (!response.ok) {
      const txt = await response.text().catch(() => response.statusText);
      setStatus(`HTTP ${response.status} — ${txt.slice(0, 200)}`, "error");
      buttons.forEach((b) => (b.disabled = false));
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let done = false;

    while (!done) {
      const { value, done: streamDone } = await reader.read();
      if (streamDone) break;
      buffer += decoder.decode(value, { stream: true });

      // Split on the SSE event delimiter (blank line = \n\n).
      let idx;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const rawEvent = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);

        // An event is one or more lines; concatenate `data:` lines.
        const lines = rawEvent.split("\n");
        let dataPayload = "";
        for (const line of lines) {
          if (line.startsWith("data:")) {
            dataPayload += line.slice(5).replace(/^ /, "");
          }
        }
        if (!dataPayload) continue;

        if (dataPayload === "[DONE]") {
          done = true;
          break;
        }
        // Unescape newlines re-encoded by the server.
        output.textContent += dataPayload.replace(/\\n/g, "\n");
      }
    }

    setStatus("done", "done");
    copyBtn.disabled = !output.textContent;
    buttons.forEach((b) => (b.disabled = false));
  }

  function setStatus(text, cls) {
    statusEl.textContent = text;
    statusEl.className = "status" + (cls ? " " + cls : "");
  }

  // --- Wire up actions -----------------------------------------------------
  document.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.action;
      if (action === "summarize") {
        const text = $("#sum-text").value.trim();
        const style = $("#sum-style").value;
        if (!text) return setStatus("text required", "error");
        streamPost("/api/summarize", { text, style }, btn);
      } else if (action === "marketing") {
        const product = $("#mk-product").value.trim();
        const audience = $("#mk-audience").value.trim();
        const tone = $("#mk-tone").value;
        if (!product || !audience) return setStatus("product + audience required", "error");
        streamPost("/api/generate-marketing", { product, audience, tone }, btn);
      } else if (action === "translate") {
        const text = $("#tr-text").value.trim();
        const target_language = $("#tr-lang").value.trim();
        if (!text || !target_language) return setStatus("text + target_language required", "error");
        streamPost("/api/translate", { text, target_language }, btn);
      }
    });
  });
})();
