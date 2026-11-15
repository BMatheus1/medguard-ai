"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge, Empty, Feedback, modalityLabels, Pagination, Panel, statusLabels } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { PatientSelect } from "@/features/patients/select";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import type { Alert, ClinicalEvent, Page } from "@/types/clinical";

type Item = { id: string; timestamp: string } & ({ kind: "event"; data: ClinicalEvent } |
  { kind: "alert" | "review" | "resolution"; data: Alert & { review_status?: string; review_note?: string } });
type Detail = { occurrence: ClinicalEvent; sources: ClinicalEvent[]; review: Alert | null };

function source(event: ClinicalEvent) {
  if (["video", "audio"].includes(event.modality) && event.analysis_id) {
    return `/${event.modality}?analysis=${event.analysis_id}`;
  }
  const section = event.modality === "prescription" ? "prescriptions" : event.modality === "movement" ? "movements" : "vitals";
  return `/anomalias?patient_id=${event.patient_id}&section=${section}`;
}

function Details({ id }: { id: string }) {
  const result = useApi<Detail>(`/monitoring/occurrences/${id}`, 5000);
  const data = result.data;
  return <div className="stack"><Feedback {...result} />{data && <>
    <p>{String(data.occurrence.evidence.explanation)}</p>
    {data.review && <Link className="link" href={`/alertas?patient_id=${data.occurrence.patient_id}&modality=fusion`}>
      Revisão · {statusLabels[data.review.status]}</Link>}
    <details><summary>Regra, parâmetros e qualidade</summary><pre className="evidence">{JSON.stringify(data.occurrence.evidence, null, 2)}</pre></details>
    <ul className="activity-list">{data.sources.map((event) => <li key={event.id}><div className="min-w-0">
      <strong>{modalityLabels[event.modality]} · {event.event_type}</strong>
      <small>{dateTime(event.timestamp)} · {event.source === "demo" ? "Evento sintético" : "Processamento demonstrativo"} · {event.algorithm_version}</small>
      <p><Link className="link" href={source(event)}>Abrir origem</Link></p>
      <details><summary>Evidências originais</summary><pre className="evidence">{JSON.stringify(event.evidence, null, 2)}</pre></details>
    </div></li>)}</ul>
  </>}</div>;
}

export function Timeline({ patientId }: { patientId?: string }) {
  const [patient, setPatient] = useState(patientId ?? "");
  const [modality, setModality] = useState("");
  const [severity, setSeverity] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [offset, setOffset] = useState(0);
  const [opened, setOpened] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const { key } = useSession();
  const query = new URLSearchParams({ offset: String(offset), limit: "15" });
  if (patient) query.set("patient_id", patient);
  if (modality) query.set("modality", modality);
  if (severity) query.set("severity", severity);
  if (start) query.set("start", start + "T00:00:00Z");
  if (end) query.set("end", end + "T23:59:59.999Z");
  const timeline = useApi<Page<Item>>("/monitoring/timeline?" + query, 5000);
  async function reprocess() {
    setBusy(true);
    try {
      await api(`/monitoring/patients/${patient}/reprocess`, key, { method: "POST" });
      setMessage("Reprocessamento enfileirado.");
    } catch (error) { setMessage(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <Panel title="Linha do tempo integrada" description="Eventos, alertas e revisões · atualização a cada 5 s"
    action={patient && <Button variant="outline" disabled={busy} onClick={reprocess}>Reprocessar</Button>}>
    {message && <p role="status" className="notice">{message}</p>}
    <div className="form-grid mb-4">
      {!patientId && <PatientSelect value={patient} onChange={(value) => { setPatient(value); setOffset(0); }} empty="Todos os pacientes" />}
      <label>Modalidade<select value={modality} onChange={(e) => { setModality(e.target.value); setOffset(0); }}>
        <option value="">Todas</option>
        {Object.entries(modalityLabels).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      </select></label>
      <label>Severidade<select value={severity} onChange={(e) => { setSeverity(e.target.value); setOffset(0); }}>
        <option value="">Todas</option><option value="info">Informativo</option><option value="warning">Atenção</option>
        <option value="critical">Crítico</option><option value="inconclusive">Inconclusivo</option>
      </select></label>
      <label>De (UTC)<input type="date" value={start} onChange={(e) => { setStart(e.target.value); setOffset(0); }} /></label>
      <label>Até (UTC)<input type="date" value={end} onChange={(e) => { setEnd(e.target.value); setOffset(0); }} /></label>
    </div>
    <Feedback {...timeline} />
    {timeline.data?.items.length ? timeline.data.items.map((item) => {
      const alert = item.kind === "event" ? null : item.data;
      const event = item.kind === "event" ? item.data : item.data.event;
      const fusion = event.modality === "fusion";
      const id = `${item.kind}/${item.id}`;
      return <article className="alert-card" key={id}>
        <div className="flex flex-wrap items-center gap-2">
          <Badge value={event.severity}>{fusion && event.evidence.interpretation === "inconclusive" ? "Inconclusivo" : undefined}</Badge>
          <span className="muted">{modalityLabels[event.modality]} · {dateTime(item.timestamp)}</span>
        </div>
        <strong>{item.kind === "review" || item.kind === "resolution" ?
          `Revisão · ${statusLabels[alert?.review_status ?? "resolved"]}` : alert?.description ?? event.event_type}</strong>
        {alert?.review_note && <p>{alert.review_note}</p>}
        <div className="flex items-center flex-wrap gap-3">
          <Link className="link" href={`/pacientes/${event.patient_id}`}>Prontuário</Link>
          {fusion ? <Button variant="outline" aria-expanded={opened === id}
            onClick={() => setOpened(opened === id ? "" : id)}>Evidências da associação</Button>
            : <Link className="link" href={source(event)}>Abrir origem</Link>}
        </div>
        {opened === id && <Details id={event.id} />}
      </article>;
    }) : timeline.data && <Empty>Nenhum registro no período.</Empty>}
    {timeline.data && <Pagination {...timeline.data} change={setOffset} />}
  </Panel>;
}
