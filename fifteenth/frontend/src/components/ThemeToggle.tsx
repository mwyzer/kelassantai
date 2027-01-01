"use client";

import { useEffect, useState } from "react";

type ResolvedScheme = "light" | "dark";

function readSystemScheme(): ResolvedScheme {
  if (typeof window === "undefined") return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function readCurrentScheme(): ResolvedScheme {
  if (typeof window === "undefined") return "light";
  try {
    const stored = localStorage.getItem("color-scheme");
    if (stored === "light" || stored === "dark") {
      return stored;
    }
  } catch {
    // Ignore storage block
  }
  return readSystemScheme();
}

function applySchemeMeta(value: "light" | "dark" | null) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) {
    meta.setAttribute("content", value ?? "light dark");
  }
  if (value === "light" || value === "dark") {
    document.documentElement.dataset.theme = value;
  } else {
    delete document.documentElement.dataset.theme;
  }
}

export function ThemeToggle() {
  const [scheme, setScheme] = useState<ResolvedScheme>("light");

  useEffect(() => {
    setScheme(readCurrentScheme());

    const mql = window.matchMedia("(prefers-color-scheme: dark)");
    const onMediaChange = () => {
      setScheme(readCurrentScheme());
    };
    const onStorage = (e: StorageEvent) => {
      if (e.key === "color-scheme") {
        const val =
          e.newValue === "light" || e.newValue === "dark" ? e.newValue : null;
        applySchemeMeta(val);
        setScheme(readCurrentScheme());
      }
    };

    mql.addEventListener("change", onMediaChange);
    window.addEventListener("storage", onStorage);
    return () => {
      mql.removeEventListener("change", onMediaChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  function handleToggle() {
    const current = readCurrentScheme();
    const target: ResolvedScheme = current === "dark" ? "light" : "dark";
    const system = readSystemScheme();

    try {
      if (target === system) {
        localStorage.removeItem("color-scheme");
        applySchemeMeta(null);
      } else {
        localStorage.setItem("color-scheme", target);
        applySchemeMeta(target);
      }
    } catch {
      applySchemeMeta(target);
    }

    setScheme(target);
  }

  const nextLabel =
    scheme === "dark" ? "Ganti ke tema terang" : "Ganti ke tema gelap";

  return (
    <button
      type="button"
      className="btn btn-compact"
      onClick={handleToggle}
      aria-label={nextLabel}
    >
      <svg
        width="18"
        height="18"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        aria-hidden="true"
      >
        {scheme === "dark" ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
          </>
        ) : (
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
        )}
      </svg>
      <span>{scheme === "dark" ? "Tema: Gelap" : "Tema: Terang"}</span>
    </button>
  );
}
