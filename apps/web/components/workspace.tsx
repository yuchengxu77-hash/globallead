"use client";

import { Globe2, LogOut, Menu } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import { api, ApiError, type Profile } from "@/lib/api";
import { navigation } from "@/lib/navigation";
import { Button } from "@/components/ui/button";

const ProfileContext = createContext<Profile | null>(null);
export const useProfile = () => useContext(ProfileContext);

export function Workspace({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loadError, setLoadError] = useState("");
  const [logoutError, setLogoutError] = useState("");
  const [mobileMenu, setMobileMenu] = useState(false);
  const [retry, setRetry] = useState(0);
  const [leaving, setLeaving] = useState(false);
  const active = navigation.find(item => pathname.split("/")[1] === item.key);

  useEffect(() => {
    const controller = new AbortController();
    api<Profile>("/auth/me", { signal: controller.signal }).then(setProfile).catch(error => {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && error.status === 401) router.replace("/login");
      else setLoadError(error.message);
    });
    return () => controller.abort();
  }, [router, retry]);

  async function signOut() {
    setLeaving(true);
    setLogoutError("");
    try {
      await api("/auth/logout", { method: "POST" });
      setProfile(null);
      router.replace("/login");
    } catch {
      setLogoutError("退出失败，请重试。");
      setLeaving(false);
    }
  }

  if (!profile) return <main className="login-wrap">
    <div className="panel" role={loadError ? "alert" : "status"}>
      {loadError || "正在检查登录状态…"}
      {loadError && <Button className="ml-4" onClick={() => { setLoadError(""); setRetry(value => value + 1); }}>重试</Button>}
    </div>
  </main>;

  return <ProfileContext.Provider value={profile}>
    <div className="shell">
      <aside id="workspace-nav" className={"sidebar" + (mobileMenu ? " sidebar-open" : "")}>
        <Link href="/dashboard" className="brand" onClick={() => setMobileMenu(false)}>
          <span className="brand-mark"><Globe2 size={21} /></span>GlobalLead AI
        </Link>
        <nav aria-label="主导航">
          {navigation.map(({ key, label, icon: Icon }) => <Link key={key} href={`/${key}`}
            aria-current={active?.key === key ? "page" : undefined} onClick={() => setMobileMenu(false)}>
            <Icon size={18} aria-hidden />{label}
          </Link>)}
        </nav>
        <div className="organization"><span className="online-dot" />{profile.organization}</div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="flex items-center gap-3">
            <Button className="menu-toggle !px-2.5" variant="outline" aria-label="切换导航"
              aria-controls="workspace-nav" aria-expanded={mobileMenu} onClick={() => setMobileMenu(!mobileMenu)}><Menu size={18} /></Button>
            <span>{active?.label ?? "工作区"}</span>
          </div>
          <div className="account"><span className="avatar" aria-hidden>{profile.email[0].toUpperCase()}</span>
            <span className="account-email">{profile.email}</span>
            <Button variant="ghost" className="!px-2.5" aria-label="退出登录" disabled={leaving} onClick={signOut}><LogOut size={17} /></Button>
          </div>
        </header>
        <main className="content">
          {logoutError && <p className="error mb-4" role="alert">{logoutError}</p>}
          {children}
        </main>
      </div>
    </div>
  </ProfileContext.Provider>;
}
