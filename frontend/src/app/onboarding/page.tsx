import { OnboardingView } from "@/modules/m3_onboarding/OnboardingView";

export default function OnboardingPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          New-Hire Readiness &amp; IT Provisioning
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Developer B workspace for Module 3: Day-1 delay risk prediction and
          KNN peer-based asset provisioning.
        </p>
      </div>

      <OnboardingView />
    </div>
  );
}
