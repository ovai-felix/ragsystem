"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  listExperiments,
  listEvalSets,
  createExperiment,
  type Experiment,
  type EvalSet,
  type PipelineConfig,
  DEFAULT_PIPELINE_CONFIG,
} from "@/lib/eval-api";
import { ConfigSelector } from "@/app/evals/components/ConfigSelector";
import { Plus } from "lucide-react";

export default function ExperimentsPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [evalSets, setEvalSets] = useState<EvalSet[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [evalSetId, setEvalSetId] = useState("");
  const [configA, setConfigA] = useState<PipelineConfig>({ ...DEFAULT_PIPELINE_CONFIG });
  const [configB, setConfigB] = useState<PipelineConfig>({ ...DEFAULT_PIPELINE_CONFIG, llm_provider: "anthropic", llm_model: "claude-sonnet-4-20250514" });
  const [sampleSize, setSampleSize] = useState(50);
  const [runsPerQuery, setRunsPerQuery] = useState(3);

  useEffect(() => {
    if (token) {
      Promise.all([listExperiments(token), listEvalSets(token)])
        .then(([exps, sets]) => {
          setExperiments(exps);
          setEvalSets(sets);
          if (sets.length > 0) setEvalSetId(sets[0].id);
        })
        .finally(() => setLoading(false));
    }
  }, [token]);

  const handleCreate = async () => {
    if (!token || !evalSetId) return;
    const exp = await createExperiment(token, {
      name: name.trim() || `${configA.llm_provider} vs ${configB.llm_provider}`,
      eval_set_id: evalSetId,
      config_a: configA,
      config_b: configB,
      sample_size: sampleSize,
      runs_per_query: runsPerQuery,
    });
    router.push(`/evals/experiments/${exp.id}`);
  };

  if (loading) return <div className="text-muted-foreground">Loading experiments...</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">A/B Experiments</h2>
        <Button size="sm" onClick={() => setShowCreate(true)}>
          <Plus className="h-4 w-4 mr-1" /> New Experiment
        </Button>
      </div>

      {showCreate && (
        <Card className="p-4 space-y-4">
          <h3 className="font-semibold">Create A/B Experiment</h3>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Name</label>
              <input
                className="w-full border rounded px-2 py-1.5 text-sm bg-background"
                placeholder="Experiment name"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Eval Set</label>
              <select
                className="w-full border rounded px-2 py-1.5 text-sm bg-background"
                value={evalSetId}
                onChange={(e) => setEvalSetId(e.target.value)}
              >
                {evalSets.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.query_count} queries)</option>
                ))}
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Sample Size</label>
              <input
                type="number"
                className="w-full border rounded px-2 py-1.5 text-sm bg-background"
                value={sampleSize}
                min={1}
                onChange={(e) => setSampleSize(parseInt(e.target.value) || 50)}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Runs per Query</label>
              <input
                type="number"
                className="w-full border rounded px-2 py-1.5 text-sm bg-background"
                value={runsPerQuery}
                min={1}
                max={10}
                onChange={(e) => setRunsPerQuery(parseInt(e.target.value) || 3)}
              />
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <ConfigSelector value={configA} onChange={setConfigA} label="Config A (Baseline)" />
            <ConfigSelector value={configB} onChange={setConfigB} label="Config B (Challenger)" />
          </div>
          <div className="flex gap-2">
            <Button size="sm" onClick={handleCreate} disabled={!evalSetId}>Create & Run</Button>
            <Button size="sm" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      {experiments.length === 0 && !showCreate ? (
        <p className="text-sm text-muted-foreground">No experiments yet. Create one to compare pipeline configurations.</p>
      ) : (
        <div className="space-y-2">
          {experiments.map((e) => (
            <Card
              key={e.id}
              className="p-4 flex items-center justify-between cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => router.push(`/evals/experiments/${e.id}`)}
            >
              <div>
                <div className="font-medium">{e.name || "Experiment"}</div>
                <div className="text-sm text-muted-foreground">
                  {(e.config_a as Record<string, string>).llm_provider}/{(e.config_a as Record<string, string>).llm_model}
                  {" vs "}
                  {(e.config_b as Record<string, string>).llm_provider}/{(e.config_b as Record<string, string>).llm_model}
                  {" \u00b7 "}
                  {e.sample_size} queries
                </div>
              </div>
              <Badge variant={e.status === "completed" ? "default" : e.status === "failed" ? "destructive" : "secondary"}>
                {e.status}
              </Badge>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
