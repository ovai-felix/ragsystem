"use client";

import { useRouter, usePathname } from "next/navigation";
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
  vertical?: string;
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
  vertical,
  children,
}: SidebarProps) {
  const router = useRouter();
  const pathname = usePathname();

  return (
    <aside className="flex h-full w-[280px] flex-col border-r bg-muted/30 p-4">
      <h2 className="text-lg font-semibold mb-4">RAG System</h2>

      <Button onClick={onNewChat} variant="outline" className="w-full mb-2">
        New Chat
      </Button>

      <div className="grid grid-cols-2 gap-1.5 mb-4">
        <Button
          variant={pathname === "/agents" ? "secondary" : "ghost"}
          size="sm"
          className="text-xs"
          onClick={() => router.push("/agents")}
        >
          Agents
        </Button>
        <Button
          variant={pathname === "/campaigns" ? "secondary" : "ghost"}
          size="sm"
          className="text-xs"
          onClick={() => router.push("/campaigns")}
        >
          Campaigns
        </Button>
        <Button
          variant={pathname === "/calls" ? "secondary" : "ghost"}
          size="sm"
          className="text-xs"
          onClick={() => router.push("/calls")}
        >
          Calls
        </Button>
        <Button
          variant={pathname === "/intake" ? "secondary" : "ghost"}
          size="sm"
          className="text-xs"
          onClick={() => router.push("/intake")}
        >
          Intake
        </Button>
        <Button
          variant={pathname === "/activity" ? "secondary" : "ghost"}
          size="sm"
          className="text-xs col-span-2"
          onClick={() => router.push("/activity")}
        >
          Activity Log
        </Button>
      </div>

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

      <FileUpload token={token} onUploadComplete={onSourceChange} vertical={vertical} />

      <Separator className="my-4" />

      <div className="flex-1 overflow-auto">
        <SourcesList token={token} refreshKey={refreshKey} vertical={vertical} />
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
