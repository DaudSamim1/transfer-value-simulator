import { useCallback, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { PlayerSummary } from "../api/types";
import { useDebouncedSearch } from "../hooks/useDebouncedSearch";
import { formatEuro, titleCase } from "../lib/format";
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

  return (
    <>
      <section className="hero">
        <span className="hero-eyebrow">Transfer negotiation support</span>
        <h1>
          If we sign this player,
          <em> what happens to their value?</em>
        </h1>
        <p>
          Built for the boardroom, not the data science lab. Search a target,
          review their profile in plain context, then stress-test a move with
          real named precedents — the kind of evidence you can bring into a
          negotiation.
        </p>

        <div className="hero-features">
          <span className="feature-chip">Named historical comps</span>
          <span className="feature-chip">Value range, not a guess</span>
          <span className="feature-chip">Honest uncertainty</span>
        </div>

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

      {error && <ErrorState message={error} />}
      {loading && <Loading label="Searching squad database..." />}

      {!loading && sortedResults.length > 0 && (
        <div className="results-header">
          <span className="results-count">
            {sortedResults.length} player{sortedResults.length !== 1 ? "s" : ""} found
          </span>
          <span className="results-sort">Sorted by market value · highest first</span>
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
          {searched && !loading && sortedResults.length === 0 && query.trim().length >= 2 && (
            <div className="center-state card empty-search">
              No players match &ldquo;{query}&rdquo;. Try a surname or full name.
            </div>
          )}
        </div>
      )}
    </>
  );
}
