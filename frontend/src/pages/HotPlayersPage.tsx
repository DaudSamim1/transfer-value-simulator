import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { HotPlayerCard } from "../api/types";
import {
  formatEuro,
  formatPct,
  formatPctShare,
  titleCase,
} from "../lib/format";
import { ErrorState, Loading } from "../components/States";

const FALLBACK_AVATAR =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    "<svg xmlns='http://www.w3.org/2000/svg' width='56' height='56'><rect width='56' height='56' rx='14' fill='%231b2440'/><text x='50%' y='58%' font-size='22' fill='%236b789e' text-anchor='middle' font-family='sans-serif'>?</text></svg>"
  );

type SortMode = "opportunity" | "rising" | "bargain" | "expiring";

const SORT_OPTIONS: { id: SortMode; label: string }[] = [
  { id: "opportunity", label: "Best opportunity" },
  { id: "rising", label: "Fastest risers" },
  { id: "bargain", label: "Biggest discount" },
  { id: "expiring", label: "Expiring deals" },
];

const POSITION_OPTIONS = [
  { id: "", label: "All positions" },
  { id: "Attack", label: "Attack" },
  { id: "Midfield", label: "Midfield" },
  { id: "Defender", label: "Defender" },
  { id: "Goalkeeper", label: "Goalkeeper" },
];

export default function HotPlayersPage() {
  const navigate = useNavigate();
  const [sort, setSort] = useState<SortMode>("opportunity");
  const [position, setPosition] = useState("");
  const [maxAge, setMaxAge] = useState<number | "">("");
  const [maxValue, setMaxValue] = useState<number | "">("");
  const [players, setPlayers] = useState<HotPlayerCard[]>([]);
  const [notes, setNotes] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    api
      .getHotPlayers(
        {
          limit: 48,
          sort,
          position: position || undefined,
          maxAge: maxAge === "" ? undefined : maxAge,
          maxValueEur: maxValue === "" ? undefined : maxValue,
        },
        controller.signal
      )
      .then((res) => {
        setPlayers(res.results);
        setNotes(res.method_notes ?? []);
        setError(null);
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        setError(e instanceof ApiError ? e.message : "Failed to load hot players.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [sort, position, maxAge, maxValue]);

  const subtitle = useMemo(() => {
    if (sort === "rising") return "Sorted by ~12-month market-value rise";
    if (sort === "bargain") return "Sorted by discount below career peak";
    if (sort === "expiring") return "Sorted by shortest remaining contract";
    return "Sorted by explainable opportunity score";
  }, [sort]);

  return (
    <div className="stack-lg">
      <section className="hot-hero">
        <span className="hero-eyebrow">Buy low · sell high</span>
        <h1>
          Hot Players
          <em> value opportunities</em>
        </h1>
        <p>
          A discovery board for targets that look underpriced relative to peak
          value, momentum, age window, contract, minutes, and xG — with reasons
          you can take into the room.
        </p>
      </section>

      <div className="hot-filters card pad-lg">
        <div className="hot-filter-row">
          <label className="hot-filter">
            <span>Sort</span>
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value as SortMode)}
            >
              {SORT_OPTIONS.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <label className="hot-filter">
            <span>Position</span>
            <select
              value={position}
              onChange={(e) => setPosition(e.target.value)}
            >
              {POSITION_OPTIONS.map((o) => (
                <option key={o.id || "all"} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <label className="hot-filter">
            <span>Max age</span>
            <select
              value={maxAge === "" ? "" : String(maxAge)}
              onChange={(e) =>
                setMaxAge(e.target.value === "" ? "" : Number(e.target.value))
              }
            >
              <option value="">Any</option>
              <option value="23">23</option>
              <option value="25">25</option>
              <option value="27">27</option>
              <option value="30">30</option>
            </select>
          </label>
          <label className="hot-filter">
            <span>Max value</span>
            <select
              value={maxValue === "" ? "" : String(maxValue)}
              onChange={(e) =>
                setMaxValue(e.target.value === "" ? "" : Number(e.target.value))
              }
            >
              <option value="">Any</option>
              <option value="10000000">€10M</option>
              <option value="25000000">€25M</option>
              <option value="50000000">€50M</option>
              <option value="80000000">€80M</option>
            </select>
          </label>
        </div>
        <div className="faint" style={{ fontSize: 12, marginTop: 10 }}>
          {subtitle}
        </div>
      </div>

      {error && <ErrorState message={error} />}
      {loading && <Loading label="Scoring opportunity board..." />}

      {!loading && !error && (
        <>
          <div className="results-header">
            <span className="results-count">
              {players.length} hot player{players.length !== 1 ? "s" : ""}
            </span>
            <Link to="/" className="back-link" style={{ margin: 0 }}>
              Search by name →
            </Link>
          </div>

          <div className="hot-grid">
            {players.map((p, index) => (
              <article
                key={p.player_id}
                className="hot-card"
                onClick={() => navigate(`/players/${p.player_id}`)}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter") navigate(`/players/${p.player_id}`);
                }}
              >
                <div className="hot-card-top">
                  <span className="hot-rank">#{index + 1}</span>
                  <span className="hot-score">
                    {p.opportunity_score.toFixed(0)}
                    <small>score</small>
                  </span>
                </div>
                <div className="hot-card-head">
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
                      {p.club_name ?? "Free agent"} ·{" "}
                      {titleCase(p.league_name) || "Unknown"}
                      {p.age != null ? ` · ${p.age}y` : ""}
                    </div>
                  </div>
                </div>

                <div className="hot-metrics">
                  <div>
                    <span className="k">Value</span>
                    <span className="v">{formatEuro(p.market_value_eur)}</span>
                  </div>
                  <div>
                    <span className="k">vs peak</span>
                    <span className="v">
                      {p.discount_to_peak_pct != null
                        ? `−${p.discount_to_peak_pct.toFixed(0)}%`
                        : "-"}
                    </span>
                  </div>
                  <div>
                    <span className="k">Momentum</span>
                    <span
                      className={`v ${
                        (p.momentum_pct ?? 0) > 3
                          ? "pos"
                          : (p.momentum_pct ?? 0) < -3
                            ? "neg"
                            : ""
                      }`}
                    >
                      {formatPct(p.momentum_pct)}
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
                  {p.xg_per90 != null && (
                    <div>
                      <span className="k">xG/90</span>
                      <span className="v">{p.xg_per90.toFixed(2)}</span>
                    </div>
                  )}
                  {p.minutes_share != null && (
                    <div>
                      <span className="k">Mins</span>
                      <span className="v">{formatPctShare(p.minutes_share)}</span>
                    </div>
                  )}
                  {p.annual_wage_eur != null && (
                    <div>
                      <span className="k">Wage</span>
                      <span className="v">{formatEuro(p.annual_wage_eur)}</span>
                    </div>
                  )}
                  {p.release_clause_eur != null && (
                    <div>
                      <span className="k">Clause</span>
                      <span className="v">{formatEuro(p.release_clause_eur)}</span>
                    </div>
                  )}
                </div>

                {p.why.length > 0 && (
                  <ul className="hot-why">
                    {p.why.slice(0, 3).map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                )}

                <div className="hot-card-actions">
                  <button
                    className="btn ghost"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/players/${p.player_id}`);
                    }}
                  >
                    Profile
                  </button>
                  <button
                    className="btn primary"
                    onClick={(e) => {
                      e.stopPropagation();
                      navigate(`/players/${p.player_id}/simulate`);
                    }}
                  >
                    Model transfer
                  </button>
                </div>
              </article>
            ))}
          </div>

          {notes.length > 0 && (
            <div className="faint" style={{ fontSize: 12, lineHeight: 1.5 }}>
              {notes.map((n) => (
                <div key={n}>{n}</div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
