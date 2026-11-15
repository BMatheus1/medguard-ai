import type { ReactNode } from "react";
import { AlertCircle, ArrowLeft, ArrowRight, Inbox, LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn, initials } from "@/lib/utils";

export const severityLabels: Record<string, string> = { info: "Informativo", warning: "Atenção", critical: "Crítico" };
export const statusLabels: Record<string, string> = {
  open: "Aberto", in_review: "Em revisão", resolved: "Resolvido", pending: "Pendente",
  completed: "Concluído", failed: "Falhou", processing: "Processando",
};
export const modalityLabels: Record<string, string> = {
  fusion: "Fusão multimodal", video: "Vídeo", audio: "Áudio", vitals: "Sinais vitais", prescription: "Prescrição", movement: "Movimentação",
};

export function Heading({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{action}</div>;
}

export function Panel({ title, description, action, children, className }: {
  title: string; description?: string; action?: ReactNode; children: ReactNode; className?: string;
}) {
  return <section className={cn("panel", className)}>
    <div className="panel-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</div>
    {children}
  </section>;
}

export function Badge({ value, children }: { value: string; children?: ReactNode }) {
  return <span className={cn("badge", "badge-" + value)}><i />{children ?? severityLabels[value] ?? statusLabels[value] ?? value}</span>;
}

export function Avatar({ name }: { name: string }) {
  return <span aria-hidden="true" className="avatar">{initials(name)}</span>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty"><Inbox size={21} /><span>{children}</span></div>;
}

export function Feedback({ loading, error, refresh }: { loading?: boolean; error?: string; refresh?: () => void }) {
  if (error) return <div className="feedback error" role="alert"><AlertCircle size={19} /><span>{error}</span>
    {refresh && <Button type="button" variant="outline" onClick={refresh}>Tentar novamente</Button>}</div>;
  if (loading) return <div className="feedback" role="status"><LoaderCircle className="spin" size={19} /> Carregando…</div>;
  return null;
}

export function Pagination({ offset, limit, total, change }: {
  offset: number; limit: number; total: number; change: (offset: number) => void;
}) {
  if (total <= limit && offset === 0) return null;
  return <div className="pagination">
    <span>{Math.min(offset + 1, total)}–{Math.min(offset + limit, total)} de {total}</span>
    <Button variant="outline" aria-label="Página anterior" disabled={offset === 0}
      onClick={() => change(Math.max(0, offset - limit))}><ArrowLeft size={16} /></Button>
    <Button variant="outline" aria-label="Próxima página" disabled={offset + limit >= total}
      onClick={() => change(offset + limit)}><ArrowRight size={16} /></Button>
  </div>;
}
