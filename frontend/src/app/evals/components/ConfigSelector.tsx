"use client";

import { useState } from "react";
import { Card } from "@/components/ui/card";
import { type PipelineConfig, DEFAULT_PIPELINE_CONFIG } from "@/lib/eval-api";

interface ConfigSelectorProps {
  value: PipelineConfig;
  onChange: (config: PipelineConfig) => void;
  label?: string;
}

const LLM_PROVIDERS = [
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
];

const LLM_MODELS: Record<string, { value: string; label: string }[]> = {
  openai: [
    { value: "gpt-4o", label: "GPT-4o" },
    { value: "gpt-4o-mini", label: "GPT-4o Mini" },
  ],
  anthropic: [
    { value: "claude-sonnet-4-20250514", label: "Claude Sonnet 4" },
    { value: "claude-haiku-4-5-20251001", label: "Claude Haiku 4.5" },
  ],
};

const JUDGE_PROVIDERS = [
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
  { value: "gemini", label: "Gemini" },
];

const JUDGE_MODELS: Record<string, { value: string; label: string }[]> = {
  openai: [{ value: "gpt-4o", label: "GPT-4o" }],
  anthropic: [{ value: "claude-sonnet-4-20250514", label: "Claude Sonnet 4" }],
  gemini: [{ value: "gemini-2.0-flash", label: "Gemini 2.0 Flash" }],
};

const RETRIEVAL_MODES = [
  { value: "hybrid", label: "Hybrid (Vector + BM25)" },
  { value: "vector", label: "Vector Only" },
  { value: "bm25", label: "BM25 Only" },
];

function SelectField({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <div className="space-y-1">
      <label className="text-xs font-medium text-muted-foreground">{label}</label>
      <select
        className="w-full border rounded px-2 py-1.5 text-sm bg-background"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
    </div>
  );
}

export function ConfigSelector({ value, onChange, label }: ConfigSelectorProps) {
  const update = (field: keyof PipelineConfig, val: string | number | boolean) => {
    const next = { ...value, [field]: val };
    // Reset model when provider changes
    if (field === "llm_provider") {
      next.llm_model = LLM_MODELS[val as string]?.[0]?.value || "gpt-4o";
    }
    if (field === "judge_provider") {
      next.judge_model = JUDGE_MODELS[val as string]?.[0]?.value || "gpt-4o";
    }
    onChange(next);
  };

  return (
    <Card className="p-4 space-y-3">
      {label && <h4 className="text-sm font-semibold">{label}</h4>}
      <div className="grid grid-cols-2 gap-3">
        <SelectField
          label="LLM Provider"
          value={value.llm_provider}
          options={LLM_PROVIDERS}
          onChange={(v) => update("llm_provider", v)}
        />
        <SelectField
          label="LLM Model"
          value={value.llm_model}
          options={LLM_MODELS[value.llm_provider] || LLM_MODELS.openai}
          onChange={(v) => update("llm_model", v)}
        />
        <SelectField
          label="Retrieval Mode"
          value={value.retrieval_mode}
          options={RETRIEVAL_MODES}
          onChange={(v) => update("retrieval_mode", v)}
        />
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">Top K</label>
          <input
            type="number"
            className="w-full border rounded px-2 py-1.5 text-sm bg-background"
            value={value.top_k}
            min={1}
            max={20}
            onChange={(e) => update("top_k", parseInt(e.target.value) || 5)}
          />
        </div>
        <div className="flex items-center gap-2 col-span-2">
          <input
            type="checkbox"
            id="reranker"
            checked={value.use_reranker}
            onChange={(e) => update("use_reranker", e.target.checked)}
          />
          <label htmlFor="reranker" className="text-sm">Use cross-encoder reranker</label>
        </div>
        <SelectField
          label="Judge Provider"
          value={value.judge_provider}
          options={JUDGE_PROVIDERS}
          onChange={(v) => update("judge_provider", v)}
        />
        <SelectField
          label="Judge Model"
          value={value.judge_model}
          options={JUDGE_MODELS[value.judge_provider] || JUDGE_MODELS.openai}
          onChange={(v) => update("judge_model", v)}
        />
      </div>
    </Card>
  );
}

export { DEFAULT_PIPELINE_CONFIG };
