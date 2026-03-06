"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listEvalSets, createEvalSet, deleteEvalSet, type EvalSet } from "@/lib/eval-api";
import { Plus, Trash2 } from "lucide-react";

export default function EvalSetsPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [sets, setSets] = useState<EvalSet[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  useEffect(() => {
    if (token) {
      listEvalSets(token).then(setSets).finally(() => setLoading(false));
    }
  }, [token]);

  const handleCreate = async () => {
    if (!token || !newName.trim()) return;
    const created = await createEvalSet(token, newName.trim(), newDesc.trim());
    setSets((prev) => [created, ...prev]);
    setNewName("");
    setNewDesc("");
    setShowCreate(false);
  };

  const handleDelete = async (id: string) => {
    if (!token) return;
    await deleteEvalSet(token, id);
    setSets((prev) => prev.filter((s) => s.id !== id));
  };

  if (loading) return <div className="text-muted-foreground">Loading eval sets...</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Evaluation Sets</h2>
        <Button size="sm" onClick={() => setShowCreate(true)}>
          <Plus className="h-4 w-4 mr-1" /> Create Eval Set
        </Button>
      </div>

      {showCreate && (
        <Card className="p-4 space-y-3">
          <input
            className="w-full border rounded px-3 py-2 text-sm bg-background"
            placeholder="Eval set name"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            autoFocus
          />
          <input
            className="w-full border rounded px-3 py-2 text-sm bg-background"
            placeholder="Description (optional)"
            value={newDesc}
            onChange={(e) => setNewDesc(e.target.value)}
          />
          <div className="flex gap-2">
            <Button size="sm" onClick={handleCreate} disabled={!newName.trim()}>Create</Button>
            <Button size="sm" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      {sets.length === 0 ? (
        <p className="text-sm text-muted-foreground">No eval sets yet. Create one to get started.</p>
      ) : (
        <div className="space-y-2">
          {sets.map((s) => (
            <Card
              key={s.id}
              className="p-4 flex items-center justify-between cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => router.push(`/evals/sets/${s.id}`)}
            >
              <div>
                <div className="font-medium">{s.name}</div>
                <div className="text-sm text-muted-foreground">
                  {s.description || "No description"} &middot; {s.query_count} queries
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={(e) => {
                  e.stopPropagation();
                  handleDelete(s.id);
                }}
              >
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
