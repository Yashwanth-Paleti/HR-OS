import { ShortlistingView } from "@/modules/m1_shortlisting/ShortlistingView";
import { InterviewView } from "@/modules/m2_interviews/InterviewView";

export default function RecruitingPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Recruiting, Shortlisting &amp; Interviews
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Developer A workspace combining Module 1 (ATS &amp; Semantic Matching)
          and Module 2 (Panel Consensus &amp; Offer Conversion).
        </p>
      </div>

      <ShortlistingView />
      <InterviewView />
    </div>
  );
}
