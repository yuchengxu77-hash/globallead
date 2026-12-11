'use client';

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Globe2, Menu, Moon, Search, Sun, User, X } from 'lucide-react';
import { api, type Profile } from '../lib/api';

type AppShellProps = {
  activePage: 'overview' | 'discovery' | 'database' | 'profile' | 'trade' | 'supply-chain' | 'crm';
  profile?: Profile;
  authError?: string;
  dockSlot?: ReactNode;
  children: ReactNode;
};

export default function AppShell({ activePage, profile, authError, dockSlot, children }: AppShellProps) {
  const router = useRouter();
  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [cmdQuery, setCmdQuery] = useState('');
  const [loginBusy, setLoginBusy] = useState(false);
  const [loginError, setLoginError] = useState('');

  const cmdRef = useRef<HTMLDialogElement>(null);
  const mobileNavRef = useRef<HTMLDialogElement>(null);
  const accountRef = useRef<HTMLDialogElement>(null);
  const imeComposing = useRef(false);
  const chordG = useRef(false);
  const chordTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const cur = document.documentElement.getAttribute('data-theme');
    if (cur === 'dark' || cur === 'light') setTheme(cur);
  }, []);

  function toggleTheme() {
    const next = theme === 'light' ? 'dark' : 'light';
    setTheme(next);
    document.documentElement.setAttribute('data-theme', next);
    try {
      localStorage.setItem('gl-v8-theme', next);
    } catch {
      // ignore storage failure
    }
  }

  // Global IME-safe keyboard shortcuts: Cmd+K / Ctrl+K, G -> O, G -> D
  useEffect(() => {
    const onCompStart = () => { imeComposing.current = true; };
    const onCompEnd = () => { imeComposing.current = false; };
    const onKeyDown = (e: KeyboardEvent) => {
      if (imeComposing.current || e.isComposing) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (cmdRef.current?.open) cmdRef.current.close();
        else cmdRef.current?.showModal();
        return;
      }
      const tag = (e.target as HTMLElement | null)?.tagName ?? '';
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) return;
      if (cmdRef.current?.open || mobileNavRef.current?.open || accountRef.current?.open) return;

      const k = e.key.toLowerCase();
      if (k === 'g') {
        chordG.current = true;
        if (chordTimer.current) clearTimeout(chordTimer.current);
        chordTimer.current = setTimeout(() => { chordG.current = false; }, 900);
      } else if (chordG.current && k === 'o') {
        chordG.current = false;
        router.push('/');
      } else if (chordG.current && k === 'd') {
        chordG.current = false;
        router.push('/discovery');
      } else if (chordG.current && k === 'b') {
        chordG.current = false;
        router.push('/database');
      } else if (chordG.current && k === 't') {
        chordG.current = false;
        router.push('/trade');
      } else if (chordG.current && k === 's') {
        chordG.current = false;
        router.push('/supply-chain');
      } else if (chordG.current && k === 'c') {
        chordG.current = false;
        router.push('/crm');
      }
    };
    document.addEventListener('compositionstart', onCompStart);
    document.addEventListener('compositionend', onCompEnd);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('compositionstart', onCompStart);
      document.removeEventListener('compositionend', onCompEnd);
      document.removeEventListener('keydown', onKeyDown);
      if (chordTimer.current) clearTimeout(chordTimer.current);
    };
  }, [router]);

  async function handleLogin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    setLoginBusy(true);
    setLoginError('');
    try {
      await api('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email: data.get('email'), password: data.get('password') }),
      });
      location.reload();
    } catch {
      setLoginError('登录失败，请核对邮箱与密码');
      form.reset();
    } finally {
      setLoginBusy(false);
    }
  }

  async function handleLogout() {
    setLoginBusy(true);
    try {
      await api('/auth/logout', { method: 'POST' });
      for (const k of Object.keys(sessionStorage)) {
        if (k.startsWith('v8-search:')) sessionStorage.removeItem(k);
      }
      location.reload();
    } catch (err) {
      setLoginError((err as Error).message);
      setLoginBusy(false);
    }
  }

  function submitCmdSearch(q: string) {
    cmdRef.current?.close();
    const trimmed = q.trim();
    router.push(trimmed ? `/discovery?q=${encodeURIComponent(trimmed)}` : '/discovery');
  }

  return (
    <>
      <a className="skip-link" href="#main-content">跳至主内容</a>
      <div className="ambient-layer" aria-hidden="true" />

      <div className="app-viewport">
        <header className="glass-dock" role="banner">
          <div className="dock-inner">
            <div className="dock-left">
              <Link href="/" className="brand-lockup">
                <div className="brand-orb" aria-hidden="true"><Globe2 size={17} /></div>
                <div className="brand-text">
                  <strong>GlobalLead AI</strong>
                  <span>Commercial Intelligence</span>
                </div>
              </Link>

              <nav className="top-nav" aria-label="主导航">
                <Link href="/" className={`nav-tab ${activePage === 'overview' ? 'active' : ''}`} aria-current={activePage === 'overview' ? 'page' : undefined}>
                  情报总览
                </Link>
                <Link href="/discovery" className={`nav-tab ${activePage === 'discovery' ? 'active' : ''}`} aria-current={activePage === 'discovery' ? 'page' : undefined}>
                  AI 智能获客
                </Link>
                <Link href="/database" className={`nav-tab ${activePage === 'database' || activePage === 'profile' ? 'active' : ''}`} aria-current={activePage === 'database' ? 'page' : undefined}>
                  企业数据库
                </Link>
                <Link href="/trade" className={`nav-tab ${activePage === 'trade' ? 'active' : ''}`} aria-current={activePage === 'trade' ? 'page' : undefined}>
                  海关情报
                </Link>
                <Link href="/supply-chain" className={`nav-tab ${activePage === 'supply-chain' ? 'active' : ''}`} aria-current={activePage === 'supply-chain' ? 'page' : undefined}>
                  供应链
                </Link>
                <Link href="/crm" className={`nav-tab ${activePage === 'crm' ? 'active' : ''}`} aria-current={activePage === 'crm' ? 'page' : undefined}>
                  CRM
                </Link>
              </nav>
            </div>

            <div className="dock-right">
              <button
                className="cmd-trigger"
                id="open-cmd"
                type="button"
                aria-label="打开全局命令面板"
                onClick={() => cmdRef.current?.showModal()}
              >
                <Search size={14} aria-hidden="true" />
                <span className="cmd-label">检索企业、产品或 HS…</span>
                <kbd>⌘K</kbd>
              </button>

              <button className="icon-pill" id="theme-toggle" type="button" onClick={toggleTheme} aria-label="切换浅色或深色主题">
                {theme === 'light' ? <Moon size={14} aria-hidden="true" /> : <Sun size={14} aria-hidden="true" />}
                <span>{theme === 'light' ? '深色' : '浅色'}</span>
              </button>

              <button className="icon-pill" id="open-account" type="button" onClick={() => accountRef.current?.showModal()} aria-label="账户与组织">
                <User size={14} aria-hidden="true" />
                <span className="cmd-label" style={{ maxWidth: 110 }}>{profile?.organization ?? '登录'}</span>
              </button>

              <button className="menu-btn" id="open-mobile-nav" type="button" aria-label="打开导航菜单" onClick={() => mobileNavRef.current?.showModal()}>
                <Menu size={18} aria-hidden="true" />
              </button>
            </div>
          </div>
        </header>

        <main id="main-content" className="v3-stage" tabIndex={-1}>
          <div className="stage-inner">
            {authError && (
              <div className="alert-bar" role="alert">
                <span>{authError}</span>
                <div style={{ display: 'flex', gap: 8 }}>
                  <button className="btn-primary" type="button" style={{ minHeight: 32 }} onClick={() => accountRef.current?.showModal()}>
                    登录账户
                  </button>
                  <button className="btn-secondary" type="button" style={{ minHeight: 32 }} onClick={() => location.reload()}>
                    刷新
                  </button>
                </div>
              </div>
            )}
            {children}
          </div>
        </main>

        <div id="dock-slot" className="dock-slot" aria-live="polite">
          {dockSlot}
        </div>
      </div>

      {/* Global Command Palette (Cmd+K / Ctrl+K) */}
      <dialog ref={cmdRef} id="cmd-dialog" className="v3-dialog" aria-label="全局命令面板">
        <div className="dlg-head">
          <input
            type="search"
            value={cmdQuery}
            onChange={e => setCmdQuery(e.target.value)}
            onCompositionStart={() => { imeComposing.current = true; }}
            onCompositionEnd={() => { imeComposing.current = false; }}
            onKeyDown={e => {
              if (e.key === 'Enter' && !imeComposing.current && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submitCmdSearch(cmdQuery);
              }
            }}
            placeholder="输入产品词、HS 候选并按回车检索…"
            aria-label="命令检索"
          />
          <button className="kbd-close" type="button" onClick={() => cmdRef.current?.close()}>Esc</button>
        </div>
        <div className="dlg-body">
          <div className="dlg-label">快速跳转</div>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/'); }}>
            <span>情报总览</span><kbd>G O</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/discovery'); }}>
            <span>AI 智能获客</span><kbd>G D</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/database'); }}>
            <span>企业数据库中心</span><kbd>G B</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/trade'); }}>
            <span>海关数据中心</span><kbd>G T</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/supply-chain'); }}>
            <span>供应链关系分析</span><kbd>G S</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { cmdRef.current?.close(); router.push('/crm'); }}>
            <span>CRM 客户管理中心</span><kbd>G C</kbd>
          </button>
          {cmdQuery.trim() && (
            <button className="cmd-row" type="button" onClick={() => submitCmdSearch(cmdQuery)}>
              <span>检索产品：{cmdQuery.trim()}</span><kbd>Enter</kbd>
            </button>
          )}
        </div>
      </dialog>

      {/* Mobile Navigation Drawer */}
      <dialog ref={mobileNavRef} id="mobile-nav-dialog" className="v3-dialog" aria-label="导航菜单">
        <div className="dlg-head">
          <strong style={{ fontSize: 15 }}>导航</strong>
          <button className="kbd-close" type="button" onClick={() => mobileNavRef.current?.close()} aria-label="关闭"><X size={14} /></button>
        </div>
        <div className="dlg-body" style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/'); }}>
            <span>情报总览</span><kbd>G O</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/discovery'); }}>
            <span>AI 智能获客</span><kbd>G D</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/database'); }}>
            <span>企业数据库中心</span><kbd>G B</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/trade'); }}>
            <span>海关数据中心</span><kbd>G T</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/supply-chain'); }}>
            <span>供应链关系分析</span><kbd>G S</kbd>
          </button>
          <button className="cmd-row" type="button" onClick={() => { mobileNavRef.current?.close(); router.push('/crm'); }}>
            <span>CRM 客户管理中心</span><kbd>G C</kbd>
          </button>
        </div>
      </dialog>

      {/* Account Dialog */}
      <dialog ref={accountRef} id="account-dialog" className="v3-dialog" aria-label="账户与组织">
        <div className="dlg-head">
          <strong style={{ fontSize: 15 }}>{profile ? '当前账户' : '登录 GlobalLead AI'}</strong>
          <button className="kbd-close" type="button" onClick={() => accountRef.current?.close()} aria-label="关闭"><X size={14} /></button>
        </div>
        <div className="dlg-body">
          {profile ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div><strong>{profile.email}</strong></div>
              <div className="kpi-sub">{profile.organization} · {profile.role}</div>
              {loginError && <div className="badge danger" role="alert">{loginError}</div>}
              <button className="btn-secondary" type="button" disabled={loginBusy} onClick={handleLogout}>
                {loginBusy ? '正在退出…' : '退出登录'}
              </button>
            </div>
          ) : (
            <form onSubmit={handleLogin} className="login-form">
              <label>
                邮箱
                <input className="filter-in" type="email" name="email" autoComplete="username" required />
              </label>
              <label>
                密码
                <input className="filter-in" type="password" name="password" autoComplete="current-password" required />
              </label>
              {loginError && <div className="badge danger" role="alert">{loginError}</div>}
              <button className="btn-primary" type="submit" disabled={loginBusy}>
                {loginBusy ? '登录中…' : '登录'}
              </button>
            </form>
          )}
        </div>
      </dialog>
    </>
  );
}
