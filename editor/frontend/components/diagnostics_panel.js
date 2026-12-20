// Bottom panel: Diagnostics, Bidirectional JSON Editor, Variables/Characters, Asset refs (Stage 5-2)

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function mountDiagnosticsPanel(tabsEl, bodyEl, store, actions) {
  function renderTabs() {
    const st = store.state;
    const errCnt = st.validation?.errorCount ?? 0;
    const warnCnt = st.validation?.warningCount ?? 0;
    const tabs = [
      { key: "diagnostics", label: `错误与警告 (${errCnt} / ${warnCnt})` },
      { key: "json", label: "JSON 预览 / 编辑" },
      { key: "vars", label: "变量与角色" },
      { key: "assets", label: `素材引用 (${st.validation?.stats?.assetRefCount ?? 0})` },
    ];
    tabsEl.innerHTML = tabs
      .map((t) => `<button class="diag-tab ${st.diagTab === t.key ? "active" : ""}" data-tab="${t.key}">${esc(t.label)}</button>`)
      .join("");
    tabsEl.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        st.diagTab = b.dataset.tab;
        renderTabs();
        renderBody();
      });
    });
  }

  function renderBody() {
    const st = store.state;
    if (st.diagTab === "diagnostics") {
      const items = [...(st.validation?.errors || []), ...(st.validation?.warnings || [])];
      if (items.length === 0) {
        bodyEl.innerHTML = `<div class="diag-item" style="color:var(--ok);cursor:default;">✓ 校验通过：0 错误，0 警告。</div>`;
        return;
      }
      bodyEl.innerHTML = items
        .map((d) => `
          <div class="diag-item" data-jump="${d.nodeIndex ?? ""}">
            <span class="badge ${d.severity === "error" ? "badge-err" : "badge-warn"}">${esc(d.severity.toUpperCase())}</span>
            <span style="font-family:var(--font-mono);color:var(--gold);">${esc(d.code)}</span>
            <span>${esc(d.message)}</span>
            ${d.nodeIndex !== null && d.nodeIndex !== undefined ? `<span class="badge badge-muted">节点 #${d.nodeIndex}</span>` : ""}
          </div>
        `).join("");
      bodyEl.querySelectorAll("[data-jump]").forEach((row) => {
        row.addEventListener("click", () => {
          if (row.dataset.jump !== "") store.selectNode(Number(row.dataset.jump), "focusNode");
        });
      });
    } else if (st.diagTab === "json") {
      let content = "";
      const editable = st.jsonView === "node" || st.jsonView === "story";
      if (st.jsonView === "node") content = JSON.stringify(store.getSelectedNode() || {}, null, 2);
      else if (st.jsonView === "story") content = JSON.stringify(st.story || {}, null, 2);
      else content = JSON.stringify(st.editor || {}, null, 2);

      bodyEl.innerHTML = `
        <div style="display:flex;gap:6px;margin-bottom:6px;align-items:center;flex-wrap:wrap;">
          <button class="btn btn-sm ${st.jsonView === "node" ? "btn-active" : ""}" data-jv="node">当前节点</button>
          <button class="btn btn-sm ${st.jsonView === "story" ? "btn-active" : ""}" data-jv="story">story.json (运行时)</button>
          <button class="btn btn-sm ${st.jsonView === "editor" ? "btn-active" : ""}" data-jv="editor">story.editor.json (布局只读)</button>
          ${editable ? `
            <button id="btn-apply-json" class="btn btn-sm btn-primary" ${!st.story ? "disabled" : ""}>应用 JSON 修改</button>
            <button id="btn-reset-json" class="btn btn-sm">重置</button>
          ` : ""}
          <span class="badge badge-muted" style="margin-left:auto;">双文件严格分离</span>
        </div>
        ${editable
          ? `<textarea id="json-editor-area" class="json-editor-area" spellcheck="false">${esc(content)}</textarea><div id="json-apply-err" style="font-size:11px;color:var(--err);margin-top:4px;"></div>`
          : `<pre class="json-preview">${esc(content)}</pre>`}
      `;
      bodyEl.querySelectorAll("[data-jv]").forEach((b) => {
        b.addEventListener("click", () => {
          st.jsonView = b.dataset.jv;
          renderBody();
        });
      });
      bodyEl.querySelector("#btn-reset-json")?.addEventListener("click", () => renderBody());
      bodyEl.querySelector("#btn-apply-json")?.addEventListener("click", () => {
        const area = bodyEl.querySelector("#json-editor-area");
        const errEl = bodyEl.querySelector("#json-apply-err");
        if (!area) return;
        try {
          const parsed = JSON.parse(area.value);
          if (st.jsonView === "node") {
            if (st.selectedIndex === null) throw new Error("请先选中一个节点");
            store.applyNodeJson(st.selectedIndex, parsed);
            actions?.toast(`已应用节点 #${st.selectedIndex} JSON 修改并同步画布`, "ok");
          } else {
            store.applyFullStoryJson(parsed);
            actions?.toast("已应用 story.json 修改并同步画布", "ok");
          }
          if (errEl) errEl.textContent = "";
        } catch (err) {
          if (errEl) errEl.textContent = `JSON 应用失败：${err.message}`;
          actions?.toast(`JSON 应用失败：${err.message}`, "error");
        }
      });
    } else if (st.diagTab === "vars") {
      const vars = Object.entries(st.story?.variables || {});
      const chars = Object.entries(st.story?.characters || {});
      bodyEl.innerHTML = `
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;">
          <div>
            <div style="color:var(--gold);font-weight:600;margin-bottom:4px;">初始变量 (${vars.length})</div>
            <table class="data-table">
              <thead><tr><th>变量名</th><th>初始值</th></tr></thead>
              <tbody>${vars.map(([k, v]) => `<tr><td style="font-family:var(--font-mono);">${esc(k)}</td><td>${esc(JSON.stringify(v))}</td></tr>`).join("") || '<tr><td colspan="2" style="color:var(--text-dim);">无</td></tr>'}</tbody>
            </table>
          </div>
          <div>
            <div style="color:var(--gold);font-weight:600;margin-bottom:4px;">角色定义 (${chars.length})</div>
            <table class="data-table">
              <thead><tr><th>charId</th><th>显示名</th><th>来源</th></tr></thead>
              <tbody>${chars.map(([k, c]) => `<tr><td style="font-family:var(--font-mono);">${esc(k)}</td><td>${esc(c.name || "")}</td><td>${esc(c.source || "custom")}</td></tr>`).join("") || '<tr><td colspan="3" style="color:var(--text-dim);">无</td></tr>'}</tbody>
            </table>
          </div>
        </div>
      `;
    } else if (st.diagTab === "assets") {
      const refs = st.validation?.stats?.assetRefs || [];
      if (refs.length === 0) {
        bodyEl.innerHTML = `<div class="empty-hint">当前剧本未引用外部或原版素材路径。</div>`;
        return;
      }
      bodyEl.innerHTML = `
        <table class="data-table">
          <thead><tr><th>节点</th><th>字段</th><th>来源</th><th>路径</th><th>验证状态</th></tr></thead>
          <tbody>
            ${refs.map((r) => `
              <tr style="cursor:pointer;" data-ref-idx="${r.nodeIndex}">
                <td style="font-family:var(--font-mono);">#${r.nodeIndex}</td>
                <td>${esc(r.field)}</td>
                <td>${esc(r.source)}</td>
                <td style="font-family:var(--font-mono);">${esc(r.path)}</td>
                <td><span class="badge badge-${esc(r.verificationStatus)}">${esc(r.verificationStatus)}</span></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      `;
      bodyEl.querySelectorAll("[data-ref-idx]").forEach((tr) => {
        tr.addEventListener("click", () => store.selectNode(Number(tr.dataset.refIdx), "focusNode"));
      });
    }
  }

  store.subscribe((_s, reason) => {
    if (reason === "layoutDrag" || reason === "viewportPan") return;
    // Don't clobber active typing inside json-editor-area itself
    const activeInJson = document.activeElement?.id === "json-editor-area";
    renderTabs();
    if (!activeInJson) renderBody();
  });
  renderTabs();
  renderBody();
}
