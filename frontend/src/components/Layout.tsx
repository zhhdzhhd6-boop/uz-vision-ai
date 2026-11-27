import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api, clearToken, getToken } from "../api";
import type { User } from "../types";
import Icon from "./Icon";

const NAV = [
  {
    section: "Studio",
    items: [
      { to: "/", label: "Boshqaruv paneli", icon: "dashboard", end: true },
      { to: "/new", label: "Yangi loyiha", icon: "plus" },
      { to: "/history", label: "Loyihalar tarixi", icon: "history" },
    ],
  },
  {
    section: "Ishlab chiqarish",
    items: [
      { to: "/timeline", label: "Timeline muharriri", icon: "timeline" },
      { to: "/render", label: "Render navbati", icon: "render" },
      { to: "/assets", label: "Aktivlar kutubxonasi", icon: "assets" },
    ],
  },
  {
    section: "Generatsiya",
    items: [
      { to: "/image-studio", label: "Rasm studiyasi", icon: "image" },
      { to: "/video-studio", label: "Video studiyasi", icon: "video" },
      { to: "/audio-studio", label: "Audio studiyasi", icon: "audio" },
    ],
  },
  {
    section: "Tizim",
    items: [
      { to: "/providers", label: "Provayderlar", icon: "providers" },
      { to: "/credentials", label: "API kalitlar", icon: "key" },
      { to: "/usage", label: "Kvota va xarajat", icon: "usage" },
      { to: "/settings", label: "Sozlamalar", icon: "settings" },
      { to: "/security", label: "Xavfsizlik", icon: "security" },
      { to: "/admin", label: "Administrator", icon: "admin" },
    ],
  },
];

export default function Layout() {
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    api.me().then(setUser).catch(() => undefined);
    api
      .notifications()
      .then((items) => setUnread(items.filter((item) => !item.read).length))
      .catch(() => undefined);
  }, [location.pathname]);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  if (!getToken()) return <Navigate to="/login" replace />;

  const logout = () => {
    clearToken();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen">
      {open && (
        <button
          aria-label="Menyuni yopish"
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[248px] shrink-0 overflow-y-auto border-r border-ink-700/80 bg-ink-900/95 px-3 py-4 backdrop-blur transition-transform lg:static lg:z-auto lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <Link to="/" className="mb-6 flex items-center gap-3 px-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-indigo-500 text-white shadow-lg shadow-accent/20">
            <Icon name="film" size={19} />
          </span>
          <span>
            <span className="block text-sm font-semibold tracking-tight text-white">UZ Vision AI</span>
            <span className="block text-[10px] uppercase tracking-[0.18em] text-slate-500">Cloud film studio</span>
          </span>
        </Link>

        <div className="mb-4 rounded-xl border border-mint/25 bg-mint/[0.06] px-3 py-2.5">
          <div className="flex items-center gap-2 text-[11px] font-semibold text-mint">
            <Icon name="lock" size={13} />
            FREE_ONLY_MODE
          </div>
          <p className="mt-1 text-[10px] leading-relaxed text-slate-400">
            Ruxsat etilgan xarajat: $0. Pullik API avtomatik chaqirilmaydi.
          </p>
        </div>

        <nav className="space-y-5 pb-6">
          {NAV.map((group) => (
            <div key={group.section}>
              <p className="mb-1.5 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-600">
                {group.section}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
                  >
                    <Icon name={item.icon} size={16} />
                    <span className="flex-1">{item.label}</span>
                    {item.to === "/admin" && user?.role !== "admin" && (
                      <Icon name="lock" size={12} className="text-slate-600" />
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-ink-700/70 bg-ink-950/80 px-4 backdrop-blur lg:px-6">
          <button className="btn btn-ghost !p-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Menyu">
            <Icon name="menu" size={18} />
          </button>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Icon name="cloud" size={14} />
            <span>Bulutda ishlaydi</span>
            <span className="hidden text-slate-700 sm:inline">/</span>
            <span className="hidden sm:inline">Lokal AI talab qilinmaydi</span>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Link to="/usage" className="chip hidden sm:inline-flex" title="Kvota va xarajat">
              <span className="h-1.5 w-1.5 rounded-full bg-mint" />
              $0 byudjet
            </Link>
            <Link to="/settings" className="chip" title="Bildirishnomalar">
              <Icon name="alert" size={13} />
              {unread}
            </Link>
            <div className="hidden items-center gap-2 border-l border-ink-700 pl-3 sm:flex">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-ink-700 text-[11px] font-semibold text-slate-200">
                {(user?.name || user?.email || "U").slice(0, 1).toUpperCase()}
              </div>
              <span className="max-w-[150px] truncate text-xs text-slate-300">{user?.name || user?.email}</span>
            </div>
            <button className="btn btn-ghost !p-2" onClick={logout} title="Chiqish" aria-label="Chiqish">
              <Icon name="logout" size={16} />
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
