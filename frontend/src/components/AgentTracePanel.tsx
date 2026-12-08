import { useState } from "react";
import {
  Activity,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Play,
  RefreshCw,
  Terminal,
  XCircle,
} from "lucide-react";
import type { ToolTraceItem } from "../types";

interface Props {
  canRun: boolean;
  isRunning: boolean;
  demoMode: boolean;
  geminiConfigured: boolean;
  onToggleDemoMode: (val: boolean) => void;
  onRunAgent: () => void;
  progressText: string;
  trace: ToolTraceItem[];
  activeToolName: string | null;
  runError: string | null;
}

function TraceCard({ item }: { item: ToolTraceItem }) {
  const [expanded, setExpanded] = useState(false);
  const [tab, setTab] = useState<"result" | "args">("result");

  return (
    <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403] overflow-hidden shadow-sm">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left hover:bg-[#FEFBF3] dark:hover:bg-[#2E0604] transition-colors"
      >
        <div className="flex items-center gap-3 min-w-0">
          <span className="h-6 w-6 rounded-sm bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/20 dark:border-[#E88C2B]/40 text-[#4E0401] dark:text-[#E88C2B] font-mono text-xs font-bold flex items-center justify-center shrink-0">
            {item.step}
          </span>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-mono text-xs sm:text-sm font-semibold text-[#4E0401] dark:text-[#FEFBF3]">
                {item.tool_name}
              </span>
              {item.status === "success" ? (
                <span className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase px-2 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800">
                  <CheckCircle2 className="h-3 w-3" />
                  success
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-[10px] font-semibold uppercase px-2 py-0.5 rounded bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800">
                  <XCircle className="h-3 w-3" />
                  error
                </span>
              )}
            </div>
            <p className="text-[11px] text-[#4E0401]/55 dark:text-[#FEFBF3]/60 truncate mt-0.5 font-mono">
              {JSON.stringify(item.arguments)}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#4E0401]/70 dark:text-[#FEFBF3]/75 bg-[#FEFBF3] dark:bg-[#1A0302] px-2 py-1 rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15">
            <Clock className="h-3 w-3 text-[#E88C2B]" />
            {item.duration_ms.toFixed(1)} ms
          </span>
          {expanded ? (
            <ChevronDown className="h-4 w-4 text-[#4E0401]/45 dark:text-[#FEFBF3]/45" />
          ) : (
            <ChevronRight className="h-4 w-4 text-[#4E0401]/45 dark:text-[#FEFBF3]/45" />
          )}
        </div>
      </button>

      {expanded && (
        <div className="border-t border-[#4E0401]/10 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-3.5 space-y-2.5">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setTab("result")}
              className={`text-xs font-semibold px-2.5 py-1 rounded-sm transition-colors ${
                tab === "result"
                  ? "bg-[#E88C2B] text-[#FEFBF3]"
                  : "bg-white dark:bg-[#260403] border border-[#4E0401]/15 text-[#4E0401] dark:text-[#FEFBF3]"
              }`}
            >
              Result Payload
            </button>
            <button
              type="button"
              onClick={() => setTab("args")}
              className={`text-xs font-semibold px-2.5 py-1 rounded-sm transition-colors ${
                tab === "args"
                  ? "bg-[#E88C2B] text-[#FEFBF3]"
                  : "bg-white dark:bg-[#260403] border border-[#4E0401]/15 text-[#4E0401] dark:text-[#FEFBF3]"
              }`}
            >
              Arguments
            </button>
          </div>
          <pre className="text-xs font-mono bg-[#350301] text-[#FEFBF3] p-3 rounded overflow-x-auto max-h-56 leading-relaxed">
            {JSON.stringify(tab === "result" ? item.result : item.arguments, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

export function AgentTracePanel({
  canRun,
  isRunning,
  demoMode,
  geminiConfigured,
  onToggleDemoMode,
  onRunAgent,
  progressText,
  trace,
  activeToolName,
  runError,
}: Props) {
  return (
    <section
      id="step-agent"
      className="bg-[#FEFBF3] dark:bg-[#1A0302] border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/12"
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-18">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          {/* LEFT COLUMN */}
          <div className="lg:col-span-7 order-2 lg:order-1 space-y-3">
            {trace.length === 0 ? (
              isRunning ? (
                <div className="space-y-2.5 animate-pulse">
                  <div className="h-14 rounded bg-white dark:bg-[#260403]" />
                  <div className="h-14 rounded bg-white dark:bg-[#260403]" />
                </div>
              ) : (
                <div className="rounded border border-dashed border-[#4E0401]/20 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] p-10 text-center space-y-2">
                  <Terminal className="h-7 w-7 mx-auto text-[#E88C2B]" />
                  <p className="text-sm font-semibold text-[#4E0401] dark:text-[#FEFBF3]">
                    Agent Tool Trace
                  </p>
                  <p className="text-xs text-[#4E0401]/65 dark:text-[#FEFBF3]/65 max-w-sm mx-auto">
                    Every tool invocation (<code className="font-mono">read_spreadsheet</code>,{" "}
                    <code className="font-mono">detect_exceptions</code>,{" "}
                    <code className="font-mono">write_status_note</code>) streams here live.
                  </p>
                </div>
              )
            ) : (
              <div className="space-y-2.5">
                {trace.map((item) => (
                  <TraceCard key={`${item.step}-${item.tool_name}`} item={item} />
                ))}
              </div>
            )}
          </div>

          {/* RIGHT COLUMN */}
          <div className="lg:col-span-5 order-1 lg:order-2 space-y-5">
            <div className="space-y-2">
              <p className="text-xs font-bold tracking-[0.2em] uppercase text-[#E88C2B]">
                Step 03
              </p>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-wider uppercase text-[#4E0401] dark:text-[#FEFBF3]">
                Run Agent &amp; Trace
              </h2>
              <p className="text-sm text-[#4E0401]/70 dark:text-[#FEFBF3]/75 leading-relaxed">
                Launch the autonomous audit loop. The agent inspects your sheet, evaluates rules,
                writes an executive status note, and validates output against our Pydantic schema.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                disabled={!canRun || isRunning}
                onClick={onRunAgent}
                className="inline-flex items-center gap-2 px-6 py-2.5 rounded-sm bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3] text-sm font-semibold tracking-wide shadow-sm disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isRunning ? (
                  <>
                    <RefreshCw className="h-4 w-4 animate-spin" />
                    Running Agent...
                  </>
                ) : (
                  <>
                    <Play className="h-4 w-4 fill-current" />
                    Run Agent
                  </>
                )}
              </button>

              <label className="inline-flex items-center gap-2 text-xs font-medium text-[#4E0401] dark:text-[#FEFBF3] cursor-pointer select-none px-3 py-2 rounded-sm border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403]">
                <input
                  type="checkbox"
                  checked={demoMode}
                  disabled={isRunning}
                  onChange={(e) => onToggleDemoMode(e.target.checked)}
                  className="rounded border-[#4E0401]/30 text-[#E88C2B] focus:ring-[#E88C2B]"
                />
                <Cpu className="h-3.5 w-3.5 text-[#E88C2B]" />
                <span>Demo Mode {!geminiConfigured && "(Auto)"}</span>
              </label>
            </div>

            {(isRunning || progressText) && (
              <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403] px-4 py-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-medium text-[#4E0401] dark:text-[#FEFBF3]">
                  <Activity
                    className={`h-4 w-4 text-[#E88C2B] shrink-0 ${
                      isRunning ? "animate-pulse" : ""
                    }`}
                  />
                  <span>{progressText}</span>
                </div>
                {activeToolName && isRunning && (
                  <span className="font-mono text-[11px] px-2 py-0.5 rounded-sm bg-[#4E0401] text-[#FEFBF3]">
                    {activeToolName}()
                  </span>
                )}
              </div>
            )}

            {runError && !isRunning && (
              <div className="rounded border border-[#4E0401]/25 bg-white dark:bg-[#260403] p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-2.5 text-xs text-[#4E0401] dark:text-[#FEFBF3]">
                  <XCircle className="h-4 w-4 text-[#E88C2B] shrink-0 mt-0.5" />
                  <div>
                    <p className="font-semibold">Agent run failed</p>
                    <p className="opacity-80 mt-0.5">{runError}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={onRunAgent}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-sm bg-[#E88C2B] text-[#FEFBF3] hover:bg-[#d87e20]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Retry
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
