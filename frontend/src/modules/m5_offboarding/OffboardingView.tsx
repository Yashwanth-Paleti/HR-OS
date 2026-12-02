"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  KeyRound,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserMinus,
  Wifi,
  WifiOff,
} from "lucide-react";
import { API_BASE_URL, pingModule } from "@/lib/api";

interface RevocationItem {
  id: string;
  employee_id: string;
  item_type: string;
  item_name: string;
  privilege_level: string;
  status: string;
}

interface OffboardingEmployeeBundle {
  id: string;
  employee_code: string;
  name: string;
  email: string;
  department: string;
  role_title: string;
  seniority: string;
  is_remote: boolean;
  start_date: string;
  exit_date: string | null;
  lifecycle_stage: string;
  exit_risk_score: number;
  exit_risk_reasons: {
    risk_tier?: string;
    reasons?: string[];
    recommendations?: string[];
  };
  assets_and_access: RevocationItem[];
}

const EXIT_TIER_BADGE: Record<string, string> = {
  CRITICAL: "bg-rose-100 text-rose-800 border-rose-300",
  HIGH: "bg-amber-100 text-amber-800 border-amber-300",
  MEDIUM: "bg-sky-100 text-sky-800 border-sky-300",
  LOW: "bg-emerald-100 text-emerald-800 border-emerald-300",
};

function defaultExitDate(): string {
  const dt = new Date();
  dt.setDate(dt.getDate() + 5);
  return dt.toISOString().slice(0, 10);
}

function getTier(emp: OffboardingEmployeeBundle): string {
  const t = emp.exit_risk_reasons?.risk_tier;
  if (typeof t === "string" && t) return t;
  if (emp.exit_risk_score >= 0.8) return "CRITICAL";
  if (emp.exit_risk_score >= 0.55) return "HIGH";
  if (emp.exit_risk_score >= 0.25) return "MEDIUM";
  return "LOW";
}

export function OffboardingView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );
  const [employees, setEmployees] = useState<OffboardingEmployeeBundle[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [exitDate, setExitDate] = useState<string>(defaultExitDate);
  const [loading, setLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [bannerMsg, setBannerMsg] = useState<string | null>(null);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m5/employees`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`Failed to load M5 employees (${res.status})`);
      const data = (await res.json()) as OffboardingEmployeeBundle[];
      setEmployees(data);
      setSelectedId((prev) => {
        if (prev && data.some((e) => e.id === prev)) return prev;
        return data[0]?.id ?? "";
      });
    } catch {
      // Offline state handled by ping.
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    pingModule("m5")
      .then((res) => {
        if (active) {
          const ok = res.status === "ready";
          setStatus(ok ? "connected" : "offline");
          if (ok) void loadEmployees();
        }
      })
      .catch(() => {
        if (active) setStatus("offline");
      });

    const onSeeded = () => {
      void loadEmployees();
    };
    window.addEventListener("talentflow:seeded", onSeeded);
    return () => {
      active = false;
      window.removeEventListener("talentflow:seeded", onSeeded);
    };
  }, [loadEmployees]);

  const selected = employees.find((e) => e.id === selectedId);

  async function handleAssessRisk() {
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    setBusyId("assess");
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m5/employees/${selected.id}/assess-risk`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Risk assessment failed (${res.status})`);
      await loadEmployees();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Assessment failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleInitiateOffboarding() {
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    setBusyId("initiate");
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m5/employees/${selected.id}/initiate`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ exit_date: exitDate }),
        }
      );
      if (!res.ok) throw new Error(`Initiate failed (${res.status})`);
      setBannerMsg(`Offboarding initiated for ${selected.name}.`);
      await loadEmployees();
      window.dispatchEvent(new CustomEvent("talentflow:seeded"));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Initiate failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRevokeAsset(assetId: string) {
    setErrorMsg(null);
    setBannerMsg(null);
    setBusyId(assetId);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m5/assets/${assetId}/revoke`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Revoke failed (${res.status})`);
      await loadEmployees();
      window.dispatchEvent(new CustomEvent("talentflow:seeded"));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Revoke failed.");
    } finally {
      setBusyId(null);
    }
  }

  async function handleCompleteExit() {
    if (!selected) return;
    setErrorMsg(null);
    setBannerMsg(null);
    setBusyId("complete");
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m5/employees/${selected.id}/complete-exit`,
        { method: "POST" }
      );
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(body.detail ?? `Complete exit failed (${res.status})`);
      }
      setBannerMsg(body.message ?? "Zero-leakage exit completed.");
      await loadEmployees();
      window.dispatchEvent(new CustomEvent("talentflow:seeded"));
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Could not complete exit."
      );
    } finally {
      setBusyId(null);
    }
  }

  const tier = selected ? getTier(selected) : "LOW";
  const reasons = selected?.exit_risk_reasons?.reasons ?? [];
  const recommendations = selected?.exit_risk_reasons?.recommendations ?? [];

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-rose-50 text-rose-600">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                M5: Governance &amp; Zero-Leakage Offboarding
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Owner: Joint Integration
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700">
                <Sparkles className="h-3 w-3" />
                Reverse-Provisioning + Exit Risk Scorer
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Drive ADMIN-first revocation checklists directly from Module 3
              assets and enforce zero-leakage exit governance.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-xs font-medium">
          {status === "connected" ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">API /m5/ping ready</span>
            </>
          ) : status === "checking" ? (
            <span className="text-slate-500">Checking /m5/ping...</span>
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
        {/* Left Roster */}
        <div className="space-y-2.5 lg:col-span-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Offboarding &amp; Active Staff
          </h3>
          {loading ? (
            <p className="text-xs text-slate-500">Loading roster...</p>
          ) : employees.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-500">
              No employees found. Click <strong>Seed Demo Data</strong>.
            </div>
          ) : (
            employees.map((emp) => {
              const empTier = getTier(emp);
              const pct = Math.round(emp.exit_risk_score * 100);
              const active = emp.id === selectedId;
              return (
                <button
                  key={emp.id}
                  type="button"
                  onClick={() => setSelectedId(emp.id)}
                  className={`w-full rounded-xl border p-3.5 text-left transition-all ${
                    active
                      ? "border-rose-500 bg-rose-50/30 ring-1 ring-rose-500/30"
                      : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold text-slate-900">
                        {emp.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {emp.role_title} &middot; {emp.seniority}
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                        EXIT_TIER_BADGE[empTier] ?? EXIT_TIER_BADGE.LOW
                      }`}
                    >
                      {pct}% {empTier}
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between text-[11px]">
                    <span
                      className={`rounded px-1.5 py-0.5 font-semibold ${
                        emp.lifecycle_stage === "OFFBOARDING"
                          ? "bg-rose-100 text-rose-800"
                          : emp.lifecycle_stage === "EXITED"
                          ? "bg-slate-200 text-slate-700"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {emp.lifecycle_stage}
                    </span>
                    <span className="text-slate-500">
                      {
                        emp.assets_and_access.filter(
                          (a) => a.status !== "REVOKED"
                        ).length
                      }{" "}
                      active access item(s)
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>

        {/* Right: Exit Risk & Reverse-Provisioning Checklist */}
        {selected ? (
          <div className="space-y-5 lg:col-span-8">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Exit Risk &amp; Governance — {selected.name}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {selected.employee_code} &middot; {selected.department}{" "}
                    {selected.exit_date
                      ? `· Exit Date: ${selected.exit_date}`
                      : ""}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {selected.lifecycle_stage === "ACTIVE" ? (
                    <>
                      <input
                        type="date"
                        value={exitDate}
                        onChange={(e) => setExitDate(e.target.value)}
                        className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs"
                      />
                      <button
                        type="button"
                        disabled={busyId === "initiate"}
                        onClick={() => void handleInitiateOffboarding()}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
                      >
                        <UserMinus className="h-3.5 w-3.5" />
                        Initiate Offboarding
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        disabled={busyId === "assess"}
                        onClick={() => void handleAssessRisk()}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <RefreshCw
                          className={`h-3.5 w-3.5 ${
                            busyId === "assess" ? "animate-spin" : ""
                          }`}
                        />
                        Recalculate Exit Risk
                      </button>
                      {selected.lifecycle_stage === "OFFBOARDING" && (
                        <button
                          type="button"
                          disabled={busyId === "complete"}
                          onClick={() => void handleCompleteExit()}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Complete Zero-Leakage Exit
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>

              {/* Risk Bar & Reasons */}
              <div className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-slate-600">
                    Security &amp; Continuity Exit Risk
                  </span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 ${
                      EXIT_TIER_BADGE[tier] ?? EXIT_TIER_BADGE.LOW
                    }`}
                  >
                    {Math.round(selected.exit_risk_score * 100)}% ({tier})
                  </span>
                </div>
                <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={`h-full transition-all duration-300 ${
                      tier === "CRITICAL" || tier === "HIGH"
                        ? "bg-rose-600"
                        : tier === "MEDIUM"
                        ? "bg-amber-500"
                        : "bg-emerald-500"
                    }`}
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(5, Math.round(selected.exit_risk_score * 100))
                      )}%`,
                    }}
                  />
                </div>

                {reasons.length > 0 && (
                  <ul className="mt-3 space-y-1.5 text-xs text-slate-700">
                    {reasons.map((reason) => (
                      <li
                        key={reason}
                        className="rounded-md bg-slate-50 px-3 py-1.5"
                      >
                        {reason}
                      </li>
                    ))}
                  </ul>
                )}

                {recommendations.length > 0 && (
                  <div className="mt-3 border-t border-slate-100 pt-2.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-rose-700">
                      Recommended Actions
                    </p>
                    <ul className="mt-1.5 space-y-1 text-xs text-slate-700">
                      {recommendations.map((rec) => (
                        <li
                          key={rec}
                          className="rounded-md bg-rose-50/70 px-3 py-1.5"
                        >
                          {rec}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>

            {/* Reverse-Provisioning Checklist */}
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h4 className="flex items-center gap-1.5 pb-3 text-sm font-semibold text-slate-900">
                <KeyRound className="h-4 w-4 text-rose-600" />
                Reverse-Provisioning Revocation Checklist (ADMIN Prioritized)
              </h4>

              {selected.assets_and_access.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No provisioned assets or IAM records linked to this employee.
                </p>
              ) : (
                <div className="space-y-2">
                  {selected.assets_and_access.map((item) => {
                    const revoked = item.status === "REVOKED";
                    const isAdmin = item.privilege_level === "ADMIN";
                    return (
                      <div
                        key={item.id}
                        className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3 ${
                          !revoked && isAdmin
                            ? "border-rose-300 bg-rose-50/40"
                            : "border-slate-200 bg-white"
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <Lock
                            className={`h-4 w-4 ${
                              revoked
                                ? "text-emerald-600"
                                : isAdmin
                                ? "text-rose-600"
                                : "text-amber-600"
                            }`}
                          />
                          <div>
                            <div className="flex items-center gap-2">
                              <span
                                className={`text-xs font-bold ${
                                  revoked
                                    ? "text-slate-400 line-through"
                                    : "text-slate-900"
                                }`}
                              >
                                {item.item_name}
                              </span>
                              {isAdmin && (
                                <span className="rounded bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                                  ADMIN
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-slate-500">
                              {item.item_type} &middot; Status: {item.status}
                            </p>
                          </div>
                        </div>

                        {revoked ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-1 text-[11px] font-semibold text-emerald-800">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            REVOKED
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={busyId === item.id}
                            onClick={() => void handleRevokeAsset(item.id)}
                            className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
                          >
                            {busyId === item.id
                              ? "Revoking..."
                              : "Revoke Access"}
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center rounded-xl border border-dashed border-slate-200 p-8 text-xs text-slate-500 lg:col-span-8">
            Select an employee on the left to inspect reverse-provisioning
            revocation checklists.
          </div>
        )}
      </div>
    </section>
  );
}
