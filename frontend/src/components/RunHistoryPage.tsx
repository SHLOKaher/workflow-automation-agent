import { ArrowRight, Calendar, Download, FileSpreadsheet, History, RefreshCw, Trash2 } from "lucide-react";
import { getExportUrl } from "../api";
import type { RunSummaryItem } from "../types";

interface Props {
  runs: RunSummaryItem[];
  loading: boolean;
  onRefresh: () => void;
  onClearHistory: () => void;
  onDeleteRun: (runId: string) => void;
  onSelectRun: (runId: string) => void;
}

export function RunHistoryPage({
  runs,
  loading,
  onRefresh,
  onClearHistory,
  onDeleteRun,
  onSelectRun,
}: Props) {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <section className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#240403] shadow-sm overflow-hidden">
        <div className="px-5 py-4 border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <History className="h-5 w-5 text-[#E88C2B]" />
            <div>
              <h2 className="text-base font-bold uppercase tracking-wider text-[#4E0401] dark:text-[#FEFBF3]">
                Audit Run History
              </h2>
              <p className="text-xs text-[#4E0401]/65 dark:text-[#FEFBF3]/70">
                Persisted in SQLite — inspect full tool traces, clear history, and export reports
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-sm bg-white dark:bg-[#260403] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 text-[#4E0401] dark:text-[#FEFBF3] hover:border-[#E88C2B] hover:text-[#E88C2B]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Reload
            </button>

            {runs.length > 0 && (
              <button
                type="button"
                onClick={onClearHistory}
                disabled={loading}
                className="inline-flex items-center gap-1.5 text-xs font-semibold px-3.5 py-1.5 rounded-sm bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3] disabled:opacity-50 transition-colors"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Clear History
              </button>
            )}
          </div>
        </div>

        {loading && runs.length === 0 ? (
          <div className="p-5 space-y-3 animate-pulse">
            <div className="h-14 bg-[#FEFBF3] dark:bg-[#1A0302] rounded" />
            <div className="h-14 bg-[#FEFBF3] dark:bg-[#1A0302] rounded" />
          </div>
        ) : runs.length === 0 ? (
          <div className="p-12 text-center space-y-2">
            <FileSpreadsheet className="h-10 w-10 text-[#E88C2B] mx-auto" />
            <p className="text-sm font-medium text-[#4E0401] dark:text-[#FEFBF3]">
              No audit runs recorded yet
            </p>
            <p className="text-xs text-[#4E0401]/65 dark:text-[#FEFBF3]/65">
              Upload a spreadsheet in the Workspace tab and click Run Agent to create your first report.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm border-collapse">
              <thead className="bg-[#FEFBF3] dark:bg-[#1A0302] text-[#4E0401] dark:text-[#FEFBF3] border-b border-[#4E0401]/12 dark:border-[#FEFBF3]/15">
                <tr>
                  <th className="px-4 py-3 font-semibold">Spreadsheet</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Mode</th>
                  <th className="px-4 py-3 font-semibold">Rows</th>
                  <th className="px-4 py-3 font-semibold">Exceptions</th>
                  <th className="px-4 py-3 font-semibold">Created</th>
                  <th className="px-4 py-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#4E0401]/8 dark:divide-[#FEFBF3]/10">
                {runs.map((r) => {
                  const statusPill = r.overall_status
                    ? {
                        green: "bg-emerald-700 text-[#FEFBF3]",
                        amber: "bg-[#E88C2B] text-[#FEFBF3]",
                        red: "bg-[#4E0401] text-[#FEFBF3]",
                      }[r.overall_status]
                    : "bg-[#FEFBF3] text-[#4E0401] border border-[#4E0401]/20";

                  return (
                    <tr
                      key={r.run_id}
                      className="hover:bg-[#FEFBF3] dark:hover:bg-[#2E0604] transition-colors"
                    >
                      <td className="px-4 py-3">
                        <div className="font-semibold text-[#4E0401] dark:text-[#FEFBF3]">
                          {r.filename}
                        </div>
                        <div className="font-mono text-[11px] opacity-55">{r.run_id}</div>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex px-2.5 py-0.5 rounded-sm text-[10px] font-bold uppercase ${statusPill}`}
                        >
                          {r.overall_status || r.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs">{r.mode}</td>
                      <td className="px-4 py-3 font-mono text-xs">{r.total_rows}</td>
                      <td className="px-4 py-3 font-mono text-xs font-bold text-[#E88C2B]">
                        {r.exceptions_count}
                      </td>
                      <td className="px-4 py-3 text-xs opacity-70 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3 w-3 text-[#E88C2B]" />
                          {new Date(r.created_at).toLocaleString()}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1.5">
                          {r.status === "completed" && (
                            <a
                              href={getExportUrl(r.run_id, "pdf")}
                              download
                              title="Download PDF report"
                              className="p-1.5 rounded-sm border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 hover:border-[#E88C2B] text-[#4E0401] dark:text-[#FEFBF3]"
                            >
                              <Download className="h-3.5 w-3.5" />
                            </a>
                          )}
                          <button
                            type="button"
                            onClick={() => onDeleteRun(r.run_id)}
                            title="Delete run"
                            aria-label={`Delete run ${r.run_id}`}
                            className="p-1.5 rounded-sm border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 hover:border-[#4E0401] hover:text-[#4E0401] dark:hover:text-[#E88C2B] text-[#4E0401]/65 dark:text-[#FEFBF3]/70"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => onSelectRun(r.run_id)}
                            className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-sm bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3]"
                          >
                            Inspect
                            <ArrowRight className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
