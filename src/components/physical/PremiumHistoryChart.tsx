"use client";

/**
 * PremiumHistoryChart — market price vs issuer NAV over time for PHYS / MNT.
 *
 * Positive = trading above the published gold value (premium).
 * Negative = trading below it (discount). Built from our vehicle_daily rows,
 * not TradingView, so only dated issuer NAVs appear.
 */

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "@/components/ui/EmptyState";
import type { PremiumHistorySeries } from "@/lib/data/gold-physical";

const dateLabel = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});

const COLORS = ["var(--accent)", "var(--muted)", "#0f766e", "#a16207"];

type ChartPoint = { date: string } & Record<string, number | string | null>;

function toChartData(series: PremiumHistorySeries[]): ChartPoint[] {
  const byDate = new Map<string, ChartPoint>();
  for (const line of series) {
    for (const point of line.points) {
      const row = byDate.get(point.date) ?? { date: point.date };
      row[line.ticker] = point.premiumDiscountPct;
      byDate.set(point.date, row);
    }
  }
  return [...byDate.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)));
}

function monthTicks(data: ChartPoint[]): string[] {
  const seen = new Set<string>();
  return data
    .filter((point) => {
      const key = String(point.date).slice(0, 7);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .map((point) => String(point.date));
}

export function PremiumHistoryChart({ series }: { series: PremiumHistorySeries[] }) {
  const data = toChartData(series);
  if (data.length < 2) {
    return (
      <EmptyState
        title="Premium history is still collecting"
        description="This chart appears once a few daily issuer NAVs have been stored."
      />
    );
  }

  const ticks = monthTicks(data);

  return (
    <div className="h-[320px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 8 }}>
          <CartesianGrid stroke="var(--border)" vertical={false} />
          <XAxis
            dataKey="date"
            ticks={ticks.length > 12 ? ticks.filter((_, index) => index % 2 === 0) : ticks}
            tickFormatter={(date: string) => date.slice(0, 7)}
            tick={{ fill: "var(--muted)", fontSize: 12 }}
            stroke="var(--border)"
          />
          <YAxis
            tickFormatter={(value: number) => `${value.toFixed(1)}%`}
            tick={{ fill: "var(--muted)", fontSize: 12 }}
            stroke="var(--border)"
            width={52}
          />
          <ReferenceLine y={0} stroke="var(--border)" strokeDasharray="4 4" />
          <Tooltip
            contentStyle={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 6,
              fontSize: 12,
            }}
            labelStyle={{ color: "var(--foreground)" }}
            labelFormatter={(date) => dateLabel.format(new Date(`${date}T12:00:00Z`))}
            formatter={(value, name) => [`${Number(value).toFixed(2)}%`, String(name)]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {series.map((line, index) => (
            <Line
              key={line.symbol}
              type="monotone"
              dataKey={line.ticker}
              name={line.ticker}
              stroke={COLORS[index % COLORS.length]}
              strokeWidth={1.75}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
