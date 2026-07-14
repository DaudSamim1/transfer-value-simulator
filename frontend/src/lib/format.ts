// Display formatting helpers.

export function formatEuro(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "-";
  if (value >= 1_000_000) {
    const m = value / 1_000_000;
    return m % 1 === 0 ? `€${m}M` : `€${m.toFixed(1)}M`;
  }
  if (value >= 1_000) {
    const k = value / 1_000;
    return k % 1 === 0 ? `€${k}K` : `€${k.toFixed(0)}K`;
  }
  return `€${value.toFixed(0)}`;
}

export function formatEuroFull(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "-";
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatPct(value: number | null | undefined, withSign = true): string {
  if (value == null || Number.isNaN(value)) return "-";
  const sign = withSign && value > 0 ? "+" : "";
  return `${sign}${value.toFixed(0)}%`;
}

export function titleCase(text: string | null | undefined): string {
  if (!text) return "";
  return text
    .split("-")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString("en-GB", { year: "numeric", month: "short" });
}

const CONFIDENCE_LABELS: Record<string, string> = {
  very_low: "Very low",
  low: "Low",
  medium: "Moderate",
  high: "High",
};

export function confidenceLabel(c: string): string {
  return CONFIDENCE_LABELS[c] ?? c;
}

export function deltaClass(value: number): string {
  if (value > 3) return "pos";
  if (value < -3) return "neg";
  return "flat";
}
