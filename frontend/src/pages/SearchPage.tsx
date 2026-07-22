import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { HotPlayerCard, PlayerSummary } from "../api/types";
import { useDebouncedSearch } from "../hooks/useDebouncedSearch";
import { formatEuro, formatPct, titleCase } from "../lib/format";
import { ErrorState, Loading } from "../components/States";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='46' height='46'><rect width='46' height='46' rx='23' fill='%231a2e1f'/><text x='50%' y='56%' font-size='18' fill='%23c9a84c' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

const EMPTY_RESULTS: PlayerSummary[] = [];

function sortByValue(players: PlayerSummary[]): PlayerSummary[] {
  return [...players].sort((a, b) => {
    const av = a.market_value_eur ?? -1;
    const bv = b.market_value_eur ?? -1;
    return bv - av;
  });
}

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const navigate = useNavigate();
  const [hotPreview, setHotPreview] = useState<HotPlayerCard[]>([]);
  const [hotLoading, setHotLoading] = useState(true);

  const searchFn = useCallback(
    (q: string, signal: AbortSignal) =>
      api.searchPlayers(q, 25, signal).then((res) => sortByValue(res.results)),
    []
  );

  const { results, loading, error, searched } = useDebouncedSearch(
    EMPTY_RESULTS,
    { query, search: searchFn, delayMs: 400 }
  );

  const sortedResults = useMemo(() => sortByValue(results), [results]);
  const searching = query.trim().length >= 2;

  useEffect(() => {
    const controller = new AbortController();
    setHotLoading(true);
    api
      .getHotPlayers({ limit: 3, sort: "opportunity" }, controller.signal)
      .then((res) => setHotPreview(res.results.slice(0, 3)))
      .catch(() => setHotPreview([]))
      .finally(() => {
        if (!controller.signal.aborted) setHotLoading(false);
      });
    return () => controller.abort();
  }, []);

  return (
    <>
      <section className="hero hero-home">
        <span className="hero-eyebrow">Transfer negotiation support</span>
        <h1>
          If we sign this player,
          <em> what happens to their value?</em>
        </h1>
        <p>
          Search a target, review the profile, then stress-test a move with named
          historical comps — boardroom evidence, not a black-box guess.
        </p>

        <div className="search-box">
          <span className="search-icon" aria-hidden="true">
            ⌕
          </span>
          <input
            autoFocus
            placeholder="Find a player — e.g. Bellingham, Osimhen, Wirtz..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </section>

      {!searching && (
        <section className="home-hot">
          <div className="home-hot-header">
            <div>
              <h2 className="section-title" style={{ marginBottom: 4 }}>
                Hot Players
              </h2>
              <p className="faint" style={{ margin: 0, fontSize: 13 }}>
                Top opportunities right now — open the full board
              </p>
            </div>
            <Link to="/hot-players" className="home-hot-link">
              View all →
            </Link>
          </div>

          {hotLoading && <Loading label="Loading hot targets..." />}

          {!hotLoading && hotPreview.length > 0 && (
            <div className="home-hot-grid">
              {hotPreview.map((p, index) => (
                <article
                  key={p.player_id}
                  className="home-hot-card"
                  onClick={() => navigate(`/players/${p.player_id}`)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") navigate(`/players/${p.player_id}`);
                  }}
                >
                  <div className="home-hot-card-top">
                    <span className="hot-rank">#{index + 1}</span>
                    <span className="home-hot-score">
                      {p.opportunity_score.toFixed(0)}
                    </span>
                  </div>
                  <div className="home-hot-card-body">
                    <img
                      className="avatar"
                      src={p.image_url ?? FALLBACK_AVATAR}
                      onError={(e) => (e.currentTarget.src = FALLBACK_AVATAR)}
                      alt=""
                    />
                    <div>
                      <div className="name">{p.name}</div>
                      <div className="meta">
                        {p.sub_position ?? p.position ?? "-"} ·{" "}
                        {p.club_name ?? "Free agent"}
                      </div>
                    </div>
                  </div>
                  <div className="home-hot-stats">
                    <span>{formatEuro(p.market_value_eur)}</span>
                    <span
                      className={
                        (p.momentum_pct ?? 0) > 3
                          ? "pos"
                          : (p.momentum_pct ?? 0) < -3
                            ? "neg"
                            : ""
                      }
                    >
                      {formatPct(p.momentum_pct)}
                    </span>
                  </div>
                  {p.why[0] && <p className="home-hot-why">{p.why[0]}</p>}
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {error && <ErrorState message={error} />}
      {loading && searching && <Loading label="Searching squad database..." />}

      {!loading && sortedResults.length > 0 && (
        <div className="results-header">
          <span className="results-count">
            {sortedResults.length} player
            {sortedResults.length !== 1 ? "s" : ""} found
          </span>
          <span className="results-sort">
            Sorted by market value · highest first
          </span>
        </div>
      )}

      {!loading && (
        <div className="results">
          {sortedResults.map((p, index) => (
            <div
              key={p.player_id}
              className="player-row"
              onClick={() => navigate(`/players/${p.player_id}`)}
              role="button"
            >
              <span className="rank-badge">{index + 1}</span>
              <img
                className="avatar"
                src={p.image_url ?? FALLBACK_AVATAR}
                onError={(e) => (e.currentTarget.src = FALLBACK_AVATAR)}
                alt=""
              />
              <div className="who">
                <div className="name">{p.name}</div>
                <div className="meta">
                  {p.sub_position ?? p.position ?? "-"} &middot;{" "}
                  {p.club_name ?? "Free agent"} &middot;{" "}
                  {titleCase(p.league_name) || "Unknown league"}
                  {p.age ? ` · ${p.age}y` : ""}
                </div>
              </div>
              <div className="value-pill">
                <span className="value-label">Market value</span>
                <span className="value">{formatEuro(p.market_value_eur)}</span>
              </div>
            </div>
          ))}
          {searched &&
            !loading &&
            sortedResults.length === 0 &&
            query.trim().length >= 2 && (
              <div className="center-state card empty-search">
                No players match &ldquo;{query}&rdquo;. Try a surname or full
                name.
              </div>
            )}
        </div>
      )}
    </>
  );
}
