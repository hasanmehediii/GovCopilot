import { LoginForm } from "@/components/login-form";
import { safeReturnPath } from "@/lib/auth";
export default async function LoginPage({ searchParams }: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  return <LoginForm next={safeReturnPath(typeof params.next === "string" ? params.next : null)} expired={params.reason === "session_expired"} />;
}
