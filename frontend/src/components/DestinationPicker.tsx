import { useCallback, useState } from "react";
import { api } from "../api/client";
import type { ClubOption } from "../api/types";
import { useDebouncedSearch } from "../hooks/useDebouncedSearch";
import { titleCase } from "../lib/format";

export interface DestinationSelection {
  clubId: number;
  label: string;
  leagueName?: string | null;
  tier?: number | null;
}

const EMPTY_CLUBS: ClubOption[] = [];

export default function DestinationPicker({
  onChange,
}: {
  onChange: (sel: DestinationSelection | null) => void;
}) {
  const [clubQuery, setClubQuery] = useState("");
  const [selected, setSelected] = useState<DestinationSelection | null>(null);

  const searchClubs = useCallback(
    (q: string, signal: AbortSignal) => api.searchClubs(q, 15, signal),
    []
  );

  const { results: clubs, loading } = useDebouncedSearch(EMPTY_CLUBS, {
    query: selected ? "" : clubQuery,
    search: searchClubs,
    delayMs: 400,
  });

  function selectClub(c: ClubOption) {
    const sel: DestinationSelection = {
      clubId: c.club_id,
      label: c.club_name,
      leagueName: c.league_name,
      tier: c.tier,
    };
    setSelected(sel);
    setClubQuery(c.club_name);
    onChange(sel);
  }

  function clearSelection() {
    setSelected(null);
    setClubQuery("");
    onChange(null);
  }

  return (
    <div>
      <div className="field">
        <label>Search destination club</label>
        <input
          placeholder="e.g. Arsenal, Bayern, Napoli..."
          value={clubQuery}
          onChange={(e) => {
            setClubQuery(e.target.value);
            if (selected) {
              setSelected(null);
              onChange(null);
            }
          }}
        />
      </div>

      {selected && (
        <div className="dest-selected">
          <div>
            <div className="name">{selected.label}</div>
            <div className="meta">
              {titleCase(selected.leagueName) || "Unknown league"}
              {selected.tier ? ` · Tier ${selected.tier}` : ""}
            </div>
          </div>
          <button type="button" className="btn ghost" onClick={clearSelection}>
            Change
          </button>
        </div>
      )}

      {!selected && loading && (
        <p className="faint" style={{ fontSize: 12.5, marginTop: 8 }}>
          Searching clubs...
        </p>
      )}

      {!selected && clubs.length > 0 && (
        <div className="results" style={{ marginTop: 10 }}>
          {clubs.map((c) => (
            <div
              key={c.club_id}
              className="player-row"
              role="button"
              onClick={() => selectClub(c)}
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
  );
}
