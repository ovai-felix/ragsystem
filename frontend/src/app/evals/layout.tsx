"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

const TABS = [
  { label: "Sets", href: "/evals/sets" },
  { label: "Suites", href: "/evals/suites" },
  { label: "Benchmarks", href: "/evals/benchmarks" },
  { label: "A/B Tests", href: "/evals/experiments" },
  { label: "Human Reviews", href: "/evals/human-reviews" },
  { label: "Red Team", href: "/evals/red-team" },
  { label: "Compare", href: "/evals/compare" },
  { label: "Scorecard", href: "/evals/scorecard" },
];

export default function EvalsLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { token } = useAuth();

  useEffect(() => {
    if (!token) router.push("/login");
  }, [token, router]);

  if (!token) return null;

  return (
    <div className="flex h-screen flex-col bg-background text-foreground">
      {/* Header */}
      <header className="flex items-center gap-4 border-b px-6 py-3">
        <Button variant="ghost" size="sm" onClick={() => router.push("/chat")}>
          <ArrowLeft className="h-4 w-4 mr-1" />
          Back
        </Button>
        <h1 className="text-lg font-semibold">AI Evaluations</h1>
      </header>

      {/* Tab Navigation */}
      <nav className="flex gap-1 border-b px-6 overflow-x-auto">
        {TABS.map((tab) => {
          const isActive =
            pathname === tab.href || pathname.startsWith(tab.href + "/");
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={`px-3 py-2 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
                isActive
                  ? "border-primary text-primary"
                  : "border-transparent text-muted-foreground hover:text-foreground hover:border-muted-foreground/50"
              }`}
            >
              {tab.label}
            </Link>
          );
        })}
      </nav>

      {/* Page Content */}
      <main className="flex-1 overflow-auto p-6">{children}</main>
    </div>
  );
}
