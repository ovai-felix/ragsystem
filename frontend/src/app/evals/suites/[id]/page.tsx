"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getSuite, addSuiteMember, removeSuiteMember, runSuite, listEvalSets, type SuiteDetail, type EvalSet } from "@/lib/eval-api";
import { Plus, X, Play } from "lucide-react";

export default function SuiteDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { token } = useAuth();
  const [suite, setSuite] = useState<SuiteDetail | null>(null);
  const [allSets, setAllSets] = useState<EvalSet[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    if (!token || !id) return;
    Promise.all([getSuite(token, id), listEvalSets(token)])
      .then(([s, sets]) => { setSuite(s); setAllSets(sets); })
      .finally(() => setLoading(false));
  };

  useEffect(load, [token, id]);

  const memberIds = new Set(suite?.members.map((m) => m.id) ?? []);
  const available = allSets.filter((s) => !memberIds.has(s.id));

  const handleAddMember = async (setId: string) => {
    if (!token || !id) return;
    await addSuiteMember(token, id, setId);
    load();
  };

  const handleRemoveMember = async (setId: string) => {
    if (!token || !id) return;
    await removeSuiteMember(token, id, setId);
    load();
  };

  const handleRun = async () => {
    if (!token || !id) return;
    await runSuite(token, id);
    setTimeout(load, 2000);
  };

  if (loading) return <div className="text-muted-foreground">Loading suite...</div>;
  if (!suite) return <div className="text-destructive">Suite not found</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold">{suite.name}</h2>
          <p className="text-sm text-muted-foreground">{suite.description || "No description"}</p>
        </div>
        <Button size="sm" onClick={handleRun} disabled={suite.members.length === 0}>
          <Play className="h-4 w-4 mr-1" /> Run Suite
        </Button>
      </div>

      <div>
        <h3 className="font-semibold mb-2">Members ({suite.members.length})</h3>
        <div className="space-y-2">
          {suite.members.map((m) => (
            <Card key={m.id} className="p-3 flex items-center justify-between">
              <span className="text-sm">{m.name} ({m.query_count} queries)</span>
              <Button variant="ghost" size="sm" onClick={() => handleRemoveMember(m.id)}><X className="h-4 w-4" /></Button>
            </Card>
          ))}
        </div>
        {available.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {available.map((s) => (
              <Button key={s.id} variant="outline" size="sm" onClick={() => handleAddMember(s.id)}>
                <Plus className="h-3 w-3 mr-1" /> {s.name}
              </Button>
            ))}
          </div>
        )}
      </div>

      <div>
        <h3 className="font-semibold mb-2">Runs ({suite.runs.length})</h3>
        <div className="space-y-2">
          {suite.runs.map((r) => (
            <Card key={r.id} className="p-3 flex items-center justify-between">
              <div className="text-sm">
                {r.completed_evals}/{r.total_evals} evals &middot; {r.passed_evals} passed, {r.failed_evals} failed
              </div>
              <div className="flex items-center gap-2">
                <Badge variant={r.status === "completed" ? "default" : "secondary"}>{r.status}</Badge>
                {r.overall_passed !== null && (
                  <Badge variant={r.overall_passed ? "default" : "destructive"}>
                    {r.overall_passed ? "PASS" : "FAIL"}
                  </Badge>
                )}
              </div>
            </Card>
          ))}
          {suite.runs.length === 0 && <p className="text-sm text-muted-foreground">No runs yet.</p>}
        </div>
      </div>
    </div>
  );
}
