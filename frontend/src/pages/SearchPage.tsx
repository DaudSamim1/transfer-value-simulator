import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { PlayerSummary } from "../api/types";
import { formatEuro, titleCase } from "../lib/format";
import { ErrorState, Loading } from "../components/States";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='46' height='46'><rect width='46' height='46' rx='23' fill='%231b2440'/><text x='50%' y='56%' font-size='18' fill='%236b789e' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PlayerSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const navigate = useNavigate();
  const debounce = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (query.trim().length < 2) {
      setResults([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setTouched(true);
    window.clearTimeout(debounce.current);
    debounce.current = window.setTimeout(async () => {
      try {
        const res = await api.searchPlayers(query.trim(), 25);
        setResults(res.results);
        setError(null);
      } catch (e) {
        setError(e instanceof ApiError ? e.message : "Search failed.");
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => window.clearTimeout(debounce.current);
  }, [query]);

  return (
    <>
      <section className="hero">
        <h1>Where does this player's value go next?</h1>
        <p>
          Search a player, see their profile in context, then simulate a move to
          any club or league &mdash; grounded in real, named historical
          transitions, not a black-box score.
        </p>
        <div className="search-box">
          <input
            autoFocus
            placeholder="Search a player  e.g. Bellingham, Osimhen, Wirtz..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </section>

      {error && <ErrorState message={error} />}
      {loading && <Loading label="Searching..." />}

      {!loading && (
        <div className="results">
          {results.map((p) => (
            <div
              key={p.player_id}
              className="player-row"
              onClick={() => navigate(`/players/${p.player_id}`)}
              role="button"
            >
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
              <div className="value">{formatEuro(p.market_value_eur)}</div>
            </div>
          ))}
          {touched && !loading && results.length === 0 && query.trim().length >= 2 && (
            <div className="center-state">No players match "{query}".</div>
          )}
        </div>
      )}
    </>
  );
}
