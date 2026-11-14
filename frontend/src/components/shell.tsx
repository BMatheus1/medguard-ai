"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, AudioLines, Bell, ChevronRight, CircleHelp, LayoutDashboard, LogOut,
  ScanHeart, Settings, UsersRound, Video } from "lucide-react";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";

const nav = [
  { title: "MONITORAMENTO", items: [
    { href: "/", label: "Visão geral", icon: LayoutDashboard },
    { href: "/pacientes", label: "Pacientes", icon: UsersRound },
    { href: "/alertas", label: "Central de alertas", icon: Bell },
  ] },
  { title: "MÓDULOS", items: [
    { href: "/video", label: "Análise de vídeo", icon: Video },
    { href: "/audio", label: "Análise de áudio", icon: AudioLines },
    { href: "/anomalias", label: "Anomalias clínicas", icon: ScanHeart },
  ] },
  { title: "SISTEMA", items: [
    { href: "/configuracoes", label: "Configurações", icon: Settings },
  ] },
];

export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { signOut } = useSession();
  const active = nav.flatMap((group) => group.items).find(({ href }) =>
    href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(href + "/"));
  return <div className="shell">
    <a className="skip-link" href="#main">Ir para o conteúdo</a>
    <aside className="sidebar">
      <Link href="/" className="brand">
        <span className="brand-icon"><Activity size={23} /></span>
        <span>MedGuard <strong>AI</strong><small>MONITORAMENTO CLÍNICO</small></span>
      </Link>
      <nav aria-label="Navegação principal">
        {nav.map((group) => <div key={group.title} className="nav-group">
          <p>{group.title}</p>
          {group.items.map(({ href, icon: Icon, label }) => <Link key={href} href={href}
            aria-current={active?.href === href ? "page" : undefined}>
            <Icon size={18} strokeWidth={1.8} />{label}
          </Link>)}
        </div>)}
      </nav>
      <div className="sidebar-info"><CircleHelp size={17} /><span><strong>Tech Challenge Fase 4</strong><small>Pós-Tech FIAP · IA para Devs</small></span></div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <div className="crumb"><span>Área de trabalho</span><ChevronRight size={14} /><strong>{active?.label ?? "MedGuard AI"}</strong></div>
        <div className="top-actions">
          <span className="demo-tag"><i /> Ambiente demonstrativo</span>
          <Button variant="ghost" onClick={signOut} title="Encerrar sessão" aria-label="Encerrar sessão"><LogOut size={18} /></Button>
        </div>
      </header>
      <main id="main" className="content">{children}</main>
    </div>
  </div>;
}
