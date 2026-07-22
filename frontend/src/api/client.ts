import type {
  ClubOption,
  ClubSquad,
  HotPlayersResponse,
  LeagueOption,
  PlayerProfile,
  SearchResponse,
  SquadInvestmentBoard,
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

  getSquadInvestment: (clubId: number, limit = 60, signal?: AbortSignal) =>
    get<SquadInvestmentBoard>(
      `/api/clubs/${clubId}/investment?limit=${limit}`,
      signal
    ),

  getHotPlayers: (
    params: {
      limit?: number;
      sort?: string;
      position?: string;
      maxAge?: number;
      maxValueEur?: number;
      maxTier?: number;
    } = {},
    signal?: AbortSignal
  ) => {
    const q = new URLSearchParams();
    if (params.limit != null) q.set("limit", String(params.limit));
    if (params.sort) q.set("sort", params.sort);
    if (params.position) q.set("position", params.position);
    if (params.maxAge != null) q.set("max_age", String(params.maxAge));
    if (params.maxValueEur != null)
      q.set("max_value_eur", String(params.maxValueEur));
    if (params.maxTier != null) q.set("max_tier", String(params.maxTier));
    const qs = q.toString();
    return get<HotPlayersResponse>(
      `/api/hot-players${qs ? `?${qs}` : ""}`,
      signal
    );
  },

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
