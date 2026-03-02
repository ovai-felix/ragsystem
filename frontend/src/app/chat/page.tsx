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
import type { ChatMessage, ChatMode, PhoneConfig } from "@/lib/types";
import { getPhoneConfig } from "@/lib/api";

function usePersistedState<T>(key: string, defaultValue: T): [T, (v: T) => void] {
  const [value, setValue] = useState<T>(defaultValue);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const stored = localStorage.getItem(key);
      if (stored) setValue(JSON.parse(stored));
    } catch {
      // ignore
    }
    setHydrated(true);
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
          <ModeToggle mode={chatMode} onModeChange={setChatMode} />
          {phoneConfig?.available && (
            <PhoneCallPanel
              token={token}
              phoneNumber={phoneConfig.phone_number}
            />
          )}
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
        />
      </main>

      {/* Mobile bottom nav */}
      <MobileNav
        onNewChat={handleNewChat}
        onOpenSettings={() => setSidebarOpen(true)}
      />
    </div>
  );
}
