import { api } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";

const FLAG_HINTS: Record<string, string> = {
  FREE_ONLY_MODE: "Faqat bepul tariflar ruxsat etilgan.",
  PAID_API_REQUIRES_APPROVAL: "Pullik API faqat aniq tasdiq bilan (adapter hali ulanmagan).",
  AUTO_PAID_FALLBACK: "Bepul provayder tugasa pullikka avtomatik o'tish taqiqlangan.",
  NO_UNAUTHORIZED_BILLING: "Ruxsatsiz hisob-kitob qat'iyan bloklangan.",
  DEFAULT_BUDGET_USD: "Sukut bo'yicha ruxsat etilgan byudjet.",
  ALLOW_OFFLINE_TEMPLATE: "Kalit bo'lmasa deterministik offline shablon ishlaydi.",
  ENVIRONMENT: "Joriy ish muhiti.",
  SAMPLE_FREE_CALL: "Namuna: bepul chaqiruv ruxsat etilganini tekshirish.",
  SAMPLE_PAID_CALL: "Namuna: pullik chaqiruv rad etilishini tekshirish.",
  SAMPLE_UNVERIFIED_CALL: "Namuna: tasdiqlanmagan tarif rad etilishini tekshirish.",
};

function flagValue(value: boolean | number | string): string {
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") return value.toFixed(2);
  return String(value);
}

function flagTone(key: string, value: boolean | number | string): string {
  if (typeof value === "boolean") {
    const negative = key === "AUTO_PAID_FALLBACK" || key.startsWith("SAMPLE_PAID") || key.startsWith("SAMPLE_UNVERIFIED");
    if (negative) return value ? "text-coral" : "text-mint";
    return value ? "text-mint" : "text-amber";
  }
  return "text-slate-200";
}

export default function Usage() {
  const usage = useAsync(() => api.usage(), []);
  const policy = useAsync(() => api.policy(), []);

  const data = usage.data;
  const policyFlags = policy.data?.flags ?? data?.policy ?? {};
  const offline = data?.offline_template_active ?? false;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tizim"
        title="Kvota va xarajat"
        description="Bepul kvota iste'moli va moliyaviy siyosat holati. Byudjet sukut bo'yicha $0 — brauzer uni oshira olmaydi."
        actions={
          <button
            className="btn"
            onClick={() => {
              usage.reload();
              policy.reload();
            }}
          >
            <Icon name="refresh" size={14} />
            Yangilash
          </button>
        }
      />

      {usage.loading && <Spinner label="Xarajat ma'lumotlari yuklanmoqda" />}
      {usage.error && <ErrorBox message={usage.error} retry={usage.reload} />}

      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Bugungi so'rovlar" value={String(data.providers.reduce((sum, p) => sum + p.today_requests, 0))} />
            <Stat label="Sarflandi" value={`$${data.estimated_spend_usd.toFixed(2)}`} tone="text-mint" />
            <Stat label="Byudjet" value={`$${data.budget_usd.toFixed(2)}`} />
            <Stat
              label="Sozlangan provayder"
              value={String(data.configured_providers.length)}
              tone={data.configured_providers.length ? "text-mint" : "text-amber"}
            />
          </div>

          <div
            className={`flex items-start gap-2 rounded-xl border px-4 py-3 text-xs leading-relaxed ${
              offline
                ? "border-amber/30 bg-amber/[0.06] text-amber"
                : "border-mint/30 bg-mint/[0.06] text-mint"
            }`}
          >
            <Icon name={offline ? "alert" : "check"} size={15} className="mt-0.5 shrink-0" />
            <p className="flex-1">
              {offline
                ? "Offline shablon faol: real bepul provayder sozlanmagan. Rejalashtirish natijalari shablon ekanligi aniq belgilanadi."
                : `Real bepul provayder faol: ${data.configured_providers.join(", ")}. Barcha so'rovlar bepul tarif doirasida.`}
            </p>
            <span className="mono text-[11px]">{data.date}</span>
          </div>

          <section className="panel">
            <div className="border-b border-ink-700/70 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-100">Provayderlar bo'yicha iste'mol</h2>
              <p className="mt-0.5 text-[11px] text-slate-500">{data.note}</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-sm">
                <thead>
                  <tr className="border-b border-ink-700/60">
                    <th className="table-head px-5 py-2.5">Provayder</th>
                    <th className="table-head px-5 py-2.5 text-right">So'rovlar</th>
                    <th className="table-head px-5 py-2.5 text-right">Bugun</th>
                    <th className="table-head px-5 py-2.5 text-right">Xatolar</th>
                    <th className="table-head px-5 py-2.5 text-right">Xarajat</th>
                  </tr>
                </thead>
                <tbody>
                  {data.providers.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-5 py-6 text-center text-xs text-slate-500">
                        Hali hech qanday provayder so'rovi qayd etilmagan.
                      </td>
                    </tr>
                  )}
                  {data.providers.map((row) => (
                    <tr key={row.provider} className="border-b border-ink-700/40 last:border-0">
                      <td className="px-5 py-2.5 text-slate-200">{row.provider}</td>
                      <td className="mono px-5 py-2.5 text-right text-slate-300">{row.requests}</td>
                      <td className="mono px-5 py-2.5 text-right text-slate-300">{row.today_requests}</td>
                      <td className={`mono px-5 py-2.5 text-right ${row.failures ? "text-coral" : "text-slate-500"}`}>
                        {row.failures}
                      </td>
                      <td className={`mono px-5 py-2.5 text-right ${row.cost_usd ? "text-amber" : "text-mint"}`}>
                        ${row.cost_usd.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      <section className="panel panel-pad">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Moliyaviy siyosat</h2>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Bu qiymatlar faqat server muhiti orqali boshqariladi; brauzer ularni o'zgartira olmaydi.
            </p>
          </div>
          <span className="chip !border-mint/30 !text-mint">
            <Icon name="lock" size={12} />
            Server tomonidan majburlangan
          </span>
        </div>

        {policy.loading && <Spinner label="Siyosat yuklanmoqda" />}
        {policy.error && <ErrorBox message={policy.error} retry={policy.reload} />}

        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          {Object.entries(policyFlags)
            .filter(([key]) => FLAG_HINTS[key])
            .map(([key, value]) => (
              <div key={key} className="flex items-start gap-3 rounded-lg border border-ink-700/60 px-3 py-2.5">
                <Icon name="lock" size={14} className="mt-0.5 shrink-0 text-slate-500" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className="mono truncate text-[11px] text-slate-300">{key}</p>
                    <span className={`mono text-[11px] font-semibold ${flagTone(key, value)}`}>
                      {flagValue(value)}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[10px] leading-relaxed text-slate-500">{FLAG_HINTS[key]}</p>
                </div>
              </div>
            ))}
        </div>

        {policy.data?.note && (
          <p className="mt-4 text-[11px] leading-relaxed text-slate-500">{policy.data.note}</p>
        )}
      </section>
    </div>
  );
}

function Stat({ label, value, tone = "text-white" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="panel panel-pad">
      <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
      <p className={`mono mt-1.5 text-xl font-semibold ${tone}`}>{value}</p>
    </div>
  );
}
