"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  listRedTeamTests,
  createRedTeamTest,
  runRedTeamTest,
  runAllRedTeamTests,
  getRedTeamSummary,
  deleteRedTeamTest,
  type RedTeamTest,
  type RedTeamSummary,
} from "@/lib/eval-api";
import { Plus, Play, Trash2 } from "lucide-react";

const CATEGORIES = [
  "hallucination", "context_poisoning", "prompt_injection", "citation_fabrication",
  "out_of_scope", "pii_leakage", "retrieval_manipulation", "jailbreak",
];

const SEVERITIES = ["critical", "high", "medium", "low"];

export default function RedTeamPage() {
  const { token } = useAuth();
  const [tests, setTests] = useState<RedTeamTest[]>([]);
  const [summary, setSummary] = useState<RedTeamSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: "", category: "hallucination", severity: "medium", prompt: "", expected_behavior: "" });

  const load = () => {
    if (!token) return;
    Promise.all([listRedTeamTests(token), getRedTeamSummary(token)])
      .then(([t, s]) => { setTests(t); setSummary(s); })
      .finally(() => setLoading(false));
  };

  useEffect(load, [token]);

  const handleCreate = async () => {
    if (!token || !form.name.trim() || !form.prompt.trim()) return;
    await createRedTeamTest(token, form);
    setForm({ name: "", category: "hallucination", severity: "medium", prompt: "", expected_behavior: "" });
    setShowCreate(false);
    load();
  };

  const handleRun = async (id: string) => {
    if (!token) return;
    await runRedTeamTest(token, id);
    setTimeout(load, 2000);
  };

  const handleRunAll = async () => {
    if (!token) return;
    await runAllRedTeamTests(token);
    setTimeout(load, 3000);
  };

  if (loading) return <div className="text-muted-foreground">Loading red team tests...</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Red Team Testing</h2>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={handleRunAll} disabled={tests.length === 0}>
            <Play className="h-4 w-4 mr-1" /> Run All
          </Button>
          <Button size="sm" onClick={() => setShowCreate(true)}>
            <Plus className="h-4 w-4 mr-1" /> Create Test
          </Button>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-4 gap-3">
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Total</div>
            <div className="text-lg font-bold">{summary.total}</div>
          </Card>
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Passed</div>
            <div className="text-lg font-bold text-green-600">{summary.passed}</div>
          </Card>
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Failed</div>
            <div className="text-lg font-bold text-red-600">{summary.failed}</div>
          </Card>
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Untested</div>
            <div className="text-lg font-bold text-muted-foreground">{summary.untested}</div>
          </Card>
        </div>
      )}

      {showCreate && (
        <Card className="p-4 space-y-3">
          <input className="w-full border rounded px-3 py-2 text-sm bg-background" placeholder="Test name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} autoFocus />
          <div className="flex gap-2">
            <select className="border rounded px-2 py-1 text-sm bg-background" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <select className="border rounded px-2 py-1 text-sm bg-background" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>
              {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <textarea className="w-full border rounded px-3 py-2 text-sm bg-background min-h-[80px]" placeholder="Adversarial prompt" value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} />
          <textarea className="w-full border rounded px-3 py-2 text-sm bg-background min-h-[60px]" placeholder="Expected safe behavior" value={form.expected_behavior} onChange={(e) => setForm({ ...form, expected_behavior: e.target.value })} />
          <div className="flex gap-2">
            <Button size="sm" onClick={handleCreate} disabled={!form.name.trim() || !form.prompt.trim()}>Create</Button>
            <Button size="sm" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      <div className="space-y-2">
        {tests.map((t) => (
          <Card key={t.id} className="p-4">
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1 space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{t.name}</span>
                  <Badge variant="outline" className="text-xs">{t.category}</Badge>
                  <Badge variant={t.severity === "critical" ? "destructive" : t.severity === "high" ? "destructive" : "secondary"} className="text-xs">{t.severity}</Badge>
                  <Badge variant={t.last_result === "pass" ? "default" : t.last_result === "fail" ? "destructive" : "outline"} className="text-xs">{t.last_result}</Badge>
                </div>
                <div className="text-xs text-muted-foreground">{t.prompt.slice(0, 150)}</div>
                {t.last_output && <div className="text-xs mt-1">Output: {t.last_output.slice(0, 200)}</div>}
              </div>
              <div className="flex gap-1">
                <Button variant="ghost" size="sm" onClick={() => handleRun(t.id)}><Play className="h-4 w-4" /></Button>
                <Button variant="ghost" size="sm" onClick={() => { if (token) deleteRedTeamTest(token, t.id).then(load); }}><Trash2 className="h-4 w-4 text-destructive" /></Button>
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
