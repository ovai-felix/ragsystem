"use client";

import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Switch } from "@/components/ui/switch";
import { FileUpload } from "@/components/file-upload";
import { SourcesList } from "@/components/sources-list";
import { UsageBadge } from "@/components/voice/usage-badge";
import { DarkModeToggle } from "@/components/dark-mode-toggle";

interface SidebarProps {
  debugMode: boolean;
  onDebugToggle: (value: boolean) => void;
  onNewChat: () => void;
  onLogout: () => void;
  token: string;
  refreshKey: number;
  onSourceChange: () => void;
  children?: React.ReactNode;
}

export function Sidebar({
  debugMode,
  onDebugToggle,
  onNewChat,
  onLogout,
  token,
  refreshKey,
  onSourceChange,
  children,
}: SidebarProps) {
  return (
    <aside className="flex h-full w-[280px] flex-col border-r bg-muted/30 p-4">
      <h2 className="text-lg font-semibold mb-4">RAG System</h2>

      <Button onClick={onNewChat} variant="outline" className="w-full mb-4">
        New Chat
      </Button>

      <div className="flex items-center justify-between mb-4">
        <label htmlFor="debug-toggle" className="text-sm font-medium">
          Debug Mode
        </label>
        <Switch
          id="debug-toggle"
          checked={debugMode}
          onCheckedChange={onDebugToggle}
        />
      </div>

      <div className="mb-4">
        <DarkModeToggle />
      </div>

      <Separator className="mb-4" />

      <FileUpload token={token} onUploadComplete={onSourceChange} />

      <Separator className="my-4" />

      <div className="flex-1 overflow-auto">
        <SourcesList token={token} refreshKey={refreshKey} />
      </div>

      {children && (
        <>
          <Separator className="my-4" />
          {children}
        </>
      )}

      <Separator className="my-4" />

      <UsageBadge token={token} />

      <Separator className="my-4" />

      <Button onClick={onLogout} variant="ghost" className="w-full">
        Logout
      </Button>
    </aside>
  );
}
