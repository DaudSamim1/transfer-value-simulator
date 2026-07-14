import type { PercentileMetric } from "../api/types";

function fillClass(pct: number): string {
  if (pct >= 70) return "fill top";
  if (pct <= 30) return "fill bottom";
  return "fill";
}

export default function PercentileBars({ metrics }: { metrics: PercentileMetric[] }) {
  if (metrics.length === 0) {
    return (
      <p className="faint">
        Not enough recent match data to build performance percentiles for this
        player.
      </p>
    );
  }
  return (
    <div>
      {metrics.map((m) => (
        <div className="pbar" key={m.key}>
          <div className="row">
            <span>{m.label}</span>
            <span>
              <span className="muted">{m.value}</span>{" "}
              <span className="pctval">{Math.round(m.percentile)}th pct</span>
            </span>
          </div>
          <div className="track">
            <div
              className={fillClass(m.percentile)}
              style={{ width: `${Math.max(2, m.percentile)}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
