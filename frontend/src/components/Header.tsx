import { Moon, Sun } from "lucide-react";
import type { HealthResponse } from "../types";

interface Props {
  activeTab: "workspace" | "history";
  onTabChange: (tab: "workspace" | "history") => void;
  theme: "light" | "dark";
  onToggleTheme: () => void;
  health: HealthResponse | null;
  historyCount: number;
}

export function Header({
  activeTab,
  onTabChange,
  theme,
  onToggleTheme,
  health,
  historyCount,
}: Props) {
  const scrollToSection = (id: string) => {
    if (activeTab !== "workspace") {
      onTabChange("workspace");
      setTimeout(() => {
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
      }, 60);
    } else {
      document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <header className="sticky top-0 z-30 border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/15 bg-[#FEFBF3]/95 dark:bg-[#1A0302]/95 backdrop-blur-md">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onTabChange("workspace")}
          className="flex items-center gap-2.5 text-left"
        >
          <span className="h-7 w-7 rounded-sm bg-[#E88C2B] flex items-center justify-center text-[#FEFBF3] font-bold text-sm">
            S
          </span>
          <span className="text-lg font-bold tracking-tight text-[#4E0401] dark:text-[#FEFBF3]">
            Sheet<span className="font-normal text-[#4E0401]/70 dark:text-[#FEFBF3]/75">Pulse</span>
          </span>
        </button>

        <nav aria-label="Primary navigation" className="flex items-center gap-4 sm:gap-7">
          <button
            type="button"
            onClick={() => scrollToSection("step-upload")}
            className="hidden sm:inline-block text-xs font-medium tracking-wide text-[#4E0401]/75 dark:text-[#FEFBF3]/75 hover:text-[#E88C2B] transition-colors"
          >
            Upload
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("step-rules")}
            className="hidden sm:inline-block text-xs font-medium tracking-wide text-[#4E0401]/75 dark:text-[#FEFBF3]/75 hover:text-[#E88C2B] transition-colors"
          >
            Rules
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("step-agent")}
            className="hidden sm:inline-block text-xs font-medium tracking-wide text-[#4E0401]/75 dark:text-[#FEFBF3]/75 hover:text-[#E88C2B] transition-colors"
          >
            Agent Trace
          </button>
          <button
            type="button"
            onClick={() => onTabChange("workspace")}
            className={`text-xs font-semibold tracking-wide transition-colors pb-0.5 border-b-2 ${
              activeTab === "workspace"
                ? "text-[#4E0401] dark:text-[#FEFBF3] border-[#E88C2B]"
                : "text-[#4E0401]/70 dark:text-[#FEFBF3]/70 border-transparent hover:text-[#E88C2B]"
            }`}
          >
            Workspace
          </button>
          <button
            type="button"
            onClick={() => onTabChange("history")}
            className={`inline-flex items-center gap-1.5 text-xs font-semibold tracking-wide transition-colors pb-0.5 border-b-2 ${
              activeTab === "history"
                ? "text-[#4E0401] dark:text-[#FEFBF3] border-[#E88C2B]"
                : "text-[#4E0401]/70 dark:text-[#FEFBF3]/70 border-transparent hover:text-[#E88C2B]"
            }`}
          >
            <span>History</span>
            {historyCount > 0 && (
              <span className="px-1.5 py-0.5 rounded-sm bg-[#4E0401]/10 dark:bg-[#FEFBF3]/15 text-[#4E0401] dark:text-[#FEFBF3] font-mono text-[10px] font-semibold">
                {historyCount}
              </span>
            )}
          </button>

          {health && (
            <span
              title={
                health.gemini_configured
                  ? `Connected to ${health.model_name}`
                  : "Demo fallback engine active"
              }
              className="hidden md:inline-flex items-center gap-1.5 text-[11px] font-medium text-[#4E0401]/65 dark:text-[#FEFBF3]/70"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health.gemini_configured ? "bg-emerald-600" : "bg-[#E88C2B]"
                }`}
              />
              {health.gemini_configured ? health.model_name : "Demo Ready"}
            </span>
          )}

          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            className="p-1.5 rounded-sm border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#2A0503] text-[#4E0401] dark:text-[#FEFBF3] hover:border-[#E88C2B] hover:text-[#E88C2B] transition-colors"
          >
            {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
          </button>
        </nav>
      </div>
    </header>
  );
}
