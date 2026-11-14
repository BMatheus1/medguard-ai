"use client";

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Empty } from "@/components/common";
import { date } from "@/lib/utils";
import type { VitalPoint } from "@/types/clinical";

export function VitalsChart({ points }: { points: VitalPoint[] }) {
  if (!points.length) return <Empty>Nenhum sinal vital no período.</Empty>;
  return <div className="chart-box" aria-label="Gráfico de frequência cardíaca, pressão arterial e saturação">
    <ResponsiveContainer width="100%" height="100%" minWidth={1} initialDimension={{ width: 1, height: 230 }}>
      <LineChart data={points} accessibilityLayer margin={{ top: 8, right: 12, bottom: 6, left: 0 }}>
        <CartesianGrid vertical={false} stroke="#e4ecf1" strokeDasharray="4 4" />
        <XAxis dataKey="date" tickFormatter={(value: string) => date(value).slice(0, 5)}
          tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#526674" }} />
        <YAxis width={35} domain={["auto", "auto"]} tickLine={false} axisLine={false}
          tick={{ fontSize: 11, fill: "#526674" }} />
        <Tooltip labelFormatter={(value) => date(String(value))} />
        <Legend iconType="circle" iconSize={7} wrapperStyle={{ fontSize: 11 }} />
        <Line type="linear" dataKey="systolic" name="Sistólica (mmHg)" stroke="#1d6799" strokeWidth={2} dot={false} isAnimationActive={false} />
        <Line type="linear" dataKey="diastolic" name="Diastólica (mmHg)" stroke="#6874a9" strokeWidth={2} dot={false} isAnimationActive={false} />
        <Line type="linear" dataKey="heart_rate" name="FC (bpm)" stroke="#078075" strokeWidth={2} dot={false} isAnimationActive={false} />
        <Line type="linear" dataKey="spo2" name="SpO₂ (%)" stroke="#9e641f" strokeWidth={2} dot={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  </div>;
}
