"use client";

import { useRouter, usePathname } from "next/navigation";
import { MessageSquare, Settings, Plus, Bot, Megaphone, Phone, ClipboardList, Activity } from "lucide-react";
import { cn } from "@/lib/utils";

interface MobileNavProps {
  onNewChat: () => void;
  onOpenSettings: () => void;
}

const navItems = [
  { path: "/chat", label: "Chat", icon: MessageSquare },
  { path: "/agents", label: "Agents", icon: Bot },
  { path: "/campaigns", label: "Campaigns", icon: Megaphone },
  { path: "/calls", label: "Calls", icon: Phone },
  { path: "/intake", label: "Intake", icon: ClipboardList },
  { path: "/activity", label: "Activity", icon: Activity },
] as const;

export function MobileNav({ onNewChat, onOpenSettings }: MobileNavProps) {
  const router = useRouter();
  const pathname = usePathname();

  return (
    <nav className="md:hidden fixed bottom-0 left-0 right-0 z-50 border-t bg-background">
      <div className="flex items-center justify-around h-14">
        {navItems.map(({ path, label, icon: Icon }) => (
          <button
            key={path}
            onClick={() => router.push(path)}
            className={cn(
              "flex flex-col items-center gap-0.5 px-3 py-1.5 text-xs transition-colors",
              pathname === path
                ? "text-primary"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className="h-5 w-5" />
            {label}
          </button>
        ))}

        <button
          onClick={onNewChat}
          className="flex flex-col items-center gap-0.5 px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          <Plus className="h-5 w-5" />
          New
        </button>

        <button
          onClick={onOpenSettings}
          className="flex flex-col items-center gap-0.5 px-3 py-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          <Settings className="h-5 w-5" />
          Settings
        </button>
      </div>
    </nav>
  );
}
