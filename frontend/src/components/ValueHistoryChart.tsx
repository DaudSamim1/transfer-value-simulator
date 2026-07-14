import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ValuationPoint } from "../api/types";
import { formatEuro } from "../lib/format";

export default function ValueHistoryChart({ data }: { data: ValuationPoint[] }) {
  if (data.length === 0) {
    return <p className="faint">No market-value history available.</p>;
  }
  const points = data.map((d) => ({
    date: d.date.slice(0, 7),
    value: d.market_value_eur,
  }));

  return (
    <ResponsiveContainer width="100%" height={220}>
      <AreaChart data={points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="valgrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4f8cff" stopOpacity={0.5} />
            <stop offset="100%" stopColor="#4f8cff" stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis
          dataKey="date"
          tick={{ fill: "#6b789e", fontSize: 11 }}
          minTickGap={40}
          axisLine={false}
          tickLine={false}
        />
        <YAxis
          tickFormatter={(v) => formatEuro(v)}
          tick={{ fill: "#6b789e", fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          width={54}
        />
        <Tooltip
          formatter={(v: number) => [formatEuro(v), "Market value"]}
          contentStyle={{
            background: "#131a2e",
            border: "1px solid #263156",
            borderRadius: 10,
            color: "#eaf0ff",
          }}
        />
        <Area
          type="monotone"
          dataKey="value"
          stroke="#4f8cff"
          strokeWidth={2}
          fill="url(#valgrad)"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
