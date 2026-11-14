import { Badge, Empty, modalityLabels } from "@/components/common";
import { date, dateTime } from "@/lib/utils";
import type { ClinicalEvent, Prescription, Vital } from "@/types/clinical";

export function VitalHistory({ rows }: { rows: Vital[] }) {
  if (!rows.length) return <Empty>Nenhum sinal vital registrado.</Empty>;
  return <div className="table-wrap"><table>
    <thead><tr><th>Registro</th><th>FC (bpm)</th><th>PA (mmHg)</th><th>SpO₂ (%)</th></tr></thead>
    <tbody>{rows.map((row) => <tr key={row.id}>
      <td>{dateTime(row.timestamp)}</td><td>{row.heart_rate}</td><td>{row.systolic}/{row.diastolic}</td><td>{row.spo2}</td>
    </tr>)}</tbody>
  </table></div>;
}

export function PrescriptionHistory({ rows }: { rows: Prescription[] }) {
  if (!rows.length) return <Empty>Nenhuma prescrição registrada.</Empty>;
  return <ul className="activity-list">{rows.map((row) => <li key={row.id}><div>
    <strong>{row.medication}</strong><small>{row.dose} · {row.frequency}</small>
    <small className="block">{date(row.start_date)}{row.end_date ? ` a ${date(row.end_date)}` : " · Sem data de término"}</small>
    {row.changes.length > 0 && <details><summary>Histórico de alterações</summary><pre className="evidence">{JSON.stringify(row.changes, null, 2)}</pre></details>}
  </div></li>)}</ul>;
}

export function EventHistory({ rows }: { rows: ClinicalEvent[] }) {
  if (!rows.length) return <Empty>Nenhum evento registrado.</Empty>;
  return <ul className="activity-list">{rows.map((event) => <li key={event.id}>
    <div className="min-w-0"><strong>{event.event_type}</strong>
      <small>{dateTime(event.timestamp)} · {modalityLabels[event.modality]}{event.source === "demo" ? " · Sintético" : ""}</small>
      {typeof event.evidence.description === "string" && <p className="mt-1 break-words">{event.evidence.description}</p>}
    </div><span className="pushed"><Badge value={event.severity} /></span>
  </li>)}</ul>;
}
