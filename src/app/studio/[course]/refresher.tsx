"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

const PAUSE = 1_500; // milliseconds

// Asks the server for the page again while the AI works. The browser stops timers in hidden tabs
// from running often, so an open tab costs little.
export function Refresher() {
  const router = useRouter();
  useEffect(() => {
    const timer = setInterval(() => router.refresh(), PAUSE);
    return () => clearInterval(timer);
  }, [router]);
  return null;
}
