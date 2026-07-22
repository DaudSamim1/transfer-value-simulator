import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { ClubSquad, PlayerProfile, TransitionSimulation } from "../api/types";
import {
  confidenceLabel,
  deltaClass,
  formatDate,
  formatEuro,
  formatPct,
  titleCase,
} from "../lib/format";
import { ErrorState, Loading } from "../components/States";
import DestinationPicker, {
  DestinationSelection,
} from "../components/DestinationPicker";
import ClubSquadPanel from "../components/ClubSquadPanel";
import BeforeAfterChart from "../components/BeforeAfterChart";
import ReplacementPanel from "../components/ReplacementPanel";

export default function SimulatorPage() {
  const { playerId } = useParams();
  const pid = Number(playerId);
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [dest, setDest] = useState<DestinationSelection | null>(null);
  const [squad, setSquad] = useState<ClubSquad | null>(null);
  const [squadLoading, setSquadLoading] = useState(false);
  const [sim, setSim] = useState<TransitionSimulation | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getProfile(pid).then(setProfile).catch(() => setProfile(null));
  }, [pid]);

  useEffect(() => {
    setSim(null);
    setError(null);
    if (!dest?.clubId) {
      setSquad(null);
      setSquadLoading(false);
      return;
    }

    const controller = new AbortController();
    setSquadLoading(true);
    setSquad(null);
    api
      .getClubSquad(dest.clubId, 40, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSquad(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setSquad(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setSquadLoading(false);
      });

    return () => controller.abort();
  }, [dest?.clubId]);

  async function run() {
    if (!dest?.clubId) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.simulate(pid, { clubId: dest.clubId });
      setSim(res);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Simulation failed.");
      setSim(null);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="stack-lg">
      <Link to={`/players/${pid}`} className="back-link">
        &larr; Back to profile
      </Link>

      <div className="row-between">
        <div>
          <h1 className="page-title">Negotiation scenario</h1>
          <div className="page-subtitle">
            {profile ? profile.name : "Player"} &middot; current value{" "}
            {formatEuro(profile?.market_value_eur)}
          </div>
        </div>
      </div>

      <div className="sim-layout">
        <div>
          <div className="card">
            <h3 className="section-title">Model a destination club</h3>
            <DestinationPicker onChange={setDest} />
            <button
              className="btn primary"
              style={{ width: "100%", justifyContent: "center", marginTop: 12 }}
              disabled={!dest?.clubId || running}
              onClick={run}
            >
              {running ? "Reviewing precedents..." : "Run scenario"}
            </button>
            {dest && (
              <p className="faint" style={{ fontSize: 12.5, marginTop: 12 }}>
                Testing a move to <strong>{dest.label}</strong>. We measure how
                comparable players&apos; values moved 12 months after a similar
                transfer.
              </p>
            )}
          </div>

          {(dest || squadLoading || squad) && (
            <ClubSquadPanel
              squad={squad}
              loading={squadLoading}
              clubLabel={dest?.label ?? "club"}
            />
          )}
        </div>

        <div>
          {error && <ErrorState message={error} />}
          {running && <Loading label="Finding comparable transitions..." />}
          {!sim && !running && !error && (
            <div className="card center-state">
              Search a destination club, review their current squad, then run the
              simulation to see the forecast and real precedents.
            </div>
          )}
          {sim && !running && <SimulationResult sim={sim} />}
        </div>
      </div>
    </div>
  );
}

function SimulationResult({ sim }: { sim: TransitionSimulation }) {
  const dcls = deltaClass(sim.expected_delta_mid_pct);
  const scale = (pct: number) => Math.min(100, Math.max(0, (pct + 100) / 2));
  const lo = scale(sim.expected_delta_low_pct);
  const hi = scale(sim.expected_delta_high_pct);
  const mid = scale(sim.expected_delta_mid_pct);

  return (
    <div className="stack-lg">
      <div className="card pad-lg">
        <div className="row-between" style={{ marginBottom: 6 }}>
          <span className="section-title" style={{ margin: 0 }}>
            Predicted value in {sim.horizon_months} months &middot;{" "}
            {sim.destination.club_name ??
              (sim.destination.league_name
                ? titleCase(sim.destination.league_name)
                : "destination")}
          </span>
          <span className={`badge ${sim.confidence}`}>
            <span className="dot" /> {confidenceLabel(sim.confidence)} confidence
          </span>
        </div>

        <div className="forecast">
          <div className="range">
            {formatEuro(sim.predicted_low_eur)} &ndash;{" "}
            {formatEuro(sim.predicted_high_eur)}
          </div>
          <div className={`delta ${dcls}`}>
            {formatPct(sim.expected_delta_low_pct)} to{" "}
            {formatPct(sim.expected_delta_high_pct)} vs current value (midpoint{" "}
            {formatPct(sim.expected_delta_mid_pct)})
          </div>
        </div>

        <div className="range-viz">
          <div className="range-bar">
            <div
              className="range-span"
              style={{ left: `${lo}%`, width: `${Math.max(2, hi - lo)}%` }}
            />
            <div className="range-mid" style={{ left: `${mid}%` }} />
          </div>
          <div className="range-ticks">
            <span>-100%</span>
            <span>no change</span>
            <span>+100%</span>
          </div>
        </div>

        <div className="split">
          <div className="half up">
            <div className="big">{Math.round(sim.share_value_up * 100)}%</div>
            <div className="faint">of comps gained value</div>
          </div>
          <div className="half down">
            <div className="big">{Math.round(sim.share_value_down * 100)}%</div>
            <div className="faint">of comps lost value</div>
          </div>
          <div className="half">
            <div className="big">{sim.sample_size}</div>
            <div className="faint">comparable moves</div>
          </div>
        </div>

        {sim.uncertainty_note && (
          <div className="uncertainty">
            <span>⚠</span>
            <span>{sim.uncertainty_note}</span>
          </div>
        )}
      </div>

      <ReplacementPanel
        signingName={sim.player_name}
        clubName={sim.destination.club_name}
        candidates={sim.replacement_candidates ?? []}
      />

      <div className="card">
        <h3 className="section-title">The scout&apos;s read</h3>
        <p className="narrative">{sim.narrative}</p>
      </div>

      <div className="card">
        <div className="row-between" style={{ marginBottom: 14 }}>
          <h3 className="section-title" style={{ margin: 0 }}>
            Similar club moves &middot; real precedents
          </h3>
          <span className="faint" style={{ fontSize: 12.5 }}>
            matched on clubs &middot; value before &rarr; ~12 months after
          </span>
        </div>
        {sim.comparables.length === 0 && (
          <p className="faint">No comparable transitions found for this profile.</p>
        )}
        {sim.comparables.map((c, i) => (
          <div className="comp" key={`${c.player_name}-${i}`}>
            <div>
              <div className="cname">{c.player_name}</div>
              <div className="cmeta">
                {c.from_club_name ?? "Unknown"} &rarr; {c.to_club_name ?? "Unknown"}
              </div>
              <div className="cmeta faint">
                {titleCase(c.from_league_name)} &rarr; {titleCase(c.to_league_name)}
              </div>
              <div className="cmeta">
                {formatDate(c.transfer_date)} &middot; age {c.age_at_transfer} &middot;{" "}
                {Math.round(c.similarity * 100)}% match
              </div>
            </div>
            <BeforeAfterChart before={c.value_before_eur} after={c.value_after_eur} />
            <div className={`cdelta ${deltaClass(c.delta_pct)}`}>
              {formatPct(c.delta_pct)}
              <small>in {c.days_after} days</small>
            </div>
          </div>
        ))}
      </div>

      <div className="card">
        <h3 className="section-title">How this was calculated</h3>
        <ul className="method">
          {sim.method_notes.map((n, i) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
        <p className="faint" style={{ fontSize: 12.5, marginTop: 10 }}>
          Median outcome {formatPct(sim.median_delta_pct)} raw &middot;{" "}
          {formatPct(sim.median_delta_pct_adjusted)} adjusted for market inflation.
        </p>
      </div>
    </div>
  );
}
