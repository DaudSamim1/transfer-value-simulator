import type { ClubStint, PlayerTransfer } from "../api/types";
import { formatDate, formatEuro, formatTransferFee, titleCase } from "../lib/format";

function ValuePill({
  label,
  value,
}: {
  label: string;
  value: number | null | undefined;
}) {
  if (value == null || value <= 0) return null;
  return (
    <span className="career-value-pill">
      <span className="career-value-label">{label}</span>
      <span className="career-value-amount">{formatEuro(value)}</span>
    </span>
  );
}

export default function CareerHistory({
  clubHistory,
  transfers,
}: {
  clubHistory: ClubStint[];
  transfers: PlayerTransfer[];
}) {
  const hasClubs = clubHistory.length > 0;
  const hasTransfers = transfers.length > 0;

  if (!hasClubs && !hasTransfers) {
    return (
      <p className="faint">
        No club or transfer history is available for this player in our dataset.
      </p>
    );
  }

  return (
    <div className="career-history">
      {hasClubs && (
        <section className="career-section">
          <h4 className="career-subtitle">Clubs played for</h4>
          <p className="faint career-hint">
            Inferred from recorded appearances (first match → last match at each club).
          </p>
          <div className="transfer-timeline">
            {clubHistory.map((s, i) => (
              <div className="transfer-row" key={`${s.club_name}-${s.from_date}-${i}`}>
                <div className="transfer-date-col">
                  <div className="transfer-date">{formatDate(s.from_date)}</div>
                  <div className="transfer-season">to {formatDate(s.to_date)}</div>
                </div>
                <div className="transfer-track">
                  <span className="transfer-dot stint-dot" aria-hidden="true" />
                  {i < clubHistory.length - 1 && (
                    <span className="transfer-line" aria-hidden="true" />
                  )}
                </div>
                <div className="transfer-body">
                  <div className="transfer-clubs">
                    <span className="transfer-dest">{s.club_name}</span>
                  </div>
                  <div className="transfer-meta">
                    {titleCase(s.league_name) || "Unknown league"}
                    {" · "}
                    {s.appearances} recorded appearance{s.appearances !== 1 ? "s" : ""}
                  </div>
                  <div className="career-value-row">
                    <ValuePill label="Value on arrival" value={s.market_value_in_eur} />
                    <ValuePill label="Value at end" value={s.market_value_out_eur} />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {hasTransfers && (
        <section className="career-section">
          <h4 className="career-subtitle">Official transfers</h4>
          <div className="transfer-timeline">
            {transfers.map((t, i) => (
              <div className="transfer-row" key={`${t.transfer_date}-${i}`}>
                <div className="transfer-date-col">
                  <div className="transfer-date">{formatDate(t.transfer_date)}</div>
                  {t.transfer_season && (
                    <div className="transfer-season">{t.transfer_season}</div>
                  )}
                </div>
                <div className="transfer-track">
                  <span className="transfer-dot" aria-hidden="true" />
                  {i < transfers.length - 1 && (
                    <span className="transfer-line" aria-hidden="true" />
                  )}
                </div>
                <div className="transfer-body">
                  <div className="transfer-clubs">
                    <span>{t.from_club_name ?? "Unknown club"}</span>
                    <span className="transfer-arrow" aria-hidden="true">
                      →
                    </span>
                    <span className="transfer-dest">{t.to_club_name ?? "Unknown club"}</span>
                  </div>
                  <div className="transfer-meta">
                    {titleCase(t.from_league_name) || "Unknown league"}
                    {" → "}
                    {titleCase(t.to_league_name) || "Unknown league"}
                  </div>
                  <div className="career-value-row">
                    <ValuePill label="Market value" value={t.market_value_eur} />
                    <span className="career-value-pill fee">
                      <span className="career-value-label">Fee</span>
                      <span className="career-value-amount">
                        {formatTransferFee(t.transfer_fee_eur)}
                      </span>
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
