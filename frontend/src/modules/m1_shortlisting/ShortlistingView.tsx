"use client";

import { useEffect, useState } from "react";
import { FileSearch, Sparkles, Wifi, WifiOff } from "lucide-react";
import { pingModule } from "@/lib/api";

export function ShortlistingView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );

  useEffect(() => {
    let active = true;
    pingModule("m1")
      .then((res) => {
        if (active) {
          setStatus(res.status === "ready" ? "connected" : "offline");
        }
      })
      .catch(() => {
        if (active) setStatus("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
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
              and generate explainable matched vs. missing skill rationales.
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

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Assigned Backend
          </p>
          <p className="mt-1 font-mono text-xs text-slate-800">
            backend/app/modules/m1_shortlisting/
          </p>
        </div>
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Shared Graph Tables
          </p>
          <p className="mt-1 text-xs text-slate-700">
            Job (jd_embedding) &rarr; Candidate (resume_embedding, match_score)
          </p>
        </div>
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Feature Branch
          </p>
          <p className="mt-1 font-mono text-xs text-indigo-700">
            feat/m1-shortlisting
          </p>
        </div>
      </div>
    </section>
  );
}
