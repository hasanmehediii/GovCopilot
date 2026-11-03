import { AcquisitionWorkspace } from "@/components/acquisition-workspace";

export default function SourcesPage() {
  return <div lang="bn">
    <p className="eyebrow mb-3">Source collection</p>
    <h1 className="text-3xl font-semibold tracking-tight">নতুন সরকারি নথি সংগ্রহ</h1>
    <p className="mt-3 max-w-3xl text-sm leading-7 text-slate-500">অনুমোদিত সরকারি উৎসে নথি খুঁজুন এবং background-এ download ও লেখা উদ্ধার করার অনুরোধ দিন। সংগ্রহ করা নথি মানব review-এর পরেই প্রশ্নোত্তরে যোগ হবে।</p>
    <AcquisitionWorkspace />
  </div>;
}
