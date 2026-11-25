"use client";

import { useCopy } from "@/lib/preferences";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";

export function PageHeader({ title, summary, action }:
  { title: string; summary?: string; action?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1><p className="muted">{summary}</p></div>{action}
  </div>;
}

export function Notice({ children }: { children: ReactNode }) {
  return <div className="notice">{children}</div>;
}

export function Pagination({ page, pages, move }: { page: number; pages: number; move: (page: number) => void }) {
  const t = useCopy();
  return <div className="pagination">
    <span aria-live="polite">{t("页码", "Page")} {page} / {pages}</span>
    <Button variant="outline" disabled={page <= 1} onClick={() => move(page - 1)}>{t("上一页", "Previous")}</Button>
    <Button variant="outline" disabled={page >= pages} onClick={() => move(page + 1)}>{t("下一页", "Next")}</Button>
  </div>;
}
