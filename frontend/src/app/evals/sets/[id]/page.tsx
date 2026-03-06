"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  getEvalSet,
  addGoldenAnswer,
  deleteGoldenAnswer,
  runBenchmark,
  listQueryLog,
  seedFromQueries,
  type EvalSetDetail,
  type PipelineConfig,
  type QueryLogEntry,
  DEFAULT_PIPELINE_CONFIG,
} from "@/lib/eval-api";
import { ConfigSelector } from "@/app/evals/components/ConfigSelector";
import { GenerateTestCasesModal } from "@/app/evals/components/GenerateTestCasesModal";
import { BenchmarkTerminal } from "@/app/evals/components/BenchmarkTerminal";
import { Plus, Trash2, Play, Sparkles, History } from "lucide-react";

export default function EvalSetDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { token } = useAuth();
  const router = useRouter();
  const [evalSet, setEvalSet] = useState<EvalSetDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [showGenerate, setShowGenerate] = useState(false);
  const [showRunBenchmark, setShowRunBenchmark] = useState(false);
  const [showSeedFromQueries, setShowSeedFromQueries] = useState(false);
  const [queryLog, setQueryLog] = useState<QueryLogEntry[]>([]);
  const [selectedQueryIds, setSelectedQueryIds] = useState<Set<string>>(new Set());
  const [seedLoading, setSeedLoading] = useState(false);
  const [runningBenchmarkId, setRunningBenchmarkId] = useState<string | null>(null);
  const [benchConfig, setBenchConfig] = useState<PipelineConfig>({ ...DEFAULT_PIPELINE_CONFIG });
  const [newQuery, setNewQuery] = useState("");
  const [newExpected, setNewExpected] = useState("");
  const [newDifficulty, setNewDifficulty] = useState("medium");
  const [newCategory, setNewCategory] = useState("factual");

  const load = useCallback(() => {
    if (token && id) {
      getEvalSet(token, id).then(setEvalSet).finally(() => setLoading(false));
    }
  }, [token, id]);

  useEffect(load, [load]);

  const handleAdd = async () => {
    if (!token || !id || !newQuery.trim() || !newExpected.trim()) return;
    await addGoldenAnswer(token, id, {
      query: newQuery.trim(),
      expected_output: newExpected.trim(),
      difficulty: newDifficulty,
      category: newCategory,
    });
    setNewQuery("");
    setNewExpected("");
    setShowAdd(false);
    load();
  };

  const handleDelete = async (gaId: string) => {
    if (!token || !id) return;
    await deleteGoldenAnswer(token, id, gaId);
    load();
  };

  const isAgentSet = evalSet?.name?.startsWith("Agent -") ?? false;

  const handleRunBenchmark = async () => {
    if (!token || !id) return;
    const bench = await runBenchmark(token, {
      eval_set_id: id,
      name: `${evalSet?.name || "Eval"} benchmark`,
      config: benchConfig,
      is_agent: isAgentSet,
    });
    setRunningBenchmarkId(bench.id);
    setShowRunBenchmark(false);
  };

  const handleBenchmarkComplete = useCallback(() => {
    if (runningBenchmarkId) {
      router.push(`/evals/benchmarks/${runningBenchmarkId}`);
    }
  }, [runningBenchmarkId, router]);

  if (loading) return <div className="text-muted-foreground">Loading...</div>;
  if (!evalSet) return <div className="text-destructive">Eval set not found</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <div>
        <div className="flex items-center gap-2">
          <h2 className="text-xl font-semibold">{evalSet.name}</h2>
          {isAgentSet && <Badge variant="outline" className="text-purple-600 border-purple-300">Agent</Badge>}
        </div>
        <p className="text-sm text-muted-foreground">{evalSet.description || "No description"}</p>
      </div>

      <div className="flex items-center gap-2 flex-wrap">
        <Button size="sm" onClick={() => setShowAdd(true)}>
          <Plus className="h-4 w-4 mr-1" /> Add Golden Answer
        </Button>
        <Button size="sm" variant="outline" onClick={() => setShowGenerate(true)}>
          <Sparkles className="h-4 w-4 mr-1" /> Generate Test Cases
        </Button>
        <Button size="sm" variant="outline" onClick={async () => {
          setShowSeedFromQueries(true);
          setSelectedQueryIds(new Set());
          if (token) {
            const log = await listQueryLog(token, 100);
            setQueryLog(log);
          }
        }}>
          <History className="h-4 w-4 mr-1" /> Seed from Queries
        </Button>
        <Button
          size="sm"
          variant="default"
          onClick={() => setShowRunBenchmark(true)}
          disabled={evalSet.golden_answers.length === 0}
        >
          <Play className="h-4 w-4 mr-1" /> Run Benchmark
        </Button>
        <span className="text-sm text-muted-foreground">{evalSet.golden_answers.length} queries</span>
      </div>

      {/* Generate Test Cases */}
      {showGenerate && token && id && (
        <GenerateTestCasesModal
          evalSetId={id}
          token={token}
          onGenerated={load}
          onClose={() => setShowGenerate(false)}
        />
      )}

      {/* Run Benchmark Config */}
      {showRunBenchmark && (
        <div className="space-y-3">
          <ConfigSelector value={benchConfig} onChange={setBenchConfig} label="Benchmark Configuration" />
          <div className="flex gap-2">
            <Button size="sm" onClick={handleRunBenchmark}>
              <Play className="h-4 w-4 mr-1" /> Start Benchmark
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setShowRunBenchmark(false)}>Cancel</Button>
          </div>
        </div>
      )}

      {/* Running Benchmark Terminal */}
      {runningBenchmarkId && token && (
        <BenchmarkTerminal
          benchmarkId={runningBenchmarkId}
          token={token}
          onComplete={handleBenchmarkComplete}
        />
      )}

      {/* Seed from Queries Modal */}
      {showSeedFromQueries && (
        <Card className="p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-medium text-sm">Seed from Previous Queries</h3>
            <span className="text-xs text-muted-foreground">{queryLog.length} queries found</span>
          </div>
          {queryLog.length === 0 ? (
            <p className="text-sm text-muted-foreground">No queries logged yet. Run some chat or agent queries first.</p>
          ) : (
            <>
              <div className="flex items-center gap-2 text-xs">
                <button
                  className="text-primary hover:underline"
                  onClick={() => setSelectedQueryIds(new Set(queryLog.map(q => q.id)))}
                >
                  Select all
                </button>
                <span className="text-muted-foreground">|</span>
                <button
                  className="text-primary hover:underline"
                  onClick={() => setSelectedQueryIds(new Set())}
                >
                  Clear
                </button>
                <span className="text-muted-foreground ml-auto">{selectedQueryIds.size} selected</span>
              </div>
              <div className="max-h-[300px] overflow-y-auto space-y-1 border rounded p-2">
                {queryLog.map((q) => (
                  <label key={q.id} className="flex items-start gap-2 p-2 rounded hover:bg-muted/50 cursor-pointer text-sm">
                    <input
                      type="checkbox"
                      className="mt-1 shrink-0"
                      checked={selectedQueryIds.has(q.id)}
                      onChange={(e) => {
                        const next = new Set(selectedQueryIds);
                        if (e.target.checked) next.add(q.id); else next.delete(q.id);
                        setSelectedQueryIds(next);
                      }}
                    />
                    <div className="flex-1 min-w-0">
                      <div className="font-medium truncate">{q.query}</div>
                      <div className="text-xs text-muted-foreground flex gap-2 mt-0.5">
                        <span>{q.use_case}</span>
                        {q.vertical && <span>{q.vertical}</span>}
                        <span>{new Date(q.created_at).toLocaleString()}</span>
                      </div>
                      {q.answer && (
                        <div className="text-xs text-muted-foreground mt-0.5 truncate">
                          {q.answer.slice(0, 120)}...
                        </div>
                      )}
                    </div>
                  </label>
                ))}
              </div>
            </>
          )}
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={async () => {
                if (!token || !id || selectedQueryIds.size === 0) return;
                setSeedLoading(true);
                await seedFromQueries(token, id, Array.from(selectedQueryIds));
                setSeedLoading(false);
                setShowSeedFromQueries(false);
                load();
              }}
              disabled={selectedQueryIds.size === 0 || seedLoading}
            >
              {seedLoading ? "Seeding..." : `Seed ${selectedQueryIds.size} queries`}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setShowSeedFromQueries(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      {/* Add Golden Answer Form */}
      {showAdd && (
        <Card className="p-4 space-y-3">
          <textarea
            className="w-full border rounded px-3 py-2 text-sm bg-background min-h-[60px]"
            placeholder="Query"
            value={newQuery}
            onChange={(e) => setNewQuery(e.target.value)}
            autoFocus
          />
          <textarea
            className="w-full border rounded px-3 py-2 text-sm bg-background min-h-[60px]"
            placeholder="Expected output"
            value={newExpected}
            onChange={(e) => setNewExpected(e.target.value)}
          />
          <div className="flex gap-2">
            <select className="border rounded px-2 py-1 text-sm bg-background" value={newDifficulty} onChange={(e) => setNewDifficulty(e.target.value)}>
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
            <select className="border rounded px-2 py-1 text-sm bg-background" value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>
              <option value="factual">Factual</option>
              <option value="multi_hop">Multi-hop</option>
              <option value="comparison">Comparison</option>
              <option value="summarization">Summarization</option>
              <option value="temporal">Temporal</option>
              <option value="numerical">Numerical</option>
              <option value="negation">Negation</option>
              <option value="ambiguous">Ambiguous</option>
            </select>
          </div>
          <div className="flex gap-2">
            <Button size="sm" onClick={handleAdd} disabled={!newQuery.trim() || !newExpected.trim()}>Add</Button>
            <Button size="sm" variant="ghost" onClick={() => setShowAdd(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      {/* Golden Answers List */}
      <div className="space-y-2">
        {evalSet.golden_answers.map((ga) => (
          <Card key={ga.id} className="p-4">
            <div className="flex items-start justify-between gap-4">
              <div className="flex-1 space-y-1">
                <div className="font-medium text-sm">{ga.query}</div>
                <div className="text-sm text-muted-foreground">{ga.expected_output}</div>
                <div className="flex gap-1 mt-1">
                  <Badge variant="outline" className="text-xs">{ga.difficulty}</Badge>
                  <Badge variant="secondary" className="text-xs">{ga.category}</Badge>
                </div>
              </div>
              <Button variant="ghost" size="sm" onClick={() => handleDelete(ga.id)}>
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
