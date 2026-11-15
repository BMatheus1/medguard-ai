"use client";

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Badge, Empty, Feedback, Heading, modalityLabels, Pagination, Panel, severityLabels, statusLabels } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { PatientSelect } from "@/features/patients/select";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import type { Alert, Page } from "@/types/clinical";

const statuses = ["open", "in_review", "resolved"];

function AlertCard({ alert, changed }: { alert: Alert; changed: () => void }) {
  const { key } = useSession();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true); setError("");
    try {
      await api(`/alerts/${alert.id}`, key, { method: "PATCH", body: JSON.stringify({
        status: form.get("status"), note: String(form.get("note")).trim() || null,
      }) });
      changed();
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <article className="alert-card">
    <div className="flex flex-wrap items-center gap-2"><Badge value={alert.severity} /><Badge value={alert.status} />
      <time className="muted">{dateTime(alert.created_at)}</time></div>
    <div><h3 className="font-semibold">{alert.description}</h3>
      <p className="muted">{alert.event.event_type} · {modalityLabels[alert.event.modality]} · {alert.event.source === "demo" ? "Evento sintético" : "Detecção sobre dados demonstrativos"}</p>
      {alert.event.algorithm_version?.startsWith("anomaly-") && <Link className="link mr-3" href={`/anomalias?patient_id=${alert.patient_id}&section=${({vitals:"vitals", prescription:"prescriptions", movement:"movements"} as Record<string,string>)[alert.event.modality]}`}>Ver histórico da anomalia</Link>}
      <Link href={`/pacientes/${alert.patient_id}`} className="link">Ver paciente</Link>
      {alert.event.modality === "video" && alert.event.analysis_id && <Link className="link ml-3"
        href={`/video?analysis=${alert.event.analysis_id}`}>Abrir análise de vídeo</Link>}
      {alert.event.modality === "audio" && alert.event.analysis_id && <Link className="link ml-3"
        href={`/audio?analysis=${alert.event.analysis_id}`}>Abrir análise de áudio</Link>}
      {alert.resolved_at && <p className="muted">Resolvido em {dateTime(alert.resolved_at)}</p>}
    </div>
    <details><summary>Evidências e revisão</summary>
      <pre className="evidence mt-2">{JSON.stringify(alert.event.evidence, null, 2)}</pre>
      {!!alert.notes.length && <ul className="activity-list">{alert.notes.map((note, index) =>
        <li key={note.timestamp + index}><div className="min-w-0"><small>{dateTime(note.timestamp)}</small>
          <p className="break-words">{note.text}</p></div></li>)}</ul>}
      <form onSubmit={save}>
        <label>Status<select name="status" defaultValue={alert.status}>{statuses.map((status) =>
          <option key={status} value={status}>{statusLabels[status]}</option>)}</select></label>
        <label>Observação<textarea name="note" maxLength={1000} rows={2} /></label>
        <Feedback error={error} />
        <div><Button disabled={busy}>{busy ? "Salvando…" : "Salvar revisão"}</Button></div>
      </form>
    </details>
  </article>;
}

function Alerts() {
  const params = useSearchParams();
  const [patient, setPatient] = useState(params.get("patient_id") ?? "");
  const [modality, setModality] = useState(params.get("modality") ?? "");
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const query = new URLSearchParams({ offset: String(offset), limit: "12" });
  if (patient) query.set("patient_id", patient);
  if (modality) query.set("modality", modality);
  if (severity) query.set("severity", severity);
  if (status) query.set("status", status);
  const result = useApi<Page<Alert>>("/alerts?" + query);
  function refresh() { setOffset(0); result.refresh(); }
  return <div className="stack">
    <Heading title="Central de alertas" description="Revise ocorrências sintéticas e registre observações." />
    <Panel title="Filtrar alertas">
      <div className="form-grid">
        <PatientSelect value={patient} onChange={(value) => { setPatient(value); setOffset(0); }} empty="Todos os pacientes" />
        <div className="grid gap-2 content-start">
          <select aria-label="Modalidade" value={modality} onChange={(event) => { setModality(event.target.value); setOffset(0); }}>
            <option value="">Todas as modalidades</option>
            {Object.entries(modalityLabels).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
          <select aria-label="Severidade" value={severity} onChange={(event) => { setSeverity(event.target.value); setOffset(0); }}>
            <option value="">Todas as severidades</option>
            {Object.entries(severityLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
          <select aria-label="Status" value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0); }}>
            <option value="">Todos os status</option>
            {statuses.map((status) => <option key={status} value={status}>{statusLabels[status]}</option>)}
          </select>
        </div>
      </div>
    </Panel>
    <Panel title="Ocorrências">
      <Feedback {...result} />
      {result.data && (result.data.items.length ? result.data.items.map((alert) =>
        <AlertCard key={alert.id} alert={alert} changed={refresh} />) : <Empty>Nenhum alerta encontrado.</Empty>)}
      {result.data && <Pagination {...result.data} change={setOffset} />}
    </Panel>
  </div>;
}

export default function Page() {
  return <Suspense fallback={<Feedback loading />}><Alerts /></Suspense>;
}
