import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { ClubOption, LeagueOption } from "../api/types";
import { titleCase } from "../lib/format";

export interface DestinationSelection {
  clubId?: number;
  leagueId?: string;
  label: string;
}

export default function DestinationPicker({
  onChange,
}: {
  onChange: (sel: DestinationSelection | null) => void;
}) {
  const [mode, setMode] = useState<"league" | "club">("league");
  const [leagues, setLeagues] = useState<LeagueOption[]>([]);
  const [clubQuery, setClubQuery] = useState("");
  const [clubs, setClubs] = useState<ClubOption[]>([]);
  const debounce = useRef<number | undefined>(undefined);

  useEffect(() => {
    api.listLeagues().then(setLeagues).catch(() => setLeagues([]));
  }, []);

  useEffect(() => {
    if (mode !== "club" || clubQuery.trim().length < 2) {
      setClubs([]);
      return;
    }
    window.clearTimeout(debounce.current);
    debounce.current = window.setTimeout(() => {
      api.searchClubs(clubQuery.trim(), 15).then(setClubs).catch(() => setClubs([]));
    }, 250);
    return () => window.clearTimeout(debounce.current);
  }, [clubQuery, mode]);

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
                    setClubs([]);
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
