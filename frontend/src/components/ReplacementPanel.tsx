import { Link } from "react-router-dom";
import type { ReplacementCandidate } from "../api/types";
import { formatEuro } from "../lib/format";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'><rect width='40' height='40' rx='20' fill='%231a2e1f'/><text x='50%' y='56%' font-size='14' fill='%23c9a84c' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

export default function ReplacementPanel({
  signingName,
  candidates,
  clubName,
}: {
  signingName: string;
  candidates: ReplacementCandidate[];
  clubName: string | null;
}) {
  if (candidates.length === 0) {
    return (
      <div className="card">
        <h3 className="section-title">Squad impact at {clubName ?? "destination"}</h3>
        <p className="faint" style={{ fontSize: 13.5, marginBottom: 0 }}>
          No clear incumbent in the same position group at this club in our dataset,
          or the signing targets a new line in the squad.
        </p>
      </div>
    );
  }

  return (
    <div className="card">
      <h3 className="section-title">Who {signingName} likely affects</h3>
      <p className="faint" style={{ fontSize: 13, marginTop: -4, marginBottom: 14 }}>
        Incumbents at {clubName ?? "the destination club"} in the same position — ranked
        by who would most likely lose minutes or be displaced (heuristic, not a transfer
        prediction).
      </p>
      <div className="replacement-list">
        {candidates.map((c) => (
          <Link
            key={c.player_id}
            to={`/players/${c.player_id}`}
            className="replacement-row"
          >
            <img
              className="avatar sm"
              src={c.image_url ?? FALLBACK_AVATAR}
              onError={(e) => {
                e.currentTarget.src = FALLBACK_AVATAR;
              }}
              alt=""
            />
            <div className="replacement-body">
              <div className="replacement-head">
                <span className="name">{c.name}</span>
                <span className="replacement-fit">
                  {Math.round(c.fit_score * 100)}% squeeze fit
                </span>
              </div>
              <div className="meta">
                {c.sub_position ?? c.position ?? "—"}
                {c.age != null ? ` · ${c.age}y` : ""}
                {" · "}
                {formatEuro(c.market_value_eur)}
              </div>
              <div className="replacement-rationale">{c.rationale}</div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
