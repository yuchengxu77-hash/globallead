// GlobalLead AI V8 — Direction A Prototype Data
// 独立来源标记：Prototype Exploration Fixture (非真实生产客户数据)
window.GL_DEMO_META = {
  sourceBadge: "原型演示数据 · Prototype Fixture",
  tenant: "华东精密制造 · 欧洲开发组",
  user: "lin.chen@demo-tenant.local",
  catalogTotal: "2,764,180",
  confirmedCount: "418,920",
  pendingReviewCount: "142",
  updatedAt: "2026-12-05 18:40 UTC+8"
};

window.GL_LEADS = [
  {
    id: "cmp-de-01",
    name: "Keller Automotive Systems GmbH",
    country: "Germany",
    city: "Stuttgart",
    industry: "Automotive Tier-1",
    mainProducts: ["Seat Frame Assemblies", "High-Strength Stamping", "Chassis Brackets"],
    hsCandidates: [
      { code: "9401.99", scope: "欧盟 CN 2026 · 座椅金属骨架零件候选", source: "产品知识库" },
      { code: "8708.29", scope: "欧盟 CN 2026 · 车身冲压总成候选", source: "海关关联" }
    ],
    tradeSummary: "企业级进口记录 18 笔（近 12 个月 · 德国海关提单）",
    tradeGranularity: "company_record",
    website: "keller-auto-sys.de",
    websiteStatus: "已核验官网",
    governance: {
      identity: { level: "positive", label: "身份已确认", detail: "德国商业登记 HRB 741920 + 官方域名交叉确认" },
      license: { level: "positive", label: "官网采集已授权", detail: "WebsitePermission #WP-2026-884 · Fetch Worker 合规抓取" },
      review: { level: "caution", label: "待人工审核", detail: "入 CRM 前须业务负责人复核采购角色" },
      retention: { level: "positive", label: "证据可引用", detail: "保留至 2027-06-30 · 原文片段有效" }
    },
    evidence: {
      fact: "官网采购页明确列明寻求欧洲及亚洲高强钢座椅骨架冲压件二级供应商（ISO/IATF 16949）。",
      sourceType: "企业官网 · Supplier Portal",
      sourceUrl: "https://keller-auto-sys.de/en/procurement/metal-stamping",
      locator: "section#supplier-requirements > p:nth-of-type(2)",
      fetchedAt: "2026-12-03 14:22 UTC+8",
      retainUntil: "2027-06-30",
      excerpt: "\"We continuously qualify Tier-2 partners for automotive seat frame stamping, laser-welded sub-assemblies, and robotic MIG welding components under IATF 16949.\""
    },
    aiAnalysis: {
      status: "cached",
      model: "DeepSeek-V3",
      costCny: "¥0.04 CNY",
      cached: true,
      analyzedAt: "2026-12-05 16:10 UTC+8",
      summary: "高匹配采购候选：主营乘用车座椅总成，官网公开招募高强钢冲压/焊接二级供应商，且近一年存在亚洲金属件进口记录。建议优先核验采购联系人后转入 CRM。",
      buyerRole: "疑似采购商（需人工确认）"
    },
    favorite: true
  },
  {
    id: "cmp-de-02",
    name: "RheinMetallbau & Stanztechnik AG",
    country: "Germany",
    city: "Düsseldorf",
    industry: "Industrial Metalwork",
    mainProducts: ["Precision Stamping Parts", "Welded Assemblies", "EV Battery Trays"],
    hsCandidates: [
      { code: "8708.29", scope: "欧盟 CN 2026 · 冲压焊接结构件候选", source: "官网主营产品" }
    ],
    tradeSummary: "企业级记录 6 笔（近 12 个月）",
    tradeGranularity: "company_record",
    website: "rhein-stanz.de",
    websiteStatus: "已核验官网",
    governance: {
      identity: { level: "positive", label: "身份已确认", detail: "HRB 88312 + 地址与域名一致" },
      license: { level: "positive", label: "官网采集已授权", detail: "WebsitePermission #WP-2026-901" },
      review: { level: "positive", label: "审核已通过", detail: "2026-12-04 复核通过 · 可转入 CRM" },
      retention: { level: "positive", label: "证据可引用", detail: "保留至 2027-05-15" }
    },
    evidence: {
      fact: "产品目录显示其为欧洲 EV 平台供货，同时外包部分深拉伸冲压模具及辅助支架。",
      sourceType: "企业官网 · About & Sourcing",
      sourceUrl: "https://rhein-stanz.de/en/sourcing",
      locator: "main > article.sourcing-scope > ul > li:nth-child(1)",
      fetchedAt: "2026-12-01 09:15 UTC+8",
      retainUntil: "2027-05-15",
      excerpt: "\"External partner capacity required for progressive die stamping (200T–800T) and secondary bracket welding for European OEM programs.\""
    },
    aiAnalysis: {
      status: "not_run",
      model: "DeepSeek-V3",
      costCny: "未调用",
      cached: false,
      analyzedAt: null,
      summary: "尚未触发付费 AI 深度分析。当前展示全部来自免费数据库规则匹配与已授权官网证据。",
      buyerRole: "待 AI 或人工判定"
    },
    favorite: false
  },
  {
    id: "cmp-mx-03",
    name: "Grupo Industrial Monterrey S.A. de C.V.",
    country: "Mexico",
    city: "Monterrey",
    industry: "Automotive Seating",
    mainProducts: ["Commercial Vehicle Seats", "Tubular Frames", "Recliner Mechanisms"],
    hsCandidates: [
      { code: "9401.20", scope: "北美 HTS 2026 · 机动车辆座椅候选", source: "产品知识库" }
    ],
    tradeSummary: "仅汇总贸易统计（墨西哥 9401 类目 · 非本企业交易）",
    tradeGranularity: "aggregate_only",
    website: "gim-seating.com.mx",
    websiteStatus: "候选域名",
    governance: {
      identity: { level: "caution", label: "身份待核验", detail: "缺少独立税号/注册号，仅命中企业目录" },
      license: { level: "caution", label: "官网未授权", detail: "尚未提交 WebsitePermission 审批" },
      review: { level: "caution", label: "待人工审核", detail: "存在身份与官网许可双重阻断" },
      retention: { level: "caution", label: "仅目录摘要", detail: "无授权官网原文" }
    },
    evidence: {
      fact: "目录主营描述包含商用车座椅管架制造；尚未获取经授权的官网采购声明或企业级提单。",
      sourceType: "企业目录 · Directory Seed",
      sourceUrl: "catalog://mx/gim-monterrey-2026",
      locator: "directory_row#418920",
      fetchedAt: "2026-11-28 11:00 UTC+8",
      retainUntil: "长期（目录索引）",
      excerpt: "Manufacturer of bus & truck seating systems and tubular steel seat frames in Nuevo León, Mexico."
    },
    aiAnalysis: {
      status: "blocked",
      model: "DeepSeek-V3",
      costCny: "已阻断（¥0）",
      cached: false,
      analyzedAt: null,
      summary: "缺少已授权的官网或贸易证据，系统已自动阻断付费 AI 调用以避免无依据推断。",
      buyerRole: "未知"
    },
    favorite: false
  },
  {
    id: "cmp-jp-04",
    name: "Nagoya Precision Seating Co., Ltd.",
    country: "Japan",
    city: "Nagoya",
    industry: "Automotive Components",
    mainProducts: ["Seat Slide Rails", "Press Stamping", "Frame Welding"],
    hsCandidates: [
      { code: "9401.99", scope: "日本 HS 2026 · 座椅金属部件候选", source: "海关关联" }
    ],
    tradeSummary: "企业级进口记录 11 笔（近 12 个月）",
    tradeGranularity: "company_record",
    website: "nagoya-seating.co.jp",
    websiteStatus: "已核验官网",
    governance: {
      identity: { level: "positive", label: "身份已确认", detail: "法人番号已核验 + 官网一致" },
      license: { level: "danger", label: "证据已过期", detail: "官网抓取授权已于 2026-11-30 到期，原文已自动隐藏" },
      review: { level: "caution", label: "待人工审核", detail: "需重新授权采集或仅凭海关记录审核" },
      retention: { level: "danger", label: "原文不可展示", detail: "依据保留策略隐藏正文，保留审计追踪" }
    },
    evidence: {
      fact: "存在 11 笔相关进口贸易记录；原官网文本因保留期到期已自动停止展示，仅保留审计元数据。",
      sourceType: "海关企业记录 + 已过期官网元数据",
      sourceUrl: "https://nagoya-seating.co.jp/products",
      locator: "audit-only (content expired 2026-11-30)",
      fetchedAt: "2026-05-30 10:12 UTC+8",
      retainUntil: "2026-11-30（已到期）",
      excerpt: "[依据保留策略，该官网原文已过期并停止展示。仍可查看已核验的 11 笔企业级贸易审计记录。]"
    },
    aiAnalysis: {
      status: "not_run",
      model: "DeepSeek-V3",
      costCny: "未调用",
      cached: false,
      analyzedAt: null,
      summary: "可基于有效海关记录按需发起 AI 分析。",
      buyerRole: "待人工确认"
    },
    favorite: true
  },
  {
    id: "cmp-us-05",
    name: "Midwest Air & Blower Solutions Inc.",
    country: "United States",
    city: "Chicago",
    industry: "Industrial Machinery",
    mainProducts: ["Regenerative Ring Blowers", "Vacuum Systems", "Air Knife Assemblies"],
    hsCandidates: [
      { code: "8414.59", scope: "美国 HTS 2026 · 漩涡气泵/风机候选", source: "产品知识库" }
    ],
    tradeSummary: "企业级进口记录 24 笔（美国 AMS 提单 · 近 12 个月）",
    tradeGranularity: "company_record",
    website: "midwest-blowers.com",
    websiteStatus: "已核验官网",
    governance: {
      identity: { level: "positive", label: "身份已确认", detail: "Illinois SOS 注册实体 + 官方域名" },
      license: { level: "positive", label: "官网采集已授权", detail: "WebsitePermission #WP-2026-772" },
      review: { level: "positive", label: "审核已通过", detail: "已确认采购商 · 已同步至 CRM" },
      retention: { level: "positive", label: "证据可引用", detail: "保留至 2027-08-01" }
    },
    evidence: {
      fact: "美国 AMS 提单显示近 12 个月 24 次进口侧流式漩涡风机（Side Channel Ring Blower），规格 0.75kW–15kW。",
      sourceType: "企业级提单 + 官网产品页",
      sourceUrl: "https://midwest-blowers.com/oem-distribution",
      locator: "div.oem-program > p.specs",
      fetchedAt: "2026-12-04 20:05 UTC+8",
      retainUntil: "2027-08-01",
      excerpt: "\"Authorized North American distributor & OEM integrator for high-pressure regenerative ring blowers (single & dual stage, 50/60Hz UL/CE).\""
    },
    aiAnalysis: {
      status: "cached",
      model: "DeepSeek-V3",
      costCny: "¥0.03 CNY",
      cached: true,
      analyzedAt: "2026-12-04 20:15 UTC+8",
      summary: "已核验北美风机集成采购商，提单频次稳定（月均 2 票），产品功率段与我司 Ring Blower 高度吻合。",
      buyerRole: "已核验采购商"
    },
    favorite: true
  }
];
