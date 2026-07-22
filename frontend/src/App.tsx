import { Link, NavLink, Route, Routes } from "react-router-dom";
import SearchPage from "./pages/SearchPage";
import ProfilePage from "./pages/ProfilePage";
import SimulatorPage from "./pages/SimulatorPage";
import HotPlayersPage from "./pages/HotPlayersPage";
import SquadBoardPage from "./pages/SquadBoardPage";

export default function App() {
  return (
    <div className="app-bg">
      <div className="app-bg-image" aria-hidden="true" />
      <div className="app-bg-overlay" aria-hidden="true" />
      <div className="app-bg-grain" aria-hidden="true" />

      <header className="topbar">
        <Link to="/" className="brand">
          <span className="logo">⚽</span>
          <span>
            Transfer Value Simulator
            <small>For sporting directors &amp; ownership</small>
          </span>
        </Link>
        <nav className="topbar-nav">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive ? "nav-tab active" : "nav-tab"
            }
          >
            Search
          </NavLink>
          <NavLink
            to="/hot-players"
            className={({ isActive }) =>
              isActive ? "nav-tab active" : "nav-tab"
            }
          >
            Hot Players
          </NavLink>
          <NavLink
            to="/squad"
            className={({ isActive }) =>
              isActive ? "nav-tab active" : "nav-tab"
            }
          >
            My Squad
          </NavLink>
        </nav>
      </header>

      <main className="app-shell">
        <Routes>
          <Route path="/" element={<SearchPage />} />
          <Route path="/hot-players" element={<HotPlayersPage />} />
          <Route path="/squad" element={<SquadBoardPage />} />
          <Route path="/players/:playerId" element={<ProfilePage />} />
          <Route path="/players/:playerId/simulate" element={<SimulatorPage />} />
        </Routes>
      </main>
    </div>
  );
}
