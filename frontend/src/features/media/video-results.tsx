"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Empty, Feedback, Panel } from "@/components/common";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui/button";
import { useApi } from "@/hooks/use-api";
import { api, errorMessage, request } from "@/lib/api";
import type { Analysis } from "@/types/clinical";

export const exercises = {
  lateral_arm_raise: "Elevação lateral dos braços",
  knee_flexion_extension: "Flexão e extensão de joelhos",
};
type Exercise = keyof typeof exercises;
type Side = "left" | "right";
type Sample = {
  time: number; left: number | null; right: number | null;
  skeleton: Record<number, [number, number]>;
};
type Interval = {
  kind: "asymmetry" | "reduced_rom" | "low_confidence"; side: "left" | "right" | "bilateral";
  start: number; end: number; measured: number; reference: number; quality: number; alert: boolean;
};
type Report = {
  exercise: Exercise; algorithm_version: string; width: number; height: number; duration: number;
  sample_hz: number; samples: Sample[]; coverage: Record<Side, number>;
  rom: Record<Side, number | null>; intervals: Interval[];
  active_side?: Side | null;
  assessment?: "measured" | "insufficient_quality" | "no_complete_cycle" | null;
  repetitions?: { start: number; peak: number; end: number; minimum_angle: number;
    maximum_angle: number; rom: number; below_reference: boolean | null }[];
  unilateral_reference?: { minimum_rom: number | null; source: string | null;
    min_visibility: number; min_coverage: number; min_observation_seconds: number;
    min_excursion: number; return_tolerance: number; min_phase_seconds: number } | null;
  reference: { minimum_rom: number; max_asymmetry: number; min_visibility: number; min_coverage: number;
    min_observation_seconds: number; asymmetry_seconds: number; alert_seconds: number; alert_rom_deficit: number } | null;
};
const kinds = { asymmetry: "Assimetria", reduced_rom: "Amplitude reduzida", low_confidence: "Baixa confiança" };
const sides = { left: "Esquerda", right: "Direita", bilateral: "Bilateral" };
const bones = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24],
  [23, 24], [23, 25], [25, 27], [24, 26], [26, 28], [27, 31], [28, 32]];

export function VideoProtocolFields({ unilateral, setUnilateral, initialSide }: {
  unilateral: boolean; setUnilateral: (value: boolean) => void; initialSide?: Side | null;
}) {
  return <>
    <label>Modo de análise<select name="mode" value={unilateral ? "unilateral" : "bilateral"}
      onChange={(event) => setUnilateral(event.target.value === "unilateral")}>
      <option value="bilateral">Bilateral</option><option value="unilateral">Unilateral</option>
    </select></label>
    {unilateral && <label>Lado analisado<select name="active_side" defaultValue={initialSide ?? "right"}>
      <option value="right">Direito</option><option value="left">Esquerdo</option>
    </select></label>}
  </>;
}

export function VideoResults({ analysis, refresh }: { analysis: Analysis; refresh: () => void }) {
  const { key } = useSession();
  const result = useApi<Report>(analysis.status === "completed" ? `/analyses/${analysis.id}/video-report` : null);
  const [unilateral, setUnilateral] = useState(Boolean(analysis.active_side));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const legacy = analysis.status === "pending" && !analysis.exercise;
  async function requeue(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true); setError("");
    try {
      await api(`/analyses/${analysis.id}/requeue`, key, { method: "POST", body: JSON.stringify(fields) });
      refresh();
    } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }
  return <Panel title="Relatório técnico">
    <Feedback {...result} />
    {(legacy || analysis.status === "failed") && <form className="stack" onSubmit={requeue}>
      {legacy && <p>Selecione o exercício para colocar este vídeo na fila.</p>}
      <label>Exercício<select name="exercise" defaultValue={analysis.exercise ?? "lateral_arm_raise"}>
        {Object.entries(exercises).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      </select></label>
      <VideoProtocolFields unilateral={unilateral} setUnilateral={setUnilateral} initialSide={analysis.active_side} />
      <Feedback error={error} />
      <div><Button disabled={busy}>{legacy ? "Iniciar análise" : "Reprocessar vídeo"}</Button></div>
    </form>}
    {!legacy && (analysis.status === "pending" || analysis.status === "processing") &&
      <div className="grid gap-2"><label htmlFor="video-progress">Progresso · {analysis.progress}%</label>
        <progress className="w-full" id="video-progress" value={analysis.progress} max={100} />
        <small>Tentativas iniciadas: {analysis.attempts}</small></div>}
    {result.data && analysis.file_id && <ReportView report={result.data} fileId={analysis.file_id} />}
  </Panel>;
}

function ReportView({ report, fileId }: { report: Report; fileId: string }) {
  const { key } = useSession();
  const player = useRef<HTMLVideoElement>(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [time, setTime] = useState(0);
  const [overlay, setOverlay] = useState(true);
  const [selected, setSelected] = useState<{ start: number; end: number } | null>(null);
  const activeSide = report.active_side;
  const shownSides: Side[] = activeSide ? [activeSide] : ["left", "right"];
  const bilateralReference = report.reference;
  const unilateralReference = report.unilateral_reference;
  function playSegment(segment: { start: number; end: number }) {
    if (!player.current || player.current.readyState < 1) return;
    player.current.currentTime = segment.start;
    setTime(segment.start); setSelected(segment);
    player.current.scrollIntoView({ block: "nearest" });
    void player.current.play().catch(() => setSelected(null));
  }
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = "";
    request(`/uploads/${fileId}/download`, key, { signal: controller.signal })
      .then(async (response) => {
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        const type = response.headers.get("x-medguard-media-type") ?? "video/mp4";
        objectUrl = URL.createObjectURL(blob.slice(0, blob.size, type));
        setUrl(objectUrl);
      })
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(errorMessage(error)); });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [fileId, key]);
  const closest = report.samples.reduce<Sample | null>((best, sample) => (
    !best || Math.abs(sample.time - time) < Math.abs(best.time - time) ? sample : best
  ), null);
  const skeleton = closest && Math.abs(closest.time - time) <= 0.21 ? closest.skeleton : {};
  return <div className="stack">
    <p><strong>{exercises[report.exercise]}</strong> · {activeSide ? `Unilateral · ${sides[activeSide]}` : "Bilateral"} · {report.duration.toFixed(1)} s · {report.width} × {report.height}</p>
    <p className="notice">Estimativas de pose em uma gravação demonstrativa. Os limites são referências técnicas sem finalidade diagnóstica.</p>
    <div className="detail-grid">
      <div className="stack">
        <Feedback loading={!url && !error} error={error} />
        {url && <div className="relative w-full bg-[#082f3a]" style={{ aspectRatio: `${report.width} / ${report.height}` }}>
          <video aria-label="Vídeo original" src={url} ref={player} controls playsInline
            className="absolute inset-0 h-full w-full" onError={() => setError("O navegador não conseguiu reproduzir este codec.")}
            onTimeUpdate={(event) => {
              setTime(event.currentTarget.currentTime);
              if (selected && event.currentTarget.currentTime >= selected.end) {
                event.currentTarget.pause(); setSelected(null);
              }
            }} />
          {overlay && <svg aria-label="Esqueleto estimado" role="img" viewBox={`0 0 ${report.width} ${report.height}`}
            className="pointer-events-none absolute inset-0 h-full w-full">
            {bones.map(([a, b]) => {
              if (!skeleton[a] || !skeleton[b]) return null;
              return <line key={a + "-" + b} x1={skeleton[a][0] * report.width} y1={skeleton[a][1] * report.height}
                x2={skeleton[b][0] * report.width} y2={skeleton[b][1] * report.height}
                stroke="#7fffe0" strokeWidth="3" vectorEffect="non-scaling-stroke" />;
            })}
          </svg>}
        </div>}
        <label className="checkbox"><input type="checkbox" checked={overlay}
          onChange={(event) => setOverlay(event.target.checked)} /> Mostrar esqueleto</label>
      </div>
      <div className="stack content-start">
        <dl className="kv">{shownSides.map((side) => <div key={side}>
          <dt>{sides[side]}</dt><dd>Amplitude {report.rom[side] === null ? "indisponível" : `${report.rom[side]}°`}</dd>
          <dd>{Math.round(report.coverage[side] * 100)}% de amostras válidas</dd>
        </div>)}</dl>
        <p className="muted">Modelo e algoritmo · {report.algorithm_version}</p>
        {bilateralReference && !activeSide && <details><summary>Referências utilizadas</summary><ul className="grid gap-1 mt-2">
          <li>Amplitude mínima: {bilateralReference.minimum_rom}°</li>
          <li>Diferença máxima entre lados: {bilateralReference.max_asymmetry}°</li>
          <li>Visibilidade mínima: {Math.round(bilateralReference.min_visibility * 100)}%</li>
          <li>Cobertura mínima: {Math.round(bilateralReference.min_coverage * 100)}%</li>
          <li>Observação mínima: {bilateralReference.min_observation_seconds} s</li>
          <li>Duração mínima de assimetria: {bilateralReference.asymmetry_seconds} s</li>
          <li>Alerta de assimetria a partir de {bilateralReference.alert_seconds} s</li>
          <li>Alerta de amplitude quando faltam pelo menos {bilateralReference.alert_rom_deficit}°</li>
        </ul></details>}
        {unilateralReference && <details><summary>Critérios unilaterais</summary><ul className="grid gap-1 mt-2">
          <li>Visibilidade mínima de {Math.round(unilateralReference.min_visibility * 100)}%</li>
          <li>Cobertura mínima de {Math.round(unilateralReference.min_coverage * 100)}%</li>
          <li>Observação contínua mínima de {unilateralReference.min_observation_seconds} s</li>
          <li>Ciclo com excursão de {unilateralReference.min_excursion}°, retorno a até {unilateralReference.return_tolerance}° do ângulo inicial e {unilateralReference.min_phase_seconds} s por fase</li>
          <li>{unilateralReference.minimum_rom === null ? "Sem referência para classificar amplitude." :
            `Amplitude mínima de ${unilateralReference.minimum_rom}°. Origem: ${unilateralReference.source}`}</li>
        </ul></details>}
        {report.intervals.some((item) => item.kind === "low_confidence") &&
          <p className="notice">Há trechos com baixa confiança ou sem detecção. Nessas amostras, o ângulo fica em branco.</p>}
      </div>
    </div>
    <h3 className="font-semibold">Ângulos articulares ao longo do vídeo</h3>
    <div className="chart-box">
      <ResponsiveContainer width="100%" height="100%" minWidth={1} initialDimension={{ width: 1, height: 230 }}>
        <LineChart data={report.samples} accessibilityLayer>
          <CartesianGrid strokeDasharray="4 4" /><XAxis dataKey="time" type="number" unit=" s"
            domain={[0, report.duration]} tickFormatter={(value: number) => value.toFixed(1)} />
          <YAxis domain={[0, 180]} unit="°" width={44} /><Tooltip /><Legend />
          {report.intervals.map((item, index) => <ReferenceArea key={index} x1={item.start} x2={item.end}
            fill={item.kind === "low_confidence" ? "#8794a0" : "#d99631"} fillOpacity={selected === item ? 0.32 : 0.10} />)}
          {shownSides.map((side) => <Line key={side} dataKey={side} name={sides[side]}
            stroke={side === "left" ? "#076378" : "#a96616"} dot={false} isAnimationActive={false} />)}
        </LineChart>
      </ResponsiveContainer>
    </div>
    {activeSide && <>
      <h3 className="font-semibold">Repetições completas detectadas{report.assessment === "measured" && ` · ${report.repetitions?.length ?? 0}`}</h3>
      {report.assessment === "insufficient_quality" && <p className="notice">Resultado inconclusivo por baixa cobertura ou tempo de observação insuficiente.</p>}
      {report.assessment === "no_complete_cycle" && <p className="notice">Contagem inconclusiva. Nenhum ciclo completo foi segmentado.</p>}
      {Boolean(report.repetitions?.length) && <div className="table-wrap"><table>
        <thead><tr><th>Tempo</th><th>Pico</th><th>Ângulo mín.–máx.</th><th>Amplitude</th><th>Avaliação</th><th>Vídeo</th></tr></thead>
        <tbody>{report.repetitions?.map((rep) => <tr key={rep.start}>
          <td>{rep.start.toFixed(2)}–{rep.end.toFixed(2)} s</td><td>{rep.peak.toFixed(2)} s</td>
          <td>{rep.minimum_angle}°–{rep.maximum_angle}°</td><td>{rep.rom}°</td>
          <td>{rep.below_reference === null ? "Sem referência" : rep.below_reference ? "Abaixo da referência" : "Atingiu a referência"}</td>
          <td><Button variant="outline" disabled={!url || Boolean(error)} onClick={() => playSegment(rep)}>Ver repetição</Button></td>
        </tr>)}</tbody>
      </table></div>}
    </>}
    <h3 className="font-semibold">Intervalos observados</h3>
    {report.intervals.length ? <div className="table-wrap"><table>
      <thead><tr><th>Ocorrência</th><th>Tempo</th><th>Medição / referência</th><th>Vídeo</th></tr></thead>
      <tbody>{report.intervals.map((item, i) => <tr key={i}>
        <td>{kinds[item.kind]} · {sides[item.side]}{item.alert && " · Revisão técnica"}</td>
        <td>{item.start.toFixed(2)}–{item.end.toFixed(2)} s</td>
        <td>{item.kind === "low_confidence" ? "Ângulo indisponível" : `${item.measured}° / ${item.reference}°`}</td>
        <td><Button variant="outline" disabled={!url || Boolean(error)} onClick={() => playSegment(item)}>Ver trecho</Button></td>
      </tr>)}</tbody>
    </table></div> : <Empty>{activeSide && unilateralReference?.minimum_rom == null ?
      "Nenhum intervalo de baixa confiança registrado." : "Nenhum desvio registrado segundo as referências utilizadas."}</Empty>}
  </div>;
}
