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

export function formatPctShare(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "-";
  return `${(value * 100).toFixed(0)}%`;
}

export function formatMinutes(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "-";
  return Math.round(value).toLocaleString("en-GB");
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

export function formatTransferFee(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value) || value <= 0) {
    return "Undisclosed / free";
  }
  return formatEuro(value);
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

/** Human-readable contract time left (Transfermarkt expiry date). */
export function formatContractRemaining(
  yearsRemaining: number | null | undefined,
  expires: string | null | undefined
): string {
  if (yearsRemaining == null && !expires) return "Not in dataset";
  if (yearsRemaining === 0) {
    return expires ? `Expired (was ${formatDate(expires)})` : "Expired";
  }
  const parts: string[] = [];
  if (yearsRemaining != null) {
    if (yearsRemaining < 1) {
      const months = Math.max(1, Math.round(yearsRemaining * 12));
      parts.push(`${months} month${months !== 1 ? "s" : ""} left`);
    } else {
      parts.push(
        `${yearsRemaining.toFixed(1).replace(/\.0$/, "")} year${
          yearsRemaining >= 1.95 ? "s" : ""
        } left`
      );
    }
  }
  if (expires) {
    parts.push(`until ${formatDate(expires)}`);
  }
  return parts.join(" · ");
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
