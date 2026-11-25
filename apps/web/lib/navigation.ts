import {
  Building2, ChartNoAxesCombined, ContactRound, Globe2, LayoutDashboard, ListTodo, Mail,
  Network, Package, PanelsTopLeft, Search, Settings, ShieldCheck, Star,
} from "lucide-react";

export const navigation = [
  { key: "dashboard", label: "工作台", en: "Overview", icon: LayoutDashboard },
  { key: "search", label: "AI 智能获客", en: "AI acquisition", icon: Search },
  { key: "companies", label: "全球企业库", en: "Company database", icon: Building2 },
  { key: "scoring", label: "智能客户评分", en: "Lead scoring", icon: Star },
  { key: "crawlers", label: "授权采集", en: "Approved collection", icon: ShieldCheck },
  { key: "templates", label: "采集模板", en: "Extraction templates", icon: PanelsTopLeft },
  { key: "customs", label: "海关数据中心", en: "Customs data", icon: Globe2 },
  { key: "supply-chain", label: "供应链关系图谱", en: "Supply chain", icon: Network },
  { key: "crm", label: "客户关系管理", en: "CRM", icon: ContactRound },
  { key: "products", label: "产品资料", en: "Products", icon: Package },
  { key: "emails", label: "AI 开发信", en: "AI outreach", icon: Mail },
  { key: "usage", label: "用量与成本", en: "Usage and costs", icon: ChartNoAxesCombined },
  { key: "settings", label: "系统设置", en: "Settings", icon: Settings },
  { key: "contacts", label: "联系人管理", en: "Contacts", icon: ContactRound, auxiliary: true },
  { key: "tasks", label: "任务中心", en: "Tasks", icon: ListTodo, auxiliary: true },
] as const;

export type Section = typeof navigation[number]["key"];
