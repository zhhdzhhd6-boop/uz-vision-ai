import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";

export default function Admin() {
  const me = useAsync(() => api.me(), []);
  const overview = useAsync(() => api.adminOverview(), []);
  const health = useAsync(() => api.adminHealth(), []);
  const logs = useAsync(() => api.auditLogs(), []);
  const approvals = useAsync(() => api.adminApprovals(), []);
  const [busy, setBusy] = useState<string | null>(null);

  const decide = async (id: string, status: "approved" | "rejected") => {
    setBusy(id);
    try {
      await api.decideApproval(id, status);
      approvals.reload();
      overview.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Qarorni saqlab bo'lmadi");
    } finally {
      setBusy(null);
    }
  };

  if (me.loading) return <Spinner label="Ruxsat tekshirilmoqda" />;

  if (me.data && me.data.role !== "admin") {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Tizim"
          title="Administrator"
          description="Bu bo'lim faqat administratorlar uchun."
        />
        <div className="panel flex flex-col items-center px-6 py-14 text-center">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-coral/30 bg-coral/10 text-coral">
            <Icon name="lock" size={20} />
          </span>
          <p className="mt-4 text-sm font-medium text-slate-200">Ruxsat yo'q</p>
          <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
            Foydalanuvchi roli: <span className="mono text-slate-300">{me.data.role}</span>. Tizim
            diagnostikasi, audit jurnallari va tasdiqlarni boshqarish faqat admin uchun ochiq.
          </p>
          <Link to="/" className="btn mt-5">
            Boshqaruv paneliga qaytish
          </Link>
        </div>
      </div>
    );
  }

  const stats = [
    { key: "users", label: "Foydalanuvchilar" },
    { key: "projects", label: "Loyihalar" },
    { key: "jobs", label: "Ish oqimlari" },
    { key: "agent_runs", label: "Agent runlar" },
    { key: "audit_logs", label: "Audit yozuvlari" },
    { key: "pending_approvals", label: "Kutilayotgan tasdiq" },
    { key: "provider_errors", label: "Provayder xatolari" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tizim"
        title="Administrator"
        description="Tizim diagnostikasi, audit jurnali va tasdiq so'rovlari. Barcha amallar audit uchun yozib olinadi."
        actions={
          <button
            className="btn"
            onClick={() => {
              overview.reload();
              health.reload();
              logs.reload();
              approvals.reload();
            }}
          >
            <Icon name="refresh" size={14} />
            Yangilash
          </button>
        }
      />

      {overview.loading && <Spinner label="Diagnostika yuklanmoqda" />}
      {overview.error && <ErrorBox message={overview.error} retry={overview.reload} />}

      {overview.data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {stats.map((item) => (
              <div key={item.key} className="panel panel-pad">
                <p className="text-[11px] uppercase tracking-wider text-slate-500">{item.label}</p>
                <p className="mono mt-1.5 text-xl font-semibold text-white">
                  {Number(overview.data?.[item.key] ?? 0)}
                </p>
              </div>
            ))}
            <div className="panel panel-pad">
              <p className="text-[11px] uppercase tracking-wider text-slate-500">Muhit</p>
              <p className="mt-1.5 text-base font-semibold text-slate-200">
                {String(overview.data.environment ?? "—")}
              </p>
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <section className="panel panel-pad">
              <h2 className="text-sm font-semibold text-slate-100">Tizim salomatligi</h2>
              {health.loading && <Spinner label="Health" />}
              {health.error && <ErrorBox message={health.error} retry={health.reload} />}
              {health.data && (
                <dl className="mt-3 space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <dt className="text-slate-500">Ma'lumotlar bazasi</dt>
                    <dd className={health.data.database === "ok" ? "text-mint" : "text-coral"}>
                      {String(health.data.database)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-slate-500">Faol vazifalar</dt>
                    <dd className="mono text-slate-200">{Number(health.data.active_jobs ?? 0)}</dd>
                  </div>
                  <div className="flex items-center justify-between">
                    <dt className="text-slate-500">Bloklangan vazifalar</dt>
                    <dd className="mono text-amber">{Number(health.data.blocked_jobs ?? 0)}</dd>
                  </div>
                  <div className="flex items-start justify-between gap-3">
                    <dt className="text-slate-500">Sozlangan provayder</dt>
                    <dd className="text-right text-slate-200">
                      {Array.isArray(health.data.configured_providers) &&
                      health.data.configured_providers.length > 0
                        ? (health.data.configured_providers as string[]).join(", ")
                        : "yo'q (offline shablon)"}
                    </dd>
                  </div>
                </dl>
              )}
            </section>

            <section className="panel panel-pad">
              <h2 className="text-sm font-semibold text-slate-100">Siyosat holati</h2>
              <div className="mt-3 space-y-1.5">
                {Object.entries((overview.data.policy as Record<string, boolean | number | string>) ?? {}).map(
                  ([key, value]) => (
                    <div key={key} className="flex items-center justify-between gap-3 text-[11px]">
                      <span className="mono truncate text-slate-400">{key}</span>
                      <span className="mono shrink-0 text-slate-200">
                        {typeof value === "boolean" ? (value ? "true" : "false") : String(value)}
                      </span>
                    </div>
                  ),
                )}
              </div>
            </section>
          </div>
        </>
      )}

      <section className="panel">
        <div className="border-b border-ink-700/70 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-100">Tasdiq so'rovlari</h2>
        </div>
        {approvals.loading && <div className="px-5"><Spinner label="Tasdiqlar" /></div>}
        {approvals.error && (
          <div className="p-4">
            <ErrorBox message={approvals.error} retry={approvals.reload} />
          </div>
        )}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-sm">
            <thead>
              <tr className="border-b border-ink-700/60">
                <th className="table-head px-5 py-2.5">Qamrov</th>
                <th className="table-head px-5 py-2.5">Loyiha</th>
                <th className="table-head px-5 py-2.5 text-right">Summa</th>
                <th className="table-head px-5 py-2.5">Holat</th>
                <th className="table-head px-5 py-2.5">Sana</th>
                <th className="table-head px-5 py-2.5 text-right">Amal</th>
              </tr>
            </thead>
            <tbody>
              {(approvals.data ?? []).length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-6 text-center text-xs text-slate-500">
                    Tasdiq so'rovlari yo'q.
                  </td>
                </tr>
              )}
              {(approvals.data ?? []).map((item) => (
                <tr key={item.id} className="border-b border-ink-700/40 last:border-0">
                  <td className="px-5 py-2.5 text-xs text-slate-200">{item.scope}</td>
                  <td className="mono px-5 py-2.5 text-[10px] text-slate-500">{item.project_id.slice(0, 8)}</td>
                  <td className="mono px-5 py-2.5 text-right text-xs text-slate-300">
                    ${item.amount_usd.toFixed(2)}
                  </td>
                  <td className="px-5 py-2.5">
                    <span
                      className={`chip !py-0.5 text-[10px] ${
                        item.status === "approved"
                          ? "!border-mint/30 !text-mint"
                          : item.status === "rejected"
                            ? "!border-coral/30 !text-coral"
                            : ""
                      }`}
                    >
                      {item.status}
                    </span>
                  </td>
                  <td className="px-5 py-2.5 text-[11px] text-slate-500">{formatDate(item.created_at)}</td>
                  <td className="px-5 py-2.5">
                    {item.status === "pending" ? (
                      <div className="flex justify-end gap-1.5">
                        <button
                          className="btn !px-2 !py-1 text-[11px]"
                          disabled={busy === item.id}
                          onClick={() => decide(item.id, "approved")}
                        >
                          Tasdiqlash
                        </button>
                        <button
                          className="btn btn-danger !px-2 !py-1 text-[11px]"
                          disabled={busy === item.id}
                          onClick={() => decide(item.id, "rejected")}
                        >
                          Rad etish
                        </button>
                      </div>
                    ) : (
                      <p className="text-right text-[10px] text-slate-600">yopilgan</p>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-ink-700/60 px-5 py-3 text-[11px] leading-relaxed text-slate-500">
          Tasdiq yozib olinadi, lekin bu versiyada pullik bajarish adapteri yo'q — tasdiq avtomatik
          to'lovga olib kelmaydi.
        </p>
      </section>

      <section className="panel">
        <div className="border-b border-ink-700/70 px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-100">Audit jurnali</h2>
        </div>
        {logs.loading && <div className="px-5"><Spinner label="Audit" /></div>}
        {logs.error && (
          <div className="p-4">
            <ErrorBox message={logs.error} retry={logs.reload} />
          </div>
        )}
        <div className="max-h-[420px] divide-y divide-ink-700/40 overflow-y-auto">
          {(logs.data ?? []).length === 0 && !logs.loading && (
            <p className="px-5 py-8 text-center text-xs text-slate-500">Audit yozuvlari yo'q.</p>
          )}
          {(logs.data ?? []).map((row) => (
            <div key={row.id} className="flex flex-wrap items-center gap-2 px-5 py-2.5 text-[11px]">
              <span className="mono min-w-[150px] text-slate-300">{row.action}</span>
              <span className="mono min-w-0 flex-1 truncate text-[10px] text-slate-500">{row.target || "—"}</span>
              <span className="mono text-[10px] text-slate-600">{row.user_id ? row.user_id.slice(0, 8) : "system"}</span>
              <span className="text-[10px] text-slate-500">{formatDate(row.created_at)}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
