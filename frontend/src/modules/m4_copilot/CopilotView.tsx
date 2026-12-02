"use client";

import { useEffect, useState } from "react";
import { MessageSquareText, Sparkles, Wifi, WifiOff } from "lucide-react";
import { pingModule } from "@/lib/api";

export function CopilotView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );

  useEffect(() => {
    let active = true;
    pingModule("m4")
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
                Hybrid BM25 + pgvector RAG + LangGraph
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Answer employee HR/IT questions with Reciprocal Rank Fusion
              citations and automate policy-grounded HR verification letters.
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

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Assigned Backend
          </p>
          <p className="mt-1 font-mono text-xs text-slate-800">
            backend/app/modules/m4_copilot/
          </p>
        </div>
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Shared Graph Tables
          </p>
          <p className="mt-1 text-xs text-slate-700">
            PolicyDocumentChunk (Vector 384) + Employee Context
          </p>
        </div>
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Feature Branch
          </p>
          <p className="mt-1 font-mono text-xs text-emerald-700">
            feat/m4-copilot
          </p>
        </div>
      </div>
    </section>
  );
}
