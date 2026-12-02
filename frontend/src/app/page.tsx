"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Briefcase,
  FileText,
  KeyRound,
  Laptop,
  ShieldAlert,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { checkHealth, getOverview, type GraphOverview } from "@/lib/api";
import { type Persona, usePersona } from "@/components/AppShell";

const PERSONA_GUIDES: Record<
  Persona,
  {
    headline: string;
    description: string;
    actions: { label: string; href: string }[];
  }
> = {
  Recruiter: {
    headline: "Recruiter & Hiring Manager Focus (M1 + M2)",
    description:
      "Rank applicants with all-MiniLM-L6-v2 semantic matching, review panel rubric consensus flags, and convert accepted offers directly into preboarding employees.",
    actions: [
      { label: "Open Recruiting & ATS (M1 + M2)", href: "/recruiting" },
      { label: "Monitor Handoff to Onboarding (M3)", href: "/onboarding" },
    ],
  },
  "HR & IT Ops": {
    headline: "HR & IT Operations Focus (M3 + M5)",
    description:
      "Prevent Day-1 delays using XGBoost + SHAP risk attributions, provision KNN-recommended hardware/IAM kits, and enforce zero-leakage ADMIN offboarding.",
    actions: [
      { label: "Open Onboarding & IT Kits (M3)", href: "/onboarding" },
      { label: "Open Zero-Leakage Offboarding (M5)", href: "/offboarding" },
    ],
  },
  Employee: {
    headline: "Employee Self-Service Focus (M4)",
    description:
      "Query HR & IT policies with hybrid BM25 + pgvector citations and generate verified employment, WFH, or visa letters via LangGraph.",
    actions: [
      { label: "Open Policy & Document Copilot (M4)", href: "/copilot" },
    ],
  },
  Executive: {
    headline: "Executive Lifecycle Command Center (M1–M5)",
    description:
      "Monitor end-to-end throughput across the unified Employee & Access Graph from candidate screening to Day-1 readiness and zero-leakage exit governance.",
    actions: [
      { label: "Recruiting (M1+M2)", href: "/recruiting" },
      { label: "Onboarding (M3)", href: "/onboarding" },
      { label: "Copilot (M4)", href: "/copilot" },
      { label: "Offboarding (M5)", href: "/offboarding" },
    ],
  },
};

const EMPTY_OVERVIEW: GraphOverview = {
  open_jobs: 0,
  candidates: 0,
  interview_scorecards: 0,
  employees_preboarding: 0,
  employees_active: 0,
  employees_offboarding: 0,
  pending_onboarding_tasks: 0,
  active_assets_and_access: 0,
  policy_chunks: 0,
};

export default function ExecutiveOverviewPage() {
  const { persona } = usePersona();
  const [overview, setOverview] = useState<GraphOverview>(EMPTY_OVERVIEW);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  const loadStats = useCallback(async () => {
    try {
      await checkHealth();
      setBackendOnline(true);
      const data = await getOverview();
      setOverview(data);
    } catch {
      setBackendOnline(false);
    }
  }, []);

  useEffect(() => {
    loadStats();
    const handler = () => {
      void loadStats();
    };
    window.addEventListener("talentflow:seeded", handler);
    return () => {
      window.removeEventListener("talentflow:seeded", handler);
    };
  }, [loadStats]);

  const chartData = [
    { stage: "Open Jobs", count: overview.open_jobs },
    { stage: "Candidates", count: overview.candidates },
    { stage: "Preboarding", count: overview.employees_preboarding },
    { stage: "Active", count: overview.employees_active },
    { stage: "Offboarding", count: overview.employees_offboarding },
    { stage: "Assets/IAM", count: overview.active_assets_and_access },
  ];

  const kpis = [
    {
      label: "Open Jobs",
      value: overview.open_jobs,
      icon: Briefcase,
      href: "/recruiting",
      tone: "text-indigo-600 bg-indigo-50",
    },
    {
      label: "Candidates in Pipeline",
      value: overview.candidates,
      icon: Users,
      href: "/recruiting",
      tone: "text-violet-600 bg-violet-50",
    },
    {
      label: "Preboarding & Active Staff",
      value: overview.employees_preboarding + overview.employees_active,
      icon: Laptop,
      href: "/onboarding",
      tone: "text-amber-600 bg-amber-50",
    },
    {
      label: "Pending Onboarding Tasks",
      value: overview.pending_onboarding_tasks,
      icon: Activity,
      href: "/onboarding",
      tone: "text-sky-600 bg-sky-50",
    },
    {
      label: "Provisioned Assets & IAM",
      value: overview.active_assets_and_access,
      icon: KeyRound,
      href: "/offboarding",
      tone: "text-emerald-600 bg-emerald-50",
    },
    {
      label: "Offboarding / Policy Chunks",
      value: `${overview.employees_offboarding} / ${overview.policy_chunks}`,
      icon: ShieldAlert,
      href: "/offboarding",
      tone: "text-rose-600 bg-rose-50",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Executive Lifecycle Overview
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Unified Employee &amp; Access Graph telemetry &middot; Viewing as{" "}
            <span className="font-semibold text-indigo-700">{persona}</span>
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium shadow-xs">
          <span
            className={`h-2 w-2 rounded-full ${
              backendOnline === true
                ? "bg-emerald-500"
                : backendOnline === false
                ? "bg-rose-500"
                : "bg-slate-400"
            }`}
          />
          <span>
            {backendOnline === true
              ? "FastAPI + pgvector connected"
              : backendOnline === false
              ? "Backend disconnected (start uvicorn :8000)"
              : "Checking API health..."}
          </span>
        </div>
      </div>

      {/* Role-Specific Workspace Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-indigo-200 bg-indigo-50/60 p-4">
        <div className="max-w-2xl">
          <p className="text-xs font-bold uppercase tracking-wider text-indigo-700">
            {PERSONA_GUIDES[persona].headline}
          </p>
          <p className="mt-1 text-xs text-slate-700">
            {PERSONA_GUIDES[persona].description}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {PERSONA_GUIDES[persona].actions.map((act) => (
            <Link
              key={act.href}
              href={act.href}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700"
            >
              {act.label}
            </Link>
          ))}
        </div>
      </div>

      {/* Live KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Link
              key={kpi.label}
              href={kpi.href}
              className="group rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition-all hover:border-indigo-300 hover:shadow-sm"
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {kpi.label}
                </p>
                <div
                  className={`flex h-9 w-9 items-center justify-center rounded-lg ${kpi.tone}`}
                >
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-3xl font-bold text-slate-900">
                {kpi.value}
              </p>
            </Link>
          );
        })}
      </div>

      {/* Recharts Graph Distribution */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-2">
          <h2 className="text-base font-semibold text-slate-900">
            Employee &amp; Access Graph Counts
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Live database totals across recruiting, onboarding, active assets,
            and offboarding.
          </p>
          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="stage" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div>
            <div className="flex items-center gap-2 text-indigo-600">
              <FileText className="h-5 w-5" />
              <h2 className="text-base font-semibold text-slate-900">
                5-Module Ownership Map
              </h2>
            </div>
            <ul className="mt-4 space-y-3 text-xs text-slate-600">
              <li className="flex justify-between border-b border-slate-100 pb-2">
                <span className="font-medium text-slate-800">
                  M1 Shortlisting &amp; M2 Interviews
                </span>
                <span className="rounded bg-indigo-50 px-2 py-0.5 font-medium text-indigo-700">
                  Dev A
                </span>
              </li>
              <li className="flex justify-between border-b border-slate-100 pb-2">
                <span className="font-medium text-slate-800">
                  M3 Onboarding &amp; M4 Copilot
                </span>
                <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                  Dev B
                </span>
              </li>
              <li className="flex justify-between">
                <span className="font-medium text-slate-800">
                  M5 Zero-Leakage Offboarding
                </span>
                <span className="rounded bg-rose-50 px-2 py-0.5 font-medium text-rose-700">
                  Joint
                </span>
              </li>
            </ul>
          </div>

          <p className="mt-6 rounded-lg bg-slate-50 p-3 text-[11px] text-slate-500">
            Click <strong>Seed Demo Data</strong> in the header after starting
            Docker and FastAPI to populate all counts immediately.
          </p>
        </div>
      </div>
    </div>
  );
}
