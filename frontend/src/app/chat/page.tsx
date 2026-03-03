"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Sidebar } from "@/components/sidebar";
import { ChatPanel } from "@/components/chat-panel";
import { ModeToggle } from "@/components/voice/mode-toggle";
import { VoiceSelector } from "@/components/voice/voice-selector";
import { PhoneCallPanel } from "@/components/voice/phone-call-panel";
import { MobileNav } from "@/components/mobile-nav";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { ConfirmationModal } from "@/components/confirmation-modal";
import { ActivityLog } from "@/components/activity-log";
import type { ChatMessage, ChatMode, PhoneConfig, AgentConfirmation } from "@/lib/types";
import { getPhoneConfig } from "@/lib/api";
import { agentConfirm } from "@/lib/agent-api";

type QueryMode = "standard" | "agent";

function usePersistedState<T>(key: string, defaultValue: T): [T, (v: T) => void] {
  const [value, setValue] = useState<T>(defaultValue);

  // Hydrate from localStorage after mount to avoid SSR mismatch
  useEffect(() => {
    try {
      const stored = localStorage.getItem(key);
      if (stored) setValue(JSON.parse(stored));
    } catch {
      // ignore
    }
  }, [key]);

  const set = useCallback(
    (v: T) => {
      setValue(v);
      try {
        localStorage.setItem(key, JSON.stringify(v));
      } catch {
        // ignore
      }
    },
    [key],
  );

  return [value, set];
}

export default function ChatPage() {
  const { token, logout } = useAuth();
  const router = useRouter();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [debugMode, setDebugMode] = useState(false);
  const [sourceRefreshKey, setSourceRefreshKey] = useState(0);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [chatMode, setChatMode] = usePersistedState<ChatMode>("rag_chat_mode", "text");
  const [selectedVoiceId, setSelectedVoiceId] = usePersistedState<string | null>(
    "rag_selected_voice",
    null,
  );
  const [phoneConfig, setPhoneConfig] = useState<PhoneConfig | null>(null);
  const [queryMode, setQueryMode] = usePersistedState<QueryMode>("rag_query_mode", "standard");
  const [pendingConfirmation, setPendingConfirmation] = useState<AgentConfirmation | null>(null);
  const [activityOpen, setActivityOpen] = useState(false);

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  useEffect(() => {
    if (!token) return;
    getPhoneConfig(token)
      .then(setPhoneConfig)
      .catch(() => setPhoneConfig(null));
  }, [token]);

  const handleNewChat = useCallback(() => {
    setMessages([]);
    setSessionId("");
  }, []);

  const handleLogout = useCallback(() => {
    logout();
    router.replace("/login");
  }, [logout, router]);

  const handleSourceChange = useCallback(() => {
    setSourceRefreshKey((k) => k + 1);
  }, []);

  const handleConfirmationApprove = useCallback(async () => {
    if (!pendingConfirmation || !token) return;
    await agentConfirm(token, pendingConfirmation.agent_id, true);
    setPendingConfirmation(null);
  }, [pendingConfirmation, token]);

  const handleConfirmationReject = useCallback(async () => {
    if (!pendingConfirmation || !token) return;
    await agentConfirm(token, pendingConfirmation.agent_id, false);
    setPendingConfirmation(null);
  }, [pendingConfirmation, token]);

  if (!token) return null;

  const sidebarContent = (
    <Sidebar
      debugMode={debugMode}
      onDebugToggle={setDebugMode}
      onNewChat={handleNewChat}
      onLogout={handleLogout}
      token={token}
      refreshKey={sourceRefreshKey}
      onSourceChange={handleSourceChange}
    >
      {chatMode !== "text" && (
        <VoiceSelector
          token={token}
          selectedVoiceId={selectedVoiceId}
          onSelect={setSelectedVoiceId}
        />
      )}
    </Sidebar>
  );

  return (
    <div className="flex h-screen">
      {/* Desktop sidebar */}
      <div className="hidden md:block">{sidebarContent}</div>

      {/* Mobile sidebar sheet (triggered from MobileNav settings) */}
      <Sheet open={sidebarOpen} onOpenChange={setSidebarOpen}>
        <SheetContent side="left" className="w-[280px] p-0">
          {sidebarContent}
        </SheetContent>
      </Sheet>

      {/* Main content */}
      <main className="flex flex-1 flex-col min-w-0 pb-14 md:pb-0">
        <div className="flex items-center justify-between border-b px-4 py-2">
          <div className="flex items-center gap-3">
            <ModeToggle mode={chatMode} onModeChange={setChatMode} />
            <button
              onClick={() => setQueryMode(queryMode === "standard" ? "agent" : "standard")}
              className={`text-xs px-2.5 py-1 rounded-full border transition-colors ${
                queryMode === "agent"
                  ? "bg-primary text-primary-foreground border-primary"
                  : "bg-muted text-muted-foreground border-border hover:bg-accent"
              }`}
            >
              {queryMode === "agent" ? "Agent" : "Standard"}
            </button>
          </div>
          <div className="flex items-center gap-2">
            {phoneConfig?.available && (
              <PhoneCallPanel
                token={token}
                phoneNumber={phoneConfig.phone_number}
              />
            )}
            <button
              onClick={() => setActivityOpen((v) => !v)}
              className={`hidden md:inline-flex text-xs px-2.5 py-1 rounded-full border transition-colors ${
                activityOpen
                  ? "bg-primary text-primary-foreground border-primary"
                  : "bg-muted text-muted-foreground border-border hover:bg-accent"
              }`}
            >
              Activity
            </button>
          </div>
        </div>
        <ChatPanel
          messages={messages}
          setMessages={setMessages}
          sessionId={sessionId}
          setSessionId={setSessionId}
          isStreaming={isStreaming}
          setIsStreaming={setIsStreaming}
          debugMode={debugMode}
          token={token}
          onAuthError={handleLogout}
          chatMode={chatMode}
          voiceId={selectedVoiceId}
          queryMode={queryMode}
          onConfirmationRequired={setPendingConfirmation}
        />
      </main>

      {/* Right-side Activity Log panel */}
      {activityOpen && (
        <aside className="hidden md:flex h-full w-[340px] flex-col border-l bg-muted/20 p-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-semibold">Activity Log</h3>
            <button
              onClick={() => setActivityOpen(false)}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              Close
            </button>
          </div>
          <div className="flex-1 min-h-0">
            <ActivityLog />
          </div>
        </aside>
      )}

      {/* Agent confirmation modal */}
      {pendingConfirmation && (
        <ConfirmationModal
          confirmation={pendingConfirmation}
          onApprove={handleConfirmationApprove}
          onReject={handleConfirmationReject}
        />
      )}

      {/* Mobile bottom nav */}
      <MobileNav
        onNewChat={handleNewChat}
        onOpenSettings={() => setSidebarOpen(true)}
      />
    </div>
  );
}
