"use client";

import { useState } from "react";
import { AgentStepEvent, IntakeSessionResponse } from "@/lib/types";
import { intakeSchedule } from "@/lib/intake-api";
import { intakeStartStream, intakeAnswerStream } from "@/lib/intake-api";
import { AgentStepViewer } from "@/components/agent-step-viewer";
import { useActivity } from "@/lib/activity-context";

interface IntakeFormProps {
  token: string;
  vertical?: string;
}

export function IntakeForm({ token, vertical = "autotrader" }: IntakeFormProps) {
  const [statement, setStatement] = useState("");
  const [answer, setAnswer] = useState("");
  const [session, setSession] = useState<IntakeSessionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [steps, setSteps] = useState<AgentStepEvent[]>([]);

  // Schedule form
  const [slotId, setSlotId] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [contactEmail, setContactEmail] = useState("");

  const { addEvent } = useActivity();

  const handleStart = async () => {
    if (!statement.trim()) return;
    setLoading(true);
    setError("");
    setSteps([]);
    try {
      for await (const event of intakeStartStream(token, statement, vertical)) {
        if (event.type === "step") {
          setSteps((prev) => [...prev, event.data]);
          addEvent("intake", event.data);
        } else if (event.type === "done") {
          setSession(event.data as IntakeSessionResponse);
          if ((event.data as IntakeSessionResponse).steps) {
            setSteps((event.data as IntakeSessionResponse).steps!);
          }
        } else if (event.type === "error") {
          setError((event.data as { error: string }).error);
        }
      }
      setStatement("");
    } catch (e: any) {
      setError(e.message || "Failed to start intake");
    } finally {
      setLoading(false);
    }
  };

  const handleAnswer = async () => {
    if (!answer.trim() || !session) return;
    setLoading(true);
    setError("");
    try {
      for await (const event of intakeAnswerStream(token, session.session_id, answer)) {
        if (event.type === "step") {
          setSteps((prev) => [...prev, event.data]);
          addEvent("intake", event.data);
        } else if (event.type === "done") {
          setSession(event.data as IntakeSessionResponse);
          if ((event.data as IntakeSessionResponse).steps) {
            setSteps((event.data as IntakeSessionResponse).steps!);
          }
        } else if (event.type === "error") {
          setError((event.data as { error: string }).error);
        }
      }
      setAnswer("");
    } catch (e: any) {
      setError(e.message || "Failed to submit answer");
    } finally {
      setLoading(false);
    }
  };

  const handleSchedule = async () => {
    if (!slotId.trim() || !session) return;
    setLoading(true);
    setError("");
    try {
      const result = await intakeSchedule(token, session.session_id, slotId, {
        name: contactName,
        phone: contactPhone,
        email: contactEmail,
      });
      setSession(result);
    } catch (e: any) {
      setError(e.message || "Failed to schedule");
    } finally {
      setLoading(false);
    }
  };

  const resetForm = () => {
    setSession(null);
    setStatement("");
    setAnswer("");
    setError("");
    setSteps([]);
    setSlotId("");
    setContactName("");
    setContactPhone("");
    setContactEmail("");
  };

  // Not started yet
  if (!session) {
    return (
      <div className="space-y-4">
        <div className="rounded-lg border p-6">
          <h2 className="text-lg font-semibold mb-3">Start Intake</h2>
          <p className="text-sm text-muted-foreground mb-4">
            Describe what you need help with, and we'll guide you through the qualification process.
          </p>
          <textarea
            value={statement}
            onChange={(e) => setStatement(e.target.value)}
            placeholder="e.g., I need help with housing assistance..."
            className="w-full rounded-md border p-3 text-sm min-h-[80px] bg-background"
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleStart();
              }
            }}
          />
          <button
            onClick={handleStart}
            disabled={loading || !statement.trim()}
            className="mt-3 px-4 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-50"
          >
            {loading ? "Starting..." : "Begin Intake"}
          </button>
        </div>

        <AgentStepViewer steps={steps} isRunning={loading} />

        {error && (
          <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
            {error}
          </div>
        )}
      </div>
    );
  }

  const isInProgress = session.status === "in_progress";
  const isEligible = session.status === "eligible";
  const isIneligible = session.status === "ineligible";
  const isScheduled = session.status === "scheduled";

  return (
    <div className="space-y-4">
      {/* Progress bar */}
      <div className="rounded-lg border p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm font-medium">
            Category: <span className="text-primary capitalize">{session.category}</span>
          </span>
          <span className="text-xs text-muted-foreground">
            {session.progress.current}/{session.progress.total} questions
          </span>
        </div>
        <div className="h-2 rounded-full bg-muted overflow-hidden">
          <div
            className="h-full bg-primary rounded-full transition-all duration-300"
            style={{
              width: `${session.progress.total > 0 ? (session.progress.current / session.progress.total) * 100 : 0}%`,
            }}
          />
        </div>
      </div>

      {/* Inline step viewer */}
      <AgentStepViewer steps={steps} isRunning={loading} />

      {/* Answers so far */}
      {Object.keys(session.answers).length > 0 && (
        <div className="rounded-lg border p-4">
          <h3 className="text-sm font-medium mb-2">Collected Information</h3>
          <div className="space-y-1">
            {Object.entries(session.answers).map(([key, value]) => (
              <div key={key} className="flex justify-between text-sm">
                <span className="text-muted-foreground">{key}:</span>
                <span>{value}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Current question */}
      {isInProgress && session.pending_question && (
        <div className="rounded-lg border p-6">
          <p className="text-sm font-medium mb-3">{session.pending_question}</p>
          <div className="flex gap-2">
            <input
              type="text"
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Your answer..."
              className="flex-1 rounded-md border p-2 text-sm bg-background"
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  handleAnswer();
                }
              }}
            />
            <button
              onClick={handleAnswer}
              disabled={loading || !answer.trim()}
              className="px-4 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-50"
            >
              {loading ? "..." : "Submit"}
            </button>
          </div>
        </div>
      )}

      {/* Eligibility result */}
      {(isEligible || isIneligible) && (
        <div
          className={`rounded-lg border p-6 ${
            isEligible
              ? "border-green-500/30 bg-green-50 dark:bg-green-950/20"
              : "border-red-500/30 bg-red-50 dark:bg-red-950/20"
          }`}
        >
          <h3 className="text-lg font-semibold mb-2">
            {isEligible ? "Eligible" : "Not Eligible"}
          </h3>
          <p className="text-sm text-muted-foreground">
            {session.eligibility_reasoning}
          </p>
        </div>
      )}

      {/* Schedule appointment (only if eligible) */}
      {isEligible && !isScheduled && (
        <div className="rounded-lg border p-6">
          <h3 className="text-sm font-semibold mb-3">Schedule an Appointment</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3">
            <input
              type="text"
              value={slotId}
              onChange={(e) => setSlotId(e.target.value)}
              placeholder="Slot ID (e.g., slot-001)"
              className="rounded-md border p-2 text-sm bg-background"
            />
            <input
              type="text"
              value={contactName}
              onChange={(e) => setContactName(e.target.value)}
              placeholder="Your name"
              className="rounded-md border p-2 text-sm bg-background"
            />
            <input
              type="text"
              value={contactPhone}
              onChange={(e) => setContactPhone(e.target.value)}
              placeholder="Phone number"
              className="rounded-md border p-2 text-sm bg-background"
            />
            <input
              type="email"
              value={contactEmail}
              onChange={(e) => setContactEmail(e.target.value)}
              placeholder="Email address"
              className="rounded-md border p-2 text-sm bg-background"
            />
          </div>
          <button
            onClick={handleSchedule}
            disabled={loading || !slotId.trim()}
            className="px-4 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-50"
          >
            {loading ? "Scheduling..." : "Schedule Appointment"}
          </button>
        </div>
      )}

      {/* Scheduled confirmation */}
      {isScheduled && (
        <div className="rounded-lg border border-green-500/30 bg-green-50 dark:bg-green-950/20 p-6">
          <h3 className="text-lg font-semibold mb-2">Appointment Scheduled</h3>
          <p className="text-sm text-muted-foreground">
            Appointment ID: {session.appointment_id}
          </p>
        </div>
      )}

      {/* Reset */}
      {(isEligible || isIneligible || isScheduled) && (
        <button
          onClick={resetForm}
          className="text-sm text-muted-foreground hover:text-foreground"
        >
          Start New Intake
        </button>
      )}

      {error && (
        <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      )}
    </div>
  );
}
