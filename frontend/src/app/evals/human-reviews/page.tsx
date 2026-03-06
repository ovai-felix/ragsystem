"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  listHumanReviews,
  submitHumanReview,
  getHumanReviewStats,
  type HumanReview,
  type HumanReviewStats,
} from "@/lib/eval-api";

export default function HumanReviewsPage() {
  const { token } = useAuth();
  const [reviews, setReviews] = useState<HumanReview[]>([]);
  const [stats, setStats] = useState<HumanReviewStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<string>("pending");
  const [activeReview, setActiveReview] = useState<string | null>(null);
  const [ratings, setRatings] = useState({ relevance: 3, accuracy: 3, completeness: 3, clarity: 3, citation_quality: 3 });
  const [notes, setNotes] = useState("");

  const load = () => {
    if (!token) return;
    Promise.all([
      listHumanReviews(token, filter),
      getHumanReviewStats(token),
    ]).then(([r, s]) => { setReviews(r); setStats(s); }).finally(() => setLoading(false));
  };

  useEffect(load, [token, filter]);

  const handleSubmit = async (id: string) => {
    if (!token) return;
    await submitHumanReview(token, id, { ...ratings, notes });
    setActiveReview(null);
    setNotes("");
    load();
  };

  if (loading) return <div className="text-muted-foreground">Loading reviews...</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-4">
      <h2 className="text-xl font-semibold">Human Reviews</h2>

      {stats && (
        <div className="grid grid-cols-3 md:grid-cols-7 gap-3">
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Total</div>
            <div className="text-lg font-bold">{stats.total}</div>
          </Card>
          <Card className="p-3 text-center">
            <div className="text-xs text-muted-foreground">Pending</div>
            <div className="text-lg font-bold">{stats.pending}</div>
          </Card>
          {["relevance", "accuracy", "completeness", "clarity", "citation_quality"].map((m) => (
            <Card key={m} className="p-3 text-center">
              <div className="text-xs text-muted-foreground capitalize">{m.replace("_", " ")}</div>
              <div className="text-lg font-bold">{stats[`avg_${m}` as keyof HumanReviewStats] != null ? (stats[`avg_${m}` as keyof HumanReviewStats] as number).toFixed(1) : "--"}</div>
            </Card>
          ))}
        </div>
      )}

      <div className="flex gap-2">
        {["pending", "completed"].map((s) => (
          <Button key={s} size="sm" variant={filter === s ? "default" : "outline"} onClick={() => setFilter(s)}>
            {s}
          </Button>
        ))}
      </div>

      <div className="space-y-2">
        {reviews.length === 0 && <p className="text-sm text-muted-foreground">No {filter} reviews.</p>}
        {reviews.map((r) => (
          <Card key={r.id} className="p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <div className="font-medium text-sm">{r.query}</div>
                <div className="text-xs text-muted-foreground mt-1">{r.model_output.slice(0, 200)}</div>
              </div>
              <Badge variant={r.status === "completed" ? "default" : "outline"}>{r.status}</Badge>
            </div>

            {r.status === "pending" && activeReview === r.id && (
              <div className="border-t pt-3 space-y-3">
                {(["relevance", "accuracy", "completeness", "clarity", "citation_quality"] as const).map((dim) => (
                  <div key={dim} className="flex items-center gap-3">
                    <span className="text-sm w-32 capitalize">{dim.replace("_", " ")}</span>
                    <input
                      type="range"
                      min={1}
                      max={5}
                      value={ratings[dim]}
                      onChange={(e) => setRatings((p) => ({ ...p, [dim]: Number(e.target.value) }))}
                      className="flex-1"
                    />
                    <span className="text-sm font-mono w-4">{ratings[dim]}</span>
                  </div>
                ))}
                <textarea
                  className="w-full border rounded px-3 py-2 text-sm bg-background"
                  placeholder="Notes (optional)"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => handleSubmit(r.id)}>Submit Review</Button>
                  <Button size="sm" variant="ghost" onClick={() => setActiveReview(null)}>Cancel</Button>
                </div>
              </div>
            )}

            {r.status === "pending" && activeReview !== r.id && (
              <Button size="sm" variant="outline" onClick={() => setActiveReview(r.id)}>Review</Button>
            )}

            {r.status === "completed" && (
              <div className="flex gap-4 text-xs text-muted-foreground">
                {["relevance", "accuracy", "completeness", "clarity", "citation_quality"].map((dim) => (
                  <span key={dim}>{dim.replace("_", " ")}: <strong>{String(r[dim as keyof HumanReview] ?? "--")}</strong></span>
                ))}
              </div>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
