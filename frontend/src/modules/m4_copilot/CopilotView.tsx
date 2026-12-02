"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  Copy,
  FileSignature,
  MessageSquareText,
  Send,
  Sparkles,
  Wifi,
  WifiOff,
} from "lucide-react";
import { API_BASE_URL, pingModule } from "@/lib/api";

interface PolicyCitation {
  chunk_id: string;
  doc_title: string;
  category: string;
  excerpt: string;
  hybrid_score: number;
  bm25_rank: number | null;
  semantic_rank: number | null;
}

interface PolicyChunk {
  id: string;
  doc_title: string;
  category: string;
  chunk_text: string;
}

interface CopilotEmployee {
  id: string;
  employee_code: string;
  name: string;
  role_title: string;
  department: string;
  lifecycle_stage: string;
}

interface GeneratedLetter {
  employee_id: string;
  employee_name: string;
  letter_title: string;
  letter_body: string;
  compliance_status: string;
  compliance_passed: boolean;
  graph_trace: string[];
  requested_information: string[];
}

const SAMPLE_QUESTIONS = [
  "How many paid annual leave days do employees receive?",
  "What is the WFH home office equipment reimbursement stipend?",
  "When must ADMIN cloud IAM and GitHub tokens be revoked?",
];

export function CopilotView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );
  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[1]);
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState<string | null>(null);
  const [citations, setCitations] = useState<PolicyCitation[]>([]);
  const [policies, setPolicies] = useState<PolicyChunk[]>([]);

  const [employees, setEmployees] = useState<CopilotEmployee[]>([]);
  const [selectedEmpId, setSelectedEmpId] = useState("");
  const [letterType, setLetterType] = useState("EMPLOYMENT_VERIFICATION");
  const [purpose, setPurpose] = useState("Bank / Apartment Lease Verification");
  const [destinationCountry, setDestinationCountry] = useState("United Kingdom");
  const [generating, setGenerating] = useState(false);
  const [letter, setLetter] = useState<GeneratedLetter | null>(null);
  const [copied, setCopied] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadContext = useCallback(async () => {
    try {
      const [polRes, empRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/m4/policies`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/m4/employees`, { cache: "no-store" }),
      ]);
      if (polRes.ok) {
        setPolicies((await polRes.json()) as PolicyChunk[]);
      }
      if (empRes.ok) {
        const empData = (await empRes.json()) as CopilotEmployee[];
        setEmployees(empData);
        setSelectedEmpId((prev) => prev || empData[0]?.id || "");
      }
    } catch {
      // Offline state handled by ping.
    }
  }, []);

  useEffect(() => {
    let active = true;
    pingModule("m4")
      .then((res) => {
        if (active) {
          const ok = res.status === "ready";
          setStatus(ok ? "connected" : "offline");
          if (ok) void loadContext();
        }
      })
      .catch(() => {
        if (active) setStatus("offline");
      });

    const onSeeded = () => {
      void loadContext();
    };
    window.addEventListener("talentflow:seeded", onSeeded);
    return () => {
      active = false;
      window.removeEventListener("talentflow:seeded", onSeeded);
    };
  }, [loadContext]);

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setErrorMsg(null);
    setAsking(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m4/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, top_k: 3 }),
      });
      if (!res.ok) throw new Error(`Copilot query failed (${res.status})`);
      const data = await res.json();
      setAnswer(data.answer);
      setCitations(data.citations ?? []);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Query failed.");
    } finally {
      setAsking(false);
    }
  }

  async function handleGenerateLetter(e: FormEvent) {
    e.preventDefault();
    if (!selectedEmpId) return;
    setErrorMsg(null);
    setGenerating(true);
    setCopied(false);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m4/generate-letter`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          employee_id: selectedEmpId,
          letter_type: letterType,
          purpose,
          destination_country:
            letterType === "VISA_SUPPORT" ? destinationCountry : undefined,
        }),
      });
      if (!res.ok) throw new Error(`Letter generation failed (${res.status})`);
      setLetter((await res.json()) as GeneratedLetter);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Letter generation failed."
      );
    } finally {
      setGenerating(false);
    }
  }

  async function handleCopyLetter() {
    if (!letter) return;
    await navigator.clipboard.writeText(letter.letter_body);
    setCopied(true);
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
            <MessageSquareText className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                M4: Employee Policy &amp; Document Copilot
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Owner: Developer B
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                <Sparkles className="h-3 w-3" />
                Hybrid BM25 + pgvector RRF + LangGraph
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Ask HR/IT policy questions with Reciprocal Rank Fusion citations
              and generate verified employee letters via LangGraph.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-xs font-medium">
          {status === "connected" ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">API /m4/ping ready</span>
            </>
          ) : status === "checking" ? (
            <span className="text-slate-500">Checking /m4/ping...</span>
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

      <div className="mt-5 grid gap-6 lg:grid-cols-12">
        {/* Left: Hybrid RAG Policy Q&A */}
        <div className="space-y-4 lg:col-span-6">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <BookOpenCheck className="h-4 w-4 text-emerald-600" />
              Policy Knowledge Base Q&amp;A ({policies.length} indexed chunks)
            </h3>

            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {SAMPLE_QUESTIONS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setQuestion(sample)}
                  className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-[11px] text-slate-600 hover:border-emerald-300 hover:text-emerald-700"
                >
                  {sample}
                </button>
              ))}
            </div>

            <form onSubmit={handleAsk} className="mt-3 flex gap-2">
              <input
                required
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask about leave, payroll, WFH stipend, or IT security..."
                className="flex-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={asking}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              >
                <Send className="h-3.5 w-3.5" />
                {asking ? "Searching..." : "Ask Copilot"}
              </button>
            </form>
          </div>

          {answer && (
            <div className="space-y-3 rounded-xl border border-emerald-200 bg-white p-4">
              <p className="whitespace-pre-line text-xs leading-relaxed text-slate-800">
                {answer}
              </p>

              <div className="space-y-2 border-t border-slate-100 pt-3">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  RRF Citations (BM25 + all-MiniLM-L6-v2)
                </p>
                {citations.map((cite, idx) => (
                  <div
                    key={cite.chunk_id}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">
                        [{idx + 1}] {cite.doc_title}
                      </span>
                      <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                        {cite.category} &middot; BM25 #
                        {cite.bm25_rank ?? "-"} &middot; Semantic #
                        {cite.semantic_rank ?? "-"}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-600">
                      {cite.excerpt}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: LangGraph HR Letter Generator */}
        <div className="space-y-4 lg:col-span-6">
          <form
            onSubmit={handleGenerateLetter}
            className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4"
          >
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <FileSignature className="h-4 w-4 text-indigo-600" />
              LangGraph Automated HR Letter Generator
            </h3>

            <div className="grid gap-2 sm:grid-cols-2">
              <label className="block text-[11px] font-medium text-slate-600">
                Employee
                <select
                  value={selectedEmpId}
                  onChange={(e) => setSelectedEmpId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                >
                  {employees.map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.name} ({emp.employee_code} - {emp.lifecycle_stage})
                    </option>
                  ))}
                </select>
              </label>

              <label className="block text-[11px] font-medium text-slate-600">
                Letter Template
                <select
                  value={letterType}
                  onChange={(e) => setLetterType(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-900"
                >
                  <option value="EMPLOYMENT_VERIFICATION">
                    Employment Verification
                  </option>
                  <option value="WFH_ALLOWANCE">
                    WFH Stipend Authorization
                  </option>
                  <option value="VISA_SUPPORT">Visa / Travel Support</option>
                </select>
              </label>
            </div>

            <label className="block text-[11px] font-medium text-slate-600">
              Purpose / Recipient Context
              <input
                required
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-900"
              />
            </label>

            {letterType === "VISA_SUPPORT" && (
              <label className="block text-[11px] font-medium text-slate-600">
                Destination Country (Required for Visa Support)
                <input
                  required
                  value={destinationCountry}
                  onChange={(e) => setDestinationCountry(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-900"
                />
              </label>
            )}

            <button
              type="submit"
              disabled={!selectedEmpId || generating}
              className="w-full rounded-lg bg-indigo-600 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {generating
                ? "Executing LangGraph Workflow..."
                : "Generate Verified HR Letter"}
            </button>
          </form>

          {letter && (
            <div className="space-y-3 rounded-xl border border-indigo-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="text-xs font-bold text-slate-900">
                    {letter.letter_title}
                  </h4>
                  <div className="mt-1 flex flex-wrap items-center gap-1">
                    {letter.graph_trace.map((node) => (
                      <span
                        key={node}
                        className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] text-indigo-700"
                      >
                        {node}
                      </span>
                    ))}
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">
                      <CheckCircle2 className="h-3 w-3" />
                      {letter.compliance_status}
                    </span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => void handleCopyLetter()}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Copy className="h-3 w-3" />
                  {copied ? "Copied!" : "Copy Letter"}
                </button>
              </div>

              <pre className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 font-sans text-xs leading-relaxed text-slate-800">
                {letter.letter_body}
              </pre>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
