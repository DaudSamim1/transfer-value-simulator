import { Link, Route, Routes } from "react-router-dom";
import SearchPage from "./pages/SearchPage";
import ProfilePage from "./pages/ProfilePage";
import SimulatorPage from "./pages/SimulatorPage";

export default function App() {
  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="logo">◆</span>
          <span>
            Transition Simulator
            <small>Transfer value intelligence</small>
          </span>
        </Link>
      </header>
      <main className="app-shell">
        <Routes>
          <Route path="/" element={<SearchPage />} />
          <Route path="/players/:playerId" element={<ProfilePage />} />
          <Route path="/players/:playerId/simulate" element={<SimulatorPage />} />
        </Routes>
      </main>
    </>
  );
}
