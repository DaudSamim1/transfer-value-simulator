import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type {
  ClubOption,
  PlayerProfile,
  PlayerSummary,
  SquadInvestmentBoard,
  TransitionSimulation,
} from "../api/types";
import { useDebouncedSearch } from "../hooks/useDebouncedSearch";
import {
  formatEuro,
  formatPctShare,
  titleCase,
} from "../lib/format";
import { CLUB_STORAGE_KEY } from "../lib/clubCache";
import { ErrorState, Loading } from "../components/States";
import SimulationResult from "../components/SimulationResult";
import PositionCompareCards, {
  compareFromProfile,
  compareFromSquadPlayer,
  type CompareCardPlayer,
} from "../components/PositionCompareCards";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'><rect width='40' height='40' rx='20' fill='%231a2e1f'/><text x='50%' y='56%' font-size='14' fill='%23c9a84c' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

const EMPTY_CLUBS: ClubOption[] = [];
const EMPTY_PLAYERS: PlayerSummary[] = [];

export default function SquadBoardPage() {
  const navigate = useNavigate();
  const [clubQuery, setClubQuery] = useState("");
  const [selectedClub, setSelectedClub] = useState<ClubOption | null>(null);
  const [board, setBoard] = useState<SquadInvestmentBoard | null>(null);
  const [loadingBoard, setLoadingBoard] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [positionFilter, setPositionFilter] = useState("");

  const [targetQuery, setTargetQuery] = useState("");
  const [selectedTarget, setSelectedTarget] = useState<PlayerSummary | null>(
    null
  );
  const [targetProfile, setTargetProfile] = useState<PlayerProfile | null>(null);
  const [sim, setSim] = useState<TransitionSimulation | null>(null);
  const [simRunning, setSimRunning] = useState(false);
  const [simError, setSimError] = useState<string | null>(null);

  const searchClubs = useCallback(
    (q: string, signal: AbortSignal) => api.searchClubs(q, 12, signal),
    []
  );

  const searchPlayers = useCallback(
    (q: string, signal: AbortSignal) =>
      api.searchPlayers(q, 12, signal).then((r) => r.results),
    []
  );

  const { results: clubs, loading: searching } = useDebouncedSearch(EMPTY_CLUBS, {
    query: selectedClub ? "" : clubQuery,
    search: searchClubs,
    delayMs: 350,
  });

  const { results: targets, loading: searchingTargets } = useDebouncedSearch(
    EMPTY_PLAYERS,
    {
      query: selectedTarget || !selectedClub ? "" : targetQuery,
      search: searchPlayers,
      delayMs: 350,
    }
  );

  // Restore last club from localStorage.
  useEffect(() => {
    const raw = localStorage.getItem(CLUB_STORAGE_KEY);
    if (!raw) return;
    const clubId = Number(raw);
    if (!Number.isFinite(clubId)) return;
    api
      .getSquadInvestment(clubId)
      .then((b) => {
        setSelectedClub({
          club_id: b.club.club_id,
          club_name: b.club.club_name,
          league_id: null,
          league_name: b.club.league_name,
          tier: b.club.league_tier,
        });
        setClubQuery(b.club.club_name);
        setBoard(b);
      })
      .catch(() => localStorage.removeItem(CLUB_STORAGE_KEY));
  }, []);

  useEffect(() => {
    if (!selectedClub) {
      setBoard(null);
      return;
    }
    const controller = new AbortController();
    setLoadingBoard(true);
    setError(null);
    api
      .getSquadInvestment(selectedClub.club_id, 60, controller.signal)
      .then((b) => {
        setBoard(b);
        localStorage.setItem(CLUB_STORAGE_KEY, String(selectedClub.club_id));
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        setError(
          e instanceof ApiError ? e.message : "Failed to load squad board."
        );
        setBoard(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingBoard(false);
      });
    return () => controller.abort();
  }, [selectedClub]);

  // Load target profile + run simulation when target + club are set.
  useEffect(() => {
    if (!selectedClub || !selectedTarget) {
      setTargetProfile(null);
      setSim(null);
      setSimError(null);
      return;
    }

    let cancelled = false;
    setSimRunning(true);
    setSimError(null);
    setSim(null);

    Promise.all([
      api.getProfile(selectedTarget.player_id),
      api.simulate(selectedTarget.player_id, { clubId: selectedClub.club_id }),
    ])
      .then(([profile, simulation]) => {
        if (cancelled) return;
        setTargetProfile(profile);
        setSim(simulation);
      })
      .catch((e) => {
        if (cancelled) return;
        setSimError(
          e instanceof ApiError ? e.message : "Simulation failed."
        );
        setTargetProfile(null);
        setSim(null);
      })
      .finally(() => {
        if (!cancelled) setSimRunning(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedClub, selectedTarget]);

  function selectClub(c: ClubOption) {
    setSelectedClub(c);
    setClubQuery(c.club_name);
    setPositionFilter("");
    clearTarget();
  }

  function clearClub() {
    setSelectedClub(null);
    setClubQuery("");
    setBoard(null);
    clearTarget();
    localStorage.removeItem(CLUB_STORAGE_KEY);
  }

  function selectTarget(p: PlayerSummary) {
    setSelectedTarget(p);
    setTargetQuery(p.name);
  }

  function clearTarget() {
    setSelectedTarget(null);
    setTargetQuery("");
    setTargetProfile(null);
    setSim(null);
    setSimError(null);
  }

  const players =
    board?.players.filter((p) => {
      if (!positionFilter) return true;
      const pos = (p.position ?? "").toLowerCase();
      return pos.includes(positionFilter.toLowerCase());
    }) ?? [];

  const club = board?.club;

  const compareCards: CompareCardPlayer[] = useMemo(() => {
    if (!targetProfile || !board) return [];
    const position = targetProfile.position;
    const signing = compareFromProfile(targetProfile);

    const samePos = board.players
      .filter(
        (p) =>
          p.player_id !== targetProfile.player_id &&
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
  }, [targetProfile, board]);

  return (
    <div className="stack-lg">
      <section className="hot-hero">
        <span className="hero-eyebrow">Squad investment</span>
        <h1>
          Your club
          <em> at a glance</em>
        </h1>
        <p>
          Pick your team, review the roster, then model a signing against your
          squad — same-position comparisons plus the full transition forecast.
        </p>
      </section>

      <div className="card pad-lg">
        <label className="hot-filter" style={{ width: "100%" }}>
          <span>Search your club</span>
          <input
            placeholder="e.g. Arsenal, Bayern, Napoli..."
            value={clubQuery}
            onChange={(e) => {
              setClubQuery(e.target.value);
              if (selectedClub) {
                setSelectedClub(null);
                setBoard(null);
                clearTarget();
              }
            }}
            style={{
              background: "rgba(0,0,0,0.25)",
              border: "1px solid var(--border-soft)",
              color: "var(--text)",
              borderRadius: 10,
              padding: "12px 14px",
              font: "inherit",
              width: "100%",
            }}
          />
        </label>

        {selectedClub && (
          <div className="dest-selected" style={{ marginTop: 12 }}>
            <div>
              <div className="name">{selectedClub.club_name}</div>
              <div className="meta">
                {titleCase(selectedClub.league_name) || "Unknown league"}
                {selectedClub.tier ? ` · Tier ${selectedClub.tier}` : ""}
              </div>
            </div>
            <button type="button" className="btn ghost" onClick={clearClub}>
              Change
            </button>
          </div>
        )}

        {!selectedClub && clubQuery.trim().length >= 2 && (
          <div className="picker-results" style={{ marginTop: 10 }}>
            {searching && <div className="faint">Searching clubs...</div>}
            {!searching &&
              clubs.map((c) => (
                <button
                  key={c.club_id}
                  type="button"
                  className="picker-row"
                  onClick={() => selectClub(c)}
                >
                  <span className="name">{c.club_name}</span>
                  <span className="meta">
                    {titleCase(c.league_name) || "Unknown"}
                    {c.tier ? ` · Tier ${c.tier}` : ""}
                  </span>
                </button>
              ))}
            {!searching && clubs.length === 0 && (
              <div className="faint">No clubs match that name.</div>
            )}
          </div>
        )}
      </div>

      {error && <ErrorState message={error} />}
      {loadingBoard && <Loading label="Loading squad investment board..." />}

      {!loadingBoard && club && board && (
        <>
          <div className="card pad-lg">
            <div className="row-between" style={{ marginBottom: 16 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 22 }}>{club.club_name}</h2>
                <div className="muted" style={{ marginTop: 4 }}>
                  {titleCase(club.league_name) || "Unknown league"}
                  {club.league_tier ? ` · Tier ${club.league_tier}` : ""}
                  {club.season != null ? ` · Season ${club.season}` : ""}
                </div>
              </div>
              <span className="tier">{club.squad_size} players</span>
            </div>

            <div className="stat-grid">
              <div className="stat stat-money">
                <div className="k">Squad value</div>
                <div className="v">{formatEuro(club.total_market_value_eur)}</div>
              </div>
              <div className="stat stat-money">
                <div className="k">Avg player value</div>
                <div className="v">{formatEuro(club.average_player_value_eur)}</div>
              </div>
              <div className="stat">
                <div className="k">Average age</div>
                <div className="v">{club.average_age ?? "-"}</div>
              </div>
              <div className="stat stat-money">
                <div className="k">Club net spend</div>
                <div className="v">
                  {formatEuro(club.net_transfer_record_eur)}
                </div>
              </div>
              <div className="stat stat-money">
                <div className="k">
                  Wage bill
                  {club.wage_coverage > 0
                    ? ` (${club.wage_coverage} known)`
                    : ""}
                </div>
                <div className="v">
                  {formatEuro(club.estimated_wage_bill_eur)}
                </div>
              </div>
              {club.stadium_name && (
                <div className="stat">
                  <div className="k">Stadium</div>
                  <div className="v" style={{ fontSize: 14, lineHeight: 1.35 }}>
                    {club.stadium_name}
                    {club.stadium_seats
                      ? ` · ${club.stadium_seats.toLocaleString("en-GB")}`
                      : ""}
                  </div>
                </div>
              )}
              {club.foreigners_percentage != null && (
                <div className="stat">
                  <div className="k">Foreign players</div>
                  <div className="v">
                    {club.foreigners_percentage.toFixed(0)}%
                  </div>
                </div>
              )}
            </div>

            {club.positions.length > 0 && (
              <div className="squad-pos-row">
                {club.positions.map((pos) => (
                  <button
                    key={pos.position}
                    type="button"
                    className={
                      positionFilter === pos.position
                        ? "feature-chip active-chip"
                        : "feature-chip"
                    }
                    onClick={() =>
                      setPositionFilter(
                        positionFilter === pos.position ? "" : pos.position
                      )
                    }
                  >
                    {pos.position} · {pos.count} ·{" "}
                    {formatEuro(pos.total_value_eur)}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Simulate a signing into this club */}
          <div className="card pad-lg">
            <h3 className="section-title">Simulate a signing into {club.club_name}</h3>
            <p className="faint" style={{ fontSize: 13, marginTop: -4, marginBottom: 14 }}>
              Search a transfer target. We compare them with same-position
              squad players and run the value transition forecast for a move
              here.
            </p>

            <label className="hot-filter" style={{ width: "100%" }}>
              <span>Signing target</span>
              <input
                placeholder="e.g. Wirtz, Osimhen, Bellingham..."
                value={targetQuery}
                onChange={(e) => {
                  setTargetQuery(e.target.value);
                  if (selectedTarget) clearTarget();
                }}
                style={{
                  background: "rgba(0,0,0,0.25)",
                  border: "1px solid var(--border-soft)",
                  color: "var(--text)",
                  borderRadius: 10,
                  padding: "12px 14px",
                  font: "inherit",
                  width: "100%",
                }}
              />
            </label>

            {selectedTarget && (
              <div className="dest-selected" style={{ marginTop: 12 }}>
                <div>
                  <div className="name">{selectedTarget.name}</div>
                  <div className="meta">
                    {selectedTarget.sub_position ?? selectedTarget.position} ·{" "}
                    {selectedTarget.club_name ?? "Free agent"} ·{" "}
                    {formatEuro(selectedTarget.market_value_eur)}
                  </div>
                </div>
                <button type="button" className="btn ghost" onClick={clearTarget}>
                  Change
                </button>
              </div>
            )}

            {!selectedTarget && targetQuery.trim().length >= 2 && (
              <div className="picker-results" style={{ marginTop: 10 }}>
                {searchingTargets && (
                  <div className="faint">Searching players...</div>
                )}
                {!searchingTargets &&
                  targets
                    .filter((p) => p.player_id) // keep all; club filter optional
                    .map((p) => (
                      <button
                        key={p.player_id}
                        type="button"
                        className="picker-row"
                        onClick={() => selectTarget(p)}
                      >
                        <span className="name">{p.name}</span>
                        <span className="meta">
                          {p.sub_position ?? p.position} ·{" "}
                          {p.club_name ?? "Free agent"} ·{" "}
                          {formatEuro(p.market_value_eur)}
                        </span>
                      </button>
                    ))}
                {!searchingTargets && targets.length === 0 && (
                  <div className="faint">No players match that name.</div>
                )}
              </div>
            )}
          </div>

          {simError && <ErrorState message={simError} />}
          {simRunning && (
            <Loading label="Comparing squad impact and running scenario..." />
          )}

          {!simRunning && selectedTarget && (
            <>
              <PositionCompareCards
                clubName={club.club_name}
                players={compareCards}
              />
              {sim && <SimulationResult sim={sim} />}
            </>
          )}

          <div className="card">
            <div className="row-between" style={{ marginBottom: 12 }}>
              <h3 className="section-title" style={{ margin: 0 }}>
                Squad roster
              </h3>
              <span className="faint" style={{ fontSize: 12 }}>
                {players.length} shown · sorted by market value
              </span>
            </div>

            {players.length === 0 ? (
              <p className="faint">No players match this filter.</p>
            ) : (
              <div className="squad-board-list">
                {players.map((p) => (
                  <button
                    key={p.player_id}
                    type="button"
                    className="squad-board-row"
                    onClick={() => navigate(`/players/${p.player_id}`)}
                  >
                    <img
                      className="avatar sm"
                      src={p.image_url ?? FALLBACK_AVATAR}
                      onError={(e) => {
                        e.currentTarget.src = FALLBACK_AVATAR;
                      }}
                      alt=""
                    />
                    <div className="who">
                      <div className="name">{p.name}</div>
                      <div className="meta">
                        {p.sub_position ?? p.position ?? "—"}
                        {p.age != null ? ` · ${p.age}y` : ""}
                        {p.contract_years_remaining != null
                          ? ` · ${p.contract_years_remaining.toFixed(1)}y left`
                          : ""}
                      </div>
                    </div>
                    <div className="squad-board-metrics">
                      <div>
                        <span className="k">Value</span>
                        <span className="v">
                          {formatEuro(p.market_value_eur)}
                        </span>
                      </div>
                      {p.annual_wage_eur != null && (
                        <div>
                          <span className="k">Wage</span>
                          <span className="v">
                            {formatEuro(p.annual_wage_eur)}
                          </span>
                        </div>
                      )}
                      {p.minutes_share != null && (
                        <div>
                          <span className="k">Mins</span>
                          <span className="v">
                            {formatPctShare(p.minutes_share)}
                          </span>
                        </div>
                      )}
                      {p.xg_per90 != null && (
                        <div>
                          <span className="k">xG/90</span>
                          <span className="v">{p.xg_per90.toFixed(2)}</span>
                        </div>
                      )}
                      {p.goals_per90 != null && (
                        <div>
                          <span className="k">G/90</span>
                          <span className="v">{p.goals_per90.toFixed(2)}</span>
                        </div>
                      )}
                      {p.goal_contributions_per90_pct != null && (
                        <div>
                          <span className="k">Output %ile</span>
                          <span className="v">
                            {p.goal_contributions_per90_pct.toFixed(0)}
                          </span>
                        </div>
                      )}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {board.method_notes?.length ? (
            <div className="faint" style={{ fontSize: 12, lineHeight: 1.5 }}>
              {board.method_notes.map((n) => (
                <div key={n}>{n}</div>
              ))}
            </div>
          ) : null}

          <p className="faint" style={{ fontSize: 13 }}>
            Looking for buy targets?{" "}
            <Link to="/hot-players" style={{ color: "var(--gold)" }}>
              Open Hot Players
            </Link>
          </p>
        </>
      )}
    </div>
  );
}
