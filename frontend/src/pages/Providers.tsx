import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";

export default function Providers() {
  const providers = useAsync(() => api.providers(), []);
  const health = useAsync(() => api.providerHealth(), []);
  const me = useAsync(() => api.me(), []);
  const [busy, setBusy] = useState<string | null>(null);

  const isAdmin = me.data?.role === "admin";
  const healthByProvider = new Map((health.data ?? []).map((item) => [item.provider, item]));
  const list = providers.data ?? [];
  const configured = list.filter((provider) => provider.configured).length;

  const toggle = async (name: string, enabled: boolean) => {
    setBusy(name);
    try {
      await api.toggleProvider(name, enabled);
      providers.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Provayder holatini o'zgartirib bo'lmadi");
    } finally {
      setBusy(null);
    }
  };

  const checkHealth = () => {
    health.reload();
    providers.reload();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tizim"
        title="Provayderlar"
        description="Faqat tasdiqlangan bepul API'lar. Kalitlarni bu yerda yoki API kalitlar sahifasida kiritishingiz mumkin; ular shifrlanib saqlanadi va brauzerga to'liq qiymat sifatida qaytmaydi. Sozlanmagan provayder uchun offline shablon ishlaydi."
        actions={
          <div className="flex flex-wrap gap-2">
            <Link to="/credentials" className="btn">
              <Icon name="key" size={14} />
              API kalitlar
            </Link>
            <button className="btn" onClick={checkHealth}>
              <Icon name="refresh" size={14} />
              Holatni tekshirish
            </button>
          </div>
        }
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Jami provayder" value={String(list.length)} />
        <Stat label="Sozlangan" value={String(configured)} tone={configured ? "text-mint" : "text-amber"} />
        <Stat label="Pullik xarajat" value="$0.00" tone="text-mint" />
      </div>

      {configured === 0 && (
        <div className="flex items-start gap-2 rounded-xl border border-amber/30 bg-amber/[0.06] px-4 py-3 text-xs leading-relaxed text-amber">
          <Icon name="alert" size={15} className="mt-0.5 shrink-0" />
          <p>
            Hozircha hech qanday bepul provayder kaliti sozlanmagan. Rejalashtirish bosqichlari halol
            "OFFLINE SHABLON" belgisi bilan ishlaydi. Kalitlarni "API kalitlar" sahifasida kiritishingiz
            yoki server muhit o'zgaruvchilari orqali qo'shishingiz mumkin — bu hech qanday pullik xizmatni
            avtomatik yoqmaydi.
          </p>
        </div>
      )}

      {providers.loading && <Spinner label="Provayderlar yuklanmoqda" />}
      {providers.error && <ErrorBox message={providers.error} retry={providers.reload} />}

      <div className="grid gap-4 lg:grid-cols-2">
        {list.map((provider) => {
          const healthItem = healthByProvider.get(provider.name);
          return (
            <div key={provider.id} className="panel panel-pad">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span
                    className={`flex h-9 w-9 items-center justify-center rounded-lg border ${
                      provider.configured
                        ? "border-mint/40 bg-mint/10 text-mint"
                        : "border-ink-600 bg-ink-800 text-slate-500"
                    }`}
                  >
                    <Icon name="providers" size={17} />
                  </span>
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-semibold text-slate-100">{provider.display_name}</p>
                      <span className="chip !py-0.5 text-[10px] uppercase">{provider.category}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-500">{provider.pricing_note}</p>
                  </div>
                </div>
                <span
                  className={`text-[10px] font-semibold uppercase tracking-wide ${
                    provider.configured ? "text-mint" : "text-slate-500"
                  }`}
                >
                  {provider.configured ? "SOZLANGAN" : "KALIT YO'Q"}
                </span>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                <span className="chip !py-0.5 text-[10px]">{provider.free_tier_status}</span>
                {provider.enabled ? (
                  <span className="chip !border-mint/30 !py-0.5 text-[10px] text-mint">Yoqilgan</span>
                ) : (
                  <span className="chip !py-0.5 text-[10px]">O'chirilgan</span>
                )}
                <a
                  href={provider.docs_url}
                  target="_blank"
                  rel="noreferrer"
                  className="chip !py-0.5 text-[10px] hover:!text-white"
                >
                  <Icon name="external" size={11} />
                  Hujjatlar
                </a>
              </div>

              <dl className="mt-4 space-y-1.5 text-[11px]">
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Tijoriy foydalanish</dt>
                  <dd className="text-right text-slate-300">{provider.commercial_use}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Hudud</dt>
                  <dd className="text-right text-slate-300">{provider.region_note}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Oxirgi tekshiruv</dt>
                  <dd className="text-right text-slate-300">{formatDate(provider.last_verified_at)}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Health</dt>
                  <dd className="text-right">
                    {healthItem ? (
                      <span className={healthItem.status === "ok" ? "text-mint" : "text-amber"}>
                        {healthItem.status}
                      </span>
                    ) : (
                      <span className="text-slate-500">tekshirilmagan</span>
                    )}
                  </dd>
                </div>
              </dl>

              <div className="mt-4 rounded-lg border border-ink-700/60">
                <p className="border-b border-ink-700/60 px-3 py-2 text-[10px] uppercase tracking-wider text-slate-500">
                  Modelllar
                </p>
                <div className="divide-y divide-ink-700/50">
                  {provider.models.length === 0 && (
                    <p className="px-3 py-2.5 text-[11px] text-slate-500">Model ro'yxati bo'sh.</p>
                  )}
                  {provider.models.map((model) => (
                    <div key={model.model_id} className="flex flex-wrap items-center gap-2 px-3 py-2">
                      <span className="mono min-w-0 flex-1 truncate text-[11px] text-slate-300">{model.model_id}</span>
                      <span className="chip !py-0.5 text-[9px]">{model.modality}</span>
                      <span
                        className={`text-[9px] font-semibold uppercase ${
                          model.cost_class === "free" ? "text-mint" : "text-amber"
                        }`}
                      >
                        {model.cost_class}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between gap-3 border-t border-ink-700/60 pt-3">
                <p className="text-[10px] leading-relaxed text-slate-500">
                  Kalit faqat serverda shifrlangan holda saqlanadi. Brauzer provayder holatini ko'ra oladi,
                  kalitning to'liq qiymatini emas.
                </p>
                <button
                  className="btn !px-3 !py-1.5 text-xs"
                  disabled={!isAdmin || busy === provider.name}
                  title={isAdmin ? undefined : "Faqat administrator o'zgartira oladi"}
                  onClick={() => toggle(provider.name, !provider.enabled)}
                >
                  {provider.enabled ? "O'chirish" : "Yoqish"}
                </button>
              </div>
            </div>
          );
        })}
      </div>

      <p className="text-[11px] leading-relaxed text-slate-500">
        Administrator bo'lmasangiz, provayder yoqish/o'chirish tugmasi faqat ko'rish rejimida ishlaydi.
        Tizim siyosati pullik chaqiruvlarni backend darajasida rad etadi.
      </p>

      <section className="panel panel-pad">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Cheklanmagan provayder qo'shish</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Ro'yxatdagi provayderlar soni cheklangan emas. O'zingizning OpenAI-compatible endpointingizni
              qo'shishingiz, modelni bepul deb belgilashingiz va kalitni shifrlab saqlashingiz mumkin.
            </p>
          </div>
          <Link to="/credentials" className="btn !px-3 !py-1.5 text-xs">
            <Icon name="plus" size={13} />
            Provayder qo'shish
          </Link>
        </div>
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
