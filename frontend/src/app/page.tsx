"use client";

import { Timeline } from "@/features/fusion/timeline";
import Link from "next/link";
import { Activity, ArrowUpRight, Bell, ClipboardCheck, HeartPulse, Plus, ShieldCheck, UsersRound } from "lucide-react";
import { Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Avatar, Badge, Empty, Feedback, Heading, modalityLabels, Panel, severityLabels } from "@/components/common";
import { VitalsChart } from "@/components/vitals-chart";
import { Button } from "@/components/ui/button";
import { useApi } from "@/hooks/use-api";
import { dateTime } from "@/lib/utils";
import type { Summary } from "@/types/clinical";

const severities = [{ key: "critical", fill: "#b94e4a" }, { key: "warning", fill: "#c7882f" },
  { key: "info", fill: "#387fa5" }];

export default function Home() {
  const result = useApi<Summary>("/dashboard/summary");
  const summary = result.data;
  const stats = summary && [
    { label: "Pacientes cadastrados", value: summary.total_patients, caption: "Registros no ambiente", icon: UsersRound, tone: "" },
    { label: "Em monitoramento", value: summary.monitored_patients, caption: "Pacientes acompanhados", icon: HeartPulse, tone: "green" },
    { label: "Alertas ativos", value: summary.active_alerts, caption: "Abertos ou em revisão", icon: Bell, tone: "amber" },
    { label: "Análises concluídas", value: summary.completed_analyses, caption: `${summary.total_uploads} arquivo(s) recebido(s)`, icon: ClipboardCheck, tone: "blue" },
  ];
  return <>
    <Heading title="Visão geral" description="Acompanhe pacientes, sinais vitais e alertas em um só lugar."
      action={<Button asChild><Link href="/pacientes?novo=1"><Plus size={17} /> Novo paciente</Link></Button>} />
    <p className="notice"><ShieldCheck size={17} /> Dados sintéticos para fins acadêmicos. Resultados para revisão técnica.</p>
    <Feedback {...result} />
    {summary && stats && <>
      <div className="stats">{stats.map(({ label, value, caption, icon: Icon, tone }) =>
        <section className="stat" key={label}><div className="stat-top"><h2>{label}</h2>
          <span className={"stat-icon " + tone}><Icon size={18} /></span></div>
          <strong>{value}</strong><small>{caption}</small>
        </section>)}</div>
      <div className="dashboard-grid">
        <Panel title="Evolução dos sinais vitais" description="Médias diárias dos registros sintéticos · últimos 14 dias">
          <VitalsChart points={summary.vitals} />
        </Panel>
        <Panel title="Alertas por severidade" description="Ocorrências ativas no ambiente">
          {summary.active_alerts ? <div className="donut-box">
            <ResponsiveContainer width="100%" height="100%" minWidth={1} initialDimension={{ width: 1, height: 155 }}>
              <PieChart accessibilityLayer>
                <Pie data={severities.map(({ key, fill }) => ({
                  name: severityLabels[key], value: summary.alert_distribution[key] ?? 0, fill,
                }))} dataKey="value" innerRadius="65%" outerRadius="93%" paddingAngle={4} isAnimationActive={false} />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-total"><strong>{summary.active_alerts}</strong>ativos</div>
          </div> : <Empty>Nenhum alerta ativo.</Empty>}
          <ul className="legend mt-3">{severities.map(({ key, fill }) => <li key={key}>
            <i style={{ color: fill }} />{severityLabels[key]} <strong>{summary.alert_distribution[key] ?? 0}</strong>
          </li>)}</ul>
        </Panel>
        <Panel title="Atividades recentes" description="Últimos eventos registrados">
          {summary.recent_events.length ? <ul className="activity-list">{summary.recent_events.map((event) =>
            <li key={event.id}><span className="activity-icon"><Activity size={17} /></span><div>
              <Link href={["video", "audio"].includes(event.modality) && event.analysis_id ? `/${event.modality}?analysis=${event.analysis_id}` : event.algorithm_version?.startsWith("anomaly-")
                ? `/anomalias?patient_id=${event.patient_id}&section=${event.modality === "prescription" ? "prescriptions" : event.modality === "movement" ? "movements" : "vitals"}`
                : `/pacientes/${event.patient_id}`}><strong>{event.event_type}</strong></Link>
              <small>{modalityLabels[event.modality]} · {dateTime(event.timestamp)}</small>
            </div><span className="pushed"><Badge value={event.severity} /></span></li>)}</ul>
            : <Empty>Nenhum evento registrado.</Empty>}
        </Panel>
        <Panel title="Pacientes monitorados" action={<Link className="link" href="/pacientes?monitoring=true"
          aria-label="Ver pacientes monitorados"><ArrowUpRight size={18} /></Link>}>
          {summary.monitored.length ? <div className="patient-list">{summary.monitored.map((patient) =>
            <Link className="patient-row" key={patient.id} href={`/pacientes/${patient.id}`}>
              <Avatar name={patient.name} /><div><strong>{patient.name}</strong><small>{patient.record_code}</small></div>
              <span className="pushed"><Badge value="monitoring">Ativo</Badge></span>
            </Link>)}</div> : <Empty>Nenhum paciente em monitoramento.</Empty>}
        </Panel>
      </div>
    </>}
    <div className="mt-4"><Timeline /></div>
  </>;
}
