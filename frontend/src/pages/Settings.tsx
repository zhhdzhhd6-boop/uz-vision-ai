import { Link } from "react-router-dom";
import { api, formatDate } from "../api";
import type { NotificationItem } from "../types";
import { useAsync } from "../hooks";
import { ErrorBox, Spinner } from "../components/EmptyState";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";

const ENV_VARS = [
  "GROQ_API_KEY",
  "GEMINI_API_KEY",
  "OPENROUTER_API_KEY",
  "CLOUDFLARE_API_TOKEN",
  "CLOUDFLARE_ACCOUNT_ID",
];

export default function Settings() {
  const me = useAsync(() => api.me(), []);
  const notifications = useAsync(() => api.notifications(), []);
  const policy = useAsync(() => api.policy(), []);

  const list = notifications.data ?? [];
  const unread = list.filter((item) => !item.read).length;

  const markRead = async (item: NotificationItem) => {
    if (item.read) return;
    try {
      await api.markRead(item.id);
      notifications.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Bildirishnomani belgilab bo'lmadi");
    }
  };

  const markAll = async () => {
    const pending = list.filter((item) => !item.read);
    if (pending.length === 0) return;
    try {
      await Promise.all(pending.map((item) => api.markRead(item.id)));
      notifications.reload();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Bildirishnomalarni belgilab bo'lmadi");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Tizim"
        title="Sozlamalar"
        description="Hisob, bildirishnomalar va server tomonidagi xavfsiz sozlamalar. Maxfiy kalitlar faqat server muhitida saqlanadi."
      />

      <div className="grid gap-6 xl:grid-cols-[1fr_1.2fr]">
        <div className="space-y-4">
          <section className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Hisob</h2>
            {me.loading && <Spinner label="Hisob yuklanmoqda" />}
            {me.error && <ErrorBox message={me.error} retry={me.reload} />}
            {me.data && (
              <div className="mt-4 flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-ink-700 text-sm font-semibold text-slate-200">
                  {(me.data.name || me.data.email).slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-100">{me.data.name || "Foydalanuvchi"}</p>
                  <p className="truncate text-xs text-slate-500">{me.data.email}</p>
                </div>
                <span className="chip ml-auto !py-0.5 text-[10px] uppercase">{me.data.role}</span>
              </div>
            )}
            <p className="mt-4 text-[11px] leading-relaxed text-slate-500">
              Sessiya tokeni brauzerda saqlanadi va faqat API so'rovlarida ishlatiladi. Uni tozalash uchun
              yuqori o'ng burchakdagi chiqish tugmasidan foydalaning.
            </p>
          </section>

          <section className="panel panel-pad">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">API kalitlar</h2>
              <span className="chip !py-0.5 text-[10px]">
                <Icon name="key" size={11} />
                Shifrlangan
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Bepul provayder kalitlarini brauzerdan kiritishingiz mumkin. Kalitlar shu foydalanuvchi uchun
              shifrlanib saqlanadi va to'liq qiymat sifatida hech qachon qaytarilmaydi.
            </p>
            <Link to="/credentials" className="btn mt-3 !px-3 !py-1.5 text-xs">
              <Icon name="key" size={13} />
              Kalitlarni boshqarish
            </Link>
          </section>

          <section className="panel panel-pad">
            <h2 className="text-sm font-semibold text-slate-100">Server muhiti</h2>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              Server kalitlari va siyosat faqat serverda o'rnatiladi. Brauzer bu qiymatlarni ko'rmaydi
              va o'zgartira olmaydi.
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {ENV_VARS.map((name) => (
                <span key={name} className="kbd">
                  {name}
                </span>
              ))}
            </div>
            <p className="mt-3 text-[10px] leading-relaxed text-slate-600">
              Kalit qiymatlari hech qachon loglarga yoki mijozga chiqarilmaydi. Siyosat bayroqlari
              (`FREE_ONLY_MODE`, `DEFAULT_BUDGET_USD`) faqat server konfiguratsiyasi orqali boshqariladi.
            </p>
          </section>

          <section className="panel panel-pad">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">Siyosat bayroqlari</h2>
              <span className="chip !py-0.5 text-[10px]">
                <Icon name="lock" size={11} />
                Server
              </span>
            </div>
            {policy.loading && <Spinner label="Siyosat" />}
            {policy.error && <ErrorBox message={policy.error} retry={policy.reload} />}
            <div className="mt-3 space-y-1.5">
              {Object.entries(policy.data?.flags ?? {})
                .filter(([key]) => !key.startsWith("SAMPLE_"))
                .map(([key, value]) => (
                  <div key={key} className="flex items-center justify-between gap-3 text-[11px]">
                    <span className="mono truncate text-slate-400">{key}</span>
                    <span className="mono shrink-0 text-slate-200">
                      {typeof value === "boolean" ? (value ? "true" : "false") : String(value)}
                    </span>
                  </div>
                ))}
            </div>
          </section>
        </div>

        <section className="panel">
          <div className="flex items-center justify-between border-b border-ink-700/70 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-100">Bildirishnomalar</h2>
              <p className="mt-0.5 text-[11px] text-slate-500">{unread} o'qilmagan</p>
            </div>
            <button className="btn !px-3 !py-1.5 text-xs" onClick={markAll} disabled={unread === 0}>
              <Icon name="check" size={13} />
              Barchasini o'qilgan qilish
            </button>
          </div>

          {notifications.loading && <div className="px-5"><Spinner label="Bildirishnomalar" /></div>}
          {notifications.error && (
            <div className="p-4">
              <ErrorBox message={notifications.error} retry={notifications.reload} />
            </div>
          )}

          <div className="max-h-[560px] divide-y divide-ink-700/50 overflow-y-auto">
            {list.length === 0 && !notifications.loading && (
              <p className="px-5 py-8 text-center text-xs text-slate-500">Hozircha bildirishnoma yo'q.</p>
            )}
            {list.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => markRead(item)}
                className={`flex w-full items-start gap-3 px-5 py-3 text-left transition hover:bg-ink-800/50 ${
                  item.read ? "opacity-60" : ""
                }`}
              >
                <span
                  className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${
                    item.level === "error" ? "bg-coral" : item.level === "warning" ? "bg-amber" : "bg-accent"
                  }`}
                />
                <span className="min-w-0 flex-1">
                  <span className="block text-xs leading-relaxed text-slate-200">{item.message}</span>
                  <span className="mt-1 block text-[10px] text-slate-500">{formatDate(item.created_at)}</span>
                </span>
                {!item.read && <span className="chip !py-0.5 text-[9px]">Yangi</span>}
              </button>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
