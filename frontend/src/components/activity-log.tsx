"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useActivity } from "@/lib/activity-context";
import type { ActivityLogEntry } from "@/lib/types";

/* ── colour maps ─────────────────────────────────────────────── */

const UC_LABELS: Record<string, string> = {
  query: "UC1:query",
  transfer: "UC2:transfer",
  campaign: "UC3:campaign",
  intake: "UC4:intake",
  after_hours: "UC5:after-hrs",
};

// Each node gets a [light, dark] colour pair
const NODE_COLORS: Record<string, [string, string]> = {
  // UC1 agent nodes
  planner: ["text-cyan-700", "text-cyan-400"],
  executor: ["text-amber-600", "text-yellow-400"],
  reflector: ["text-purple-700", "text-purple-400"],
  synthesizer: ["text-green-700", "text-green-400"],
  // UC4 intake nodes
  classifier: ["text-green-700", "text-green-400"],
  interviewer: ["text-teal-700", "text-teal-400"],
  eligibility: ["text-cyan-700", "text-cyan-400"],
  scheduler: ["text-emerald-700", "text-emerald-400"],
  // UC5 after-hours nodes
  greeting_intent: ["text-rose-600", "text-rose-400"],
  triage: ["text-red-600", "text-red-400"],
  resolve: ["text-pink-600", "text-pink-400"],
  capture: ["text-rose-500", "text-rose-300"],
  escalate: ["text-red-700", "text-red-500"],
  reporting: ["text-rose-700", "text-rose-500"],
};

const UC_COLORS: Record<string, [string, string]> = {
  query: ["text-blue-600", "text-blue-400"],
  transfer: ["text-purple-600", "text-purple-400"],
  campaign: ["text-amber-600", "text-amber-400"],
  intake: ["text-green-700", "text-green-400"],
  after_hours: ["text-rose-600", "text-rose-400"],
};

/* ── dark mode hook ──────────────────────────────────────────── */

function useIsDark() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const el = document.documentElement;
    setDark(el.classList.contains("dark"));
    const obs = new MutationObserver(() =>
      setDark(el.classList.contains("dark")),
    );
    obs.observe(el, { attributes: true, attributeFilter: ["class"] });
    return () => obs.disconnect();
  }, []);
  return dark;
}

/* ── streaming line ──────────────────────────────────────────── */

function formatLine(entry: ActivityLogEntry): string {
  const { node, summary, latency_ms } = entry.step;
  let line = node;
  if (summary) line += ` — ${summary}`;
  if (latency_ms != null && latency_ms > 0)
    line += ` (${latency_ms.toFixed(0)}ms)`;
  return line;
}

function StreamingLine({
  entry,
  animate,
  dark,
}: {
  entry: ActivityLogEntry;
  animate: boolean;
  dark: boolean;
}) {
  const text = formatLine(entry);
  const [displayed, setDisplayed] = useState(animate ? "" : text);
  const [done, setDone] = useState(!animate);

  useEffect(() => {
    if (!animate || !text) {
      setDisplayed(text);
      setDone(true);
      return;
    }

    let idx = 0;
    const charsPerTick = Math.max(1, Math.ceil(text.length / 50));

    const interval = setInterval(() => {
      idx += charsPerTick;
      if (idx >= text.length) {
        setDisplayed(text);
        setDone(true);
        clearInterval(interval);
      } else {
        setDisplayed(text.slice(0, idx));
      }
    }, 16);

    return () => clearInterval(interval);
  }, [text, animate]);

  const [nodeLight, nodeDark] = NODE_COLORS[entry.step.node] || [
    "text-gray-700",
    "text-gray-300",
  ];
  const [ucLight, ucDark] = UC_COLORS[entry.use_case] || [
    "text-gray-500",
    "text-gray-400",
  ];
  const nodeColor = dark ? nodeDark : nodeLight;
  const ucColor = dark ? ucDark : ucLight;
  const ts = new Date(entry.timestamp).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <div
      className="break-words"
      style={{
        overflowWrap: "anywhere",
        animation: "fadeIn 0.15s ease-out",
      }}
    >
      <span className={dark ? "text-gray-600" : "text-gray-400"}>
        {ts}
      </span>{" "}
      <span className={`font-bold ${ucColor}`}>
        [{UC_LABELS[entry.use_case] || entry.use_case}]
      </span>{" "}
      <span className={nodeColor}>
        {displayed}
        {!done && (
          <span
            className={`inline-block w-1.5 h-3 ml-0.5 animate-pulse align-middle ${
              dark ? "bg-green-400" : "bg-green-600"
            }`}
          />
        )}
      </span>
    </div>
  );
}

/* ── terminal component ──────────────────────────────────────── */

export function ActivityLog() {
  const { events, clearEvents } = useActivity();
  const containerRef = useRef<HTMLDivElement>(null);
  const [autoScroll, setAutoScroll] = useState(true);
  const [visibleCount, setVisibleCount] = useState(0);
  const prevLenRef = useRef(0);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const dark = useIsDark();

  // Staggered reveal: drip new lines in one at a time
  useEffect(() => {
    const prevLen = prevLenRef.current;
    const newLen = events.length;

    if (newLen <= prevLen) {
      setVisibleCount(newLen);
      prevLenRef.current = newLen;
      return;
    }

    const newLines = newLen - prevLen;
    prevLenRef.current = newLen;

    if (newLines === 1) {
      setVisibleCount(newLen);
      return;
    }

    let revealed = 0;
    if (timerRef.current) clearInterval(timerRef.current);

    timerRef.current = setInterval(() => {
      revealed++;
      setVisibleCount(prevLen + revealed);
      if (revealed >= newLines) {
        clearInterval(timerRef.current!);
        timerRef.current = null;
      }
    }, 60);

    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, [events.length]);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  // Auto-scroll
  useEffect(() => {
    if (autoScroll && containerRef.current) {
      containerRef.current.scrollTop = containerRef.current.scrollHeight;
    }
  }, [visibleCount, autoScroll]);

  // Disable auto-scroll on manual scroll up
  const handleScroll = useCallback(() => {
    if (!containerRef.current) return;
    const el = containerRef.current;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 32;
    if (!atBottom && autoScroll) setAutoScroll(false);
    if (atBottom && !autoScroll) setAutoScroll(true);
  }, [autoScroll]);

  const visibleLines = events.slice(0, visibleCount);

  return (
    <div
      className={`rounded-lg font-mono text-[11px] leading-relaxed flex flex-col border h-full min-h-0 ${
        dark
          ? "bg-gray-950 border-gray-800"
          : "bg-gray-50 border-gray-200"
      }`}
    >
      {/* macOS-style header */}
      <div
        className={`flex items-center justify-between px-4 py-2 border-b shrink-0 ${
          dark
            ? "border-gray-800 bg-gray-900/50"
            : "border-gray-200 bg-white"
        }`}
      >
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-red-500" />
          <div className="w-3 h-3 rounded-full bg-yellow-500" />
          <div className="w-3 h-3 rounded-full bg-green-500" />

          {events.length > 0 && (
            <span className="w-2 h-2 rounded-full animate-pulse bg-green-400 ml-1" />
          )}

          <span
            className={`ml-2 text-xs ${dark ? "text-gray-400" : "text-gray-500"}`}
          >
            Activity Log
          </span>
          {events.length > 0 && (
            <span
              className={`text-xs ml-1 ${dark ? "text-gray-600" : "text-gray-400"}`}
            >
              ({events.length} events)
            </span>
          )}
        </div>

        <div className="flex items-center gap-3">
          <label
            className={`flex items-center gap-1 text-xs cursor-pointer ${
              dark ? "text-gray-400" : "text-gray-500"
            }`}
          >
            <input
              type="checkbox"
              checked={autoScroll}
              onChange={() => setAutoScroll(!autoScroll)}
              className="rounded"
            />
            Auto-scroll
          </label>
          {events.length > 0 && (
            <button
              onClick={clearEvents}
              className={`text-xs px-2 py-1 rounded ${
                dark
                  ? "text-gray-400 hover:text-white hover:bg-gray-700"
                  : "text-gray-500 hover:text-gray-900 hover:bg-gray-200"
              }`}
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Terminal body */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto p-3 space-y-0.5"
      >
        {visibleLines.length === 0 && (
          <div
            className={`italic flex items-center gap-2 ${
              dark ? "text-gray-600" : "text-gray-400"
            }`}
          >
            <span
              className={`inline-block w-2 h-4 animate-pulse ${
                dark ? "bg-gray-600" : "bg-gray-400"
              }`}
            />
            Waiting for agent output...
          </div>
        )}

        {visibleLines.map((entry, i) => (
          <StreamingLine
            key={entry.id}
            entry={entry}
            animate={
              i === visibleCount - 1 && visibleCount === events.length
            }
            dark={dark}
          />
        ))}

        {visibleLines.length > 0 && (
          <div
            className={`inline-block w-2 h-4 animate-pulse mt-1 ${
              dark ? "bg-green-400" : "bg-green-600"
            }`}
          />
        )}
      </div>
    </div>
  );
}
