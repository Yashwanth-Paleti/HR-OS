"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useState } from "react";
import {
  Briefcase,
  Database,
  LayoutDashboard,
  Laptop,
  MessageSquareText,
  ShieldAlert,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { seedDemoData } from "@/lib/api";

export type Persona = "Recruiter" | "HR & IT Ops" | "Employee" | "Executive";

const PERSONAS: Persona[] = [
  "Recruiter",
  "HR & IT Ops",
  "Employee",
  "Executive",
];

interface PersonaContextValue {
  persona: Persona;
  setPersona: (persona: Persona) => void;
}

const PersonaContext = createContext<PersonaContextValue>({
  persona: "Executive",
  setPersona: () => {},
});

export function usePersona() {
  return useContext(PersonaContext);
}

const NAV_ITEMS = [
  { href: "/", label: "Executive Overview", icon: LayoutDashboard },
  { href: "/recruiting", label: "Recruiting & ATS", icon: Briefcase },
  { href: "/onboarding", label: "Onboarding & IT", icon: Laptop },
  { href: "/copilot", label: "Policy Copilot", icon: MessageSquareText },
  { href: "/offboarding", label: "Offboarding", icon: ShieldAlert },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [persona, setPersona] = useState<Persona>("Executive");
  const [seeding, setSeeding] = useState(false);
  const [seedFeedback, setSeedFeedback] = useState<string | null>(null);

  async function handleSeed() {
    setSeeding(true);
    setSeedFeedback(null);
    try {
      const res = await seedDemoData();
      const totalInserted = Object.values(res.newly_inserted).reduce(
        (acc, val) => acc + val,
        0
      );
      setSeedFeedback(
        totalInserted > 0
          ? `Seeded ${totalInserted} new records`
          : "Demo graph already seeded"
      );
      window.dispatchEvent(new CustomEvent("talentflow:seeded"));
    } catch {
      setSeedFeedback("Seed failed — is backend running on :8000?");
    } finally {
      setSeeding(false);
    }
  }

  return (
    <PersonaContext.Provider value={{ persona, setPersona }}>
      <div className="flex min-h-screen bg-slate-50 text-slate-900">
        {/* Enterprise Sidebar */}
        <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
          <div className="flex h-16 items-center gap-2.5 border-b border-slate-200 px-6">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-slate-900">
                TalentFlow OS
              </p>
              <p className="text-[11px] text-slate-500">
                AI Employee Lifecycle
              </p>
            </div>
          </div>

          <nav className="flex-1 space-y-1 p-4">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="border-t border-slate-200 p-4">
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-xs font-semibold text-slate-700">
                Unified Graph
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                Candidate &rarr; Employee &rarr; AssetAndAccess
              </p>
            </div>
          </div>
        </aside>

        {/* Main Workspace */}
        <div className="flex flex-1 flex-col">
          {/* Top Header */}
          <header className="sticky top-0 z-10 flex h-16 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6">
            <div className="flex items-center gap-2 lg:hidden">
              <Sparkles className="h-5 w-5 text-indigo-600" />
              <span className="font-bold text-slate-900">TalentFlow OS</span>
            </div>

            {/* Mobile nav links */}
            <div className="hidden items-center gap-2 text-xs text-slate-500 lg:flex">
              <UserCheck className="h-4 w-4 text-indigo-600" />
              <span>Active Persona:</span>
              <span className="font-semibold text-slate-800">{persona}</span>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {/* Persona Switcher */}
              <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1">
                {PERSONAS.map((option) => (
                  <button
                    key={option}
                    type="button"
                    onClick={() => setPersona(option)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                      persona === option
                        ? "bg-white text-indigo-700 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    {option}
                  </button>
                ))}
              </div>

              {/* Seed Demo Data */}
              <button
                type="button"
                onClick={handleSeed}
                disabled={seeding}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-indigo-700 disabled:opacity-60"
              >
                <Database className="h-3.5 w-3.5" />
                {seeding ? "Seeding..." : "Seed Demo Data"}
              </button>

              {seedFeedback && (
                <span className="text-xs font-medium text-slate-600">
                  {seedFeedback}
                </span>
              )}
            </div>
          </header>

          {/* Compact Mobile Nav */}
          <div className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden">
            {NAV_ITEMS.map((item) => {
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`shrink-0 rounded-md px-3 py-1.5 text-xs font-medium ${
                    isActive
                      ? "bg-indigo-50 text-indigo-700"
                      : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>

          <main className="mx-auto w-full max-w-6xl flex-1 p-6">
            {children}
          </main>
        </div>
      </div>
    </PersonaContext.Provider>
  );
}
