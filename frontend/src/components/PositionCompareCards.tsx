import { Link } from "react-router-dom";
import type { PlayerProfile, SquadInvestmentPlayer } from "../api/types";
import { formatEuro, formatPctShare } from "../lib/format";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48'><rect width='48' height='48' rx='14' fill='%231b2440'/><text x='50%' y='58%' font-size='18' fill='%236b789e' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

export type CompareCardPlayer = {
  player_id: number;
  name: string;
  role: "signing" | "incumbent";
  position: string | null;
  sub_position: string | null;
  age: number | null;
  image_url: string | null;
  market_value_eur: number | null;
  annual_wage_eur: number | null;
  minutes_share: number | null;
  xg_per90: number | null;
  goals_per90: number | null;
  assists_per90: number | null;
  contract_years_remaining: number | null;
  note?: string | null;
};

export function compareFromProfile(profile: PlayerProfile): CompareCardPlayer {
  return {
    player_id: profile.player_id,
    name: profile.name,
    role: "signing",
    position: profile.position,
    sub_position: profile.sub_position,
    age: profile.age,
    image_url: profile.image_url,
    market_value_eur: profile.market_value_eur,
    annual_wage_eur: profile.wages?.annual_gross_eur ?? null,
    minutes_share: profile.playing_time?.minutes_share ?? null,
    xg_per90: profile.xg?.xg_per90 ?? null,
    goals_per90:
      profile.percentiles.find((m) => m.key === "goals_per90")?.value ?? null,
    assists_per90:
      profile.percentiles.find((m) => m.key === "assists_per90")?.value ?? null,
    contract_years_remaining: profile.contract_years_remaining,
    note: "Signing target",
  };
}

export function compareFromSquadPlayer(
  p: SquadInvestmentPlayer,
  note?: string
): CompareCardPlayer {
  return {
    player_id: p.player_id,
    name: p.name,
    role: "incumbent",
    position: p.position,
    sub_position: p.sub_position,
    age: p.age,
    image_url: p.image_url,
    market_value_eur: p.market_value_eur,
    annual_wage_eur: p.annual_wage_eur,
    minutes_share: p.minutes_share,
    xg_per90: p.xg_per90,
    goals_per90: p.goals_per90,
    assists_per90: p.assists_per90,
    contract_years_remaining: p.contract_years_remaining,
    note: note ?? "Same position at club",
  };
}

export default function PositionCompareCards({
  clubName,
  players,
}: {
  clubName: string;
  players: CompareCardPlayer[];
}) {
  if (players.length === 0) return null;

  return (
    <div className="card pad-lg">
      <h3 className="section-title">Position comparison at {clubName}</h3>
      <p className="faint" style={{ fontSize: 13, marginTop: -4, marginBottom: 16 }}>
        Signing target vs current squad players in the same position — values,
        wages, minutes and output side by side.
      </p>
      <div className="compare-grid">
        {players.map((p) => (
          <Link
            key={`${p.role}-${p.player_id}`}
            to={`/players/${p.player_id}`}
            className={`compare-card ${p.role === "signing" ? "signing" : ""}`}
          >
            <div className="compare-card-top">
              <span className="compare-badge">
                {p.role === "signing" ? "Target" : "Squad"}
              </span>
              {p.note && <span className="faint" style={{ fontSize: 11 }}>{p.note}</span>}
            </div>
            <div className="compare-card-head">
              <img
                className="avatar"
                src={p.image_url ?? FALLBACK_AVATAR}
                onError={(e) => {
                  e.currentTarget.src = FALLBACK_AVATAR;
                }}
                alt=""
              />
              <div>
                <div className="name">{p.name}</div>
                <div className="meta">
                  {p.sub_position ?? p.position ?? "—"}
                  {p.age != null ? ` · ${p.age}y` : ""}
                </div>
              </div>
            </div>
            <div className="compare-metrics">
              <div>
                <span className="k">Value</span>
                <span className="v">{formatEuro(p.market_value_eur)}</span>
              </div>
              <div>
                <span className="k">Wage</span>
                <span className="v">{formatEuro(p.annual_wage_eur)}</span>
              </div>
              <div>
                <span className="k">Mins</span>
                <span className="v">{formatPctShare(p.minutes_share)}</span>
              </div>
              <div>
                <span className="k">xG/90</span>
                <span className="v">
                  {p.xg_per90 != null ? p.xg_per90.toFixed(2) : "-"}
                </span>
              </div>
              <div>
                <span className="k">G/90</span>
                <span className="v">
                  {p.goals_per90 != null ? p.goals_per90.toFixed(2) : "-"}
                </span>
              </div>
              <div>
                <span className="k">A/90</span>
                <span className="v">
                  {p.assists_per90 != null ? p.assists_per90.toFixed(2) : "-"}
                </span>
              </div>
              <div>
                <span className="k">Contract</span>
                <span className="v">
                  {p.contract_years_remaining != null
                    ? `${p.contract_years_remaining.toFixed(1)}y`
                    : "-"}
                </span>
              </div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
