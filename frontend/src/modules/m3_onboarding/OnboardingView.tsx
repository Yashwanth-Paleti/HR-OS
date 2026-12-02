"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  KeyRound,
  Laptop,
  PackageCheck,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Wifi,
  WifiOff,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  API_BASE_URL,
  type AssetAndAccess,
  type AssetStatus,
  type Employee,
  type OnboardingTask,
  type TaskStatus,
  pingModule,
} from "@/lib/api";

interface ShapFactor {
  feature: string;
  impact: number;
  detail: string;
}

interface OnboardingEmployee extends Employee {
  onboarding_tasks: OnboardingTask[];
  assets_and_access: AssetAndAccess[];
}

interface RecommendedKitItem {
  item_type: string;
  item_name: string;
  privilege_level: string;
  reason: string;
}

interface KitRecommendationResponse {
  employee_id: string;
  peer_cluster: string;
  peer_count: number;
  recommended_items: RecommendedKitItem[];
}

const RISK_TIER_BADGE: Record<string, string> = {
  CRITICAL: "bg-rose-100 text-rose-800 border-rose-300",
  HIGH: "bg-amber-100 text-amber-800 border-amber-300",
  MEDIUM: "bg-sky-100 text-sky-800 border-sky-300",
  LOW: "bg-emerald-100 text-emerald-800 border-emerald-300",
};

const NEXT_TASK_STATUS: Record<TaskStatus, TaskStatus> = {
  PENDING: "IN_PROGRESS",
  IN_PROGRESS: "COMPLETED",
  COMPLETED: "PENDING",
};

function getRiskTierFromEmployee(emp: OnboardingEmployee): string {
  const fromReasons = emp.day1_shap_reasons?.risk_tier;
  if (typeof fromReasons === "string" && fromReasons) return fromReasons;
  if (emp.day1_risk_score >= 0.85) return "CRITICAL";
  if (emp.day1_risk_score >= 0.6) return "HIGH";
  if (emp.day1_risk_score >= 0.3) return "MEDIUM";
  return "LOW";
}

function getShapFactors(emp: OnboardingEmployee): ShapFactor[] {
  const raw = emp.day1_shap_reasons?.top_factors;
  if (!Array.isArray(raw)) return [];
  return raw.filter(
    (item): item is ShapFactor =>
      typeof item === "object" &&
      item !== null &&
      typeof item.feature === "string" &&
      typeof item.impact === "number" &&
      typeof item.detail === "string"
  );
}

export function OnboardingView() {
  const [status, setStatus] = useState<"checking" | "connected" | "offline">(
    "checking"
  );
  const [employees, setEmployees] = useState<OnboardingEmployee[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [kitRec, setKitRec] = useState<KitRecommendationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [provisioning, setProvisioning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m3/employees`, {
        cache: "no-store",
      });
      if (!res.ok) throw new Error(`Failed to load employees (${res.status})`);
      const data = (await res.json()) as OnboardingEmployee[];
      setEmployees(data);
      setSelectedId((prev) => {
        if (prev && data.some((e) => e.id === prev)) return prev;
        return data[0]?.id ?? "";
      });
    } catch {
      // Handled by ping status when backend is offline.
    } finally {
      setLoading(false);
    }
  }, []);

  const loadKitRecommendation = useCallback(async (employeeId: string) => {
    if (!employeeId) {
      setKitRec(null);
      return;
    }
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m3/employees/${employeeId}/recommend-kit`,
        { cache: "no-store" }
      );
      if (!res.ok) return;
      const data = (await res.json()) as KitRecommendationResponse;
      setKitRec(data);
    } catch {
      setKitRec(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    pingModule("m3")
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

  useEffect(() => {
    if (selectedId && status === "connected") {
      void loadKitRecommendation(selectedId);
    }
  }, [selectedId, status, loadKitRecommendation]);

  const selectedEmployee = employees.find((e) => e.id === selectedId);

  async function handlePredictRisk() {
    if (!selectedEmployee) return;
    setErrorMsg(null);
    setPredicting(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m3/employees/${selectedEmployee.id}/predict-risk`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Prediction failed (${res.status})`);
      await loadEmployees();
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Risk prediction failed."
      );
    } finally {
      setPredicting(false);
    }
  }

  async function handleProvisionItems(items: RecommendedKitItem[]) {
    if (!selectedEmployee || items.length === 0) return;
    setErrorMsg(null);
    setProvisioning(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m3/employees/${selectedEmployee.id}/provision-kit`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            items: items.map((i) => ({
              item_type: i.item_type,
              item_name: i.item_name,
              privilege_level: i.privilege_level,
            })),
          }),
        }
      );
      if (!res.ok) throw new Error(`Provisioning failed (${res.status})`);
      await Promise.all([
        loadEmployees(),
        loadKitRecommendation(selectedEmployee.id),
      ]);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Provisioning failed.");
    } finally {
      setProvisioning(false);
    }
  }

  async function handleToggleTask(task: OnboardingTask) {
    setErrorMsg(null);
    const nextStatus = NEXT_TASK_STATUS[task.status] ?? "COMPLETED";
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m3/tasks/${task.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (!res.ok) throw new Error(`Task update failed (${res.status})`);
      await loadEmployees();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Task update failed.");
    }
  }

  async function handleAssetStatus(assetId: string, nextStatus: AssetStatus) {
    setErrorMsg(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/m3/assets/${assetId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (!res.ok) throw new Error(`Asset update failed (${res.status})`);
      await loadEmployees();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Asset update failed.");
    }
  }

  async function handleActivateEmployee() {
    if (!selectedEmployee) return;
    setErrorMsg(null);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/m3/employees/${selectedEmployee.id}/activate`,
        { method: "POST" }
      );
      if (!res.ok) throw new Error(`Activation failed (${res.status})`);
      await loadEmployees();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Activation failed.");
    }
  }

  const shapFactors = selectedEmployee ? getShapFactors(selectedEmployee) : [];
  const riskTier = selectedEmployee
    ? getRiskTierFromEmployee(selectedEmployee)
    : "LOW";

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Module Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
            <Laptop className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-slate-900">
                M3: AI New-Hire Readiness &amp; Onboarding
              </h2>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Owners: Dev B (ML) + Dev A (Integration)
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                <Sparkles className="h-3 w-3" />
                XGBoost + SHAP + KNN Kit Recommender
              </span>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Predict Day-1 readiness delays with SHAP feature attributions and
              provision peer-matched hardware, SaaS, and IAM access kits.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-slate-200 px-3 py-1 text-xs font-medium">
          {status === "connected" ? (
            <>
              <Wifi className="h-3.5 w-3.5 text-emerald-600" />
              <span className="text-emerald-700">API /m3/ping ready</span>
            </>
          ) : status === "checking" ? (
            <span className="text-slate-500">Checking /m3/ping...</span>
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

      {/* Main Content Grid */}
      <div className="mt-5 grid gap-6 lg:grid-cols-12">
        {/* Left Roster: Preboarding & Active Employees */}
        <div className="space-y-3 lg:col-span-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Onboarding &amp; Active Cohort
          </h3>
          {loading ? (
            <p className="text-xs text-slate-500">Loading employees...</p>
          ) : employees.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-4 text-xs text-slate-500">
              No onboarding employees found. Click{" "}
              <strong>Seed Demo Data</strong> in the top header.
            </div>
          ) : (
            employees.map((emp) => {
              const tier = getRiskTierFromEmployee(emp);
              const pct = Math.round(emp.day1_risk_score * 100);
              const isSelected = emp.id === selectedId;
              return (
                <button
                  key={emp.id}
                  type="button"
                  onClick={() => setSelectedId(emp.id)}
                  className={`w-full rounded-xl border p-4 text-left transition-all ${
                    isSelected
                      ? "border-amber-500 bg-amber-50/30 ring-1 ring-amber-500/30"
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
                        RISK_TIER_BADGE[tier] ?? RISK_TIER_BADGE.LOW
                      }`}
                    >
                      {pct}% {tier}
                    </span>
                  </div>

                  <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span
                      className={`rounded px-1.5 py-0.5 font-semibold ${
                        emp.lifecycle_stage === "PREBOARDING"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {emp.lifecycle_stage}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">
                      {emp.is_remote ? "Remote" : "On-site"}
                    </span>
                    <span className="text-slate-500">
                      Start: {emp.start_date}
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>

        {/* Right Workspace: SHAP Risk + Tasks + KNN Kit */}
        {selectedEmployee ? (
          <div className="space-y-5 lg:col-span-8">
            {/* Day-1 Risk & SHAP Card */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-amber-600" />
                    <h3 className="text-sm font-bold text-slate-900">
                      Day-1 Readiness Risk &amp; SHAP Attribution —{" "}
                      {selectedEmployee.name}
                    </h3>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Code {selectedEmployee.employee_code} &middot;{" "}
                    {selectedEmployee.department}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handlePredictRisk}
                    disabled={predicting}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${predicting ? "animate-spin" : ""}`}
                    />
                    {predicting ? "Running SHAP..." : "Run XGBoost + SHAP"}
                  </button>
                  {selectedEmployee.lifecycle_stage === "PREBOARDING" && (
                    <button
                      type="button"
                      onClick={handleActivateEmployee}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      Mark Active
                    </button>
                  )}
                </div>
              </div>

              {/* Risk Meter */}
              <div className="mt-4 rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-slate-600">
                    Predicted Day-1 Delay Probability
                  </span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 ${
                      RISK_TIER_BADGE[riskTier] ?? RISK_TIER_BADGE.LOW
                    }`}
                  >
                    {Math.round(selectedEmployee.day1_risk_score * 100)}% (
                    {riskTier})
                  </span>
                </div>
                <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={`h-full transition-all duration-300 ${
                      riskTier === "CRITICAL" || riskTier === "HIGH"
                        ? "bg-rose-500"
                        : riskTier === "MEDIUM"
                        ? "bg-amber-500"
                        : "bg-emerald-500"
                    }`}
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(4, Math.round(selectedEmployee.day1_risk_score * 100))
                      )}%`,
                    }}
                  />
                </div>

                {/* SHAP Chart + Human-Readable Reasons */}
                {shapFactors.length > 0 && (
                  <div className="mt-4 grid gap-4 md:grid-cols-2">
                    <div className="h-44 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={shapFactors}
                          layout="vertical"
                          margin={{ top: 4, right: 12, left: 8, bottom: 4 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                          <XAxis type="number" tick={{ fontSize: 10 }} />
                          <YAxis
                            dataKey="feature"
                            type="category"
                            width={125}
                            tick={{ fontSize: 10 }}
                          />
                          <Tooltip />
                          <ReferenceLine x={0} stroke="#64748b" />
                          <Bar dataKey="impact" radius={[3, 3, 3, 3]}>
                            {shapFactors.map((entry) => (
                              <Cell
                                key={entry.feature}
                                fill={entry.impact >= 0 ? "#e11d48" : "#059669"}
                              />
                            ))}
                          </Bar>
                        </BarChart>
                      </ResponsiveContainer>
                    </div>

                    <ul className="space-y-1.5 text-xs">
                      {shapFactors.map((f) => (
                        <li
                          key={f.feature}
                          className="rounded-md bg-slate-50 px-2.5 py-1.5 text-slate-700"
                        >
                          <span
                            className={`mr-1.5 font-mono font-bold ${
                              f.impact >= 0 ? "text-rose-600" : "text-emerald-600"
                            }`}
                          >
                            {f.impact >= 0 ? `+${f.impact}` : f.impact}
                          </span>
                          <span>{f.detail}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>

            {/* Tasks & Assets Grid */}
            <div className="grid gap-5 md:grid-cols-2">
              {/* Onboarding Tasks Checklist */}
              <div className="rounded-xl border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between pb-3">
                  <h4 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                    <Clock className="h-4 w-4 text-sky-600" />
                    Onboarding Tasks ({selectedEmployee.onboarding_tasks.length})
                  </h4>
                  <span className="text-[11px] text-slate-500">
                    Click to advance status
                  </span>
                </div>

                {selectedEmployee.onboarding_tasks.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No onboarding tasks assigned.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {selectedEmployee.onboarding_tasks.map((task) => {
                      const done = task.status === "COMPLETED";
                      return (
                        <button
                          key={task.id}
                          type="button"
                          onClick={() => void handleToggleTask(task)}
                          className="flex w-full items-start justify-between gap-2 rounded-lg border border-slate-200 p-2.5 text-left hover:bg-slate-50"
                        >
                          <div className="flex items-start gap-2">
                            <CheckCircle2
                              className={`mt-0.5 h-4 w-4 shrink-0 ${
                                done ? "text-emerald-600" : "text-slate-300"
                              }`}
                            />
                            <div>
                              <p
                                className={`text-xs font-medium ${
                                  done
                                    ? "text-slate-400 line-through"
                                    : "text-slate-800"
                                }`}
                              >
                                {task.title}
                              </p>
                              <p className="mt-0.5 text-[10px] text-slate-500">
                                {task.owner_team} &middot; Due {task.due_date}
                              </p>
                            </div>
                          </div>

                          <div className="flex flex-col items-end gap-1">
                            <span
                              className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                                done
                                  ? "bg-emerald-100 text-emerald-700"
                                  : task.status === "IN_PROGRESS"
                                  ? "bg-sky-100 text-sky-700"
                                  : "bg-slate-100 text-slate-700"
                              }`}
                            >
                              {task.status}
                            </span>
                            {task.sla_breached && !done && (
                              <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[9px] font-bold text-rose-700">
                                SLA BREACH
                              </span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Assets & KNN Recommended Kit */}
              <div className="space-y-4">
                {/* Assigned Assets */}
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <h4 className="flex items-center gap-1.5 pb-3 text-sm font-semibold text-slate-900">
                    <KeyRound className="h-4 w-4 text-indigo-600" />
                    Assigned Hardware &amp; Access (
                    {selectedEmployee.assets_and_access.length})
                  </h4>
                  {selectedEmployee.assets_and_access.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      No assets provisioned yet. Use KNN Kit below.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {selectedEmployee.assets_and_access.map((asset) => (
                        <div
                          key={asset.id}
                          className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 p-2.5"
                        >
                          <div>
                            <p className="text-xs font-semibold text-slate-800">
                              {asset.item_name}
                            </p>
                            <p className="text-[10px] text-slate-500">
                              {asset.item_type} &middot; {asset.privilege_level}
                            </p>
                          </div>
                          {asset.status === "REQUESTED" ? (
                            <button
                              type="button"
                              onClick={() =>
                                void handleAssetStatus(asset.id, "PROVISIONED")
                              }
                              className="rounded-md bg-emerald-600 px-2.5 py-1 text-[10px] font-semibold text-white hover:bg-emerald-700"
                            >
                              Mark Provisioned
                            </button>
                          ) : (
                            <span
                              className={`rounded px-2 py-0.5 text-[10px] font-semibold ${
                                asset.status === "PROVISIONED"
                                  ? "bg-emerald-100 text-emerald-700"
                                  : "bg-rose-100 text-rose-700"
                              }`}
                            >
                              {asset.status}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* KNN Peer-Recommended Kit */}
                <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-2">
                    <h4 className="flex items-center gap-1.5 text-sm font-semibold text-indigo-950">
                      <PackageCheck className="h-4 w-4 text-indigo-600" />
                      KNN Recommended IT Kit
                    </h4>
                    {kitRec && kitRec.recommended_items.length > 0 && (
                      <button
                        type="button"
                        disabled={provisioning}
                        onClick={() =>
                          void handleProvisionItems(kitRec.recommended_items)
                        }
                        className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {provisioning ? "Provisioning..." : "Provision All"}
                      </button>
                    )}
                  </div>

                  {kitRec && kitRec.recommended_items.length > 0 ? (
                    <div className="space-y-2">
                      <p className="text-[11px] text-indigo-800">
                        Peer cluster: <strong>{kitRec.peer_cluster}</strong> (
                        {kitRec.peer_count} active peer(s))
                      </p>
                      {kitRec.recommended_items.map((item) => (
                        <div
                          key={`${item.item_type}-${item.item_name}`}
                          className="rounded-lg border border-indigo-100 bg-white p-2.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-slate-900">
                              {item.item_name}
                            </span>
                            <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                              {item.item_type}
                            </span>
                          </div>
                          <p className="mt-0.5 text-[10px] text-slate-500">
                            {item.reason}
                          </p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-500">
                      Need at least 1 active peer employee with provisioned assets
                      to generate KNN recommendations.
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center rounded-xl border border-dashed border-slate-200 p-8 text-xs text-slate-500 lg:col-span-8">
            Select an employee on the left to inspect Day-1 SHAP readiness risk
            and KNN kit recommendations.
          </div>
        )}
      </div>
    </section>
  );
}
