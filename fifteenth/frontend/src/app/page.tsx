"use client";

import { useEffect, useState } from "react";
import { AuthDesk } from "@/components/AuthDesk";
import { StudyWorkspace } from "@/components/StudyWorkspace";

const SESSION_STORAGE_KEY = "santai_ai_p15_session";

interface SavedSession {
  token: string;
  nama: string;
}

export default function HomePage() {
  const [session, setSession] = useState<SavedSession | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(SESSION_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<SavedSession>;
        if (
          typeof parsed.token === "string" &&
          parsed.token &&
          typeof parsed.nama === "string"
        ) {
          setSession({ token: parsed.token, nama: parsed.nama });
        }
      }
    } catch {
      // Ignore corrupt session storage
    } finally {
      setHydrated(true);
    }
  }, []);

  function handleAuthenticated(nextSession: SavedSession) {
    setSession(nextSession);
    try {
      localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(nextSession));
    } catch {
      // Ignore storage error
    }
  }

  function handleLogout() {
    setSession(null);
    try {
      localStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage error
    }
  }

  if (!hydrated) {
    return (
      <div
        role="status"
        aria-live="polite"
        style={{
          minHeight: "100svh",
          display: "grid",
          placeItems: "center",
          padding: "1.5rem",
        }}
      >
        Menyiapkan ruang belajar Santai AI...
      </div>
    );
  }

  if (!session) {
    return <AuthDesk onAuthenticated={handleAuthenticated} />;
  }

  return (
    <StudyWorkspace
      token={session.token}
      nama={session.nama}
      onLogout={handleLogout}
    />
  );
}
