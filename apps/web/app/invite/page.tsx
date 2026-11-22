"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

export default function InvitePage() {
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true); setError("");
    try {
      await api("/organization-invitations/accept", { method: "POST", body: JSON.stringify(Object.fromEntries(new FormData(form))) });
      form.reset();
      setStatus("邀请已接受，请使用受邀邮箱登录。");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "无法接受邀请");
    } finally { setBusy(false); }
  }
  return <main className="login-wrap"><section className="login-panel">
    <h1>接受组织邀请</h1>
    <form className="grid gap-3" onSubmit={accept}>
      <label>受邀邮箱<input className="field" name="email" type="email" required /></label>
      <label>邀请令牌<input className="field" name="token" type="password" minLength={43} maxLength={43} required /></label>
      <label>设置密码<input className="field" name="password" type="password" minLength={12} maxLength={128} required /></label>
      <Button disabled={busy || Boolean(status)}>接受邀请</Button>
      {error && <p role="alert">{error}</p>}
      {status && <p role="status">{status}</p>}
    </form>
    <Link className="underline" href="/login">返回登录</Link>
  </section></main>;
}
