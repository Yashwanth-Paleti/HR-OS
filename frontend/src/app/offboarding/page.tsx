import { OffboardingView } from "@/modules/m5_offboarding/OffboardingView";

export default function OffboardingPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Governance &amp; Zero-Leakage Offboarding
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Joint integration workspace for Module 5: Reverse-provisioning
          revocation checklists and exit risk scoring.
        </p>
      </div>

      <OffboardingView />
    </div>
  );
}
