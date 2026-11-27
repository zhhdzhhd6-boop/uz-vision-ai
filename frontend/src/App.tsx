import { Link, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import NewProject from "./pages/NewProject";
import Workspace from "./pages/Workspace";
import Studios from "./pages/Studios";
import Timeline from "./pages/Timeline";
import RenderQueue from "./pages/RenderQueue";
import Assets from "./pages/Assets";
import Providers from "./pages/Providers";
import Credentials from "./pages/Credentials";
import Usage from "./pages/Usage";
import Settings from "./pages/Settings";
import Security from "./pages/Security";
import History from "./pages/History";
import Admin from "./pages/Admin";
import ScriptPage from "./pages/Script";
import StoryboardPage from "./pages/Storyboard";
import CharactersPage from "./pages/Characters";

function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="text-5xl font-semibold text-ink-600">404</p>
      <p className="mt-3 text-sm text-slate-400">Bu sahifa topilmadi.</p>
      <Link to="/" className="btn btn-primary mt-6">
        Boshqaruv paneliga qaytish
      </Link>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="new" element={<NewProject />} />
        <Route path="history" element={<History />} />
        <Route path="projects/:id" element={<Workspace />} />
        <Route path="projects/:id/script" element={<ScriptPage />} />
        <Route path="projects/:id/storyboard" element={<StoryboardPage />} />
        <Route path="projects/:id/characters" element={<CharactersPage />} />
        <Route path="image-studio" element={<Studios kind="image" />} />
        <Route path="video-studio" element={<Studios kind="video" />} />
        <Route path="audio-studio" element={<Studios kind="audio" />} />
        <Route path="timeline" element={<Timeline />} />
        <Route path="render" element={<RenderQueue />} />
        <Route path="assets" element={<Assets />} />
        <Route path="providers" element={<Providers />} />
        <Route path="credentials" element={<Credentials />} />
        <Route path="usage" element={<Usage />} />
        <Route path="settings" element={<Settings />} />
        <Route path="security" element={<Security />} />
        <Route path="admin" element={<Admin />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
