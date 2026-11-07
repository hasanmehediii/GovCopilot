import { setLocale } from "@/app/actions";
import { messages, type Locale } from "@/lib/i18n";
import { cn } from "@/lib/utils";

const options = [{ value: "bn", label: "বাংলা" }, { value: "en", label: "English" }] as const;

export function LanguageToggle({ locale }: { locale: Locale }) {
  return <form action={setLocale} aria-label={messages[locale].layout.language} className="flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
    {options.map(({ value, label }) => <button key={value} type="submit" name="locale" value={value} lang={value} aria-pressed={locale === value}
      className={cn("rounded-md px-3 py-1.5 transition-colors", locale === value ? "bg-emerald-800 font-semibold text-white" : "text-slate-600 hover:bg-slate-50")}>{label}</button>)}
  </form>;
}
