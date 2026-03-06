"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { listSuites, createSuite, deleteSuite, type Suite } from "@/lib/eval-api";
import { Plus, Trash2 } from "lucide-react";

export default function SuitesPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [suites, setSuites] = useState<Suite[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  useEffect(() => {
    if (token) listSuites(token).then(setSuites).finally(() => setLoading(false));
  }, [token]);

  const handleCreate = async () => {
    if (!token || !newName.trim()) return;
    const created = await createSuite(token, { name: newName.trim(), description: newDesc.trim() });
    setSuites((prev) => [created, ...prev]);
    setNewName("");
    setNewDesc("");
    setShowCreate(false);
  };

  if (loading) return <div className="text-muted-foreground">Loading suites...</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Eval Suites</h2>
        <Button size="sm" onClick={() => setShowCreate(true)}>
          <Plus className="h-4 w-4 mr-1" /> Create Suite
        </Button>
      </div>

      {showCreate && (
        <Card className="p-4 space-y-3">
          <input className="w-full border rounded px-3 py-2 text-sm bg-background" placeholder="Suite name" value={newName} onChange={(e) => setNewName(e.target.value)} autoFocus />
          <input className="w-full border rounded px-3 py-2 text-sm bg-background" placeholder="Description" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
          <div className="flex gap-2">
            <Button size="sm" onClick={handleCreate} disabled={!newName.trim()}>Create</Button>
            <Button size="sm" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
          </div>
        </Card>
      )}

      {suites.length === 0 ? (
        <p className="text-sm text-muted-foreground">No suites yet.</p>
      ) : (
        <div className="space-y-2">
          {suites.map((s) => (
            <Card
              key={s.id}
              className="p-4 flex items-center justify-between cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => router.push(`/evals/suites/${s.id}`)}
            >
              <div>
                <div className="font-medium">{s.name}</div>
                <div className="text-sm text-muted-foreground">{s.description || "No description"} &middot; {s.member_count} eval sets</div>
              </div>
              <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); if (token) deleteSuite(token, s.id).then(() => setSuites((p) => p.filter((x) => x.id !== s.id))); }}>
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
