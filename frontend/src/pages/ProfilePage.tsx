import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { PlayerProfile } from "../api/types";
import { formatContractRemaining, formatEuro, titleCase } from "../lib/format";
import { ErrorState, Loading } from "../components/States";
import CareerHistory from "../components/CareerHistory";
import PercentileBars from "../components/PercentileBars";
import ValueHistoryChart from "../components/ValueHistoryChart";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='92' height='92'><rect width='92' height='92' rx='18' fill='%231b2440'/><text x='50%' y='58%' font-size='34' fill='%236b789e' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

export default function ProfilePage() {
  const { playerId } = useParams();
  const navigate = useNavigate();
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getProfile(Number(playerId))
      .then((p) => {
        setProfile(p);
        setError(null);
      })
      .catch((e) =>
        setError(e instanceof ApiError ? e.message : "Failed to load profile.")
      )
      .finally(() => setLoading(false));
  }, [playerId]);

  if (loading) return <Loading label="Loading profile..." />;
  if (error) return <ErrorState message={error} />;
  if (!profile) return null;

  return (
    <div className="stack-lg">
      <Link to="/" className="back-link">
        &larr; Back to player search
      </Link>

      <div className="card pad-lg">
        <div className="profile-head">
          <img
            className="avatar-lg"
            src={profile.image_url ?? FALLBACK_AVATAR}
            onError={(e) => (e.currentTarget.src = FALLBACK_AVATAR)}
            alt=""
          />
          <div style={{ flex: 1 }}>
            <div className="row-between">
              <h1>{profile.name}</h1>
              {profile.league_tier && (
                <span className="tier">Tier {profile.league_tier} league</span>
              )}
            </div>
            <div className="muted">
              {profile.sub_position ?? profile.position} &middot;{" "}
              {profile.club_name} &middot; {titleCase(profile.league_name)}
            </div>
            <div className="stat-grid">
              <div className="stat stat-money">
                <div className="k">Market value</div>
                <div className="v">{formatEuro(profile.market_value_eur)}</div>
              </div>
              <div className="stat stat-money">
                <div className="k">Peak value</div>
                <div className="v">{formatEuro(profile.highest_market_value_eur)}</div>
              </div>
              <div className="stat">
                <div className="k">Age</div>
                <div className="v">{profile.age ?? "-"}</div>
              </div>
              <div className="stat">
                <div className="k">Contract</div>
                <div className="v" style={{ fontSize: 14, lineHeight: 1.35 }}>
                  {formatContractRemaining(
                    profile.contract_years_remaining,
                    profile.contract_expires
                  )}
                </div>
              </div>
              <div className="stat">
                <div className="k">Nationality</div>
                <div className="v" style={{ fontSize: 15 }}>
                  {profile.nationality ?? "-"}
                </div>
              </div>
              <div className="stat">
                <div className="k">Height</div>
                <div className="v">
                  {profile.height_cm ? `${profile.height_cm} cm` : "-"}
                </div>
              </div>
              <div className="stat">
                <div className="k">Foot</div>
                <div className="v" style={{ textTransform: "capitalize" }}>
                  {profile.foot ?? "-"}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div style={{ marginTop: 24 }} className="row-between">
          <div className="faint">
            Ready to model a move? Run the transition simulator and see what
            happened to comparable players in the same situation.
          </div>
          <button
            className="btn primary"
            onClick={() => navigate(`/players/${profile.player_id}/simulate`)}
          >
            Model this transfer &rarr;
          </button>
        </div>
      </div>

      <div className="card">
        <h3 className="section-title">Club &amp; transfer history</h3>
        <CareerHistory
          clubHistory={profile.club_history ?? []}
          transfers={profile.transfer_history ?? []}
        />
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 className="section-title">Market value history</h3>
          <ValueHistoryChart data={profile.value_history} />
        </div>
        <div className="card">
          <h3 className="section-title">Performance in context</h3>
          <PercentileBars metrics={profile.percentiles} />
          <p className="faint" style={{ fontSize: 12, marginTop: 14 }}>
            {profile.percentile_context}
          </p>
        </div>
      </div>
    </div>
  );
}
