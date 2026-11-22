"use client";

import { Globe2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setError("");
    setBusy(true);
    try {
      await api("/auth/login", { method: "POST", body: JSON.stringify(data) });
      router.replace("/dashboard");
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "登录失败");
      setBusy(false);
    }
  }

  return <main className="login-wrap">
    <div className="login-panel">
      <div className="brand text-slate-900"><span className="brand-mark"><Globe2 size={22} /></span>GlobalLead AI</div>
      <h1>登录工作台</h1>
      <p className="muted">使用组织账号管理海外客户。</p>
      <form className="grid gap-4 mt-7" onSubmit={submit}>
        <label>邮箱<Input name="email" type="email" autoComplete="username" maxLength={254} required /></label>
        <label>密码<Input name="password" type="password" autoComplete="current-password" maxLength={128} required /></label>
        {error && <p role="alert" className="error">{error}</p>}
        <Button type="submit" disabled={busy}>{busy ? "正在登录…" : "登录"}</Button>
      </form>
    </div>
  </main>;
}
