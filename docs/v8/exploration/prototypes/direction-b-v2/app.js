// GlobalLead AI V8 — Direction B (V2): Vanguard Linear × Raycast App
(function () {
  const state = {
    view: "overview",
    expandedId: window.GL_LEADS[0].id,
    query: "automotive seat frame",
    checkedIds: new Set(["cmp-de-01", "cmp-us-05"]),
    theme: "dark"
  };

  const $main = document.getElementById("main-content");
  const $cmd = document.getElementById("cmd-dialog");

  function badge(item) {
    const ico = item.level === "positive" ? "●" : item.level === "caution" ? "▲" : "■";
    return `<span class="badge ${item.level}"><span aria-hidden="true">${ico}</span> ${item.label}</span>`;
  }

  function blocker(l) {
    const g = l.governance;
    for (const k of ["retention", "license", "identity", "review"]) if (g[k].level === "danger") return g[k];
    for (const k of ["identity", "license", "review"]) if (g[k].level === "caution") return g[k];
    return g.review;
  }

  function renderOverview() {
    const m = window.GL_DEMO_META;
    $main.innerHTML = `
      <section class="v-hero">
        <p class="eyebrow">VANGUARD INTELLIGENCE ENGINE · LINEAR × RAYCAST CRAFT</p>
        <h1>输入产品，穿透全球 276 万企业与真实提单</h1>
        <p>默认 ¥0 免费规则库精准筛选，所有商业判断绑定原始官网定位与海关提单；DeepSeek 仅按需勾选触发。</p>
        <div class="raycast-bar">
          <input id="v-q" type="search" value="${state.query}" aria-label="输入主营产品或 HS 候选" />
          <span class="badge positive">● ¥0 数据库模式</span>
          <button class="btn-primary" id="v-go" type="button">启动检索 →</button>
        </div>
        <div class="chip-row">
          <button class="q-chip" data-chip="Automotive Seat Frame">汽车座椅骨架 · HS 9401.99</button>
          <button class="q-chip" data-chip="Precision Stamping">汽车冲压件 · HS 8708.29</button>
          <button class="q-chip" data-chip="Ring Blower">漩涡气泵 Ring Blower · HS 8414.59</button>
        </div>
      </section>

      <section class="v-bento" aria-label="核心资产口径">
        <article class="v-card"><div class="v-label">全球企业库索引</div><div class="v-num">${m.catalogTotal}</div><div class="v-sub">已去重目录 · 服务端分页</div></article>
        <article class="v-card"><div class="v-label">身份已确认企业</div><div class="v-num">${m.confirmedCount}</div><div class="v-sub">注册号 / 官方域名核验</div></article>
        <article class="v-card"><div class="v-label">待人工审核队列</div><div class="v-num" style="color:var(--accent)">${m.pendingReviewCount}</div><div class="v-sub">入 CRM 前须业务负责人复核</div></article>
        <article class="v-card"><div class="v-label">本月 DeepSeek 用量</div><div class="v-num mono">¥0.68</div><div class="v-sub">18 次调用 · 缓存命中 42%</div></article>
      </section>

      <div class="v-deck">
        <section class="v-card">
          <div class="v-head">
            <h2>待人工核验与高证据商机</h2>
            <button class="btn-ghost" id="to-grid" type="button">进入 7 列全宽表 →</button>
          </div>
          ${window.GL_LEADS.slice(0, 4).map(l => `
            <article class="v-row" data-open="${l.id}">
              <div>
                <strong>${l.name}</strong> <span class="v-sub">· ${l.country} · ${l.industry}</span>
                <p style="margin:4px 0;font-size:13px">${l.evidence.fact}</p>
                <div class="v-sub">${l.evidence.sourceType} · ${l.tradeSummary}</div>
              </div>
              <div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px">
                ${badge(blocker(l))}
                <span class="v-sub">展开证据带 ›</span>
              </div>
            </article>
          `).join("")}
        </section>

        <aside class="v-card">
          <div class="v-head"><h2>四维证据治理漏斗</h2><span class="v-sub">演示样本 5 家</span></div>
          <div class="funnel">
            <div><div class="f-top"><span>1. 身份已确认（注册号/域名）</span><strong class="mono">4 / 5</strong></div><div class="f-track"><div class="f-fill" style="width:80%;background:var(--accent)"></div></div></div>
            <div><div class="f-top"><span>2. 官网采集已授权且未过期</span><strong class="mono">3 / 5</strong></div><div class="f-track"><div class="f-fill" style="width:60%;background:var(--positive)"></div></div></div>
            <div><div class="f-top"><span>3. 人工审核已通过（可入 CRM）</span><strong class="mono">2 / 5</strong></div><div class="f-track"><div class="f-fill" style="width:40%;background:var(--caution)"></div></div></div>
            <div><div class="f-top"><span>4. DeepSeek 缓存已命中</span><strong class="mono">2 / 5</strong></div><div class="f-track"><div class="f-fill" style="width:40%;background:var(--accent)"></div></div></div>
          </div>
          <p class="v-sub" style="margin:14px 0 0">身份、许可、审核、保留互相独立，不以 AI 高分替代人工审核门禁。</p>
        </aside>
      </div>
    `;
  }

  function renderDiscovery() {
    $main.innerHTML = `
      <div class="d-top">
        <div>
          <p class="eyebrow">VANGUARD POWER GRID · FULL-WIDTH INLINE EVIDENCE</p>
          <h1>AI 智能获客</h1>
          <p class="v-sub" style="font-size:13.5px;margin:4px 0 0">全宽 7 列横向比较；点击行展开三栏镜像证据带，勾选企业呼出底部悬浮玻璃操作坞。</p>
        </div>
        <div style="display:flex;gap:10px">
          <button class="btn-secondary" type="button">本页规则匹配（免费）</button>
          <button class="btn-primary" type="button">DeepSeek 深度分析（${state.checkedIds.size}/20）</button>
        </div>
      </div>

      <section class="tok-bar">
        <input class="tok-in" type="search" value="${state.query}" aria-label="产品或 HS 候选检索" />
        <span class="tok-pill">● 免费数据库模式</span>
        <span class="tok-pill">服务端 25 条/页 · 名称/ID</span>
        <button class="btn-secondary" type="button" style="min-height:36px">检索企业</button>
      </section>

      <section class="grid-wrap">
        <div class="grid-bar">
          <span>当前页 <strong>${window.GL_LEADS.length}</strong> 家示例候选 · 点击行展开三栏证据带</span>
          <span>按 <kbd class="mono">⌘K</kbd> 呼出命令面板</span>
        </div>
        <table>
          <thead>
            <tr>
              <th style="width:36px"></th>
              <th>企业名称与地域</th>
              <th>主营产品</th>
              <th>HS 候选</th>
              <th>贸易粒度</th>
              <th>首要治理状态</th>
              <th>AI 费用 / 缓存</th>
              <th style="text-align:right">证据带</th>
            </tr>
          </thead>
          <tbody>
            ${window.GL_LEADS.map(l => {
              const isExp = l.id === state.expandedId;
              return `
                <tr class="l-row ${isExp ? "exp" : ""}" data-exp="${l.id}">
                  <td><input type="checkbox" data-chk="${l.id}" ${state.checkedIds.has(l.id) ? "checked" : ""} aria-label="选择 ${l.name}" /></td>
                  <td><strong>${l.name}</strong><div class="v-sub">${l.country} · ${l.city} · ${l.websiteStatus}</div></td>
                  <td>${l.mainProducts.slice(0, 2).join(" / ")}</td>
                  <td>${l.hsCandidates.map(h => `<span class="hs-b">${h.code}</span>`).join("")}</td>
                  <td><div>${l.tradeGranularity === "company_record" ? "企业级提单" : "仅汇总统计"}</div><div class="v-sub">${l.tradeSummary.split("（")[0]}</div></td>
                  <td>${badge(blocker(l))}</td>
                  <td class="mono" style="font-size:12px">${l.aiAnalysis.costCny}${l.aiAnalysis.cached ? " · 缓存" : ""}</td>
                  <td style="text-align:right"><button class="btn-ghost" type="button" aria-expanded="${isExp}">${isExp ? "收起 ▴" : "展开 ▾"}</button></td>
                </tr>
                ${isExp ? `
                  <tr class="rib-row"><td colspan="8">
                    <div class="rib">
                      <div class="rib-box">
                        <h3 class="rib-h">1. 四维独立合规门禁</h3>
                        <div style="display:flex;flex-direction:column;gap:7px;font-size:12.5px">
                          <div style="display:flex;justify-content:space-between"><span>企业身份</span>${badge(l.governance.identity)}</div>
                          <div style="display:flex;justify-content:space-between"><span>官网许可</span>${badge(l.governance.license)}</div>
                          <div style="display:flex;justify-content:space-between"><span>人工审核</span>${badge(l.governance.review)}</div>
                          <div style="display:flex;justify-content:space-between"><span>保留期限</span>${badge(l.governance.retention)}</div>
                        </div>
                      </div>
                      <div class="rib-box">
                        <h3 class="rib-h">2. 原始证据 · CompanyEvidence</h3>
                        <p style="margin:0 0 8px;font-size:12.5px;line-height:1.55;border-left:2px solid var(--accent);padding-left:10px">${l.evidence.excerpt}</p>
                        <div class="v-sub mono" style="word-break:break-all">${l.evidence.locator} · ${l.evidence.fetchedAt} → ${l.evidence.retainUntil}</div>
                      </div>
                      <div class="rib-box">
                        <h3 class="rib-h">3. DeepSeek 判断与 CRM 门禁</h3>
                        <p style="margin:0 0 12px;font-size:12.5px;color:var(--secondary)">${l.aiAnalysis.summary}</p>
                        <div style="display:flex;gap:8px">
                          <button class="btn-secondary" type="button" style="min-height:34px;font-size:12px">企业画像</button>
                          <button class="btn-primary" type="button" style="min-height:34px;font-size:12px">${l.governance.review.level === "positive" ? "加入 CRM" : "人工复核"}</button>
                        </div>
                      </div>
                    </div>
                  </td></tr>
                ` : ""}
              `;
            }).join("")}
          </tbody>
        </table>
      </section>

      ${state.checkedIds.size > 0 ? `
        <div class="float-dock" role="region" aria-label="批量操作栏">
          <span style="font-size:12.5px">当前页已选 <strong class="mono">${state.checkedIds.size}</strong> 家</span>
          <button class="btn-secondary" type="button" style="min-height:32px;font-size:12px">免费规则匹配</button>
          <button class="btn-primary" type="button" style="min-height:32px;font-size:12px">触发 DeepSeek 分析</button>
        </div>
      ` : ""}
    `;
  }

  function render() {
    if (state.view === "overview") renderOverview(); else renderDiscovery();
    document.querySelectorAll(".v-tab").forEach(el => {
      const ok = el.getAttribute("data-tab") === state.view;
      el.classList.toggle("active", ok);
      if (ok) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
    });
    bind();
  }

  function bind() {
    document.getElementById("v-go")?.addEventListener("click", () => { state.query = document.getElementById("v-q").value || state.query; state.view = "discovery"; render(); });
    document.getElementById("to-grid")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.querySelectorAll("[data-chip]").forEach(b => b.addEventListener("click", () => { state.query = b.getAttribute("data-chip"); state.view = "discovery"; render(); }));
    document.querySelectorAll("[data-open]").forEach(r => r.addEventListener("click", () => { state.expandedId = r.getAttribute("data-open"); state.view = "discovery"; render(); }));
    document.querySelectorAll("[data-exp]").forEach(tr => tr.addEventListener("click", e => { if (e.target.tagName === "INPUT") return; const id = tr.getAttribute("data-exp"); state.expandedId = state.expandedId === id ? null : id; render(); }));
    document.querySelectorAll("[data-chk]").forEach(cb => cb.addEventListener("change", () => { const id = cb.getAttribute("data-chk"); cb.checked ? state.checkedIds.add(id) : state.checkedIds.delete(id); render(); }));
  }

  document.querySelectorAll(".v-tab").forEach(b => b.addEventListener("click", () => {
    const t = b.getAttribute("data-tab");
    state.view = (t === "discovery" || t === "catalog") ? "discovery" : "overview";
    render();
  }));
  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-label").textContent = state.theme === "dark" ? "浅色预览" : "深色预览";
  });
  document.getElementById("open-cmd")?.addEventListener("click", () => $cmd.showModal());
  document.getElementById("close-cmd")?.addEventListener("click", () => $cmd.close());
  document.querySelectorAll("[data-go]").forEach(b => b.addEventListener("click", () => { state.view = b.getAttribute("data-go"); $cmd.close(); render(); }));
  document.addEventListener("keydown", e => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $cmd.open ? $cmd.close() : $cmd.showModal(); } });

  const p = new URLSearchParams(location.search);
  if (p.get("view") === "discovery") state.view = "discovery";
  if (p.get("theme") === "light") { state.theme = "light"; document.documentElement.setAttribute("data-theme", "light"); document.getElementById("theme-label").textContent = "深色预览"; }
  render();
})();
