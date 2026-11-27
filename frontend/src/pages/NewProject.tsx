import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox } from "../components/EmptyState";
import Icon from "../components/Icon";

const PRESETS = [
  {
    title: "Marsga sayohat",
    idea: "Marsga birinchi inson sayohati haqida kinematografik qisqa metrajli film. Realistik personajlar, dramatik kamera harakati va o'zbek tilidagi narratsiya.",
  },
  {
    title: "Registon sirlari",
    idea: "Registon maydonida kechqurun sodir bo'ladigan sirli va poetik voqea haqida qisqa badiiy film. Issiq ranglar, sekin kamera va kuchli ovoz dizayni.",
  },
  {
    title: "Yangi kun",
    idea: "Toshkentda yashovchi yosh tadbirkor haqida ilhomlantiruvchi 30 soniyalik reklama rolik. Tez ritm, yorqin ranglar va optimistik musiqa.",
  },
];

export default function NewProject() {
  const navigate = useNavigate();
  const providers = useAsync(() => api.providers(), []);
  const [title, setTitle] = useState("");
  const [idea, setIdea] = useState("");
  const [language, setLanguage] = useState("uz");
  const [contentType, setContentType] = useState("short_film");
  const [aspect, setAspect] = useState("16:9");
  const [duration, setDuration] = useState(60);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const configured = providers.data?.filter((p) => p.configured) ?? [];

  const persist = async (startWorkflow: boolean) => {
    setBusy(true);
    setError(null);
    try {
      const project = await api.createProject({
        title: title.trim() || "Nomsiz loyiha",
        idea: idea.trim(),
        language,
        content_type: contentType,
        aspect_ratio: aspect,
        target_duration_seconds: duration,
      });
      if (startWorkflow) await api.start(project.id);
      navigate(`/projects/${project.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Loyiha yaratishda xatolik");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-accent-soft">Yangi loyiha</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white">G'oyani kinoga aylantirish</h1>
        <p className="mt-1 max-w-2xl text-sm text-slate-500">
          Supreme Director g'oyani tahlil qiladi, brif, ssenariy, storyboard, personajlar va kadr
          rejasini tayyorlaydi. Har bir bosqichni kuzatish, to'xtatish va qayta ishga tushirish mumkin.
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void persist(true);
          }}
          className="panel panel-pad space-y-5"
        >
          <div>
            <label className="label" htmlFor="title">
              Loyiha nomi
            </label>
            <input
              id="title"
              className="input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Masalan: Marsga sayohat"
              maxLength={200}
            />
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="label !mb-0" htmlFor="idea">
                G'oya
              </label>
              <span className="text-[10px] text-slate-600">{idea.length} / 8000</span>
            </div>
            <textarea
              id="idea"
              required
              minLength={10}
              maxLength={8000}
              className="input min-h-[150px] resize-y leading-relaxed"
              value={idea}
              onChange={(e) => setIdea(e.target.value)}
              placeholder="Film g'oyasini batafsil yozing: janr, qahramon, kayfiyat, til va davomiylik..."
            />
          </div>

          <div>
            <p className="label">Tayyor g'oyalar</p>
            <div className="flex flex-wrap gap-2">
              {PRESETS.map((preset) => (
                <button
                  type="button"
                  key={preset.title}
                  className="chip hover:border-accent/50 hover:text-white"
                  onClick={() => {
                    setTitle(preset.title);
                    setIdea(preset.idea);
                  }}
                >
                  <Icon name="spark" size={12} />
                  {preset.title}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="language">
                Til
              </label>
              <select id="language" className="input" value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="uz">O'zbek (lotin)</option>
                <option value="ru">Rus</option>
                <option value="en">Ingliz</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="content-type">
                Format
              </label>
              <select
                id="content-type"
                className="input"
                value={contentType}
                onChange={(e) => setContentType(e.target.value)}
              >
                <option value="short_film">Qisqa metrajli film</option>
                <option value="advertisement">Reklama</option>
                <option value="music_video">Musiqa video</option>
                <option value="trailer">Tizer</option>
                <option value="educational">Ta'limiy video</option>
                <option value="documentary">Hujjatli</option>
              </select>
            </div>
            <div>
              <label className="label">Tomonlar nisbati</label>
              <div className="flex gap-2">
                {["16:9", "9:16", "1:1"].map((value) => (
                  <button
                    key={value}
                    type="button"
                    className={`btn flex-1 !px-2 ${aspect === value ? "!border-accent !bg-accent/15 !text-white" : ""}`}
                    onClick={() => setAspect(value)}
                  >
                    {value}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label className="label" htmlFor="duration">
                Davomiylik: <span className="mono text-slate-300">{duration}s</span>
              </label>
              <input
                id="duration"
                type="range"
                min={10}
                max={300}
                step={5}
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value))}
                className="mt-2 w-full accent-accent"
              />
            </div>
          </div>

          {error && <ErrorBox message={error} />}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-ink-700/70 pt-4">
            <p className="text-[11px] leading-relaxed text-slate-500">
              Boshlangandan so'ng progress avtomatik saqlanadi. Bepul provayder bo'lmasa, vazifa
              halol xabar bilan to'xtaydi.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <button
                className="btn"
                type="button"
                disabled={busy || idea.trim().length < 10}
                onClick={() => void persist(false)}
              >
                <Icon name="lock" size={14} />
                Qoralama saqlash
              </button>
              <button className="btn btn-primary" type="submit" disabled={busy || idea.trim().length < 10}>
                {busy ? "Yaratilmoqda..." : "Yaratish va boshlash"}
                <Icon name="play" size={14} />
              </button>
            </div>
          </div>
        </form>

        <aside className="space-y-4">
          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Provayder holati</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Faqat tasdiqlangan bepul API'lar ishlatiladi. Kalitlar server muhitida saqlanadi.
            </p>
            <div className="mt-4 space-y-2">
              {(providers.data ?? []).map((provider) => (
                <div key={provider.id} className="flex items-center gap-2 rounded-lg border border-ink-700/60 px-3 py-2">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${provider.configured ? "bg-mint" : "bg-slate-600"}`}
                  />
                  <span className="min-w-0 flex-1 truncate text-xs text-slate-300">{provider.display_name}</span>
                  <span className="text-[10px] uppercase text-slate-500">{provider.category}</span>
                </div>
              ))}
            </div>
            {configured.length === 0 && (
              <div className="mt-4 rounded-lg border border-amber/30 bg-amber/[0.06] px-3 py-2.5 text-[11px] leading-relaxed text-amber">
                Hozircha real provayder yo'q. Rejalashtirish bosqichlari "OFFLINE SHABLON" belgisi
                bilan ishlaydi, rasm/video generatsiyasi esa to'xtatiladi.
              </div>
            )}
          </div>

          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Ish oqimi</h2>
            <ol className="mt-3 space-y-2 text-xs text-slate-400">
              {[
                "Brif tahlili",
                "Ssenariy",
                "Storyboard",
                "Personajlar",
                "Kadr rejasi",
                "Rasm generatsiyasi",
                "Video generatsiyasi",
                "Audio",
                "Montaj",
                "Sifat nazorati",
                "Eksport",
              ].map((label, index) => (
                <li key={label} className="flex items-center gap-3">
                  <span className="mono flex h-5 w-5 items-center justify-center rounded border border-ink-600 text-[10px] text-slate-500">
                    {index + 1}
                  </span>
                  {label}
                </li>
              ))}
            </ol>
          </div>
        </aside>
      </div>
    </div>
  );
}
