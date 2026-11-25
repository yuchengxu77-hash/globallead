import {
  Building2, ChartNoAxesCombined, ContactRound, LayoutDashboard, ListTodo, Mail, PanelsTopLeft, Search, Settings,
} from "lucide-react";

export const navigation = [
  { key: "dashboard", label: "工作台", icon: LayoutDashboard },
  { key: "search", label: "AI 客户搜索", icon: Search },
  { key: "templates", label: "采集模板", icon: PanelsTopLeft },
  { key: "companies", label: "企业客户库", icon: Building2 },
  { key: "contacts", label: "联系人管理", icon: ContactRound },
  { key: "emails", label: "AI 开发信", icon: Mail },
  { key: "tasks", label: "任务中心", icon: ListTodo },
  { key: "analytics", label: "数据分析", icon: ChartNoAxesCombined },
  { key: "settings", label: "系统设置", icon: Settings },
] as const;

export type Section = typeof navigation[number]["key"];
