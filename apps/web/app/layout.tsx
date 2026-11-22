import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "GlobalLead AI", template: "%s | GlobalLead AI" },
  description: "外贸客户开发工作台",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="zh-CN"><body>{children}</body></html>;
}
