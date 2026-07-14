import { formatEuro } from "../lib/format";

// A compact before/after pair of bars so the value swing for each comparable is
// visible at a glance (the brief asks for "a small before/after chart per comp,
// not just two numbers in a table").
export default function BeforeAfterChart({
  before,
  after,
}: {
  before: number;
  after: number;
}) {
  const max = Math.max(before, after, 1);
  const beforeH = Math.max(6, (before / max) * 46);
  const afterH = Math.max(6, (after / max) * 46);
  const up = after >= before;

  return (
    <div
      style={{
        display: "flex",
        alignItems: "flex-end",
        gap: 10,
        height: 62,
      }}
    >
      <Bar height={beforeH} label="before" value={before} color="#48507a" />
      <div
        style={{
          alignSelf: "center",
          color: up ? "#34d399" : "#f87171",
          fontSize: 16,
          fontWeight: 800,
        }}
      >
        {up ? "↗" : "↘"}
      </div>
      <Bar
        height={afterH}
        label="+12m"
        value={after}
        color={up ? "#34d399" : "#f87171"}
      />
    </div>
  );
}

function Bar({
  height,
  label,
  value,
  color,
}: {
  height: number;
  label: string;
  value: number;
  color: string;
}) {
  return (
    <div style={{ textAlign: "center", width: 52 }}>
      <div
        style={{
          fontSize: 10.5,
          color: "#9aa7c7",
          marginBottom: 3,
          whiteSpace: "nowrap",
        }}
      >
        {formatEuro(value)}
      </div>
      <div
        style={{
          height,
          borderRadius: 4,
          background: color,
        }}
      />
      <div style={{ fontSize: 10, color: "#6b789e", marginTop: 3 }}>{label}</div>
    </div>
  );
}
