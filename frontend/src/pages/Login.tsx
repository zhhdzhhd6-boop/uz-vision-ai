import { FormEvent, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { api, getToken, setToken } from "../api";
import Icon from "../components/Icon";

const FEATURES = [
  ["Supreme Director", "G'oyadan kadr rejasigacha bo'lgan avtonom ish oqimi."],
  ["Free-only router", "Faqat tasdiqlangan bepul API provayderlari ishlatiladi."],
  ["Halol natijalar", "Real generatsiya va offline shablon doim ajratib ko'rsatiladi."],
  ["Bulutli arxitektura", "Kompyuteringizda AI modeli yoki GPU talab qilinmaydi."],
];

export default function Login() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (getToken()) return <Navigate to="/" replace />;

  const finish = (token: string) => {
    setToken(token);
    navigate("/", { replace: true });
  };

  const devLogin = async () => {
    setBusy(true);
    setError(null);
    try {
      const result = await api.devLogin();
      finish(result.access_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result =
        mode === "login" ? await api.login(email, password) : await api.register(email, password, name);
      finish(result.access_token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kirishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_0.9fr]">
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-ink-700/60 p-12 lg:flex">
        <div className="pointer-events-none absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full bg-accent/10 blur-3xl" />
        <div className="relative">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-indigo-500 text-white">
              <Icon name="film" size={20} />
            </span>
            <div>
              <p className="text-lg font-semibold tracking-tight text-white">UZ Vision AI</p>
              <p className="text-[11px] uppercase tracking-[0.2em] text-slate-500">Autonomous film studio</p>
            </div>
          </div>
          <h1 className="mt-14 max-w-xl text-4xl font-semibold leading-tight tracking-tight text-white">
            G'oyadan tayyor film rejasigacha — bitta aqlli direktor boshqaruvida.
          </h1>
          <p className="mt-4 max-w-lg text-sm leading-relaxed text-slate-400">
            UZ Vision AI — bulutda ishlaydigan avtonom kinostudiya. Ssenariy, storyboard, personajlar va
            kadr rejasi agentlar tomonidan tayyorlanadi. Video generatsiyasi faqat tasdiqlangan bepul
            provayder mavjud bo'lsa ishlaydi.
          </p>

          <div className="mt-10 grid max-w-xl grid-cols-2 gap-3">
            {FEATURES.map(([title, description]) => (
              <div key={title} className="rounded-xl border border-ink-700 bg-ink-900/60 p-4">
                <p className="text-xs font-semibold text-slate-200">{title}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{description}</p>
              </div>
            ))}
          </div>
        </div>
        <div className="relative flex items-center gap-3 text-[11px] text-slate-500">
          <span className="chip border-mint/30 bg-mint/10 text-mint">FREE_ONLY_MODE</span>
          <span>Ruxsat etilgan xarajat: $0</span>
          <span className="text-slate-700">/</span>
          <span>NO_UNAUTHORIZED_BILLING</span>
        </div>
      </section>

      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-indigo-500 text-white">
                <Icon name="film" size={18} />
              </span>
              <p className="text-base font-semibold text-white">UZ Vision AI</p>
            </div>
          </div>

          <div className="panel panel-pad">
            <div className="mb-5 flex rounded-lg border border-ink-600 bg-ink-900 p-1">
              {(["login", "register"] as const).map((item) => (
                <button
                  key={item}
                  className={`flex-1 rounded-md px-3 py-2 text-xs font-medium transition ${
                    mode === item ? "bg-ink-700 text-white" : "text-slate-400 hover:text-slate-200"
                  }`}
                  onClick={() => setMode(item)}
                >
                  {item === "login" ? "Kirish" : "Ro'yxatdan o'tish"}
                </button>
              ))}
            </div>

            <form className="space-y-4" onSubmit={submit}>
              {mode === "register" && (
                <div>
                  <label className="label" htmlFor="name">
                    Ism
                  </label>
                  <input
                    id="name"
                    className="input"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Ismingiz"
                    autoComplete="name"
                  />
                </div>
              )}
              <div>
                <label className="label" htmlFor="email">
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  className="input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="siz@studio.uz"
                  autoComplete="email"
                />
              </div>
              <div>
                <label className="label" htmlFor="password">
                  Parol
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  minLength={8}
                  className="input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Kamida 8 belgi"
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                />
              </div>
              {error && (
                <p className="rounded-lg border border-coral/30 bg-coral/10 px-3 py-2 text-xs text-coral">{error}</p>
              )}
              <button type="submit" className="btn btn-primary w-full" disabled={busy}>
                {busy ? "Tekshirilmoqda..." : mode === "login" ? "Kirish" : "Hisob yaratish"}
              </button>
            </form>

            <div className="my-5 flex items-center gap-3 text-[10px] uppercase tracking-wider text-slate-600">
              <span className="h-px flex-1 bg-ink-700" />
              yoki
              <span className="h-px flex-1 bg-ink-700" />
            </div>

            <button className="btn w-full" onClick={devLogin} disabled={busy} type="button">
              <Icon name="spark" size={15} />
              Demo direktor sifatida kirish
            </button>
            <p className="mt-3 text-center text-[11px] leading-relaxed text-slate-500">
              Demo kirish faqat <span className="kbd">DEV_AUTH_ENABLED=true</span> bo'lganda ishlaydi.
              Ishlab chiqarishda o'chiriladi.
            </p>
          </div>

          <p className="mt-5 text-center text-[11px] text-slate-600">
            API kalitlari brauzerda saqlanmaydi. Barcha maxfiy kalitlar server muhitida.
          </p>
        </div>
      </section>
    </div>
  );
}
