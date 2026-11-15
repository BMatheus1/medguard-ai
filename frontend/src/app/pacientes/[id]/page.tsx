"use client";

import { Timeline } from "@/features/fusion/timeline";
import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Pencil } from "lucide-react";
import { Badge, Empty, Feedback, Heading, modalityLabels, Panel } from "@/components/common";
import { Button } from "@/components/ui/button";
import { FileList } from "@/features/media/files";
import { PatientForm } from "@/features/patients/form";
import { EventHistory, PrescriptionHistory, VitalHistory } from "@/features/patients/history";
import { useApi } from "@/hooks/use-api";
import { date, dateTime } from "@/lib/utils";
import type { PatientDetail } from "@/types/clinical";

export default function PatientPage() {
  const { id } = useParams<{ id: string }>();
  const result = useApi<PatientDetail>(`/patients/${id}`);
  const [editing, setEditing] = useState(false);
  const details = result.data;
  const patient = details?.patient;
  return <div className="stack">
    <Link className="link flex items-center gap-2" href="/pacientes"><ArrowLeft size={16} /> Voltar aos pacientes</Link>
    <Heading title={patient?.name ?? "Paciente"} description={patient ? `${patient.record_code} · Prontuário sintético` : "Prontuário sintético"}
      action={patient && <Button onClick={() => setEditing(!editing)} variant="outline"><Pencil size={15} /> Editar</Button>} />
    <Feedback {...result} />
    {details && patient && <>
      <Panel title={editing ? "Editar paciente" : "Informações do paciente"}>
        {editing ? <PatientForm patient={patient} cancel={() => setEditing(false)} onSaved={() => {
          setEditing(false); result.refresh();
        }} /> : <dl className="kv">
          <div><dt>Identificador</dt><dd>{patient.id}</dd></div>
          <div><dt>Nascimento</dt><dd>{date(patient.birth_date)}</dd></div>
          <div><dt>Sexo</dt><dd>{patient.sex ? { female: "Feminino", male: "Masculino", other: "Outro" }[patient.sex] : "Não informado"}</dd></div>
          <div><dt>Cadastro</dt><dd>{date(patient.created_at)}</dd></div>
          <div><dt>Monitoramento</dt><dd><Badge value={patient.monitoring ? "monitoring" : "inactive"}>{patient.monitoring ? "Ativo" : "Inativo"}</Badge></dd></div>
        </dl>}
      </Panel>
      <div className="detail-grid">
        <Panel title="Linha do tempo"><EventHistory rows={details.events} /></Panel>
        <Panel title="Histórico de análises">
          {details.analyses.length ? <ul className="activity-list">{details.analyses.map((analysis) =>
            <li key={analysis.id}><div><Link className="link" href={analysis.modality === "video" || analysis.modality === "audio"
                ? `/${analysis.modality}?analysis=${analysis.id}`
                : `/anomalias?patient_id=${patient.id}&section=${analysis.modality === "prescription" ? "prescriptions" : analysis.modality === "movement" ? "movements" : "vitals"}`}><strong>{modalityLabels[analysis.modality]}</strong></Link><small>{dateTime(analysis.created_at)}</small></div>
              <span className="pushed"><Badge value={analysis.status} /></span></li>)}</ul> : <Empty>Nenhuma análise registrada.</Empty>}
        </Panel>
        <Panel title="Sinais vitais" action={<Link className="link" href={`/anomalias?patient_id=${id}`}>Consultar</Link>}><VitalHistory rows={details.vitals} /></Panel>
        <Panel title="Prescrições"><PrescriptionHistory rows={details.prescriptions} /></Panel>
        <Panel title="Alertas associados" action={<Link className="link" href={`/alertas?patient_id=${id}`}>Consultar</Link>}>
          {details.alerts.length ? <ul className="activity-list">{details.alerts.map((alert) =>
            <li key={alert.id}><div><strong>{alert.description}</strong><small>{dateTime(alert.created_at)}</small></div>
              <span className="pushed"><Badge value={alert.status} /></span></li>)}</ul> : <Empty>Nenhum alerta associado.</Empty>}
        </Panel>
        <Panel title="Arquivos enviados"><FileList files={details.files} /></Panel>
      </div>
      <Timeline patientId={patient.id} />
    </>}
  </div>;
}
