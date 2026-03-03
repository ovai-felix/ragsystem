"use client";

import { createContext, useCallback, useContext, useState } from "react";
import type { ActivityLogEntry, AgentStepEvent } from "./types";

const MAX_EVENTS = 500;

interface ActivityContextValue {
  events: ActivityLogEntry[];
  addEvent: (useCase: string, step: AgentStepEvent) => void;
  clearEvents: () => void;
}

const ActivityContext = createContext<ActivityContextValue>({
  events: [],
  addEvent: () => {},
  clearEvents: () => {},
});

export function ActivityProvider({ children }: { children: React.ReactNode }) {
  const [events, setEvents] = useState<ActivityLogEntry[]>([]);

  const addEvent = useCallback((useCase: string, step: AgentStepEvent) => {
    const entry: ActivityLogEntry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      use_case: useCase,
      step,
      timestamp: new Date().toISOString(),
    };
    setEvents((prev) => {
      const next = [...prev, entry];
      return next.length > MAX_EVENTS ? next.slice(-MAX_EVENTS) : next;
    });
  }, []);

  const clearEvents = useCallback(() => setEvents([]), []);

  return (
    <ActivityContext.Provider value={{ events, addEvent, clearEvents }}>
      {children}
    </ActivityContext.Provider>
  );
}

export function useActivity() {
  return useContext(ActivityContext);
}
