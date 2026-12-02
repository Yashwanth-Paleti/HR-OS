"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowRightCircle,
  Award,
  CheckCircle2,
  ClipboardCheck,
  MessageSquarePlus,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";
import { API_BASE_URL, pingModule } from "@/lib/api";

interface ScorecardItem {
  id: string;
  candidate_id: string;
  interviewer_name: string;
  round_name: string;
  technical_score: number;
  communication_score: number;
  culture_score: number;
  feedback_text: string;
  ai_flag: string | null;
  created_at: string;
}

interface ConsensusSummary {
  candidate_id: string;
  scorecard_count: number;
  avg_technical: number;
  avg_communication: number;
  avg_culture: number;
  overall_avg: number;
  consensus_status: string;
  flags: string[];
  reasons: string[];
}

interface InterviewCandidateBundle {
  id: string;
  job_id: string;
  job_title: string;
  department: string;
  seniority: string;
  name: string;
  email: string;
  match_score: number;
  stage: string;
  scorecards: ScorecardItem[];
  consensus: ConsensusSummary;
}

const CONSENSUS_STYLES: Record<string, string> = {
  STRONG_HIRE: "bg-emerald-100 text-emerald-800 border-emerald-200",
  LEAN_HIRE: "bg-sky-100 text-sky-800 border-sky-200",
  NEEDS_CALIBRATION: "bg-amber-100 text-amber-800 border-amber-200",
  NO_HIRE: "bg-rose-100 text-rose-800 border-rose-200",
  NO_REVIEWS: "bg-slate-100 text-slate-600 border-slate-200",
};

function defaultStartDate(): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + 14);
  return dt.toISOString().slice(0, 10);
}

export function InterviewView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );
  const [bundles, setBundles] = useState<InterviewCandidateBundle[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  // Scorecard form
  const [interviewerName, setInterviewerName] = useState("Devon Brooks");
  const [roundName, setRoundName] = useState("Technical Deep Dive");
  const [techScore, setTechScore] = useState(4);
  const [commScore, setCommScore] = useState(4);
  const [cultureScore, setCultureScore] = useState(5);
  const [feedbackText, setFeedbackText] = useState("");
  const [submittingCard, setSubmittingCard] = useState(false);

  // Offer acceptance form
  const [startDate, setStartDate] = useState<string>(defaultStartDate);
  const [isRemote, setIsRemote] = useState(true);
  const [convertingOffer, setConvertingOffer] = useState(false);

  const loadCandidates = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m2/candidates`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`Failed to load M2 candidates (${res.status})`);
      const data = (await res.json()) as InterviewCandidateBundle[];
      setBundles(data);
      setSelectedId((prev) => {
        if (prev && data.some((c) => c.id === prev)) return prev;
        return data[0]?.id ?? "";
      });
    } catch {
      // Handled by ping status when backend is offline.
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    pingModule("m2")
      .then((res) => {
        if (active) {
          const ok = res.status === "ready";
          setStatus(ok ? "connected" : "offline");
          if (ok) void loadCandidates();
        }
      })
      .catch(() => {
        if (active) setStatus("offline");
      });

    const onSeeded = () => {
      void loadCandidates();
    };
    window.addEventListener("talentflow:seeded", onSeeded);
    return () => {
      active = false;
      window.removeEventListener("talentflow:seeded", onSeeded);
    };
  }, [loadCandidates]);

  const selected = bundles.find((b) => b.id === selectedId);

  async function handleSubmitScorecard(e: FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    setSubmittingCard(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m2/scorecards`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          candidate_id: selected.id,
          interviewer_name: interviewerName,
          round_name: roundName,
          technical_score: techScore,
          communication_score: commScore,
          culture_score: cultureScore,
          feedback_text: feedbackText,
        }),
      });
      if (!res.ok) throw new Error(`Scorecard failed (${res.status})`);
      setFeedbackText("");
      await loadCandidates();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to submit scorecard."
      );
    } finally {
      setSubmittingCard(false);
    }
  }

  async function handleExtendOffer() {
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m2/candidates/${selected.id}/extend-offer`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Extend offer failed (${res.status})`);
      setBannerMsg(`Offer extended to ${selected.name}.`);
      await loadCandidates();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Offer action failed.");
    }
  }

  async function handleAcceptOffer() {
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    setConvertingOffer(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m2/accept-offer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          candidate_id: selected.id,
          is_remote: isRemote,
          start_date: startDate,
        }),
      });
      if (!res.ok) throw new Error(`Offer acceptance failed (${res.status})`);
      const data = await res.json();
      setBannerMsg(
        `Converted ${data.employee_name} (${data.employee_code}) to ${data.lifecycle_stage} with ${data.created_tasks_count} onboarding tasks.`
      );
      await loadCandidates();
      window.dispatchEvent(new CustomEvent("talentflow:seeded"));
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Offer acceptance failed."
      );
    } finally {
      setConvertingOffer(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-violet-50 text-violet-600">
            <ClipboardCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                M2: Smart Interview-to-Offer Manager
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Owner: Developer A
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-violet-50 px-2.5 py-0.5 text-xs font-medium text-violet-700">
                <Sparkles className="h-3 w-3" />
                NLP Panel Consensus + 1-Click Offer Transition
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Submit structured panel rubrics, detect score or sentiment
              divergence, and convert accepted offers into PREBOARDING employees.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-xs font-medium">
          {status === "connected" ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">API /m2/ping ready</span>
            </>
          ) : status === "checking" ? (
            <span className="text-slate-500">Checking /m2/ping...</span>
          ) : (
            <>
              <WifiOff className="h-3.5 w-3.5 text-rose-500" />
              <span className="text-rose-600">Backend offline</span>
            </>
          )}
        </div>
      </div>

      {errorMsg && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {bannerMsg && (
        <div className="mt-4 flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{bannerMsg}</span>
        </div>
      )}

      <div className="mt-5 grid gap-6 lg:grid-cols-12">
        {/* Left: Interviewing & Offered Candidates */}
        <div className="space-y-2.5 lg:col-span-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Interview &amp; Offer Funnel
          </h3>
          {loading ? (
            <p className="text-xs text-slate-500">Loading funnel...</p>
          ) : bundles.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-500">
              No screened/interviewing candidates yet. Move a candidate in M1 or
              seed demo data.
            </div>
          ) : (
            bundles.map((item) => {
              const active = item.id === selectedId;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full rounded-xl border p-3.5 text-left transition-all ${
                    active
                      ? "border-violet-500 bg-violet-50/40 ring-1 ring-violet-500/30"
                      : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-slate-900">
                        {item.name}
                      </p>
                      <p className="text-xs text-slate-500">{item.job_title}</p>
                    </div>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                      {item.stage}
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px]">
                    <span
                      className={`rounded border px-1.5 py-0.5 font-semibold ${
                        CONSENSUS_STYLES[item.consensus.consensus_status] ??
                        CONSENSUS_STYLES.NO_REVIEWS
                      }`}
                    >
                      {item.consensus.consensus_status}
                    </span>
                    <span className="text-slate-500">
                      {item.scorecards.length} scorecard(s)
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>

        {/* Right: Consensus, Scorecards & Offer Transition */}
        {selected ? (
          <div className="space-y-5 lg:col-span-8">
            {/* AI Consensus Summary */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
                    <Award className="h-4 w-4 text-violet-600" />
                    Panel Consensus — {selected.name}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {selected.job_title} ({selected.department})
                  </p>
                </div>
                <span
                  className={`rounded-full border px-3 py-1 text-xs font-bold ${
                    CONSENSUS_STYLES[selected.consensus.consensus_status] ??
                    CONSENSUS_STYLES.NO_REVIEWS
                  }`}
                >
                  {selected.consensus.consensus_status} &middot;{" "}
                  {selected.consensus.overall_avg}/5.0
                </span>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                <div className="rounded-lg border border-slate-200 bg-white p-2.5">
                  <p className="text-[10px] font-semibold uppercase text-slate-500">
                    Technical
                  </p>
                  <p className="text-lg font-bold text-slate-900">
                    {selected.consensus.avg_technical}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-2.5">
                  <p className="text-[10px] font-semibold uppercase text-slate-500">
                    Communication
                  </p>
                  <p className="text-lg font-bold text-slate-900">
                    {selected.consensus.avg_communication}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-2.5">
                  <p className="text-[10px] font-semibold uppercase text-slate-500">
                    Culture
                  </p>
                  <p className="text-lg font-bold text-slate-900">
                    {selected.consensus.avg_culture}
                  </p>
                </div>
              </div>

              {selected.consensus.reasons.length > 0 && (
                <ul className="mt-3 space-y-1 text-xs text-slate-700">
                  {selected.consensus.reasons.map((r) => (
                    <li key={r} className="rounded bg-white px-2.5 py-1.5">
                      {r}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Existing Scorecards + New Scorecard Form */}
            <div className="grid gap-5 md:grid-cols-2">
              <div className="space-y-2.5 rounded-xl border border-slate-200 bg-white p-4">
                <h4 className="text-sm font-semibold text-slate-900">
                  Submitted Scorecards ({selected.scorecards.length})
                </h4>
                {selected.scorecards.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No scorecards yet. Submit the first rubric review.
                  </p>
                ) : (
                  selected.scorecards.map((sc) => (
                    <div
                      key={sc.id}
                      className="rounded-lg border border-slate-200 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">
                          {sc.round_name}
                        </span>
                        {sc.ai_flag && (
                          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                            {sc.ai_flag}
                          </span>
                        )}
                      </div>
                      <p className="text-[11px] text-slate-500">
                        By {sc.interviewer_name} &middot; Tech{" "}
                        {sc.technical_score}/5 &middot; Comm{" "}
                        {sc.communication_score}/5 &middot; Culture{" "}
                        {sc.culture_score}/5
                      </p>
                      <p className="mt-1.5 text-slate-700">
                        {sc.feedback_text}
                      </p>
                    </div>
                  ))
                )}
              </div>

              <form
                onSubmit={handleSubmitScorecard}
                className="space-y-2.5 rounded-xl border border-slate-200 bg-white p-4"
              >
                <h4 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                  <MessageSquarePlus className="h-4 w-4 text-violet-600" />
                  Submit Panel Rubric
                </h4>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    required
                    value={interviewerName}
                    onChange={(e) => setInterviewerName(e.target.value)}
                    placeholder="Interviewer"
                    className="rounded-md border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                  <input
                    required
                    value={roundName}
                    onChange={(e) => setRoundName(e.target.value)}
                    placeholder="Round name"
                    className="rounded-md border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-3 gap-2 text-[11px]">
                  <label className="block">
                    Tech (1-5)
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={techScore}
                      onChange={(e) => setTechScore(Number(e.target.value))}
                      className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-xs"
                    />
                  </label>
                  <label className="block">
                    Comm (1-5)
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={commScore}
                      onChange={(e) => setCommScore(Number(e.target.value))}
                      className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-xs"
                    />
                  </label>
                  <label className="block">
                    Culture (1-5)
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={cultureScore}
                      onChange={(e) => setCultureScore(Number(e.target.value))}
                      className="mt-0.5 w-full rounded border border-slate-200 px-2 py-1 text-xs"
                    />
                  </label>
                </div>
                <textarea
                  required
                  rows={2}
                  value={feedbackText}
                  onChange={(e) => setFeedbackText(e.target.value)}
                  placeholder="Written feedback (NLP checks alignment with numeric scores)..."
                  className="w-full rounded-md border border-slate-200 px-2.5 py-1.5 text-xs"
                />
                <button
                  type="submit"
                  disabled={submittingCard}
                  className="w-full rounded-lg bg-violet-600 py-1.5 text-xs font-semibold text-white hover:bg-violet-700 disabled:opacity-60"
                >
                  {submittingCard ? "Saving..." : "Save Scorecard"}
                </button>
              </form>
            </div>

            {/* 1-Click Offer -> Preboarding Employee Transition */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
              <div>
                <h4 className="text-sm font-bold text-emerald-950">
                  Offer &rarr; Employee Lifecycle Transition
                </h4>
                <p className="text-xs text-emerald-800">
                  Atomically converts {selected.name} to HIRED and creates a
                  PREBOARDING Employee + HR/IT/Manager tasks for Module 3.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {selected.stage !== "OFFERED" && selected.stage !== "HIRED" && (
                  <button
                    type="button"
                    onClick={() => void handleExtendOffer()}
                    className="rounded-lg border border-violet-300 bg-white px-3 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-50"
                  >
                    Extend Offer
                  </button>
                )}

                {selected.stage === "HIRED" ? (
                  <span className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white">
                    Already Hired &amp; in Preboarding
                  </span>
                ) : (
                  <>
                    <input
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                      className="rounded-md border border-emerald-300 bg-white px-2.5 py-1 text-xs"
                    />
                    <label className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-900">
                      <input
                        type="checkbox"
                        checked={isRemote}
                        onChange={(e) => setIsRemote(e.target.checked)}
                      />
                      Remote
                    </label>
                    <button
                      type="button"
                      disabled={convertingOffer}
                      onClick={() => void handleAcceptOffer()}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
                    >
                      <ArrowRightCircle className="h-3.5 w-3.5" />
                      {convertingOffer
                        ? "Creating Employee..."
                        : "Accept Offer -> Create Employee"}
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center rounded-xl border border-dashed border-slate-200 p-8 text-xs text-slate-500 lg:col-span-8">
            Select a candidate on the left to review panel consensus and
            offers.
          </div>
        )}
      </div>
    </section>
  );
}
