import { cookies } from "next/headers";
import { defaultLocale, isLocale, localeCookie, messages, type Locale } from "@/lib/i18n";

/** Server-only: the interface language saved by the language toggle. */
export async function getLocale(): Promise<Locale> {
  const value = (await cookies()).get(localeCookie)?.value;
  return isLocale(value) ? value : defaultLocale;
}

export async function getMessages() { return messages[await getLocale()]; }
