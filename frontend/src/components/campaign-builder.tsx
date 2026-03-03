"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { CampaignCreateRequest } from "@/lib/types";

interface CampaignBuilderProps {
  token: string;
  onCreated: () => void;
  vertical?: string;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

export function CampaignBuilder({ token, onCreated, vertical = "autotrader" }: CampaignBuilderProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [contactIds, setContactIds] = useState("");
  const [scriptTemplate, setScriptTemplate] = useState("");
  const [collectionName, setCollectionName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    setLoading(true);
    setError(null);

    const req: CampaignCreateRequest = {
      name: name.trim(),
      description: description.trim(),
      contact_ids: contactIds
        .split(",")
        .map((id) => id.trim())
        .filter(Boolean),
      script_template: scriptTemplate.trim(),
      collection_name: collectionName.trim(),
      vertical,
    };

    try {
      const res = await fetch(`${API_URL}/agent/campaigns`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(req),
      });

      if (!res.ok) throw new Error(`Failed: ${res.status}`);
      onCreated();
      setName("");
      setDescription("");
      setContactIds("");
      setScriptTemplate("");
      setCollectionName("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create campaign");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-sm font-medium mb-1">Campaign Name</label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="w-full rounded border bg-background px-3 py-2 text-sm"
          placeholder="Q1 Outreach"
          required
        />
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">Description / Objective</label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="w-full rounded border bg-background px-3 py-2 text-sm"
          rows={2}
          placeholder="Introduce our new product to enterprise prospects"
        />
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">Contact IDs (comma-separated)</label>
        <input
          type="text"
          value={contactIds}
          onChange={(e) => setContactIds(e.target.value)}
          className="w-full rounded border bg-background px-3 py-2 text-sm"
          placeholder="c001, c002, c003"
        />
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">Script Template</label>
        <textarea
          value={scriptTemplate}
          onChange={(e) => setScriptTemplate(e.target.value)}
          className="w-full rounded border bg-background px-3 py-2 text-sm"
          rows={3}
          placeholder="Hi {name}, I'm calling from..."
        />
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">RAG Collection</label>
        <input
          type="text"
          value={collectionName}
          onChange={(e) => setCollectionName(e.target.value)}
          className="w-full rounded border bg-background px-3 py-2 text-sm"
          placeholder="product_docs"
        />
      </div>

      {error && <p className="text-sm text-red-500">{error}</p>}

      <Button type="submit" disabled={loading || !name.trim()}>
        {loading ? "Creating..." : "Create Campaign"}
      </Button>
    </form>
  );
}
