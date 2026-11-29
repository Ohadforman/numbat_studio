import { useEffect, useState } from "react";

import type { ThemeMode } from "../types/api";

const storageKey = "numbat-studio-theme";

export function useLocalTheme() {
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = window.localStorage.getItem(storageKey) as ThemeMode | null;
    return saved ?? "dark";
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    window.localStorage.setItem(storageKey, theme);
  }, [theme]);

  return { theme, setTheme };
}
