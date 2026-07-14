import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { ClubOption, LeagueOption } from "../api/types";
import { useDebouncedSearch } from "../hooks/useDebouncedSearch";
import { titleCase } from "../lib/format";

export interface DestinationSelection {
  clubId?: number;
  leagueId?: string;
  label: string;
}

const EMPTY_CLUBS: ClubOption[] = [];

export default function DestinationPicker({
  onChange,
}: {
  onChange: (sel: DestinationSelection | null) => void;
}) {
  const [mode, setMode] = useState<"league" | "club">("league");
  const [leagues, setLeagues] = useState<LeagueOption[]>([]);
  const [clubQuery, setClubQuery] = useState("");

  useEffect(() => {
    api.listLeagues().then(setLeagues).catch(() => setLeagues([]));
  }, []);

  const searchClubs = useCallback(
    (q: string, signal: AbortSignal) => api.searchClubs(q, 15, signal),
    []
  );

  const { results: clubs } = useDebouncedSearch(EMPTY_CLUBS, {
    query: mode === "club" ? clubQuery : "",
    search: searchClubs,
    delayMs: 400,
  });

  return (
    <div>
      <div className="seg">
        <button
          className={mode === "league" ? "active" : ""}
          onClick={() => {
            setMode("league");
            onChange(null);
          }}
        >
          Destination league
        </button>
        <button
          className={mode === "club" ? "active" : ""}
          onClick={() => {
            setMode("club");
            onChange(null);
          }}
        >
          Specific club
        </button>
      </div>

      {mode === "league" ? (
        <div className="field">
          <label>Pick a destination league</label>
          <select
            className="league-select"
            defaultValue=""
            onChange={(e) => {
              const lg = leagues.find((l) => l.league_id === e.target.value);
              onChange(
                lg
                  ? { leagueId: lg.league_id, label: titleCase(lg.league_name) }
                  : null
              );
            }}
          >
            <option value="" disabled>
              Select a league...
            </option>
            {[1, 2, 3, 4, 5].map((tier) => {
              const inTier = leagues.filter((l) => l.tier === tier);
              if (inTier.length === 0) return null;
              return (
                <optgroup key={tier} label={`Tier ${tier}`}>
                  {inTier.map((l) => (
                    <option key={l.league_id} value={l.league_id}>
                      {titleCase(l.league_name)}
                      {l.country_name ? ` (${l.country_name})` : ""}
                    </option>
                  ))}
                </optgroup>
              );
            })}
          </select>
        </div>
      ) : (
        <div className="field">
          <label>Search a destination club</label>
          <input
            placeholder="e.g. Arsenal, Bayern, Napoli..."
            value={clubQuery}
            onChange={(e) => setClubQuery(e.target.value)}
          />
          {clubs.length > 0 && (
            <div className="results" style={{ marginTop: 10 }}>
              {clubs.map((c) => (
                <div
                  key={c.club_id}
                  className="player-row"
                  role="button"
                  onClick={() => {
                    onChange({ clubId: c.club_id, label: c.club_name });
                    setClubQuery(c.club_name);
                  }}
                >
                  <div className="who">
                    <div className="name">{c.club_name}</div>
                    <div className="meta">
                      {titleCase(c.league_name) || "Unknown league"}
                      {c.tier ? ` · Tier ${c.tier}` : ""}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
