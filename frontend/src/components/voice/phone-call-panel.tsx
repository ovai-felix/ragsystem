"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Phone, PhoneOff, PhoneCall, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { initiateCall, getCallStatus } from "@/lib/api";
import type { PhoneCallStatus } from "@/lib/types";

type CallState = "idle" | "calling" | "in-progress" | "done" | "failed";

interface PhoneCallPanelProps {
  token: string;
  phoneNumber?: string;
  vertical?: string;
}

export function PhoneCallPanel({ token, phoneNumber, vertical }: PhoneCallPanelProps) {
  const [number, setNumber] = useState("");
  const [callState, setCallState] = useState<CallState>("idle");
  const [conversationId, setConversationId] = useState("");
  const [status, setStatus] = useState<PhoneCallStatus | null>(null);
  const [error, setError] = useState("");
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  // Poll call status while active
  useEffect(() => {
    if (!conversationId || callState === "idle" || callState === "done" || callState === "failed") {
      return;
    }

    const poll = async () => {
      try {
        const s = await getCallStatus(conversationId, token);
        setStatus(s);

        if (s.status === "done" || s.status === "failed") {
          setCallState(s.status);
          stopPolling();
        } else if (s.status === "in-progress") {
          setCallState("in-progress");
        }
      } catch {
        // keep polling on transient errors
      }
    };

    poll();
    pollRef.current = setInterval(poll, 3000);

    return () => stopPolling();
  }, [conversationId, callState, token, stopPolling]);

  const handleCall = async () => {
    const target = number.trim();
    if (!target) return;

    setError("");
    setCallState("calling");
    setStatus(null);

    try {
      const result = await initiateCall({ phone_number: target, vertical }, token);
      setConversationId(result.conversation_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to initiate call");
      setCallState("failed");
    }
  };

  const handleReset = () => {
    stopPolling();
    setCallState("idle");
    setConversationId("");
    setStatus(null);
    setError("");
  };

  const stateIcon = {
    idle: <Phone className="h-4 w-4" />,
    calling: <Loader2 className="h-4 w-4 animate-spin" />,
    "in-progress": <PhoneCall className="h-4 w-4" />,
    done: <PhoneOff className="h-4 w-4" />,
    failed: <PhoneOff className="h-4 w-4" />,
  };

  return (
    <div className="flex flex-col gap-2 p-3 border rounded-lg bg-card">
      <div className="flex items-center gap-2">
        {stateIcon[callState]}
        <span className="text-sm font-medium">
          {callState === "idle" && "Phone Call"}
          {callState === "calling" && "Calling..."}
          {callState === "in-progress" && "In Progress"}
          {callState === "done" && "Call Ended"}
          {callState === "failed" && "Call Failed"}
        </span>
        {phoneNumber && (
          <span className="text-xs text-muted-foreground ml-auto">{phoneNumber}</span>
        )}
      </div>

      {callState === "idle" && (
        <div className="flex gap-2">
          <Input
            type="tel"
            placeholder="+1234567890"
            value={number}
            onChange={(e) => setNumber(e.target.value)}
            className="text-sm"
          />
          <Button size="sm" onClick={handleCall} disabled={!number.trim()}>
            <Phone className="h-4 w-4 mr-1" />
            Call Me
          </Button>
        </div>
      )}

      {error && <p className="text-xs text-destructive">{error}</p>}

      {status && status.duration_seconds > 0 && (
        <p className="text-xs text-muted-foreground">
          Duration: {Math.round(status.duration_seconds)}s
        </p>
      )}

      {status && status.transcript.length > 0 && (
        <div className="max-h-40 overflow-y-auto text-xs space-y-1 border-t pt-2">
          {status.transcript.map((t, i) => (
            <div key={i} className="flex gap-1">
              <span className="font-medium capitalize">{t.role}:</span>
              <span>{t.message}</span>
            </div>
          ))}
        </div>
      )}

      {(callState === "done" || callState === "failed") && (
        <Button size="sm" variant="outline" onClick={handleReset}>
          New Call
        </Button>
      )}
    </div>
  );
}
