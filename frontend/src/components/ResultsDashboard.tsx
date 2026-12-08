import { useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowUpDown,
  Check,
  CheckCircle2,
  CheckSquare,
  Copy,
  Download,
  FileText,
  Filter,
  Search,
  ShieldCheck,
  Square,
  XOctagon,
} from "lucide-react";
import { getExportUrl } from "../api";
import type { ExceptionItem, RunDetailResponse, Severity } from "../types";

interface Props {
  run: RunDetailResponse;
}

type SortField = "row" | "column" | "severity";

const SEVERITY_WEIGHT: Record<Severity, number> = {
  high: 3,
  medium: 2,
  low: 1,
};

export function ResultsDashboard({ run }: Props) {
  const report = run.report;
  const [copied, setCopied] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [severityFilter, setSeverityFilter] = useState<"all" | Severity>("all");
  const [sortField, setSortField] = useState<SortField>("row");
  const [sortAsc, setSortAsc] = useState(true);
  const [checkedActions, setCheckedActions] = useState<Record<number, boolean>>({});

  const filteredExceptions = useMemo(() => {
    if (!report) return [];
    const q = searchQuery.trim().toLowerCase();
    const list = report.exceptions.filter((exc) => {
      if (severityFilter !== "all" && exc.severity !== severityFilter) return false;
      if (!q) return true;
      return (
        exc.column.toLowerCase().includes(q) ||
        exc.rule.toLowerCase().includes(q) ||
        exc.explanation.toLowerCase().includes(q) ||
        String(exc.row).includes(q)
      );
    });

    list.sort((a: ExceptionItem, b: ExceptionItem) => {
      let cmp = 0;
      if (sortField === "row") cmp = a.row - b.row;
      else if (sortField === "column") cmp = a.column.localeCompare(b.column);
      else cmp = SEVERITY_WEIGHT[a.severity] - SEVERITY_WEIGHT[b.severity];
      return sortAsc ? cmp : -cmp;
    });

    return list;
  }, [report, searchQuery, severityFilter, sortField, sortAsc]);

  if (!report) return null;

  const highCount = report.exceptions.filter((e) => e.severity === "high").length;
  const flaggedRowsCount = new Set(report.exceptions.map((e) => e.row)).size;
  const flaggedPct =
    report.total_rows > 0 ? Math.round((flaggedRowsCount / report.total_rows) * 100) : 0;

  const statusMeta = {
    green: {
      label: "GREEN — Healthy",
      badgeClass: "bg-emerald-700 text-[#FEFBF3]",
      noteBorder: "border-l-emerald-600",
      Icon: CheckCircle2,
    },
    amber: {
      label: "AMBER — Attention Needed",
      badgeClass: "bg-[#E88C2B] text-[#FEFBF3]",
      noteBorder: "border-l-[#E88C2B]",
      Icon: AlertTriangle,
    },
    red: {
      label: "RED — Action Required",
      badgeClass: "bg-[#4E0401] text-[#FEFBF3]",
      noteBorder: "border-l-[#4E0401] dark:border-l-[#E88C2B]",
      Icon: XOctagon,
    },
  }[report.overall_status];

  const StatusIcon = statusMeta.Icon;

  const handleCopyNote = async () => {
    try {
      await navigator.clipboard.writeText(report.status_note);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard fallback
    }
  };

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortAsc((prev) => !prev);
    } else {
      setSortField(field);
      setSortAsc(field === "row");
    }
  };

  return (
    <section
      id="step-results"
      className="bg-white dark:bg-[#240403] border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/12"
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-14 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="space-y-1.5">
            <p className="text-xs font-bold tracking-[0.2em] uppercase text-[#E88C2B]">
              Audit Output
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-2xl sm:text-3xl font-bold tracking-wider uppercase text-[#4E0401] dark:text-[#FEFBF3]">
                Status Report
              </h2>
              <span
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-sm text-xs font-bold tracking-wide ${statusMeta.badgeClass}`}
              >
                <StatusIcon className="h-3.5 w-3.5" />
                {statusMeta.label}
              </span>
              <span className="text-xs font-mono px-2.5 py-1 rounded-sm bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 text-[#4E0401] dark:text-[#FEFBF3]">
                {run.filename} • {run.mode}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(["pdf", "csv", "json"] as const).map((fmt) => (
              <a
                key={fmt}
                href={getExportUrl(run.run_id, fmt)}
                download
                className="inline-flex items-center gap-1.5 text-xs font-semibold px-3.5 py-2 rounded-sm bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 text-[#4E0401] dark:text-[#FEFBF3] hover:border-[#E88C2B] hover:text-[#E88C2B] transition-colors"
              >
                <Download className="h-3.5 w-3.5 text-[#E88C2B]" />
                Export {fmt.toUpperCase()}
              </a>
            ))}
          </div>
        </div>

        {run.warnings.length > 0 && (
          <div className="rounded border border-[#E88C2B]/40 bg-[#FEFBF3] dark:bg-[#1A0302] px-4 py-3 text-xs text-[#4E0401] dark:text-[#FEFBF3] space-y-1">
            {run.warnings.map((w, idx) => (
              <p key={idx} className="flex items-center gap-2">
                <AlertTriangle className="h-3.5 w-3.5 text-[#E88C2B] shrink-0" />
                <span>{w}</span>
              </p>
            ))}
          </div>
        )}

        {/* Stat Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#4E0401]/60 dark:text-[#FEFBF3]/65">
              Total Rows
            </p>
            <p className="text-2xl font-bold text-[#4E0401] dark:text-[#FEFBF3] mt-1 font-mono">
              {report.total_rows}
            </p>
          </div>
          <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#4E0401]/60 dark:text-[#FEFBF3]/65">
              Exceptions Flagged
            </p>
            <p className="text-2xl font-bold text-[#E88C2B] mt-1 font-mono">
              {report.exceptions_count}
            </p>
          </div>
          <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#4E0401]/60 dark:text-[#FEFBF3]/65">
              High Severity
            </p>
            <p className="text-2xl font-bold text-[#4E0401] dark:text-[#E88C2B] mt-1 font-mono">
              {highCount}
            </p>
          </div>
          <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#4E0401]/60 dark:text-[#FEFBF3]/65">
              Rows Impacted
            </p>
            <p className="text-2xl font-bold text-[#4E0401] dark:text-[#FEFBF3] mt-1 font-mono">
              {flaggedRowsCount}{" "}
              <span className="text-xs font-normal opacity-60">({flaggedPct}%)</span>
            </p>
          </div>
        </div>

        {/* Status Note + Recommended Actions */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div
            className={`lg:col-span-2 rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 border-l-4 ${statusMeta.noteBorder} bg-[#FEFBF3] dark:bg-[#1A0302] p-5 flex flex-col justify-between gap-4`}
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-bold uppercase tracking-wider text-[#4E0401] dark:text-[#FEFBF3] flex items-center gap-2">
                  <FileText className="h-4 w-4 text-[#E88C2B]" />
                  Executive Status Note
                </h3>
                <button
                  type="button"
                  onClick={handleCopyNote}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-sm bg-white dark:bg-[#260403] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 hover:border-[#E88C2B] hover:text-[#E88C2B] text-[#4E0401] dark:text-[#FEFBF3] transition-colors"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      Copy Note
                    </>
                  )}
                </button>
              </div>
              <p className="text-sm leading-relaxed text-[#4E0401]/85 dark:text-[#FEFBF3]/85">
                {report.status_note}
              </p>
            </div>
          </div>

          <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] p-5 space-y-3">
            <h3 className="text-sm font-bold uppercase tracking-wider text-[#4E0401] dark:text-[#FEFBF3]">
              Recommended Actions
            </h3>
            {report.recommended_actions.length === 0 ? (
              <p className="text-xs text-[#4E0401]/65 dark:text-[#FEFBF3]/65">
                No remediation actions needed.
              </p>
            ) : (
              <ul className="space-y-2">
                {report.recommended_actions.map((action, idx) => {
                  const isChecked = !!checkedActions[idx];
                  return (
                    <li key={idx}>
                      <button
                        type="button"
                        onClick={() =>
                          setCheckedActions((prev) => ({ ...prev, [idx]: !prev[idx] }))
                        }
                        className="w-full flex items-start gap-2.5 text-left text-xs leading-relaxed p-2 rounded hover:bg-white dark:hover:bg-[#260403] transition-colors"
                      >
                        {isChecked ? (
                          <CheckSquare className="h-4 w-4 text-[#E88C2B] shrink-0 mt-0.5" />
                        ) : (
                          <Square className="h-4 w-4 text-[#4E0401]/35 dark:text-[#FEFBF3]/35 shrink-0 mt-0.5" />
                        )}
                        <span
                          className={
                            isChecked
                              ? "line-through opacity-50"
                              : "text-[#4E0401]/85 dark:text-[#FEFBF3]/85"
                          }
                        >
                          {action}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>

        {/* Exceptions Table */}
        <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-[#FEFBF3] dark:bg-[#1A0302] overflow-hidden">
          <div className="px-5 py-4 border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403] flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-bold uppercase tracking-wider text-[#4E0401] dark:text-[#FEFBF3]">
              Flagged Exceptions ({filteredExceptions.length})
            </h3>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-[#4E0401]/45 dark:text-[#FEFBF3]/45 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter column, rule, row..."
                  className="pl-8 pr-3 py-1.5 text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-[#FEFBF3] dark:bg-[#1A0302] text-[#4E0401] dark:text-[#FEFBF3] w-48"
                />
              </div>

              <div className="flex items-center gap-1 bg-[#FEFBF3] dark:bg-[#1A0302] p-1 rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15">
                <Filter className="h-3.5 w-3.5 text-[#E88C2B] ml-1.5 mr-0.5" />
                {(["all", "high", "medium", "low"] as const).map((sev) => (
                  <button
                    key={sev}
                    type="button"
                    onClick={() => setSeverityFilter(sev)}
                    className={`px-2.5 py-1 rounded-sm text-xs font-semibold capitalize transition-colors ${
                      severityFilter === sev
                        ? "bg-[#E88C2B] text-[#FEFBF3]"
                        : "text-[#4E0401]/70 dark:text-[#FEFBF3]/70 hover:text-[#4E0401]"
                    }`}
                  >
                    {sev}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {filteredExceptions.length === 0 ? (
            <div className="p-10 text-center space-y-2 bg-white dark:bg-[#1A0302]">
              <ShieldCheck className="h-9 w-9 text-emerald-600 mx-auto" />
              <p className="text-sm font-medium text-[#4E0401] dark:text-[#FEFBF3]">
                {report.exceptions.length === 0
                  ? "Zero exceptions detected — your spreadsheet looks clean!"
                  : "No exceptions match your current filter."}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto bg-white dark:bg-[#1A0302]">
              <table className="w-full text-left text-xs sm:text-sm border-collapse">
                <thead className="bg-[#FEFBF3] dark:bg-[#260403] text-[#4E0401] dark:text-[#FEFBF3] border-b border-[#4E0401]/12 dark:border-[#FEFBF3]/15">
                  <tr>
                    <th className="px-4 py-3 font-semibold w-20">
                      <button
                        type="button"
                        onClick={() => toggleSort("row")}
                        className="inline-flex items-center gap-1 hover:text-[#E88C2B]"
                      >
                        Row
                        <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">
                      <button
                        type="button"
                        onClick={() => toggleSort("column")}
                        className="inline-flex items-center gap-1 hover:text-[#E88C2B]"
                      >
                        Column
                        <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">Rule Violated</th>
                    <th className="px-4 py-3 font-semibold w-28">
                      <button
                        type="button"
                        onClick={() => toggleSort("severity")}
                        className="inline-flex items-center gap-1 hover:text-[#E88C2B]"
                      >
                        Severity
                        <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">Explanation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#4E0401]/8 dark:divide-[#FEFBF3]/10">
                  {filteredExceptions.map((exc, idx) => {
                    const chip = {
                      high: "bg-[#4E0401]/8 text-[#4E0401] dark:bg-[#4E0401] dark:text-[#FEFBF3] border-[#4E0401]/35",
                      medium: "bg-[#E88C2B]/15 text-[#A85A0A] dark:text-[#E88C2B] border-[#E88C2B]/40",
                      low: "bg-[#FEFBF3] text-[#4E0401]/75 dark:bg-[#260403] dark:text-[#FEFBF3]/80 border-[#4E0401]/15",
                    }[exc.severity];

                    return (
                      <tr
                        key={`${exc.row}-${exc.column}-${idx}`}
                        className="hover:bg-[#FEFBF3] dark:hover:bg-[#260403] transition-colors"
                      >
                        <td className="px-4 py-3 font-mono text-xs font-semibold text-[#4E0401] dark:text-[#FEFBF3]">
                          #{exc.row}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-[#E88C2B] font-semibold">
                          {exc.column}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <span className="px-2 py-0.5 rounded bg-[#FEFBF3] dark:bg-[#260403] border border-[#4E0401]/10 font-mono text-[#4E0401] dark:text-[#FEFBF3]">
                            {exc.rule}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-sm text-[10px] font-bold uppercase border ${chip}`}
                          >
                            {exc.severity}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-xs text-[#4E0401]/80 dark:text-[#FEFBF3]/85 leading-relaxed">
                          {exc.explanation}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
