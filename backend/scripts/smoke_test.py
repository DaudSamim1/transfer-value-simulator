"""Quick end-to-end smoke test of the service layer (not a unit test)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.deps import get_player_service, get_simulation_service  # noqa: E402


def main() -> None:
    ps = get_player_service()
    ss = get_simulation_service()

    for name in ["Bellingham", "Osimhen", "Rodri"]:
        hits = ps.search(name, limit=3)
        print(f"\nSearch '{name}': {len(hits)} hits")
        for h in hits:
            print(f"  {h.player_id:>7} {h.name:25s} {h.position} @ {h.club_name} "
                  f"({h.league_name}, tier {h.league_tier}) MV={h.market_value_eur}")
        if not hits:
            continue
        pid = hits[0].player_id
        prof = ps.profile(pid)
        print(f"  profile: age={prof.age} percentiles={len(prof.percentiles)} "
              f"history_pts={len(prof.value_history)}")

        sim = ss.simulate(pid, club_id=None, league_id="GB1")
        print(f"  SIM -> {sim.destination.league_name}: "
              f"{sim.expected_delta_low_pct}%..{sim.expected_delta_high_pct}% "
              f"(mid {sim.expected_delta_mid_pct}%), conf={sim.confidence}, "
              f"n={sim.sample_size}")
        print(f"  range EUR {sim.predicted_low_eur:,.0f}..{sim.predicted_high_eur:,.0f}")
        print(f"  narrative: {sim.narrative}")
        print(f"  top comp: {sim.comparables[0].player_name if sim.comparables else 'none'}")


if __name__ == "__main__":
    main()
