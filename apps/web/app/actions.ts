"use server";

import { cookies } from "next/headers";
import { defaultLocale, isLocale, localeCookie } from "@/lib/i18n";

export async function setLocale(formData: FormData) {
  const value = formData.get("locale");
  (await cookies()).set(localeCookie, isLocale(value) ? value : defaultLocale, { maxAge: 60 * 60 * 24 * 365, sameSite: "lax" });
}
