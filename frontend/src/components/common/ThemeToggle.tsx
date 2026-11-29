import { MoonStar, SunMedium } from "lucide-react";

import type { ThemeMode } from "../../types/api";

export function ThemeToggle({ theme, onToggle }: { theme: ThemeMode; onToggle: (theme: ThemeMode) => void }) {
  return (
    <button
      onClick={() => onToggle(theme === "dark" ? "light" : "dark")}
      className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-2 text-sm text-[color:var(--text)] transition hover:bg-white/10"
    >
      {theme === "dark" ? <SunMedium size={16} /> : <MoonStar size={16} />}
      {theme === "dark" ? "Light mode" : "Dark mode"}
    </button>
  );
}
