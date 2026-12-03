"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

// This context now holds only the toast notification. Everything that used to live here
// (internships, candidates, skills, postings) was sample data and has been replaced by real API calls.

type ToastType = "success" | "info" | "warning";

interface ToastNotification {
  id: string;
  type: ToastType;
  title: string;
  message: string;
}

interface AppContextType {
  toast: ToastNotification | null;
  showToast: (title: string, message: string, type?: ToastType) => void;
  dismissToast: () => void;
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [toast, setToast] = useState<ToastNotification | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const dismissToast = useCallback(() => setToast(null), []);

  const showToast = useCallback((title: string, message: string, type: ToastType = "success") => {
    const id = Date.now().toString();
    if (timer.current) clearTimeout(timer.current);
    setToast({ id, title, message, type });
    timer.current = setTimeout(() => {
      setToast((curr) => (curr?.id === id ? null : curr));
    }, 4500);
  }, []);

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  return <AppContext.Provider value={{ toast, showToast, dismissToast }}>{children}</AppContext.Provider>;
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) throw new Error("useApp must be used within an AppProvider");
  return context;
}
