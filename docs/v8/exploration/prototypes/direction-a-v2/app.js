// GlobalLead AI V8 — Direction A (V2): Horizon Glass App
(function () {
  const state = {
    view: "overview",
    selectedId: window.GL_LEADS[0].id,
    checkedIds: new Set(["cmp-de-01"]),
    theme: "light"
  };

  const $main = document.getElementById("main-content");
  const $crumb = document.getElementById("breadcrumb");

  function badge(item) {
    const ico = item.level === "positive" ? "●" : item.level === "caution" ? "▲" : "■";
    return `<span class="badge ${item.level}"><span aria-hidden="true">${ico}</span> ${item.label}</span>`;
  }

  function blocker(l) {
    const g = l.governance;
    for (const k of ["retention", "license", "identity", "review"]) {
      if (g[k].level === "danger") return g[k];
    }
    for (const k of ["identity", "license", "review"]) {
      if (g[k].level === "caution") return g[k];
    }
    return g.review;
  }

  function initials(name) {
    return name.split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase();
  }

  function sparkline(vals, colorVar) {
    const max = Math.max(...vals, 1);
    const pts = vals.map((v, i) => `${(i * 18) + 4},${34 - Math.round((v / max) * 28)}`).join(" ");
    return `<svg class="spark" viewBox="0 0 96 38" aria-hidden="true">
      <polyline fill="none" stroke="var(${colorVar})" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" points="${pts}" />
    </svg>`;
  }

  function renderOverview() {
    $crumb.textContent = "商业发现 / 情报驾驶舱";
    const m = window.GL_DEMO_META;
    $main.innerHTML = `
      <section class="hero-banner">
        <div>
          <p class="eyebrow">HORIZON GLASS · GLOBAL TRADE INTELLIGENCE</p>
          <h1>商业情报驾驶舱</h1>
          <p class="sub">先以 ¥0 免费规则库锁定全球真实采购候选，再按需触发 DeepSeek 深度核验。</p>
        </div>
        <div class="launch-pill">
          <input type="search" value="汽车座椅骨架 / Automotive Seat Frame" aria-label="输入产品或 HS 候选" />
          <button class="btn-primary" id="go-disc" type="button">智能检索 →</button>
        </div>
      </section>

      <section class="bento-kpis" aria-label="核心资产与贸易遥测">
        <article class="kpi">
          <div>
            <div class="kpi-label">全球企业目录索引</div>
            <div class="kpi-num">${m.catalogTotal}</div>
            <div class="kpi-foot">已去重企业 · 25 条/页服务端分页</div>
          </div>
          ${sparkline([18, 22, 24, 29, 35, 42], "--accent")}
        </article>
        <article class="kpi">
          <div>
            <div class="kpi-label">身份已确认企业</div>
            <div class="kpi-num">${m.confirmedCount}</div>
            <div class="kpi-foot">独立注册号 / 官方域名交叉核验</div>
          </div>
          ${sparkline([12, 16, 19, 25, 31, 38], "--positive")}
        </article>
        <article class="kpi">
          <div>
            <div class="kpi-label">DeepSeek 本月成本 / 缓存</div>
            <div class="kpi-num mono">¥0.68</div>
            <div class="kpi-foot">18 次显式调用 · 缓存命中 42%</div>
          </div>
          ${sparkline([30, 26, 22, 18, 14, 12], "--caution")}
        </article>
      </section>

      <div class="bento-main">
        <section class="card">
          <div class="card-head">
            <div>
              <h2>今日优先核验队列</h2>
              <p class="card-sub">点击任意企业直接进入主从分栏实时检视原始依据</p>
            </div>
            <button class="btn-quiet" id="all-leads" type="button">进入全表对比 →</button>
          </div>
          ${window.GL_LEADS.slice(0, 4).map(l => `
            <article class="queue-item" data-open="${l.id}">
              <div class="monogram" aria-hidden="true">${initials(l.name)}</div>
              <div class="q-body">
                <div style="display:flex;justify-content:space-between;gap:8px;align-items:center">
                  <span class="q-title">${l.name}</span>
                  ${badge(blocker(l))}
                </div>
                <div class="q-meta">${l.country} · ${l.industry} · ${l.tradeSummary}</div>
                <p class="q-fact">${l.evidence.fact}</p>
              </div>
            </article>
          `).join("")}
        </section>

        <div style="display:flex;flex-direction:column;gap:16px">
          <section class="card">
            <div class="card-head">
              <div>
                <h2>演示样本区域分布</h2>
                <p class="card-sub">口径：当前 5 家演示候选 · 非全球全库覆盖率</p>
              </div>
            </div>
            <div class="corridor-list">
              <div class="corridor-row"><div class="corridor-top"><span>Germany（德国）</span><strong class="mono">2 家 · 企业级提单</strong></div><div class="bar-track"><div class="bar-fill" style="width:40%"></div></div></div>
              <div class="corridor-row"><div class="corridor-top"><span>United States（美国）</span><strong class="mono">1 家 · 24 笔 AMS</strong></div><div class="bar-track"><div class="bar-fill" style="width:28%;background:var(--positive)"></div></div></div>
              <div class="corridor-row"><div class="corridor-top"><span>Japan（日本）</span><strong class="mono">1 家 · 证据到期</strong></div><div class="bar-track"><div class="bar-fill" style="width:20%;background:var(--danger)"></div></div></div>
              <div class="corridor-row"><div class="corridor-top"><span>Mexico（墨西哥）</span><strong class="mono">1 家 · 仅汇总统计</strong></div><div class="bar-track"><div class="bar-fill" style="width:20%;background:var(--caution)"></div></div></div>
            </div>
          </section>

          <section class="card">
            <div class="card-head"><h2>CRM 待跟进</h2><span class="card-sub">当前租户</span></div>
            <div style="display:flex;flex-direction:column;gap:10px;font-size:13px">
              <div><strong>复核 Keller Automotive 采购联系人</strong><div class="q-meta">今天 17:00 · 入 CRM 前须复核角色</div></div>
              <div><strong>发送 Midwest Air 规格书</strong><div class="q-meta">明天 10:00 · 已核验采购商（24 笔）</div></div>
            </div>
          </section>
        </div>
      </div>
    `;
  }

  function renderDiscovery() {
    $crumb.textContent = "商业发现 / AI 智能获客（Horizon Split Inspector）";
    const active = window.GL_LEADS.find(l => l.id === state.selectedId) || window.GL_LEADS[0];
    $main.innerHTML = `
      <div class="disc-top">
        <div>
          <p class="eyebrow">AI LEAD DISCOVERY · SPATIAL INSPECTOR</p>
          <h1>AI 智能获客</h1>
          <p class="sub">左侧高密度多列比较，右侧实时检视四维合规门禁与 CompanyEvidence 原文。</p>
        </div>
        <div style="display:flex;gap:10px">
          <button class="btn-secondary" type="button">核对本页规则匹配（免费）</button>
          <button class="btn-primary" type="button">DeepSeek 深度分析（${state.checkedIds.size}/20）</button>
        </div>
      </div>

      <section class="filter-strip">
        <input class="search-in" type="search" value="automotive seat frame" aria-label="产品或 HS 候选检索" />
        <button class="btn-secondary" type="button" style="min-height:36px">检索企业</button>
      </section>

      <div class="split-grid">
        <section class="table-box">
          <div class="table-bar">
            <span>共 <strong>${window.GL_LEADS.length}</strong> 家示例候选（服务端 25 条/页）</span>
            <span>当前页已选 <strong>${state.checkedIds.size}</strong> 家</span>
          </div>
          <table>
            <thead>
              <tr>
                <th style="width:34px"></th>
                <th>企业与地域</th>
                <th>主营产品 / HS 候选</th>
                <th>贸易粒度</th>
                <th>首要状态</th>
              </tr>
            </thead>
            <tbody>
              ${window.GL_LEADS.map(l => `
                <tr class="${l.id === active.id ? "selected" : ""}" data-row="${l.id}">
                  <td><input type="checkbox" data-chk="${l.id}" ${state.checkedIds.has(l.id) ? "checked" : ""} aria-label="选择 ${l.name}" /></td>
                  <td>
                    <div style="display:flex;align-items:center;gap:10px">
                      <div class="monogram" style="width:30px;height:30px;font-size:11px">${initials(l.name)}</div>
                      <div><strong>${l.name}</strong><div class="q-meta">${l.country} · ${l.websiteStatus}</div></div>
                    </div>
                  </td>
                  <td>
                    <div>${l.mainProducts[0]}</div>
                    <div>${l.hsCandidates.map(h => `<span class="hs-tag">${h.code}</span>`).join("")}</div>
                  </td>
                  <td>
                    <div style="font-weight:500">${l.tradeGranularity === "company_record" ? "企业级提单" : "仅汇总统计"}</div>
                    <div class="q-meta">${l.tradeSummary.split("（")[0]}</div>
                  </td>
                  <td>${badge(blocker(l))}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </section>

        <aside class="inspector" aria-label="实时证据检视器">
          <p class="eyebrow">LIVE EVIDENCE LEDGER</p>
          <h2 style="font-size:17px">${active.name}</h2>
          <div class="q-meta">${active.country} · ${active.industry} · <span class="mono">${active.website}</span></div>

          <div class="gov-2x2">
            <div class="gov-box"><small>1. 企业身份</small>${badge(active.governance.identity)}<p>${active.governance.identity.detail}</p></div>
            <div class="gov-box"><small>2. 官网许可</small>${badge(active.governance.license)}<p>${active.governance.license.detail}</p></div>
            <div class="gov-box"><small>3. 人工审核</small>${badge(active.governance.review)}<p>${active.governance.review.detail}</p></div>
            <div class="gov-box"><small>4. 保留期限</small>${badge(active.governance.retention)}<p>${active.governance.retention.detail}</p></div>
          </div>

          <div class="ev-card">
            <p class="eyebrow" style="margin-bottom:4px">CompanyEvidence 原文</p>
            <p style="margin:0 0 6px;font-size:12.5px;line-height:1.5">${active.evidence.excerpt}</p>
            <div class="q-meta mono" style="font-size:11px;word-break:break-all">${active.evidence.locator} · ${active.evidence.fetchedAt}</div>
          </div>

          <div class="ai-card">
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:5px">
              <strong>DeepSeek 商业判断</strong>
              <span class="mono">${active.aiAnalysis.costCny}${active.aiAnalysis.cached ? " · 缓存" : ""}</span>
            </div>
            <p style="margin:0;font-size:12.5px;color:var(--secondary)">${active.aiAnalysis.summary}</p>
          </div>

          <div style="display:flex;gap:8px">
            <button class="btn-secondary" type="button" style="flex:1;justify-content:center">完整画像</button>
            <button class="btn-primary" type="button" style="flex:1;justify-content:center">${active.governance.review.level === "positive" ? "加入 CRM" : "人工复核后入 CRM"}</button>
          </div>
        </aside>
      </div>
    `;
  }

  function render() {
    if (state.view === "overview") renderOverview();
    else renderDiscovery();
    document.querySelectorAll(".sb-item").forEach(el => {
      const ok = el.getAttribute("data-nav") === state.view;
      el.classList.toggle("active", ok);
      if (ok) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
    });
    document.querySelectorAll(".seg-btn").forEach(el => {
      const ok = el.getAttribute("data-view") === state.view;
      el.classList.toggle("active", ok);
      el.setAttribute("aria-selected", String(ok));
    });
    bind();
  }

  function bind() {
    document.getElementById("go-disc")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.getElementById("all-leads")?.addEventListener("click", () => { state.view = "discovery"; render(); });
    document.querySelectorAll("[data-open]").forEach(el => el.addEventListener("click", () => { state.selectedId = el.getAttribute("data-open"); state.view = "discovery"; render(); }));
    document.querySelectorAll("[data-row]").forEach(tr => tr.addEventListener("click", e => { if (e.target.tagName === "INPUT") return; state.selectedId = tr.getAttribute("data-row"); render(); }));
    document.querySelectorAll("[data-chk]").forEach(cb => cb.addEventListener("change", () => { const id = cb.getAttribute("data-chk"); cb.checked ? state.checkedIds.add(id) : state.checkedIds.delete(id); render(); }));
  }

  document.querySelectorAll("[data-view]").forEach(el => el.addEventListener("click", () => { state.view = el.getAttribute("data-view"); render(); }));
  document.getElementById("theme-toggle")?.addEventListener("click", () => {
    state.theme = state.theme === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    document.getElementById("theme-label").textContent = state.theme === "light" ? "深色预览" : "浅色预览";
  });

  const palNames = {
    cobalt: "方案1 · 深海钴蓝 Pacific Cobalt",
    indigo: "方案2 · 皇家靛紫 Royal Indigo",
    emerald: "方案3 · 深翠绿 Deep Emerald",
    copper: "方案4 · 石墨琥珀铜 Graphite Copper"
  };

  function setPalette(pal) {
    if (!palNames[pal]) return;
    document.documentElement.setAttribute("data-palette", pal);
    document.querySelectorAll(".pal-dot").forEach(b => b.classList.toggle("active", b.getAttribute("data-pal") === pal));
    const badgeEl = document.querySelector(".tb-badge");
    if (badgeEl) badgeEl.textContent = palNames[pal];
  }

  document.querySelectorAll(".pal-dot").forEach(b => b.addEventListener("click", () => setPalette(b.getAttribute("data-pal"))));

  const p = new URLSearchParams(location.search);
  if (p.get("view") === "discovery") state.view = "discovery";
  if (p.get("theme") === "dark") { state.theme = "dark"; document.documentElement.setAttribute("data-theme", "dark"); document.getElementById("theme-label").textContent = "浅色预览"; }
  if (p.get("palette")) setPalette(p.get("palette"));
  render();
})();
