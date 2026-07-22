import { Link } from "react-router-dom";
import type { ClubSquad } from "../api/types";
import { formatEuro, titleCase } from "../lib/format";
import { Loading } from "./States";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'><rect width='40' height='40' rx='20' fill='%231a2e1f'/><text x='50%' y='56%' font-size='14' fill='%23c9a84c' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

export default function ClubSquadPanel({
  squad,
  loading,
  clubLabel,
}: {
  squad: ClubSquad | null;
  loading: boolean;
  clubLabel: string;
}) {
  if (loading) {
    return (
      <div className="card" style={{ marginTop: 14 }}>
        <Loading label={`Loading ${clubLabel} squad...`} />
      </div>
    );
  }

  if (!squad) return null;

  const totalValue = squad.members.reduce(
    (sum, m) => sum + (m.market_value_eur ?? 0),
    0
  );

  return (
    <div className="card" style={{ marginTop: 14 }}>
      <div className="row-between" style={{ marginBottom: 10 }}>
        <h3 className="section-title" style={{ margin: 0 }}>
          Current squad · {squad.club_name}
        </h3>
        {squad.season != null && (
          <span className="faint" style={{ fontSize: 12.5 }}>
            Season {squad.season}
          </span>
        )}
      </div>
      <p className="faint" style={{ fontSize: 12.5, marginTop: 0, marginBottom: 12 }}>
        {squad.count} players
        {totalValue > 0 && <> · squad value {formatEuro(totalValue)}</>}
        {squad.league_name ? ` · ${titleCase(squad.league_name)}` : ""}
      </p>

      {squad.members.length === 0 ? (
        <p className="faint">No current squad members found for this club.</p>
      ) : (
        <div className="squad-list">
          {squad.members.map((m) => (
            <Link
              key={m.player_id}
              to={`/players/${m.player_id}`}
              className="squad-row"
            >
              <img
                className="avatar sm"
                src={m.image_url ?? FALLBACK_AVATAR}
                onError={(e) => {
                  e.currentTarget.src = FALLBACK_AVATAR;
                }}
                alt=""
              />
              <div className="who">
                <div className="name">{m.name}</div>
                <div className="meta">
                  {m.sub_position ?? m.position ?? "—"}
                  {m.age != null ? ` · ${m.age}y` : ""}
                </div>
              </div>
              <div className="value-pill compact">
                <span className="value-label">Value</span>
                <span className="value">{formatEuro(m.market_value_eur)}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
