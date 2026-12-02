"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  FileSearch,
  FileUp,
  Plus,
  RefreshCw,
  Sparkles,
  Wifi,
  WifiOff,
  XCircle,
} from "lucide-react";
import {
  API_BASE_URL,
  type Candidate,
  type CandidateStage,
  type Job,
  pingModule,
} from "@/lib/api";

interface JobWithCount extends Job {
  candidate_count?: number;
}

const STAGE_STYLES: Record<string, string> = {
  APPLIED: "bg-slate-100 text-slate-700",
  SCREENED: "bg-sky-100 text-sky-700",
  INTERVIEWING: "bg-violet-100 text-violet-700",
  OFFERED: "bg-emerald-100 text-emerald-700",
  HIRED: "bg-emerald-600 text-white",
  REJECTED: "bg-rose-100 text-rose-700",
};

export function ShortlistingView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );
  const [jobs, setJobs] = useState<JobWithCount[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [loadingJobs, setLoadingJobs] = useState(false);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [rescoring, setRescoring] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Create Job form state
  const [showNewJob, setShowNewJob] = useState(false);
  const [jobTitle, setJobTitle] = useState("");
  const [jobDept, setJobDept] = useState("Platform Engineering");
  const [jobSeniority, setJobSeniority] = useState("Senior");
  const [jobDesc, setJobDesc] = useState("");
  const [jobSkillsText, setJobSkillsText] = useState(
    "Python, FastAPI, PostgreSQL, Docker"
  );
  const [creatingJob, setCreatingJob] = useState(false);

  // Candidate upload/shortlist form state
  const [candName, setCandName] = useState("");
  const [candEmail, setCandEmail] = useState("");
  const [candResumeText, setCandResumeText] = useState("");
  const [candPdfFile, setCandPdfFile] = useState<File | null>(null);
  const [submittingCand, setSubmittingCand] = useState(false);

  const loadCandidates = useCallback(async (jobId: string) => {
    if (!jobId) {
      setCandidates([]);
      return;
    }
    setLoadingCandidates(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m1/jobs/${jobId}/candidates`,
        { cache: "no-store" }
      );
      if (!res.ok) throw new Error(`Failed to load candidates (${res.status})`);
      const data = (await res.json()) as Candidate[];
      setCandidates(data);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not load candidates."
      );
    } finally {
      setLoadingCandidates(false);
    }
  }, []);

  const loadJobs = useCallback(async () => {
    setLoadingJobs(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m1/jobs`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`Failed to load jobs (${res.status})`);
      const data = (await res.json()) as JobWithCount[];
      setJobs(data);
      setSelectedJobId((prev) => {
        if (prev && data.some((j) => j.id === prev)) return prev;
        return data[0]?.id ?? "";
      });
    } catch {
      // Handled by ping status when backend is offline.
    } finally {
      setLoadingJobs(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    pingModule("m1")
      .then((res) => {
        if (active) {
          const ok = res.status === "ready";
          setStatus(ok ? "connected" : "offline");
          if (ok) void loadJobs();
        }
      })
      .catch(() => {
        if (active) setStatus("offline");
      });

    const onSeeded = () => {
      void loadJobs();
    };
    window.addEventListener("talentflow:seeded", onSeeded);
    return () => {
      active = false;
      window.removeEventListener("talentflow:seeded", onSeeded);
    };
  }, [loadJobs]);

  useEffect(() => {
    if (selectedJobId) {
      void loadCandidates(selectedJobId);
    }
  }, [selectedJobId, loadCandidates]);

  async function handleCreateJob(e: FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    setCreatingJob(true);
    try {
      const skills = jobSkillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await fetch(`${API_BASE_URL}/api/v1/m1/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: jobTitle,
          department: jobDept,
          seniority: jobSeniority,
          description: jobDesc,
          required_skills: skills,
        }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? `Job creation failed (${res.status})`);
      }
      const created = (await res.json()) as JobWithCount;
      setJobTitle("");
      setJobDesc("");
      setShowNewJob(false);
      await loadJobs();
      setSelectedJobId(created.id);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to create job.");
    } finally {
      setCreatingJob(false);
    }
  }

  async function handleShortlistCandidate(e: FormEvent) {
    e.preventDefault();
    if (!selectedJobId) return;
    setErrorMsg(null);
    setSubmittingCand(true);

    try {
      const formData = new FormData();
      formData.append("job_id", selectedJobId);
      formData.append("name", candName);
      formData.append("email", candEmail);
      if (candPdfFile) {
        formData.append("resume_file", candPdfFile);
      } else {
        formData.append("resume_text", candResumeText);
      }

      const res = await fetch(`${API_BASE_URL}/api/v1/m1/shortlist`, {
        method: "POST",
        body: formData,
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? `Shortlisting failed (${res.status})`);
      }

      setCandName("");
      setCandEmail("");
      setCandResumeText("");
      setCandPdfFile(null);
      await Promise.all([loadCandidates(selectedJobId), loadJobs()]);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to shortlist candidate."
      );
    } finally {
      setSubmittingCand(false);
    }
  }

  async function handleRescoreAll() {
    if (!selectedJobId) return;
    setErrorMsg(null);
    setRescoring(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m1/jobs/${selectedJobId}/rescore`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Rescore failed (${res.status})`);
      const data = (await res.json()) as Candidate[];
      setCandidates(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Rescore failed.");
    } finally {
      setRescoring(false);
    }
  }

  async function handleStageChange(candidateId: string, stage: CandidateStage) {
    setErrorMsg(null);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m1/candidates/${candidateId}/stage`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ stage }),
        }
      );
      if (!res.ok) throw new Error(`Stage update failed (${res.status})`);
      await loadCandidates(selectedJobId);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to update stage."
      );
    }
  }

  const selectedJob = jobs.find((j) => j.id === selectedJobId);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Module Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <FileSearch className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                M1: AI Talent Shortlisting &amp; ATS
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Owner: Developer A
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                <Sparkles className="h-3 w-3" />
                all-MiniLM-L6-v2 + pypdf + Skill-Gap JSON
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Parse candidate PDF resumes, compute 384-dim semantic JD similarity,
              and inspect explainable matched vs. missing skill rationales.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-xs font-medium">
          {status === "connected" ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">API /m1/ping ready</span>
            </>
          ) : status === "checking" ? (
            <span className="text-slate-500">Checking /m1/ping...</span>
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

      {/* Main M1 Grid */}
      <div className="mt-5 grid gap-6 lg:grid-cols-12">
        {/* Left Column: Open Jobs + Upload Form */}
        <div className="space-y-5 lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Briefcase className="h-4 w-4 text-indigo-600" />
                <h3 className="text-sm font-semibold text-slate-900">
                  Open Job Requisitions
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowNewJob((v) => !v)}
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3.5 w-3.5" />
                {showNewJob ? "Close" : "New Job"}
              </button>
            </div>

            {showNewJob && (
              <form
                onSubmit={handleCreateJob}
                className="mt-3 space-y-2.5 rounded-lg border border-slate-200 bg-white p-3"
              >
                <input
                  required
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  placeholder="Job title (e.g. ML Platform Engineer)"
                  className="w-full rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    required
                    value={jobDept}
                    onChange={(e) => setJobDept(e.target.value)}
                    placeholder="Department"
                    className="rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                  />
                  <input
                    required
                    value={jobSeniority}
                    onChange={(e) => setJobSeniority(e.target.value)}
                    placeholder="Seniority"
                    className="rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <textarea
                  required
                  rows={2}
                  value={jobDesc}
                  onChange={(e) => setJobDesc(e.target.value)}
                  placeholder="Role description (min 10 chars)..."
                  className="w-full rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                />
                <input
                  value={jobSkillsText}
                  onChange={(e) => setJobSkillsText(e.target.value)}
                  placeholder="Comma-separated required skills"
                  className="w-full rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={creatingJob}
                  className="w-full rounded-md bg-indigo-600 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                >
                  {creatingJob ? "Embedding JD..." : "Create Job Requisition"}
                </button>
              </form>
            )}

            <div className="mt-3 space-y-2">
              {loadingJobs ? (
                <p className="text-xs text-slate-500">Loading jobs...</p>
              ) : jobs.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No jobs yet. Click <strong>Seed Demo Data</strong> in the top
                  bar or create a job above.
                </p>
              ) : (
                jobs.map((job) => {
                  const active = job.id === selectedJobId;
                  return (
                    <button
                      key={job.id}
                      type="button"
                      onClick={() => setSelectedJobId(job.id)}
                      className={`w-full rounded-lg border p-3 text-left transition-colors ${
                        active
                          ? "border-indigo-500 bg-white ring-1 ring-indigo-500/30"
                          : "border-slate-200 bg-white hover:border-slate-300"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {job.title}
                        </span>
                        <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                          {job.candidate_count ?? 0} applicants
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {job.department} &middot; {job.seniority}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {job.required_skills.map((skill) => (
                          <span
                            key={skill}
                            className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700"
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Resume Upload & Shortlist Form */}
          <form
            onSubmit={handleShortlistCandidate}
            className="space-y-3 rounded-xl border border-slate-200 bg-white p-4"
          >
            <div className="flex items-center gap-2">
              <FileUp className="h-4 w-4 text-indigo-600" />
              <h3 className="text-sm font-semibold text-slate-900">
                Score New Candidate Resume
              </h3>
            </div>
            <p className="text-xs text-slate-500">
              Target role:{" "}
              <span className="font-semibold text-slate-700">
                {selectedJob?.title ?? "Select a job above"}
              </span>
            </p>

            <div className="grid grid-cols-2 gap-2">
              <input
                required
                value={candName}
                onChange={(e) => setCandName(e.target.value)}
                placeholder="Candidate name"
                className="rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              />
              <input
                required
                type="email"
                value={candEmail}
                onChange={(e) => setCandEmail(e.target.value)}
                placeholder="candidate@email.com"
                className="rounded-md border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              />
            </div>

            <label className="block rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-center text-xs text-slate-600 hover:border-indigo-400">
              <span className="font-medium text-indigo-700">
                {candPdfFile
                  ? `Selected PDF: ${candPdfFile.name}`
                  : "Upload PDF Resume (pypdf)"}
              </span>
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => setCandPdfFile(e.target.files?.[0] ?? null)}
                className="sr-only"
              />
            </label>

            {!candPdfFile && (
              <textarea
                rows={4}
                required
                value={candResumeText}
                onChange={(e) => setCandResumeText(e.target.value)}
                placeholder="Or paste candidate resume text (skills, experience, stack)..."
                className="w-full rounded-md border border-slate-200 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
              />
            )}

            <div className="flex items-center gap-2">
              <button
                type="submit"
                disabled={!selectedJobId || submittingCand}
                className="flex-1 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {submittingCand
                  ? "Running all-MiniLM-L6-v2..."
                  : "Parse & Score Candidate"}
              </button>
              {candPdfFile && (
                <button
                  type="button"
                  onClick={() => setCandPdfFile(null)}
                  className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50"
                >
                  Clear PDF
                </button>
              )}
            </div>
          </form>
        </div>

        {/* Right Column: Ranked Candidates */}
        <div className="lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Ranked Candidates{" "}
                {selectedJob ? `— ${selectedJob.title}` : ""}
              </h3>
              <p className="text-xs text-slate-500">
                Sorted by semantic JD cosine similarity + required skill
                coverage.
              </p>
            </div>
            {selectedJobId && (
              <button
                type="button"
                onClick={handleRescoreAll}
                disabled={rescoring || candidates.length === 0}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${rescoring ? "animate-spin" : ""}`}
                />
                {rescoring ? "Re-scoring..." : "Re-score with MiniLM"}
              </button>
            )}
          </div>

          {loadingCandidates ? (
            <div className="rounded-xl border border-slate-200 p-8 text-center text-xs text-slate-500">
              Loading candidate rankings...
            </div>
          ) : candidates.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center text-xs text-slate-500">
              No candidates found for this role yet.
            </div>
          ) : (
            <div className="space-y-3">
              {candidates.map((cand) => {
                const pct = Math.round(cand.match_score * 100);
                const scoreTone =
                  pct >= 80
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : pct >= 60
                    ? "bg-amber-50 text-amber-700 border-amber-200"
                    : "bg-rose-50 text-rose-700 border-rose-200";
                const matched = cand.match_explanation?.matched_skills ?? [];
                const missing = cand.match_explanation?.missing_skills ?? [];

                return (
                  <div
                    key={cand.id}
                    className="rounded-xl border border-slate-200 bg-white p-4 transition-shadow hover:shadow-xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h4 className="text-sm font-bold text-slate-900">
                            {cand.name}
                          </h4>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              STAGE_STYLES[cand.stage] ??
                              "bg-slate-100 text-slate-700"
                            }`}
                          >
                            {cand.stage}
                          </span>
                        </div>
                        <p className="text-xs text-slate-500">{cand.email}</p>
                      </div>

                      <div
                        className={`rounded-lg border px-3 py-1 text-center ${scoreTone}`}
                      >
                        <p className="text-base font-bold leading-tight">
                          {pct}%
                        </p>
                        <p className="text-[10px] font-medium uppercase">
                          Match
                        </p>
                      </div>
                    </div>

                    {/* Skill-gap breakdown */}
                    <div className="mt-3 space-y-2 rounded-lg bg-slate-50 p-3">
                      {cand.match_explanation?.rationale && (
                        <p className="text-xs text-slate-700">
                          {cand.match_explanation.rationale}
                        </p>
                      )}
                      <div className="flex flex-wrap gap-1.5">
                        {matched.map((sk) => (
                          <span
                            key={`m-${sk}`}
                            className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {sk}
                          </span>
                        ))}
                        {missing.map((sk) => (
                          <span
                            key={`g-${sk}`}
                            className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800"
                          >
                            <XCircle className="h-3 w-3" />
                            Missing: {sk}
                          </span>
                        ))}
                      </div>
                    </div>

                    {/* Quick Stage Controls */}
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <span className="text-[11px] font-medium text-slate-500">
                        Move stage:
                      </span>
                      {(
                        [
                          "SCREENED",
                          "INTERVIEWING",
                          "REJECTED",
                        ] as CandidateStage[]
                      ).map((targetStage) => (
                        <button
                          key={targetStage}
                          type="button"
                          disabled={cand.stage === targetStage}
                          onClick={() =>
                            void handleStageChange(cand.id, targetStage)
                          }
                          className="rounded-md border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-default disabled:bg-slate-100 disabled:text-slate-400"
                        >
                          {targetStage}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
