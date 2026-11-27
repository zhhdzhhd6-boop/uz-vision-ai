import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import EmptyState from "../components/EmptyState";
import Icon from "../components/Icon";
import { ProgressBar, StatusBadge } from "../components/Status";

export default function Dashboard() {
  const projects = useAsync(() => api.listProjects(), []);
  const usage = useAsync(() => api.usage(), []);
  const providers = useAsync(() => api.providers(), []);

  const list = projects.data ?? [];
  const active = list.filter((item) =>
    ["running", "queued", "paused", "waiting_for_free_quota"].includes(item.status),
  ).length;
  const blocked = list.filter((item) => item.status === "waiting_for_free_quota").length;
  const configured = providers.data?.filter((provider) => provider.configured) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-accent-soft">Studio</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-white">Boshqaruv paneli</h1>
          <p className="mt-1 text-sm text-slate-500">
            Avtonom kinostudiya holati, loyihalar va bepul provayderlar.
          </p>
        </div>
        <Link to="/new" className="btn btn-primary">
          <Icon name="plus" size={15} />
          Yangi loyiha
        </Link>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Loyihalar" value={String(list.length)} hint="Jami yaratilgan" icon="film" />
        <StatCard label="Faol ish oqimi" value={String(active)} hint="Navbatda yoki ishlamoqda" icon="spark" />
        <StatCard label="Bepul kvota kutayotgan" value={String(blocked)} hint="Ochiq xabar bilan to'xtatilgan" icon="alert" />
        <StatCard
          label="Sozlangan provayder"
          value={String(configured.length)}
          hint={configured.length ? configured.map((p) => p.display_name).join(", ") : "Kalitlar yo'q — offline shablon"}
          icon="providers"
        />
      </div>

      {usage.data?.offline_template_active && (
        <div className="flex flex-wrap items-start gap-3 rounded-xl border border-amber/30 bg-amber/[0.06] px-4 py-3 text-sm text-amber">
          <Icon name="alert" size={17} className="mt-0.5 shrink-0" />
          <div className="flex-1">
            <p className="font-medium">Real AI provayder hali sozlanmagan.</p>
            <p className="mt-0.5 text-xs leading-relaxed text-amber/80">
              Rejalashtirish bosqichlari halol ravishda "OFFLINE SHABLON" belgisi bilan ishlaydi.
              Haqiqiy generatsiya uchun serverga bepul provayder kalitlarini qo'shing. Bu hech qanday
              pullik xizmatni avtomatik yoqmaydi.
            </p>
          </div>
          <Link to="/providers" className="btn btn-ghost !border-amber/30 !text-amber">
            Provayderlar
          </Link>
        </div>
      )}

      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <section className="panel">
          <div className="flex items-center justify-between border-b border-ink-700/70 px-5 py-4">
            <h2 className="text-sm font-semibold text-slate-100">So'nggi loyihalar</h2>
            <Link to="/history" className="text-xs text-accent-soft hover:text-white">
              Barchasi
            </Link>
          </div>
          <div className="p-3">
            {projects.loading && <Spinner label="Loyihalar yuklanmoqda" />}
            {projects.error && <ErrorBox message={projects.error} retry={projects.reload} />}
            {!projects.loading && !projects.error && list.length === 0 && (
              <EmptyState
                icon="film"
                title="Hozircha loyiha yo'q"
                description="Birinchi g'oyangizni kiriting — Supreme Director brif, ssenariy va storyboard tayyorlaydi."
                action={
                  <Link to="/new" className="btn btn-primary">
                    Loyiha yaratish
                  </Link>
                }
              />
            )}
            <div className="space-y-2">
              {list.slice(0, 6).map((project) => (
                <Link
                  key={project.id}
                  to={`/projects/${project.id}`}
                  className="block rounded-xl border border-ink-700/60 bg-ink-900/40 p-4 transition hover:border-accent/50 hover:bg-ink-800/60"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="min-w-0 flex-1 truncate text-sm font-medium text-slate-100">{project.title}</p>
                    <StatusBadge status={project.status} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500">{project.idea}</p>
                  <div className="mt-3 flex items-center gap-3">
                    <div className="flex-1">
                      <ProgressBar value={project.stages_completed} total={project.stages_total} />
                    </div>
                    <span className="mono text-[11px] text-slate-500">
                      {project.stages_completed}/{project.stages_total}
                    </span>
                    <span className="text-[11px] text-slate-600">{formatDate(project.updated_at)}</span>
                  </div>
                </Link>
              ))}
            </div>
          </div>
        </section>

        <section className="space-y-6">
          <div className="panel panel-pad">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">Bepul provayderlar</h2>
              <Link to="/providers" className="text-xs text-accent-soft hover:text-white">
                Boshqarish
              </Link>
            </div>
            {providers.loading && <Spinner label="Provayderlar" />}
            {providers.error && <ErrorBox message={providers.error} retry={providers.reload} />}
            <div className="space-y-2">
              {(providers.data ?? []).map((provider) => (
                <div key={provider.id} className="flex items-center gap-3 rounded-lg border border-ink-700/60 px-3 py-2.5">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      provider.configured ? "bg-mint" : "bg-slate-600"
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-medium text-slate-200">{provider.display_name}</p>
                    <p className="text-[10px] uppercase tracking-wide text-slate-500">{provider.category}</p>
                  </div>
                  <span
                    className={`text-[10px] font-semibold ${
                      provider.configured ? "text-mint" : "text-slate-500"
                    }`}
                  >
                    {provider.configured ? "SOZLANGAN" : "KALIT YO'Q"}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
              Kalitlar faqat server muhitida. Brauzerga hech qachon uzatilmaydi.
            </p>
          </div>

          <div className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Xarajat holati</h2>
            <div className="mt-3 grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-ink-700/60 px-3 py-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Sarflandi</p>
                <p className="mono mt-1 text-lg font-semibold text-mint">
                  ${usage.data?.estimated_spend_usd?.toFixed(2) ?? "0.00"}
                </p>
              </div>
              <div className="rounded-lg border border-ink-700/60 px-3 py-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Byudjet</p>
                <p className="mono mt-1 text-lg font-semibold text-slate-200">
                  ${usage.data?.budget_usd?.toFixed(2) ?? "0.00"}
                </p>
              </div>
            </div>
            <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
              Pullik API chaqiruvlari backend darajasida bloklangan. Tasdiqlangan bepul provayder
              limitlari tugasa, vazifa to'xtaydi va progress saqlanadi.
            </p>
          </div>
        </section>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string;
  hint: string;
  icon: string;
}) {
  return (
    <div className="panel panel-pad">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
          <p className="mono mt-2 text-2xl font-semibold text-white">{value}</p>
        </div>
        <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-ink-600 bg-ink-800 text-slate-400">
          <Icon name={icon} size={17} />
        </span>
      </div>
      <p className="mt-2 line-clamp-2 text-[11px] leading-relaxed text-slate-500">{hint}</p>
    </div>
  );
}
