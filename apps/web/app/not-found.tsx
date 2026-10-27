import Link from "next/link";
export default function NotFound() {
  return <div className="panel p-8"><h1 className="text-2xl font-semibold">Page not found</h1><Link className="mt-4 inline-block text-emerald-800 underline" href="/dashboard">Return to the workspace</Link></div>;
}
