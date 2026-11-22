import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";

export function PageHeader({ title, summary, action }:
  { title: string; summary: string; action?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1><p className="muted">{summary}</p></div>{action}
  </div>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <div className="notice">{children}</div>;
}

export function Pagination({ page, pages, move }: { page: number; pages: number; move: (page: number) => void }) {
  return <div className="pagination">
    <span aria-live="polite">第 {page} / {pages} 页</span>
    <Button variant="outline" disabled={page <= 1} onClick={() => move(page - 1)}>上一页</Button>
    <Button variant="outline" disabled={page >= pages} onClick={() => move(page + 1)}>下一页</Button>
  </div>;
}
