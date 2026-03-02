"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { AuthForm } from "@/components/auth-form";

export default function LoginPage() {
  const { token } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (token) router.replace("/chat");
  }, [token, router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-4">
      <AuthForm />
    </main>
  );
}
