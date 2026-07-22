import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type {
  ClubSquad,
  PlayerProfile,
  SquadInvestmentBoard,
  TransitionSimulation,
} from "../api/types";
import { formatEuro } from "../lib/format";
import { CLUB_STORAGE_KEY } from "../lib/clubCache";
import { ErrorState, Loading } from "../components/States";
import DestinationPicker, {
  DestinationSelection,
} from "../components/DestinationPicker";
import ClubSquadPanel from "../components/ClubSquadPanel";
import SimulationResult from "../components/SimulationResult";
import PositionCompareCards, {
  compareFromProfile,
  compareFromSquadPlayer,
  type CompareCardPlayer,
} from "../components/PositionCompareCards";

export default function SimulatorPage() {
  const { playerId } = useParams();
  const pid = Number(playerId);
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [dest, setDest] = useState<DestinationSelection | null>(null);
  const [cachedDest, setCachedDest] = useState<DestinationSelection | null>(
    null
  );
  const [squad, setSquad] = useState<ClubSquad | null>(null);
  const [investment, setInvestment] = useState<SquadInvestmentBoard | null>(
    null
  );
  const [squadLoading, setSquadLoading] = useState(false);
  const [sim, setSim] = useState<TransitionSimulation | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getProfile(pid).then(setProfile).catch(() => setProfile(null));
  }, [pid]);

  // Prefill destination from My Squad cache.
  useEffect(() => {
    const raw = localStorage.getItem(CLUB_STORAGE_KEY);
    if (!raw) return;
    const clubId = Number(raw);
    if (!Number.isFinite(clubId)) return;
    api
      .getSquadInvestment(clubId)
      .then((board) => {
        const sel: DestinationSelection = {
          clubId: board.club.club_id,
          label: board.club.club_name,
          leagueName: board.club.league_name,
          tier: board.club.league_tier,
        };
        setCachedDest(sel);
        setDest(sel);
        setInvestment(board);
      })
      .catch(() => {
        /* ignore stale cache */
      });
  }, []);

  useEffect(() => {
    setSim(null);
    setError(null);
    if (!dest?.clubId) {
      setSquad(null);
      setInvestment(null);
      setSquadLoading(false);
      return;
    }

    const controller = new AbortController();
    setSquadLoading(true);
    setSquad(null);

    Promise.all([
      api.getClubSquad(dest.clubId, 40, controller.signal),
      api.getSquadInvestment(dest.clubId, 60, controller.signal),
    ])
      .then(([squadData, board]) => {
        if (controller.signal.aborted) return;
        setSquad(squadData);
        setInvestment(board);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setSquad(null);
        setInvestment(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setSquadLoading(false);
      });

    return () => controller.abort();
  }, [dest?.clubId]);

  const compareCards: CompareCardPlayer[] = useMemo(() => {
    if (!profile || !investment) return [];
    const position = profile.position;
    const signing = compareFromProfile(profile);
    const samePos = investment.players
      .filter(
        (p) =>
          p.player_id !== profile.player_id &&
          position != null &&
          (p.position ?? "").toLowerCase() === position.toLowerCase()
      )
      .slice(0, 4)
      .map((p, i) =>
        compareFromSquadPlayer(
          p,
          i === 0 ? "Primary incumbent" : "Same position"
        )
      );
    return [signing, ...samePos];
  }, [profile, investment]);

  async function run() {
    if (!dest?.clubId) return;
    setRunning(true);
    setError(null);
    try {
      localStorage.setItem(CLUB_STORAGE_KEY, String(dest.clubId));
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
            {cachedDest && !dest && (
              <p className="faint" style={{ fontSize: 12.5, marginBottom: 10 }}>
                Loading your saved club from My Squad…
              </p>
            )}
            <DestinationPicker
              key={cachedDest?.clubId ?? "empty"}
              initialSelection={cachedDest}
              onChange={setDest}
            />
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
                Testing a move to <strong>{dest.label}</strong>
                {cachedDest?.clubId === dest.clubId
                  ? " (from My Squad)"
                  : ""}
                . We measure how comparable players&apos; values moved 12 months
                after a similar transfer.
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
              {dest
                ? `Destination set to ${dest.label}. Run the scenario to see the forecast, position comparison, and real precedents.`
                : "Search a destination club (or pick one on My Squad first), then run the simulation."}
            </div>
          )}
          {sim && !running && (
            <div className="stack-lg">
              <PositionCompareCards
                clubName={dest?.label ?? sim.destination.club_name ?? "club"}
                players={compareCards}
              />
              <SimulationResult sim={sim} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
