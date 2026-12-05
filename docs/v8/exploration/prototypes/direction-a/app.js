// GlobalLead AI V8 — Direction A: Meridian Studio Interactive App
(function () {
  const state = {
    view: "overview",
    selectedId: window.GL_LEADS[0].id,
    query: "automotive seat frame",
    country: "ALL",
    checkedIds: new Set(["cmp-de-01"]),
    theme: "light"
  };

  const $main = document.getElementById("main-content");
  const $breadcrumb = document.getElementById("breadcrumb");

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
    $breadcrumb.textContent = "发现 / 情报工作台 (Overview)";
    const m = window.GL_DEMO_META;
    const priorityLeads = window.GL_LEADS.slice(0, 4);

    $main.innerHTML = `
      <div class="page-head">
        <div>
          <p class="eyebrow">MERIDIAN INTELLIGENCE WORKBENCH</p>
          <h1>情报工作台</h1>
          <p class="subtitle">围绕“产品需求 → 有据候选 → 人工核验 → CRM”推进今日优先商机。</p>
        </div>
        <div class="head-actions">
          <button class="btn-secondary" id="go-discovery-db">检索全球企业库</button>
          <button class="btn-primary" id="go-discovery-ai">启动 AI 智能获客 →</button>
        </div>
      </div>

      <!-- Quick Product Launch Strip -->
      <section class="launch-strip" aria-label="快速产品检索">
        <div class="launch-input-wrap">
          <span class="launch-label">输入主营产品或 HS 候选</span>
          <input id="quick-product-input" type="text" value="汽车座椅骨架 / Automotive Seat Frame" aria-label="产品关键词" />
        </div>
        <div class="launch-meta">默认免费数据库检索 · AI 深度分析需显式确认</div>
        <button class="btn-primary" id="quick-search-go">立即检索</button>
      </section>

      <!-- KPI Telemetry Row -->
      <section class="kpi-grid" aria-label="核心资产口径">
        <article class="kpi-card">
          <div class="kpi-label">全球企业目录规模</div>
          <div class="kpi-value">${m.catalogTotal}</div>
          <div class="kpi-foot">已去重企业索引 · 更新 ${m.updatedAt}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">身份已确认企业</div>
          <div class="kpi-value">${m.confirmedCount}</div>
          <div class="kpi-foot">含独立注册号 / 官方域名交叉确认</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">待人工核验队列</div>
          <div class="kpi-value accent">${m.pendingReviewCount}</div>
          <div class="kpi-foot">当前租户 · 入 CRM 前须复核证据与许可</div>
        </article>
      </section>

      <!-- Asymmetric 2-Column Executive Grid -->
      <div class="overview-grid">
        <section class="panel">
          <div class="panel-head">
            <div>
              <h2>今日优先核验队列</h2>
              <p class="panel-sub">按采购证据强度与待审核阻断排序 · 点击直接进入证据检视</p>
            </div>
            <button class="link-btn" id="view-all-leads">查看全部候选 →</button>
          </div>

          <div class="queue-list">
            ${priorityLeads.map(l => {
              const blocker = primaryBlocker(l);
              return `
                <article class="queue-row" data-open-lead="${l.id}">
                  <div class="queue-main">
                    <div class="queue-title-line">
                      <strong>${l.name}</strong>
                      <span class="country-tag">${l.country} · ${l.industry}</span>
                    </div>
                    <p class="queue-fact">${l.evidence.fact}</p>
                    <div class="queue-meta">
                      <span>${l.evidence.sourceType}</span>
                      <span>·</span>
                      <span>${l.tradeSummary}</span>
                    </div>
                  </div>
                  <div class="queue-right">
                    ${statusBadge(blocker)}
                    <button class="btn-quiet" data-inspect="${l.id}">检视依据 ›</button>
                  </div>
                </article>
              `;
            }).join("")}
          </div>
        </section>

        <aside class="side-rail">
          <section class="panel">
            <div class="panel-head"><h2>CRM 待跟进任务</h2></div>
            <ul class="task-list">
              <li>
                <div class="task-title">复核 Keller Automotive 采购联系人</div>
                <div class="task-meta">今天 17:00 · 需确认 IATF 16949 报价要求</div>
              </li>
              <li>
                <div class="task-title">向 Midwest Air 发送 Ring Blower 规格书</div>
                <div class="task-meta">明天 10:00 · 已核验采购商（24 笔提单）</div>
              </li>
              <li>
                <div class="task-title">申请 Nagoya Seating 官网重新授权抓取</div>
                <div class="task-meta">原证据已于 11-30 到期 · 保留期已满</div>
              </li>
            </ul>
          </section>

          <section class="panel">
            <div class="panel-head"><h2>DeepSeek 用量与缓存</h2></div>
            <div class="usage-row">
              <span>本月已调用</span>
              <strong class="mono">18 / 200 次</strong>
            </div>
            <div class="usage-bar" aria-hidden="true"><span style="width: 14%"></span></div>
            <div class="usage-stats">
              <div><small>估算成本</small><strong class="mono">¥0.68 CNY</strong></div>
              <div><small>缓存命中</small><strong class="mono">42%</strong></div>
            </div>
            <p class="panel-note">数据库检索与规则匹配均为 ¥0；AI 分析仅在手动勾选并确认后执行。</p>
          </section>
        </aside>
      </div>
    `;
  }

  function renderDiscovery() {
    $breadcrumb.textContent = "发现 / AI 智能获客 (Master-Detail Split View)";
    const filtered = window.GL_LEADS.filter(l => {
      const okCountry = state.country === "ALL" || l.country === state.country;
      return okCountry;
    });
    const active = filtered.find(l => l.id === state.selectedId) || filtered[0] || window.GL_LEADS[0];
    state.selectedId = active.id;

    $main.innerHTML = `
      <div class="page-head">
        <div>
          <p class="eyebrow">AI LEAD DISCOVERY · MASTER-DETAIL INSPECTOR</p>
          <h1>AI 智能获客</h1>
          <p class="subtitle">左表高密度横向比较，右侧实时检视四维合规状态与原始商业证据，零上下文切换。</p>
        </div>
        <div class="head-actions">
          <button class="btn-secondary" type="button">核对本页规则匹配（免费）</button>
          <button class="btn-primary" type="button">DeepSeek 深度分析（已选 ${state.checkedIds.size}/20）</button>
        </div>
      </div>

      <section class="filter-bar" aria-label="检索与筛选">
        <input class="search-box" id="disc-search" type="search" value="${state.query}" aria-label="产品或 HS 候选检索" placeholder="输入产品名称、英文词或 HS Code 候选..." />
        <select class="select-box" id="disc-country" aria-label="按国家筛选">
          <option value="ALL" ${state.country === "ALL" ? "selected" : ""}>全部国家 / 地区</option>
          <option value="Germany" ${state.country === "Germany" ? "selected" : ""}>Germany</option>
          <option value="United States" ${state.country === "United States" ? "selected" : ""}>United States</option>
          <option value="Japan" ${state.country === "Japan" ? "selected" : ""}>Japan</option>
          <option value="Mexico" ${state.country === "Mexico" ? "selected" : ""}>Mexico</option>
        </select>
        <button class="btn-secondary" id="run-search" type="button">检索企业</button>
      </section>

      <div class="discovery-split">
        <section class="table-card" aria-label="企业候选列表">
          <div class="table-toolbar">
            <span>共 <strong>${filtered.length}</strong> 家示例候选（服务端 25 条/页 · 按名称/ID 排序）</span>
            <span>当前页已选 <strong>${state.checkedIds.size}</strong> 家</span>
          </div>
          <table class="data-table">
            <thead>
              <tr>
                <th style="width:36px"><span class="skip-link">选择</span></th>
                <th>企业与地域</th>
                <th>主营产品与 HS 候选</th>
                <th>贸易信号</th>
                <th>首要状态</th>
              </tr>
            </thead>
            <tbody>
              ${filtered.map(l => {
                const blocker = primaryBlocker(l);
                const isSel = l.id === active.id;
                const isChk = state.checkedIds.has(l.id);
                return `
                  <tr class="${isSel ? "selected" : ""}" data-select-row="${l.id}">
                    <td><input type="checkbox" data-check="${l.id}" ${isChk ? "checked" : ""} aria-label="选择 ${l.name}" /></td>
                    <td>
                      <span class="cmp-name">${l.name}</span>
                      <span class="cmp-sub">${l.country} · ${l.city} · ${l.websiteStatus}</span>
                    </td>
                    <td>
                      <div>${l.mainProducts.slice(0, 2).join(" / ")}</div>
                      <div>${l.hsCandidates.map(h => `<span class="hs-chip">${h.code}</span>`).join("")}</div>
                    </td>
                    <td>
                      <div class="cmp-sub" style="color:var(--ink)">${l.tradeGranularity === "company_record" ? "企业级记录" : "仅汇总统计"}</div>
                      <div class="cmp-sub">${l.tradeSummary.split("（")[0]}</div>
                    </td>
                    <td>${statusBadge(blocker)}</td>
                  </tr>
                `;
              }).join("")}
            </tbody>
          </table>
        </section>

        <!-- Signature Element: Live Evidence Dossier Inspector -->
        <aside class="inspector" aria-label="实时证据检视器">
          <div class="inspector-head">
            <p class="eyebrow">LIVE EVIDENCE LEDGER · 唯一标志性元素</p>
            <h2>${active.name}</h2>
            <div class="cmp-sub">${active.country} · ${active.city} · ${active.industry} · <span class="mono">${active.website}</span></div>
          </div>

          <div class="gov-grid" aria-label="四维独立合规状态">
            <div class="gov-cell">
              <small>1. 企业身份</small>
              ${statusBadge(active.governance.identity)}
              <p>${active.governance.identity.detail}</p>
            </div>
            <div class="gov-cell">
              <small>2. 官网采集许可</small>
              ${statusBadge(active.governance.license)}
              <p>${active.governance.license.detail}</p>
            </div>
            <div class="gov-cell">
              <small>3. 人工审核门禁</small>
              ${statusBadge(active.governance.review)}
              <p>${active.governance.review.detail}</p>
            </div>
            <div class="gov-cell">
              <small>4. 证据保留期限</small>
              ${statusBadge(active.governance.retention)}
              <p>${active.governance.retention.detail}</p>
            </div>
          </div>

          <div class="evidence-box">
            <p class="eyebrow" style="margin-bottom:6px">原始可追溯依据 · CompanyEvidence</p>
            <p class="evidence-excerpt">${active.evidence.excerpt}</p>
            <div class="evidence-meta">
              <span><strong>来源：</strong>${active.evidence.sourceType}</span>
              <span><strong>定位：</strong><code class="mono">${active.evidence.locator}</code></span>
              <span><strong>采集 / 保留：</strong>${active.evidence.fetchedAt} → ${active.evidence.retainUntil}</span>
            </div>
          </div>

          <div class="ai-box">
            <div class="ai-head">
              <strong>AI 商业判断（${active.aiAnalysis.model}）</strong>
              <span class="mono">${active.aiAnalysis.costCny}${active.aiAnalysis.cached ? " · 缓存命中" : ""}</span>
            </div>
            <p class="panel-note" style="color:var(--ink);line-height:1.5">${active.aiAnalysis.summary}</p>
          </div>

          <div class="inspector-actions">
            <button class="btn-secondary" type="button">完整企业画像</button>
            <button class="btn-primary" type="button">${active.governance.review.level === "positive" ? "加入 CRM" : "人工复核后入 CRM"}</button>
          </div>
        </aside>
      </div>
    `;
  }

  function render() {
    if (state.view === "overview") renderOverview();
    else renderDiscovery();
    document.querySelectorAll(".nav-item").forEach(el => {
      const isCurrent = el.getAttribute("data-nav") === state.view;
      el.classList.toggle("active", isCurrent);
      if (isCurrent) el.setAttribute("aria-current", "page");
      else el.removeAttribute("aria-current");
    });
    document.querySelectorAll(".seg-btn").forEach(el => {
      const isCurrent = el.getAttribute("data-view") === state.view;
      el.classList.toggle("active", isCurrent);
      el.setAttribute("aria-selected", String(isCurrent));
    });
    bindEvents();
  }

  function bindEvents() {
    document.getElementById("go-discovery-db")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.getElementById("go-discovery-ai")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.getElementById("quick-search-go")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.getElementById("view-all-leads")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.querySelectorAll("[data-open-lead], [data-inspect]").forEach(el => {
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        state.selectedId = el.getAttribute("data-open-lead") || el.getAttribute("data-inspect");
        state.view = "discovery";
        render();
      });
    });
    document.querySelectorAll("[data-select-row]").forEach(tr => {
      tr.addEventListener("click", (e) => {
        if (e.target.tagName === "INPUT") return;
        state.selectedId = tr.getAttribute("data-select-row");
        render();
      });
    });
    document.querySelectorAll("[data-check]").forEach(cb => {
      cb.addEventListener("change", () => {
        const id = cb.getAttribute("data-check");
        if (cb.checked) state.checkedIds.add(id);
        else state.checkedIds.delete(id);
        render();
      });
    });
    document.getElementById("disc-country")?.addEventListener("change", (e) => {
      state.country = e.target.value;
      render();
    });
  }

  document.querySelectorAll("[data-view]").forEach(el => {
    el.addEventListener("click", () => {
      state.view = el.getAttribute("data-view");
      render();
    });
  });

  document.getElementById("toggle-sidebar")?.addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("collapsed");
  });

  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-label").textContent = state.theme === "light" ? "深色预览" : "浅色预览";
  });

  // Allow URL params ?view=discovery&theme=dark for deterministic screenshot capture
  const params = new URLSearchParams(window.location.search);
  if (params.get("view") === "discovery") state.view = "discovery";
  if (params.get("theme") === "dark") {
    state.theme = "dark";
    document.documentElement.setAttribute("data-theme", "dark");
    document.getElementById("theme-label").textContent = "浅色预览";
  }

  render();
})();
