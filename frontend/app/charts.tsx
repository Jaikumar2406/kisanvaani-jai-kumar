"use client";

// Small charts and ticket helpers shared by the expert and field officer
// dashboards: a two-line chart, a donut, priority from the escalating rule,
// area colours and "x min ago".

import { T } from "./shell";

// Priority is read from the rule that sent the question to an expert:
// chemicals, doses and spraying (S01-S07) first, unsure answers and crop symptoms next.
export function priority(rule: string): "high" | "medium" | "normal" {
  const number = Number((rule || "").replace(/\D/g, ""));
  if (number >= 1 && number <= 7) return "high";
  if (number === 12 || number === 13) return "medium";
  return "normal";
}

export const DOMAIN_COLOURS: Record<string, string> = {
  crop_health: "#2f9e44",
  inputs: "#f08c00",
  market: "#1c7ed6",
  finance: "#7048e8",
  schemes: "#ae3ec9",
  supply_chain: "#0ca678",
};

export function ago(iso: string, t: T): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 60) return t("expert.ago_min", { n: minutes });
  const hours = Math.round(minutes / 60);
  if (hours < 48) return t("expert.ago_hour", { n: hours });
  return t("expert.ago_day", { n: Math.round(hours / 24) });
}

export function lastDays(count: number): string[] {
  const days: string[] = [];
  for (let back = count - 1; back >= 0; back -= 1) {
    days.push(new Date(Date.now() - back * 86400000).toISOString().slice(0, 10));
  }
  return days;
}

export function LineChart({ days, series }: { days: string[]; series: { colour: string; values: number[] }[] }) {
  const width = 520;
  const height = 190;
  const pad = 28;
  const max = Math.max(1, ...series.flatMap((line) => line.values));
  const x = (index: number) => pad + (index * (width - pad * 2)) / Math.max(1, days.length - 1);
  const y = (value: number) => height - pad - (value / max) * (height - pad * 2);
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="line-chart" role="img">
      {[0, 0.5, 1].map((share) => (
        <g key={share}>
          <line x1={pad} x2={width - pad} y1={y(max * share)} y2={y(max * share)} className="grid" />
          <text x={4} y={y(max * share) + 4} className="axis">
            {Math.round(max * share)}
          </text>
        </g>
      ))}
      {series.map((line) => (
        <g key={line.colour}>
          <polyline
            fill="none"
            stroke={line.colour}
            strokeWidth="3"
            strokeLinejoin="round"
            points={line.values.map((value, index) => `${x(index)},${y(value)}`).join(" ")}
          />
          {line.values.map((value, index) => (
            <circle key={index} cx={x(index)} cy={y(value)} r="4" fill="#fff" stroke={line.colour} strokeWidth="2.5" />
          ))}
        </g>
      ))}
      {days.map((day, index) => (
        <text key={day} x={x(index)} y={height - 6} textAnchor="middle" className="axis">
          {day.slice(5)}
        </text>
      ))}
    </svg>
  );
}

export function Donut({ parts, total, label }: { parts: { name: string; value: number; colour: string }[]; total: number; label: string }) {
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;
  return (
    <svg viewBox="0 0 150 150" className="donut" role="img" aria-label={`${total} ${label}`}>
      <circle cx="75" cy="75" r={radius} fill="none" stroke="#eef2ec" strokeWidth="20" />
      {parts.map((part) => {
        const length = total ? (part.value / total) * circumference : 0;
        const arc = (
          <circle
            key={part.name}
            cx="75"
            cy="75"
            r={radius}
            fill="none"
            stroke={part.colour}
            strokeWidth="20"
            strokeDasharray={`${length} ${circumference - length}`}
            strokeDashoffset={-offset}
            transform="rotate(-90 75 75)"
          />
        );
        offset += length;
        return arc;
      })}
      <text x="75" y="74" textAnchor="middle" className="donut-total">
        {total}
      </text>
      <text x="75" y="92" textAnchor="middle" className="axis">
        {label}
      </text>
    </svg>
  );
}
