"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { generateGoldenAnswers } from "@/lib/eval-api";
import { Sparkles, Loader2 } from "lucide-react";

interface GenerateTestCasesModalProps {
  evalSetId: string;
  token: string;
  onGenerated: () => void;
  onClose: () => void;
}

export function GenerateTestCasesModal({ evalSetId, token, onGenerated, onClose }: GenerateTestCasesModalProps) {
  const [maxChunks, setMaxChunks] = useState(20);
  const [category, setCategory] = useState("synthetic");
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<string | null>(null);

  const handleGenerate = async () => {
    setGenerating(true);
    setResult(null);
    try {
      const answers = await generateGoldenAnswers(token, {
        eval_set_id: evalSetId,
        max_chunks: maxChunks,
        category,
      });
      setResult(`Generated ${answers.length} golden answers from ingested documents.`);
      onGenerated();
    } catch (e) {
      setResult(`Error: ${e instanceof Error ? e.message : String(e)}`);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <Card className="p-4 space-y-3 border-2 border-primary/20">
      <div className="flex items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary" />
        <h4 className="font-semibold text-sm">Generate Test Cases from Documents</h4>
      </div>
      <p className="text-xs text-muted-foreground">
        Uses an LLM to read ingested document chunks and generate Q&A pairs automatically.
      </p>
      <div className="flex gap-3">
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">Max Chunks</label>
          <input
            type="number"
            className="w-24 border rounded px-2 py-1.5 text-sm bg-background"
            value={maxChunks}
            min={1}
            max={100}
            onChange={(e) => setMaxChunks(parseInt(e.target.value) || 20)}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">Category</label>
          <select
            className="border rounded px-2 py-1.5 text-sm bg-background"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="synthetic">Synthetic</option>
            <option value="factual">Factual</option>
            <option value="multi_hop">Multi-hop</option>
            <option value="summarization">Summarization</option>
          </select>
        </div>
      </div>
      {result && (
        <div className={`text-xs ${result.startsWith("Error") ? "text-destructive" : "text-green-600"}`}>
          {result}
        </div>
      )}
      <div className="flex gap-2">
        <Button size="sm" onClick={handleGenerate} disabled={generating}>
          {generating ? <Loader2 className="h-4 w-4 mr-1 animate-spin" /> : <Sparkles className="h-4 w-4 mr-1" />}
          {generating ? "Generating..." : "Generate"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onClose}>Close</Button>
      </div>
    </Card>
  );
}
