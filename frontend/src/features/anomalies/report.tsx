"use client";

import { useState } from "react";
import { Bar, BarChart, Cell, Line, LineChart, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Empty, Feedback, Pagination, Panel } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import type { Analysis, ClinicalEvent, Page, Vital } from "@/types/clinical";
import type { Section } from "./records";

const modalities = { vitals: "vitals", prescriptions: "prescription", movements: "movement" };
const labels: Record<string, string> = {
  heart_rate: "Frequência cardíaca (bpm)", systolic: "Sistólica (mmHg)",
  diastolic: "Diastólica (mmHg)", spo2: "SpO₂ (%)",
  abrupt_change: "mudança abrupta", multivariate: "perfil multivariado",
  version_comparison: "comparação de versões", individual_gap: "intervalo individual",
  daily_frequency: "frequência diária",
};

type Report = {
  job: Analysis | null;
  report: { available_checks: Record<string, boolean>; version: string; detections: number;
    activity?: { date: string; count: number; partial: boolean }[];
    rules: { vital_limits: Record<string, [number, number]> } } | null;
};

export function AnomalyReport({ patient, section, vitals }: { patient: string; section: Section; vitals: Vital[] }) {
  const { key } = useSession();
  const [offset, setOffset] = useState(0);
  const [metric, setMetric] = useState("heart_rate");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = `/patients/${patient}/anomalies/${modalities[section]}`;
  const status = useApi<Report>(path, 3000);
  const events = useApi<Page<ClinicalEvent>>(path + `/events?limit=15&offset=${offset}`, 4000);
  const job = status.data?.job;
  const report = status.data?.report;
  const limits = report?.rules.vital_limits[metric];
  const anomalyDates = new Set(events.data?.items.filter((event) =>
    event.evidence.variable === metric || event.evidence.rule === "multivariate").map((event) => new Date(event.timestamp).getTime()));
  const points = [...vitals].reverse().map((row) => ({ ...row, time: new Date(row.timestamp).getTime() }));
  const insufficient = Object.entries(report?.available_checks ?? {}).filter(([, ready]) => !ready);
  async function run() {
    setBusy(true); setError("");
    try { await api(path, key, { method: "POST" }); status.refresh(); }
    catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <Panel title="Detecções para revisão técnica" description="Referências demonstrativas aplicadas aos dados do prontuário."
    action={<Button variant="outline" onClick={run} disabled={busy || job?.status === "pending" || job?.status === "processing"}>Executar análise</Button>}>
    <Feedback {...status} />
    <Feedback error={error ?? job?.error ?? undefined} />
    {job && <div className="flex items-center gap-2 mb-3"><Badge value={job.status} /><span>{job.progress}%</span>
      {job.error && <span className="error">{job.error}</span>}</div>}
    {report && <p className="muted mb-3">{report.detections} detecção(ões) na execução · {report.version}</p>}
    {insufficient.length > 0 && <p className="notice">Dados insuficientes para {insufficient.map(([name]) => labels[name]).join(", ")}.</p>}
    {section === "vitals" && points.length > 0 && <div className="stack mb-4">
      <select aria-label="Variável do gráfico" value={metric} onChange={(event) => setMetric(event.target.value)}>
        {Object.keys(labels).slice(0, 4).map((id) => <option key={id} value={id}>{labels[id]}</option>)}
      </select>
      {limits && <p className="muted">Referência demonstrativa {limits[0]}–{limits[1]} · {labels[metric]}</p>}
      <div className="chart-box"><ResponsiveContainer width="100%" height="100%" minWidth={1}>
        <LineChart data={points} accessibilityLayer>
          <XAxis dataKey="time" type="number" domain={["dataMin", "dataMax"]} tickFormatter={(value: number) => dateTime(new Date(value).toISOString())} />
          <YAxis /><Tooltip labelFormatter={(value) => dateTime(new Date(Number(value)).toISOString())} />
          <Line dataKey={metric} name={labels[metric]} stroke="#076378" isAnimationActive={false} />
          {limits?.map((limit) => <ReferenceLine key={limit} y={limit} stroke="#a96616" strokeDasharray="4 4" ifOverflow="extendDomain" />)}
          {points.filter((row) => anomalyDates.has(row.time)).map((row) => <ReferenceDot key={row.id}
            x={row.time} y={row[metric as "heart_rate" | "systolic" | "diastolic" | "spo2"]} r={6} fill="#b94e4a" />)}
        </LineChart>
      </ResponsiveContainer></div>
    </div>}
    {section === "movements" && !!report?.activity?.length && <div className="chart-box">
      <ResponsiveContainer width="100%" height="100%" minWidth={1}>
        <BarChart data={report.activity} accessibilityLayer>
          <XAxis dataKey="date" tickFormatter={(value: string) => value.slice(5)} /><YAxis allowDecimals={false} />
          <Tooltip /><Bar dataKey="count" name="Registros manuais">
            {report.activity.map((day) => <Cell key={day.date} fill={events.data?.items.some((event) =>
              event.timestamp.slice(0, 10) === day.date) ? "#b94e4a" : day.partial ? "#8ab5bd" : "#076378"} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>}
    <Feedback {...events} />
    {events.data && (events.data.items.length ? <ul className="activity-list">{events.data.items.map((event) =>
      <li key={event.id}><div className="min-w-0"><strong>{event.event_type}</strong><small>{dateTime(event.timestamp)}</small>
        {typeof event.evidence.observed === "number" && <p>{event.evidence.observed} {String(event.evidence.unit)}</p>}
        {typeof event.evidence.baseline_hours === "number" && <p>{Number(event.evidence.hours).toFixed(1)} h entre registros · referência individual {event.evidence.baseline_hours.toFixed(1)} h</p>}
        {typeof event.evidence.baseline_count === "number" && <p>{String(event.evidence.count)} registro(s) · referência individual {event.evidence.baseline_count}</p>}
        <details><summary>Evidências</summary><pre className="evidence">{JSON.stringify(event.evidence, null, 2)}</pre></details>
      </div><span className="pushed"><Badge value={event.severity} /></span></li>)}</ul> : <Empty>Nenhuma detecção registrada.</Empty>)}
    {events.data && <Pagination {...events.data} change={setOffset} />}
  </Panel>;
}
