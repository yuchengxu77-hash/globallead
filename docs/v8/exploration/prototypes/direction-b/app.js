// GlobalLead AI V8 — Direction B: Atlas Command Interactive App
(function () {
  const state = {
    view: "overview",
    expandedId: window.GL_LEADS[0].id,
    query: "automotive seat frame",
    checkedIds: new Set(["cmp-de-01", "cmp-us-05"]),
    theme: "light"
  };

  const $main = document.getElementById("main-content");
  const $cmd = document.getElementById("cmd-dialog");

  function statusBadge(item) {
    const icon = item.level === "positive" ? "●" : item.level === "caution" ? "▲" : "■";
    return `<span class="badge ${item.level}"><span aria-hidden="true">${icon}</span> ${item.label}</span>`;
  }

  function primaryBlocker(lead) {
    const g = lead.governance;
    if (g.retention.level === "danger") return g.retention;
    if (g.license.level === "danger") return g.license;
    if (g.identity.level === "caution") return g.identity;
    if (g.license.level === "caution") return g.license;
    if (g.review.level === "caution") return g.review;
    return g.review;
  }

  function renderOverview() {
    const m = window.GL_DEMO_META;
    $main.innerHTML = `
      <section class="command-hero" aria-label="产品智能获客入口">
        <p class="eyebrow">ATLAS COMMAND · GLOBAL B2B INTELLIGENCE</p>
        <h1>输入您的产品，发现有据可查的全球买家</h1>
        <p>在 276 万级企业数据库、数百万条历史贸易记录与已授权官网证据中，先以 ¥0 规则精准筛选，再按需触发 DeepSeek 深度分析。</p>
        <div class="hero-search-shell">
          <input id="hero-query" type="search" value="${state.query}" aria-label="输入主营产品或 HS 候选" placeholder="输入产品中英文名称、应用场景或 HS Code 候选…" />
          <span class="hero-mode-pill">● 免费数据库模式</span>
          <button class="btn-primary" id="hero-go" type="button">开始检索 →</button>
        </div>
        <div class="prompt-chips">
          <button class="prompt-chip" data-chip="Automotive Seat Frame">汽车座椅骨架 · HS 9401.99</button>
          <button class="prompt-chip" data-chip="Precision Stamping">汽车冲压件 · HS 8708.29</button>
          <button class="prompt-chip" data-chip="Ring Blower">漩涡气泵 Ring Blower · HS 8414.59</button>
        </div>
      </section>

      <section class="telemetry-ribbon" aria-label="租户与全局资产口径">
        <div class="tel-cell">
          <div class="tel-label">全球企业库索引</div>
          <div class="tel-val">${m.catalogTotal}</div>
          <div class="tel-sub">已去重目录 · 非全部已核验</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">身份已确认企业</div>
          <div class="tel-val">${m.confirmedCount}</div>
          <div class="tel-sub">含独立注册号 / 官方域名</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">待人工审核队列</div>
          <div class="tel-val" style="color:var(--accent)">${m.pendingReviewCount}</div>
          <div class="tel-sub">入 CRM 前须业务负责人复核</div>
        </div>
        <div class="tel-cell">
          <div class="tel-label">本月 DeepSeek 用量</div>
          <div class="tel-val mono">¥0.68</div>
          <div class="tel-sub">18 次调用 · 缓存命中 42%</div>
        </div>
      </section>

      <div class="deck-grid">
        <section class="sheet">
          <div class="sheet-head">
            <h2>待人工核验与高证据商机</h2>
            <button class="btn-ghost" id="deck-all" type="button">进入全宽对比表 →</button>
          </div>
          ${window.GL_LEADS.slice(0, 4).map(l => `
            <article class="editorial-row" data-open-id="${l.id}">
              <div>
                <strong>${l.name}</strong>
                <span class="sheet-sub" style="margin-left:8px">${l.country} · ${l.industry}</span>
                <p>${l.evidence.fact}</p>
                <div class="editorial-meta">
                  <span>${l.evidence.sourceType}</span>
                  <span>·</span>
                  <span>${l.tradeSummary}</span>
                </div>
              </div>
              <div style="display:flex;flex-direction:column;align-items:flex-end;gap:8px">
                ${statusBadge(primaryBlocker(l))}
                <span class="sheet-sub">展开证据带 ›</span>
              </div>
            </article>
          `).join("")}
        </section>

        <aside class="sheet">
          <div class="sheet-head">
            <h2>CRM 跟进与合规提醒</h2>
            <span class="sheet-sub">当前租户</span>
          </div>
          <div class="editorial-row" style="grid-template-columns:1fr">
            <div>
              <strong>复核 Keller Automotive 采购联系人</strong>
              <p class="sheet-sub">今天 17:00 · 官网已授权抓取，入 CRM 前须确认采购角色</p>
            </div>
          </div>
          <div class="editorial-row" style="grid-template-columns:1fr">
            <div>
              <strong>Midwest Air &amp; Blower 已同步 CRM</strong>
              <p class="sheet-sub">24 笔美国 AMS 企业级进口提单 · DeepSeek 缓存已命中</p>
            </div>
          </div>
          <div class="editorial-row" style="grid-template-columns:1fr">
            <div>
              <strong>Nagoya Seating 官网证据已到期</strong>
              <p class="sheet-sub">2026-11-30 过期，原文已按保留策略隐藏，可重新发起授权</p>
            </div>
          </div>
        </aside>
      </div>
    `;
  }

  function renderDiscovery() {
    $main.innerHTML = `
      <div class="disc-header">
        <div>
          <p class="eyebrow">FULL-WIDTH POWER TABLE · INLINE EVIDENCE RIBBON</p>
          <h1>AI 智能获客</h1>
          <p>释放 100% 视口宽度用于 7 列横向对比；点击任意企业行即在行内展开三栏结构化证据带。</p>
        </div>
        <div style="display:flex;gap:10px">
          <button class="btn-secondary" type="button">本页规则匹配（免费）</button>
          <button class="btn-primary" type="button">DeepSeek 深度分析（${state.checkedIds.size}/20）</button>
        </div>
      </div>

      <section class="token-bar" aria-label="检索与筛选标签">
        <input class="token-input" id="b-search" type="search" value="${state.query}" aria-label="产品或 HS 候选" />
        <span class="filter-token">模式：免费数据库检索</span>
        <span class="filter-token">排序：名称 / ID（服务端）</span>
        <span class="filter-token">HS 仅作候选提示</span>
        <button class="btn-secondary" type="button" style="min-height:36px">检索企业</button>
      </section>

      <section class="power-table-wrap" aria-label="全宽企业候选对比表">
        <div class="power-toolbar">
          <span>当前页 <strong>${window.GL_LEADS.length}</strong> 家示例企业（服务端 25 条/页）· 点击行展开或收起证据带</span>
          <span>当前页已选 <strong>${state.checkedIds.size}</strong> 家</span>
        </div>
        <table class="power-table">
          <thead>
            <tr>
              <th style="width:38px"><span class="skip-link">选择</span></th>
              <th>企业名称与地域</th>
              <th>主营产品</th>
              <th>HS 候选</th>
              <th>贸易粒度与信号</th>
              <th>首要治理状态</th>
              <th>AI 成本 / 缓存</th>
              <th style="text-align:right">证据带</th>
            </tr>
          </thead>
          <tbody>
            ${window.GL_LEADS.map(l => {
              const isExp = l.id === state.expandedId;
              const isChk = state.checkedIds.has(l.id);
              const blocker = primaryBlocker(l);
              return `
                <tr class="lead-row ${isExp ? "expanded" : ""}" data-expand="${l.id}">
                  <td><input type="checkbox" data-chk="${l.id}" ${isChk ? "checked" : ""} aria-label="选择 ${l.name}" /></td>
                  <td>
                    <strong>${l.name}</strong>
                    <div class="sheet-sub">${l.country} · ${l.city} · ${l.websiteStatus}</div>
                  </td>
                  <td>${l.mainProducts.slice(0, 2).join(" / ")}</td>
                  <td>${l.hsCandidates.map(h => `<span class="hs-pill">${h.code}</span>`).join("")}</td>
                  <td>
                    <div style="font-weight:500">${l.tradeGranularity === "company_record" ? "企业级提单" : "仅汇总统计"}</div>
                    <div class="sheet-sub">${l.tradeSummary.split("（")[0]}</div>
                  </td>
                  <td>${statusBadge(blocker)}</td>
                  <td class="mono" style="font-size:12px">${l.aiAnalysis.costCny}${l.aiAnalysis.cached ? " · 缓存" : ""}</td>
                  <td style="text-align:right"><button class="btn-ghost" type="button" aria-expanded="${isExp}">${isExp ? "收起 ▴" : "展开 ▾"}</button></td>
                </tr>
                ${isExp ? `
                  <tr class="ribbon-row">
                    <td colspan="8">
                      <div class="evidence-ribbon" role="region" aria-label="${l.name} 结构化证据带">
                        <div class="ribbon-col">
                          <h3 class="ribbon-title">1. 四维独立合规门禁</h3>
                          <div class="gov-list">
                            <div class="gov-item"><span>企业身份</span>${statusBadge(l.governance.identity)}</div>
                            <div class="gov-item"><span>官网许可</span>${statusBadge(l.governance.license)}</div>
                            <div class="gov-item"><span>人工审核</span>${statusBadge(l.governance.review)}</div>
                            <div class="gov-item"><span>保留期限</span>${statusBadge(l.governance.retention)}</div>
                          </div>
                        </div>
                        <div class="ribbon-col">
                          <h3 class="ribbon-title">2. 原始可追溯证据 · CompanyEvidence</h3>
                          <p class="excerpt-quote">${l.evidence.excerpt}</p>
                          <div class="locator-meta">
                            <span><strong>来源：</strong>${l.evidence.sourceType}</span>
                            <span><strong>定位：</strong><code class="mono">${l.evidence.locator}</code></span>
                            <span><strong>时间：</strong>${l.evidence.fetchedAt} · 保留至 ${l.evidence.retainUntil}</span>
                          </div>
                        </div>
                        <div class="ribbon-col">
                          <h3 class="ribbon-title">3. DeepSeek 分析与 CRM 门禁</h3>
                          <p style="margin:0 0 12px;font-size:12.5px;line-height:1.55">${l.aiAnalysis.summary}</p>
                          <div style="display:flex;gap:8px">
                            <button class="btn-secondary" type="button" style="min-height:34px;font-size:12.5px">企业画像</button>
                            <button class="btn-primary" type="button" style="min-height:34px;font-size:12.5px">${l.governance.review.level === "positive" ? "加入 CRM" : "人工复核"}</button>
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                ` : ""}
              `;
            }).join("")}
          </tbody>
        </table>
      </section>
    `;
  }

  function render() {
    if (state.view === "overview") renderOverview();
    else renderDiscovery();
    document.querySelectorAll(".top-tab").forEach(el => {
      const isCurrent = (state.view === "overview" && el.textContent.includes("总览")) ||
        (state.view === "discovery" && el.textContent.includes("获客"));
      el.classList.toggle("active", isCurrent);
      if (isCurrent) el.setAttribute("aria-current", "page");
      else el.removeAttribute("aria-current");
    });
    bindEvents();
  }

  function bindEvents() {
    document.getElementById("hero-go")?.addEventListener("click", () => {
      state.query = document.getElementById("hero-query").value || state.query;
      state.view = "discovery";
      render();
    });
    document.querySelectorAll("[data-chip]").forEach(btn => {
      btn.addEventListener("click", () => {
        state.query = btn.getAttribute("data-chip");
        state.view = "discovery";
        render();
      });
    });
    document.getElementById("deck-all")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.querySelectorAll("[data-open-id]").forEach(row => {
      row.addEventListener("click", () => {
        state.expandedId = row.getAttribute("data-open-id");
        state.view = "discovery";
        render();
      });
    });
    document.querySelectorAll("[data-expand]").forEach(tr => {
      tr.addEventListener("click", (e) => {
        if (e.target.tagName === "INPUT") return;
        const id = tr.getAttribute("data-expand");
        state.expandedId = state.expandedId === id ? null : id;
        render();
      });
    });
    document.querySelectorAll("[data-chk]").forEach(cb => {
      cb.addEventListener("change", () => {
        const id = cb.getAttribute("data-chk");
        if (cb.checked) state.checkedIds.add(id);
        else state.checkedIds.delete(id);
        render();
      });
    });
  }

  document.querySelectorAll(".top-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      state.view = btn.getAttribute("data-view");
      render();
    });
  });

  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-label").textContent = state.theme === "light" ? "深色预览" : "浅色预览";
  });

  document.getElementById("open-cmd")?.addEventListener("click", () => $cmd.showModal());
  document.getElementById("close-cmd")?.addEventListener("click", () => $cmd.close());
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      $cmd.open ? $cmd.close() : $cmd.showModal();
    }
  });
  document.querySelectorAll("[data-cmd-view]").forEach(b => {
    b.addEventListener("click", () => { state.view = b.getAttribute("data-cmd-view"); $cmd.close(); render(); });
  });
  document.querySelectorAll("[data-cmd-query]").forEach(b => {
    b.addEventListener("click", () => { state.query = b.getAttribute("data-cmd-query"); state.view = "discovery"; $cmd.close(); render(); });
  });

  const params = new URLSearchParams(window.location.search);
  if (params.get("view") === "discovery") state.view = "discovery";
  if (params.get("theme") === "dark") {
    state.theme = "dark";
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("theme-label").textContent = "浅色预览";
  }

  render();
})();
