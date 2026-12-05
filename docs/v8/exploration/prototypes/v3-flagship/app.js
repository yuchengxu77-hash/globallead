// GlobalLead AI V8 — V3 Final Acceptance App (Pacific Cobalt Frozen)
// Dedicated Mobile Cards + Collapsible Batch Panel + Unambiguous 4-Way AI Cost + IME-Safe Shortcuts
(function () {
  const isMobileInit = window.matchMedia("(max-width: 900px)").matches;
  const state = {
    view: "overview",
    expandedId: window.GL_LEADS[0].id,
    query: "automotive seat frame",
    checkedIds: new Set(["cmp-de-01", "cmp-de-02", "cmp-mx-03"]),
    dockExpanded: !isMobileInit,
    theme: "light",
    imeComposing: false,
    chordG: false,
    chordTimer: null
  };

  const $main = document.getElementById("main-content");
  const $dockSlot = document.getElementById("dock-slot");
  const $live = document.getElementById("live-status");
  const $cmd = document.getElementById("cmd-dialog");
  const $aiDlg = document.getElementById("ai-dialog");
  const $mNav = document.getElementById("mobile-nav-dialog");

  function announce(msg) { if ($live) $live.textContent = msg; }

  function badge(item) {
    const ico = item.level === "positive" ? "●" : item.level === "caution" ? "▲" : "■";
    return `<span class="badge ${item.level}"><span aria-hidden="true">${ico}</span> ${item.label}</span>`;
  }

  function primaryBlocker(l) {
    const g = l.governance;
    for (const k of ["retention", "license", "identity", "review"]) if (g[k].level === "danger") return g[k];
    for (const k of ["identity", "license", "review"]) if (g[k].level === "caution") return g[k];
    return g.review;
  }

  function initials(name) {
    return name.split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase();
  }

  function spark(vals, colorVar) {
    const max = Math.max(...vals, 1);
    const pts = vals.map((v, i) => `${(i * 13) + 3},${28 - Math.round((v / max) * 22)}`).join(" ");
    return `<svg class="spark" viewBox="0 0 72 32" aria-hidden="true"><polyline fill="none" stroke="var(${colorVar})" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/></svg>`;
  }

  // Unambiguous 4-Way AI Cost Cell Renderer
  function renderAiCostCell(ai) {
    if (ai.status === "cached") {
      return `
        <div style="font-weight:600;color:var(--positive)">本次复用缓存 ¥0</div>
        <div class="kpi-sub mono">历史分析 ${ai.costCny}</div>
      `;
    }
    if (ai.status === "blocked") {
      return `
        <div style="font-weight:600;color:var(--danger)">已阻断（¥0）</div>
        <div class="kpi-sub">缺已授权证据</div>
      `;
    }
    return `
      <div style="font-weight:500">未调用</div>
      <div class="kpi-sub">新调用以实际返回为准</div>
    `;
  }

  function getSelectionSummary() {
    const selected = window.GL_LEADS.filter(l => state.checkedIds.has(l.id));
    const cached = selected.filter(l => l.aiAnalysis.status === "cached");
    const blocked = selected.filter(l => l.aiAnalysis.status === "blocked");
    const newCalls = selected.filter(l => l.aiAnalysis.status === "not_run");
    return { total: selected.length, cached, blocked, newCalls };
  }

  function renderEvidenceBlocks(l) {
    return `
      <div class="rib-card">
        <h3 class="rib-title">1. 四维独立合规门禁</h3>
        <div style="display:flex;flex-direction:column;gap:8px;font-size:12.5px">
          <div style="display:flex;justify-content:space-between;gap:8px"><span>企业身份</span>${badge(l.governance.identity)}</div>
          <div style="display:flex;justify-content:space-between;gap:8px"><span>官网许可</span>${badge(l.governance.license)}</div>
          <div style="display:flex;justify-content:space-between;gap:8px"><span>人工审核</span>${badge(l.governance.review)}</div>
          <div style="display:flex;justify-content:space-between;gap:8px"><span>保留期限</span>${badge(l.governance.retention)}</div>
        </div>
      </div>
      <div class="rib-card">
        <h3 class="rib-title">2. 原始可追溯证据 · CompanyEvidence</h3>
        <p style="margin:0 0 8px;font-size:12.5px;line-height:1.55;border-left:2.5px solid var(--accent);padding-left:10px">${l.evidence.excerpt}</p>
        <div class="kpi-sub mono" style="word-break:break-all">
          <div>来源：${l.evidence.sourceType}</div>
          <div>定位：${l.evidence.locator}</div>
          <div>时间：${l.evidence.fetchedAt} → ${l.evidence.retainUntil}</div>
        </div>
      </div>
      <div class="rib-card">
        <h3 class="rib-title">3. DeepSeek 商业判断与 CRM 门禁</h3>
        <div style="margin-bottom:8px;font-size:12px">${renderAiCostCell(l.aiAnalysis)}</div>
        <p style="margin:0 0 12px;font-size:12.5px;color:var(--secondary);line-height:1.55">${l.aiAnalysis.summary}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn-secondary" type="button" style="min-height:34px;font-size:12px;flex:1">企业画像</button>
          <button class="btn-primary" type="button" style="min-height:34px;font-size:12px;flex:1">
            ${l.governance.review.level === "positive" ? "加入 CRM" : "人工复核"}
          </button>
        </div>
      </div>
    `;
  }

  function renderOverview() {
    const m = window.GL_DEMO_META;
    if ($dockSlot) $dockSlot.innerHTML = "";
    $main.innerHTML = `<div class="stage-inner">
      <div class="demo-banner" role="note">
        <span class="demo-tag">原型演示数据 · Prototype Fixture</span>
        <span>本页展示为独立演示样例，不代表真实租户生产统计；正式接入后由实时 API 驱动，绝不保留虚构指标。</span>
      </div>

      <section class="hero-shell" aria-label="命令式产品获客入口">
        <p class="eyebrow">GLOBALLEAD AI V8 · PACIFIC COBALT</p>
        <h1>输入您的产品，发现有据可查的全球买家</h1>
        <p>默认 ¥0 免费规则库精准筛选，所有商业判断绑定原始官网定位与企业级提单；DeepSeek 仅在手动勾选并确认后按需触发。</p>
        <div class="omnibox">
          <input id="hero-q" type="search" value="${state.query}" aria-label="输入主营产品或 HS 候选" placeholder="输入产品中英文词、应用场景或 HS 候选…" />
          <span class="badge positive">● ¥0 数据库模式</span>
          <button class="btn-primary" id="hero-go" type="button">开始检索 →</button>
        </div>
        <div class="chip-list">
          <button class="chip" data-chip="Automotive Seat Frame">汽车座椅骨架 · HS 9401.99</button>
          <button class="chip" data-chip="Precision Stamping">汽车冲压件 · HS 8708.29</button>
          <button class="chip" data-chip="Ring Blower">漩涡气泵 Ring Blower · HS 8414.59</button>
        </div>
      </section>

      <section class="kpi-row" aria-label="演示口径资产概览">
        <article class="card kpi-card">
          <div><div class="kpi-label">企业目录索引（演示）</div><div class="kpi-val">${m.catalogTotal}</div><div class="kpi-sub">正式版读取 /catalog/overview</div></div>
          ${spark([16, 20, 23, 27, 33, 40], "--accent")}
        </article>
        <article class="card kpi-card">
          <div><div class="kpi-label">身份已确认（演示）</div><div class="kpi-val">${m.confirmedCount}</div><div class="kpi-sub">注册号 / 官方域名核验</div></div>
          ${spark([11, 15, 19, 24, 30, 36], "--positive")}
        </article>
        <article class="card kpi-card">
          <div><div class="kpi-label">待人工审核（演示）</div><div class="kpi-val" style="color:var(--accent)">${m.pendingReviewCount}</div><div class="kpi-sub">入 CRM 前须人工复核</div></div>
          ${spark([26, 24, 21, 22, 19, 17], "--caution")}
        </article>
        <article class="card kpi-card">
          <div><div class="kpi-label">本月 DeepSeek（演示）</div><div class="kpi-val mono">18 次</div><div class="kpi-sub">历史估算 ¥0.68 · 缓存复用 42%</div></div>
          ${spark([28, 22, 19, 15, 13, 11], "--accent")}
        </article>
      </section>

      <div class="overview-grid">
        <section class="card">
          <div class="sec-head">
            <div><h2>待人工核验与高证据商机</h2><div class="kpi-sub">演示样本 · 点击直接展开行内证据带</div></div>
            <button class="btn-ghost" id="to-discovery" type="button">进入全表对比 →</button>
          </div>
          ${window.GL_LEADS.slice(0, 4).map(l => `
            <article class="q-row" data-open="${l.id}">
              <div class="monogram" aria-hidden="true">${initials(l.name)}</div>
              <div style="flex:1;min-width:0">
                <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap">
                  <strong>${l.name}</strong>${badge(primaryBlocker(l))}
                </div>
                <div class="kpi-sub">${l.country} · ${l.industry} · ${l.tradeSummary}</div>
                <p style="margin:4px 0 0;font-size:13px">${l.evidence.fact}</p>
              </div>
            </article>
          `).join("")}
        </section>

        <aside style="display:flex;flex-direction:column;gap:16px">
          <section class="card">
            <div class="sec-head"><h2>四维证据治理漏斗</h2><span class="kpi-sub">5 家演示样本</span></div>
            <div class="funnel-list">
              <div><div class="f-top"><span>1. 身份已确认</span><strong class="mono">4 / 5</strong></div><div class="f-bar"><span style="width:80%;background:var(--accent)"></span></div></div>
              <div><div class="f-top"><span>2. 官网已授权且有效</span><strong class="mono">3 / 5</strong></div><div class="f-bar"><span style="width:60%;background:var(--positive)"></span></div></div>
              <div><div class="f-top"><span>3. 人工审核已通过</span><strong class="mono">2 / 5</strong></div><div class="f-bar"><span style="width:40%;background:var(--caution)"></span></div></div>
              <div><div class="f-top"><span>4. 已有缓存可复用（¥0）</span><strong class="mono">2 / 5</strong></div><div class="f-bar"><span style="width:40%;background:var(--accent)"></span></div></div>
            </div>
          </section>
          <section class="card">
            <div class="sec-head"><h2>CRM 待跟进（演示）</h2><span class="kpi-sub">/follow-up-tasks</span></div>
            <div style="display:flex;flex-direction:column;gap:10px;font-size:13px">
              <div><strong>复核 Keller Automotive 采购联系人</strong><div class="kpi-sub">今天 17:00 · 须确认采购角色</div></div>
              <div><strong>发送 Midwest Air 规格书</strong><div class="kpi-sub">明天 10:00 · 已核验 24 笔提单</div></div>
            </div>
          </section>
        </aside>
      </div>
    </div>`;
  }

  function renderDiscovery() {
    const sel = getSelectionSummary();

    $main.innerHTML = `<div class="stage-inner">
      <div class="demo-banner" role="note">
        <span class="demo-tag">原型演示数据 · Prototype Fixture</span>
        <span>固定 25 条/页服务端分页契约 · 按名称/ID 排序 · 真实环境调用 /catalog/companies 与 /catalog/match</span>
      </div>

      <div class="disc-head">
        <div>
          <p class="eyebrow">AI LEAD DISCOVERY · FULL-WIDTH TABLE &amp; MOBILE CARDS</p>
          <h1>AI 智能获客</h1>
          <div class="kpi-sub" style="font-size:13.5px;margin-top:4px">桌面端 100% 全宽 7 列横向对比 + 行内三栏证据带；移动端自动切换专用卡片与纵向证据流。</div>
        </div>
        <div class="disc-actions">
          <button class="btn-secondary" id="free-match-btn" type="button">本页规则匹配（¥0）</button>
          <button class="btn-primary" id="open-ai-confirm" type="button" ${sel.total === 0 ? "disabled" : ""}>
            DeepSeek 分析（${sel.total}/20）
          </button>
        </div>
      </div>

      <section class="filter-bar" aria-label="检索与筛选">
        <input class="filter-in" id="disc-q" type="search" value="${state.query}" aria-label="产品或 HS 候选检索" />
        <div class="tok-row">
          <span class="tok">● ¥0 数据库模式</span>
          <span class="tok">25 条/页 · 名称/ID</span>
          <span class="tok">HS 仅作候选</span>
        </div>
        <button class="btn-secondary" id="run-disc-search" type="button" style="min-height:38px">检索企业</button>
      </section>

      <!-- Desktop/Tablet (>=768px): Full-Width 7-Column Power Table -->
      <section class="table-card" aria-label="全宽企业候选对比表">
        <div class="table-bar">
          <span>当前页 <strong>${window.GL_LEADS.length}</strong> 家示例企业 · 点击行展开三栏证据带</span>
          <span>快捷键：<kbd class="mono">⌘K</kbd> 命令 · <kbd class="mono">G O</kbd> 总览 · <kbd class="mono">G D</kbd> 获客</span>
        </div>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th style="width:36px"><span class="sr-only">选择</span></th>
                <th>企业名称与地域</th>
                <th>主营产品</th>
                <th>HS 候选</th>
                <th>贸易粒度</th>
                <th>首要治理状态</th>
                <th>AI 费用与状态</th>
                <th style="text-align:right">证据带</th>
              </tr>
            </thead>
            <tbody>
              ${window.GL_LEADS.map(l => {
                const isExp = l.id === state.expandedId;
                const isChk = state.checkedIds.has(l.id);
                return `
                  <tr class="lead-row ${isExp ? "expanded" : ""}" data-exp="${l.id}">
                    <td><input type="checkbox" data-chk="${l.id}" ${isChk ? "checked" : ""} aria-label="选择 ${l.name}" /></td>
                    <td>
                      <div style="display:flex;align-items:center;gap:10px">
                        <div class="monogram" style="width:30px;height:30px;font-size:11px" aria-hidden="true">${initials(l.name)}</div>
                        <div><strong>${l.name}</strong><div class="kpi-sub">${l.country} · ${l.city} · ${l.websiteStatus}</div></div>
                      </div>
                    </td>
                    <td>${l.mainProducts.slice(0, 2).join(" / ")}</td>
                    <td>${l.hsCandidates.map(h => `<span class="hs-chip">${h.code}</span>`).join("")}</td>
                    <td>
                      <div style="font-weight:500">${l.tradeGranularity === "company_record" ? "企业级提单" : "仅汇总统计"}</div>
                      <div class="kpi-sub">${l.tradeSummary.split("（")[0]}</div>
                    </td>
                    <td>${badge(primaryBlocker(l))}</td>
                    <td style="font-size:12px">${renderAiCostCell(l.aiAnalysis)}</td>
                    <td style="text-align:right">
                      <button class="btn-ghost" type="button" aria-expanded="${isExp}">${isExp ? "收起 ▴" : "展开 ▾"}</button>
                    </td>
                  </tr>
                  ${isExp ? `
                    <tr class="ribbon-row">
                      <td colspan="8">
                        <div class="ribbon" role="region" aria-label="${l.name} 三栏结构化证据带">
                          ${renderEvidenceBlocks(l)}
                        </div>
                      </td>
                    </tr>
                  ` : ""}
                `;
              }).join("")}
            </tbody>
          </table>
        </div>
      </section>

      <!-- Mobile (<768px): Dedicated Company Card List with Vertical Evidence Flow -->
      <section class="mobile-cards" aria-label="移动端企业候选卡片列表">
        ${window.GL_LEADS.map(l => {
          const isExp = l.id === state.expandedId;
          const isChk = state.checkedIds.has(l.id);
          return `
            <article class="m-card ${isExp ? "expanded" : ""}">
              <div class="m-card-top">
                <input type="checkbox" data-chk="${l.id}" ${isChk ? "checked" : ""} aria-label="选择 ${l.name}" style="margin-top:4px" />
                <div style="flex:1;min-width:0">
                  <div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start;flex-wrap:wrap">
                    <strong style="font-size:14px;word-break:break-word">${l.name}</strong>
                    ${badge(primaryBlocker(l))}
                  </div>
                  <div class="kpi-sub" style="margin-top:2px">${l.country} · ${l.city} · ${l.websiteStatus}</div>
                </div>
              </div>
              <div class="m-card-meta">
                <span><strong>主营：</strong>${l.mainProducts.slice(0, 2).join(" / ")}</span>
                <span><strong>贸易：</strong>${l.tradeGranularity === "company_record" ? "企业级提单" : "仅汇总统计"}</span>
              </div>
              <div style="margin-top:6px">${l.hsCandidates.map(h => `<span class="hs-chip">HS ${h.code}</span>`).join("")}</div>
              <div class="m-card-foot">
                <div style="font-size:12px">${renderAiCostCell(l.aiAnalysis)}</div>
                <button class="btn-ghost" data-mexp="${l.id}" type="button" aria-expanded="${isExp}">
                  ${isExp ? "收起证据 ▴" : "查看证据 ▾"}
                </button>
              </div>
              ${isExp ? `<div class="m-evidence" role="region" aria-label="${l.name} 纵向证据流">${renderEvidenceBlocks(l)}</div>` : ""}
            </article>
          `;
        }).join("")}
      </section>
    </div>`;

    // Render Collapsible Batch Action Panel into Dedicated Non-Overlapping #dock-slot
    if ($dockSlot) {
      $dockSlot.innerHTML = sel.total > 0 ? `
        <div class="selection-dock" id="selection-dock" role="region" aria-label="可折叠批量操作面板">
          <div class="dock-summary-row">
            <span class="dock-summary-text">
              <span>已选 <strong class="mono">${sel.total}</strong> 家</span>
              <span class="dock-detail-inline">· 缓存复用 ¥0：${sel.cached.length} · 新调用：${sel.newCalls.length} · 阻断：${sel.blocked.length}</span>
            </span>
            <button class="btn-ghost" id="toggle-dock" type="button" aria-expanded="${state.dockExpanded}">
              ${state.dockExpanded ? "收起 ▾" : "展开操作 ▴"}
            </button>
          </div>
          ${state.dockExpanded ? `
            <div class="dock-actions-row">
              <span class="kpi-sub">缓存复用 ¥0：${sel.cached.length} · 待新调用（以实际返回为准）：${sel.newCalls.length} · 缺证据阻断 ¥0：${sel.blocked.length}</span>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn-secondary" id="dock-match" type="button" style="min-height:34px;font-size:12px">规则匹配（¥0）</button>
                <button class="btn-primary" id="dock-ai" type="button" style="min-height:34px;font-size:12px">确认触发 DeepSeek</button>
              </div>
            </div>
          ` : ""}
        </div>
      ` : "";
    }
  }

  function openAiConfirm() {
    const sel = getSelectionSummary();
    document.getElementById("ai-dialog-body").innerHTML = `
      <p style="margin:0 0 10px;font-size:13px">本次勾选 <strong>${sel.total}</strong> 家企业（单批上限 20 家，严格按当前页具体 ID 提交）：</p>
      <ul style="margin:0 0 12px;padding-left:18px;font-size:13px;line-height:1.7">
        <li><strong>${sel.cached.length} 家（缓存复用）</strong>：本次增量费用 <strong>¥0</strong>（列表另单独标示其历史实际分析费用）。</li>
        <li><strong>${sel.newCalls.length} 家（本次新调用）</strong>：无调用前可靠预估接口，<strong>以接口实际返回的人民币用量与缓存统计为准</strong>。</li>
        <li><strong>${sel.blocked.length} 家（已阻断 · ¥0）</strong>：缺少已授权官网或有效证据，后端自动阻断不计费。</li>
      </ul>
      <p class="kpi-sub" style="margin:0 0 14px">若请求超时，仅查询既有任务/缓存结果，禁止自动重提导致重复计费。</p>
      <div style="display:flex;justify-content:flex-end;gap:8px">
        <button class="btn-secondary" id="ai-cancel" type="button">取消</button>
        <button class="btn-primary" id="ai-submit" type="button">确认提交（原型模拟）</button>
      </div>
    `;
    $aiDlg.showModal();
    document.getElementById("ai-cancel")?.addEventListener("click", () => $aiDlg.close());
    document.getElementById("ai-submit")?.addEventListener("click", () => {
      $aiDlg.close();
      announce("原型演示模式：未发起真实 DeepSeek 付费调用。");
    });
  }

  function render() {
    if (state.view === "overview") renderOverview(); else renderDiscovery();
    document.querySelectorAll(".nav-tab").forEach(el => {
      const ok = el.getAttribute("data-nav") === state.view;
      el.classList.toggle("active", ok);
      if (ok) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
    });
    bind();
  }

  function bind() {
    const heroIn = document.getElementById("hero-q");
    const discIn = document.getElementById("disc-q");
    [heroIn, discIn].forEach(inp => {
      if (!inp) return;
      inp.addEventListener("compositionstart", () => { state.imeComposing = true; });
      inp.addEventListener("compositionend", () => { state.imeComposing = false; });
      inp.addEventListener("keydown", e => {
        if (e.key === "Enter" && !state.imeComposing && !e.isComposing) {
          e.preventDefault();
          state.query = inp.value || state.query;
          state.view = "discovery";
          render();
          announce("已提交产品检索：" + state.query);
        }
      });
    });
    document.getElementById("hero-go")?.addEventListener("click", () => { state.query = heroIn?.value || state.query; state.view = "discovery"; render(); });
    document.getElementById("run-disc-search")?.addEventListener("click", () => { state.query = discIn?.value || state.query; render(); });
    document.getElementById("to-discovery")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.querySelectorAll("[data-chip]").forEach(b => b.addEventListener("click", () => { state.query = b.getAttribute("data-chip"); state.view = "discovery"; render(); }));
    document.querySelectorAll("[data-open]").forEach(r => r.addEventListener("click", () => { state.expandedId = r.getAttribute("data-open"); state.view = "discovery"; render(); }));
    document.querySelectorAll("[data-exp]").forEach(tr => tr.addEventListener("click", e => { if (e.target.tagName === "INPUT") return; const id = tr.getAttribute("data-exp"); state.expandedId = state.expandedId === id ? null : id; render(); }));
    document.querySelectorAll("[data-mexp]").forEach(btn => btn.addEventListener("click", () => { const id = btn.getAttribute("data-mexp"); state.expandedId = state.expandedId === id ? null : id; render(); }));
    document.querySelectorAll("[data-chk]").forEach(cb => cb.addEventListener("change", () => { const id = cb.getAttribute("data-chk"); cb.checked ? state.checkedIds.add(id) : state.checkedIds.delete(id); render(); }));
    document.getElementById("toggle-dock")?.addEventListener("click", () => { state.dockExpanded = !state.dockExpanded; render(); });
    document.getElementById("open-ai-confirm")?.addEventListener("click", openAiConfirm);
    document.getElementById("dock-ai")?.addEventListener("click", openAiConfirm);
  }

  function setTheme(theme) {
    state.theme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-label").textContent = state.theme === "dark" ? "浅色" : "深色";
  }

  document.querySelectorAll(".nav-tab").forEach(b => b.addEventListener("click", () => {
    const n = b.getAttribute("data-nav");
    state.view = (n === "discovery" || n === "catalog") ? "discovery" : "overview";
    render();
  }));
  document.getElementById("theme-toggle")?.addEventListener("click", () => setTheme(state.theme === "light" ? "dark" : "light"));
  document.getElementById("open-cmd")?.addEventListener("click", () => $cmd.showModal());
  document.getElementById("close-cmd")?.addEventListener("click", () => $cmd.close());
  document.getElementById("close-ai")?.addEventListener("click", () => $aiDlg.close());
  document.getElementById("open-mobile-nav")?.addEventListener("click", () => $mNav.showModal());
  document.getElementById("close-mobile-nav")?.addEventListener("click", () => $mNav.close());
  document.querySelectorAll("[data-mnav]").forEach(b => b.addEventListener("click", () => { state.view = b.getAttribute("data-mnav"); $mNav.close(); render(); }));
  document.querySelectorAll("[data-cmd-nav]").forEach(b => b.addEventListener("click", () => { state.view = b.getAttribute("data-cmd-nav"); $cmd.close(); render(); }));
  document.querySelectorAll("[data-cmd-query]").forEach(b => b.addEventListener("click", () => { state.query = b.getAttribute("data-cmd-query"); state.view = "discovery"; $cmd.close(); render(); }));

  document.addEventListener("compositionstart", () => { state.imeComposing = true; });
  document.addEventListener("compositionend", () => { state.imeComposing = false; });

  document.addEventListener("keydown", e => {
    if (state.imeComposing || e.isComposing) return;
    const tag = (e.target && e.target.tagName) || "";
    const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      $cmd.open ? $cmd.close() : $cmd.showModal();
      return;
    }
    if (inInput || $cmd.open || $aiDlg.open || $mNav.open) return;
    const k = e.key.toLowerCase();
    if (k === "g") {
      state.chordG = true; clearTimeout(state.chordTimer);
      state.chordTimer = setTimeout(() => { state.chordG = false; }, 900);
    } else if (state.chordG && k === "o") {
      state.chordG = false; state.view = "overview"; render(); announce("已切换到情报总览");
    } else if (state.chordG && k === "d") {
      state.chordG = false; state.view = "discovery"; render(); announce("已切换到 AI 智能获客");
    }
  });

  const p = new URLSearchParams(location.search);
  if (p.get("view") === "discovery") state.view = "discovery";
  if (p.get("theme") === "dark") setTheme("dark");
  if (p.get("palette") === "indigo") document.documentElement.setAttribute("data-palette", "indigo");
  if (p.get("dock") === "collapsed") state.dockExpanded = false;
  if (p.get("dock") === "expanded") state.dockExpanded = true;
  render();
})();
