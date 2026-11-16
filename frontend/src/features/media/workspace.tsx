"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { FileUp, Info } from "lucide-react";
import { Badge, Empty, Feedback, Heading, Pagination, Panel } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { AudioResults } from "@/features/media/audio-results";
import { FileList } from "@/features/media/files";
import { exercises, VideoProtocolFields, VideoResults } from "@/features/media/video-results";
import { PatientSelect } from "@/features/patients/select";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage } from "@/lib/api";
import { dateTime } from "@/lib/utils";
import type { Analysis, Integrations, MediaFile, Page } from "@/types/clinical";

export function MediaWorkspace({ modality, initialId }: { modality: "audio" | "video"; initialId?: string }) {
  const { key } = useSession();
  const [patient, setPatient] = useState("");
  const [activeId, setActive] = useState<string | null>(initialId ?? null);
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [unilateral, setUnilateral] = useState(false);
  const settings = useApi<Integrations>("/integrations/status");
  const list = useApi<Page<Analysis>>(`/analyses?modality=${modality}&offset=${offset}&limit=10`, 7000);
  const detail = useApi<Analysis>(activeId ? "/analyses/" + activeId : null, 2500);
  const active = detail.data?.modality === modality ? detail.data : undefined;
  const { refresh: refreshList } = list;
  useEffect(() => { if (active?.status) refreshList(); }, [active?.status, refreshList]);
  const file = useApi<MediaFile>(active?.file_id ? "/uploads/" + active.file_id : null);
  const video = modality === "video";
  const audioReady = settings.data?.azure_speech === "configured" && settings.data.azure_language === "configured";
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData(form);
    const selected = body.get("file");
    if (!patient || !(selected instanceof File) || !selected.size) {
      setError("Selecione um paciente e um arquivo."); return;
    }
    if (settings.data && selected.size > settings.data.max_upload_bytes) {
      setError("Arquivo acima do limite configurado."); return;
    }
    body.set("patient_id", patient);
    setError(""); setBusy(true);
    try {
      const saved = await api<{ analysis: Analysis }>(`/uploads/${modality}`, key, { method: "POST", body });
      setActive(saved.analysis.id); setOffset(0); list.refresh(); form.reset(); setUnilateral(false);
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <Heading title={video ? "Análise de vídeo" : "Análise de áudio"}
      description={video ? "Associe vídeos autorizados a prontuários de demonstração." : "Associe gravações sintéticas a prontuários de demonstração."} />
    <p className="notice"><Info size={17} /> {video ? "O processamento local começa após o envio. Use somente gravações demonstrativas." : "Azure recebe o áudio e a transcrição quando configurado. Use gravações fictícias."}</p>
    <Feedback {...settings} />
    {!video && settings.data && !audioReady && <p className="notice">Azure Speech ou Language indisponível. Envio e histórico continuam disponíveis. Consulte o README para configurar a análise.</p>}
    <div className="detail-grid">
      <Panel title="Enviar arquivo" description={`${video ? "MP4 ou WebM" : "WAV, MP3 ou M4A"}${settings.data ? ` · Até ${(settings.data.max_upload_bytes / 1048576).toFixed(0)} MiB` : ""}`}>
        <form className="stack" onSubmit={upload}>
          <PatientSelect value={patient} onChange={setPatient} />
          {video && <label>Exercício<select name="exercise">{Object.entries(exercises).map(([id, name]) =>
            <option key={id} value={id}>{name}</option>)}</select></label>}
          {video && <VideoProtocolFields unilateral={unilateral} setUnilateral={setUnilateral} />}
          <label>{video ? "Arquivo de vídeo" : "Arquivo sintético"}<input name="file" type="file" required accept={video ? ".mp4,.webm" : ".wav,.mp3,.m4a"} /></label>
          <Feedback error={error} />
          <div><Button disabled={busy || !patient}><FileUp size={16} />{busy ? "Enviando…" : "Enviar arquivo"}</Button></div>
        </form>
      </Panel>
      <Panel title="Arquivo selecionado" description="Selecione um registro no histórico para consultar os metadados.">
        <Feedback {...detail} />
        {active ? <>
          <p className="mb-2"><Badge value={active.status} /></p>
          <Feedback {...file} />
          {file.data && <FileList files={[file.data]} />}
          {active.error && <Feedback error={active.error} />}
        </> : <Empty>Nenhum arquivo selecionado.</Empty>}
      </Panel>
    </div>
    <Panel title="Histórico de uploads">
      <Feedback {...list} />
      {list.data && (list.data.items.length ? <div className="table-wrap"><table>
        <thead><tr><th>Recebido em</th><th>Status</th><th>Prontuário</th><th>Arquivo</th></tr></thead>
        <tbody>{list.data.items.map((analysis) => <tr key={analysis.id}>
          <td>{dateTime(analysis.created_at)}</td><td><Badge value={analysis.status} /></td>
          <td><Link href={`/pacientes/${analysis.patient_id}`}>Ver paciente</Link></td>
          <td><Button variant="outline" onClick={() => setActive(analysis.id)}>Abrir análise</Button></td>
        </tr>)}</tbody></table></div> : <Empty>Nenhum upload registrado.</Empty>)}
      {list.data && <Pagination {...list.data} change={setOffset} />}
    </Panel>
    {video ? (active ? <VideoResults key={active.id} analysis={active} refresh={detail.refresh} /> : null)
      : (active ? <AudioResults key={active.id} analysis={active} ready={audioReady} refresh={detail.refresh} /> : null)}
  </div>;
}
