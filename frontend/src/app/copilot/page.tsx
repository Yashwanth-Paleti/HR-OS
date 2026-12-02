import { CopilotView } from "@/modules/m4_copilot/CopilotView";

export default function CopilotPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Employee Policy &amp; Document Copilot
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Developer B workspace for Module 4: Hybrid BM25 + pgvector policy RAG
          and LangGraph HR letter workflows.
        </p>
      </div>

      <CopilotView />
    </div>
  );
}
