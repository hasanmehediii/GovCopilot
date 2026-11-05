"use client";

import { createContext, useContext, type ReactNode } from "react";
import { defaultLocale, messages, type Locale } from "@/lib/i18n";

const LocaleContext = createContext<Locale>(defaultLocale);

export function LocaleProvider({ locale, children }: { locale: Locale; children: ReactNode }) {
  return <LocaleContext value={locale}>{children}</LocaleContext>;
}

export function useMessages() {
  const locale = useContext(LocaleContext);
  return { locale, t: messages[locale] };
}
