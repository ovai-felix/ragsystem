"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function EvalsPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/evals/sets");
  }, [router]);
  return null;
}
