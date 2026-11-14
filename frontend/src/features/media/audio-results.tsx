"use client";

import { useEffect, useRef, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Empty, Feedback, Panel } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage, request } from "@/lib/api";
import type { Analysis } from "@/types/clinical";

type Report = {
  transcript: string;
  segments: { text: string; start: number; end: number }[];
  critical_terms: { term: string; segment: number; review: boolean }[];
  key_phrases: string[];
  sentiments: { label: string; scores: Record<string, number> }[];
  acoustic_features: {
    duration: number; sample_rate: number; channels: number; rms_dbfs: number;
    words_per_minute: number | null; silence: { start: number; end: number }[];
    energy: { start: number; dbfs: number }[];
  };
};

const labels: Record<string, string> = { positive: "Positivo", negative: "Negativo", neutral: "Neutro", mixed: "Misto" };

export function AudioResults({ analysis, ready, refresh }: { analysis: Analysis; ready: boolean; refresh: () => void }) {
  const { key } = useSession();
  const player = useRef<HTMLAudioElement>(null);
  const [src, setSrc] = useState("");
  const [error, setError] = useState("");
  const [retrying, setRetrying] = useState(false);
  const result = useApi<Report>(analysis.status === "completed" ? `/analyses/${analysis.id}/audio-report` : null);
  useEffect(() => {
    if (!analysis.file_id) return;
    const controller = new AbortController();
    let objectUrl = "";
    request(`/uploads/${analysis.file_id}/download`, key, { signal: controller.signal })
      .then(async (response) => {
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob.slice(0, blob.size, response.headers.get("x-medguard-media-type") ?? ""));
        setSrc(objectUrl);
      })
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(errorMessage(error)); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [analysis.file_id, key]);

  async function retry() {
    setRetrying(true); setError("");
    try {
      await api(`/analyses/${analysis.id}/requeue`, key, { method: "POST", body: "{}" });
      refresh();
    } catch (error) { setError(errorMessage(error)); }
    finally { setRetrying(false); }
  }

  function play(start: number) {
    if (!player.current || player.current.readyState < 1) return;
    player.current.currentTime = start;
    void player.current.play().catch(() => setError("Não foi possível reproduzir o trecho."));
  }

  const report = result.data;
  const metrics = report?.acoustic_features;
  return <div className="stack">
    <Panel title="Gravação e processamento">
      <Feedback error={error} />
      {src && <audio className="w-full" ref={player} src={src} controls aria-label="Gravação original"
        onError={() => setError("O navegador não conseguiu reproduzir este arquivo.")} />}
      {ready && ["pending", "processing"].includes(analysis.status) && <div className="mt-3">
        <label htmlFor="audio-progress">Progresso · {analysis.progress}%</label>
        <progress className="w-full" id="audio-progress" value={analysis.progress} max={100} />
        <small>Tentativas iniciadas: {analysis.attempts}</small>
      </div>}
      {ready && analysis.status === "failed" && <Button disabled={retrying} onClick={retry}>Reprocessar áudio</Button>}
    </Panel>
    <Feedback {...result} />
    {report && metrics && <>
      <Panel title="Transcrição · português brasileiro" description="As expressões indicam texto reconhecido e precisam de interpretação humana.">
        <ul className="activity-list">{report.segments.map((segment, index) => <li key={index}>
          <Button variant="outline" disabled={!src} onClick={() => play(segment.start)}>{segment.start.toFixed(2)} s</Button>
          <div><p>{segment.text}</p>{report.critical_terms.filter((match) => match.segment === index).map((match) =>
            <mark key={match.term} className="mr-2 rounded bg-amber-100 px-1">{match.term}{match.review ? " · Revisão técnica" : ""}</mark>)}</div>
        </li>)}</ul>
      </Panel>
      <div className="detail-grid">
        <Panel title="Frases-chave">{report.key_phrases.length ? <ul className="activity-list">
          {report.key_phrases.map((phrase) => <li key={phrase}>{phrase}</li>)}
        </ul> : <Empty>Nenhuma frase-chave extraída.</Empty>}</Panel>
        <Panel title="Sentimento do texto" description="Resultado do Azure Language por bloco de transcrição.">
          <ul className="activity-list">{report.sentiments.map((item, index) => <li key={index}>
            <div><strong>Bloco {index + 1} · {labels[item.label]}</strong>
              <small>{Object.entries(item.scores).map(([label, score]) => `${labels[label]} ${Math.round(score * 100)}%`).join(" · ")}</small></div>
          </li>)}</ul>
        </Panel>
      </div>
      <Panel title="Características acústicas">
        <dl className="kv mb-4">
          <div><dt>Duração</dt><dd>{metrics.duration.toFixed(2)} s</dd></div>
          <div><dt>Origem</dt><dd>{metrics.sample_rate} Hz · {metrics.channels} canal(is)</dd></div>
          <div><dt>Intensidade relativa</dt><dd>{metrics.rms_dbfs} dBFS</dd></div>
          <div><dt>Ritmo na gravação</dt><dd>{metrics.words_per_minute ?? "Indisponível"} palavras/min</dd></div>
          <div><dt>Silêncio detectado</dt><dd>{metrics.silence.reduce((total, item) => total + item.end - item.start, 0).toFixed(2)} s</dd></div>
        </dl>
        <div className="chart-box"><ResponsiveContainer width="100%" height="100%" minWidth={1}>
          <LineChart data={metrics.energy} accessibilityLayer><XAxis dataKey="start" unit=" s" />
            <YAxis unit=" dBFS" width={74} /><Tooltip />
            <Line dataKey="dbfs" name="Energia relativa" stroke="#076378" dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer></div>
        <details><summary>Intervalos de silêncio ({metrics.silence.length})</summary>
          <ul className="activity-list">{metrics.silence.map(({ start, end }) => <li key={start}>
            <Button variant="outline" disabled={!src} onClick={() => play(start)}>{start.toFixed(2)}–{end.toFixed(2)} s</Button>
            <span>{(end - start).toFixed(2)} s de duração</span>
          </li>)}</ul>
        </details>
      </Panel>
    </>}
  </div>;
}
