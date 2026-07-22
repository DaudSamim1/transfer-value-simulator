import type {
  ClubOption,
  ClubSquad,
  LeagueOption,
  PlayerProfile,
  SearchResponse,
  TransitionSimulation,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { signal });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  searchPlayers: (q: string, limit = 20, signal?: AbortSignal) =>
    get<SearchResponse>(
      `/api/players/search?q=${encodeURIComponent(q)}&limit=${limit}`,
      signal
    ),

  getProfile: (playerId: number) =>
    get<PlayerProfile>(`/api/players/${playerId}`),

  listLeagues: () => get<LeagueOption[]>(`/api/leagues`),

  searchClubs: (q: string, limit = 20, signal?: AbortSignal) =>
    get<ClubOption[]>(
      `/api/clubs/search?q=${encodeURIComponent(q)}&limit=${limit}`,
      signal
    ),

  getClubSquad: (clubId: number, limit = 40, signal?: AbortSignal) =>
    get<ClubSquad>(`/api/clubs/${clubId}/squad?limit=${limit}`, signal),

  simulate: (
    playerId: number,
    dest: { clubId?: number; leagueId?: string }
  ) => {
    const params = new URLSearchParams();
    if (dest.clubId != null) params.set("to_club_id", String(dest.clubId));
    if (dest.leagueId != null) params.set("to_league_id", dest.leagueId);
    return get<TransitionSimulation>(
      `/api/players/${playerId}/simulate?${params.toString()}`
    );
  },
};

export { ApiError };
