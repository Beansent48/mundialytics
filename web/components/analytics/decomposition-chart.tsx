"use client";

import { useTranslations } from "next-intl";
import { useMemo } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { DecompositionMatch } from "@/lib/api";

function titleCase(s: string) {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Matches per average. One match says little: goals come in zeros and threes. */
export const WINDOW = 10;

const SERIES = [
  { key: "served", color: "var(--chart-1)", width: 2.5, dash: undefined },
  { key: "xr", color: "var(--chart-3)", width: 1.5, dash: undefined },
  { key: "ad", color: "var(--chart-2)", width: 1.5, dash: undefined },
  { key: "goals", color: "var(--text-muted)", width: 1.5, dash: "4 3" },
] as const;

type Key = (typeof SERIES)[number]["key"];

/** Mean of the last WINDOW matches, or null if any of them lacks the value. */
function trailing(matches: DecompositionMatch[], end: number, key: Key) {
  const values = matches.slice(end - WINDOW + 1, end + 1).map((m) => m[key]);
  if (values.some((v) => v === null)) return null;
  const sum = values.reduce<number>((a, v) => a + (v ?? 0), 0);
  return Math.round((sum / WINDOW) * 100) / 100;
}

export function DecompositionChart({
  matches,
}: {
  matches: DecompositionMatch[];
}) {
  const t = useTranslations("analytics.decomposition");

  const data = useMemo(
    () =>
      matches.slice(WINDOW - 1).map((m, i) => {
        const end = i + WINDOW - 1;
        return {
          date: m.date,
          label: `${m.date} vs ${titleCase(m.opponent)}`,
          served: trailing(matches, end, "served"),
          xr: trailing(matches, end, "xr"),
          ad: trailing(matches, end, "ad"),
          goals: trailing(matches, end, "goals"),
        };
      }),
    [matches],
  );

  if (!data.length) {
    return (
      <p className="py-8 text-center text-[0.87rem] text-muted">{t("empty")}</p>
    );
  }

  return (
    <div className="mt-6">
      <ResponsiveContainer width="100%" height={360}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--border)"
            vertical={false}
          />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "var(--text-dim)" }}
            tickLine={false}
            axisLine={{ stroke: "var(--border)" }}
            interval="preserveStartEnd"
            minTickGap={60}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "var(--text-dim)" }}
            tickLine={false}
            axisLine={false}
            width={40}
          />
          <Tooltip
            contentStyle={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--text)", fontWeight: 600 }}
            labelFormatter={(_, payload) => {
              const p = payload?.[0]?.payload;
              return p ? p.label : "";
            }}
          />
          <Legend
            iconType="plainline"
            iconSize={16}
            wrapperStyle={{ fontSize: 12, color: "var(--text-muted)" }}
          />
          {SERIES.map((s) => (
            <Line
              key={s.key}
              type="monotone"
              dataKey={s.key}
              name={t(`series.${s.key}`)}
              stroke={s.color}
              strokeWidth={s.width}
              strokeDasharray={s.dash}
              dot={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
