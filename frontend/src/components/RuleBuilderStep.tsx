import { Plus, ShieldAlert, Trash2, Wand2 } from "lucide-react";
import type { RuleDefinition, RuleOperator, Severity } from "../types";

interface Props {
  columns: string[];
  rules: RuleDefinition[];
  suggestedRules: RuleDefinition[];
  onChangeRules: (rules: RuleDefinition[]) => void;
  disabled?: boolean;
}

const OPERATORS: { value: RuleOperator; label: string; needsValue: boolean }[] = [
  { value: "gt", label: "> Greater than", needsValue: true },
  { value: "gte", label: ">= Greater or equal", needsValue: true },
  { value: "lt", label: "< Less than", needsValue: true },
  { value: "lte", label: "<= Less or equal", needsValue: true },
  { value: "eq", label: "= Equals", needsValue: true },
  { value: "neq", label: "!= Not equals", needsValue: true },
  { value: "is_blank", label: "Is blank", needsValue: false },
  { value: "not_blank", label: "Is not blank", needsValue: false },
  { value: "in_past", label: "Date in past", needsValue: false },
  { value: "in_future", label: "Date in future", needsValue: false },
  { value: "duplicate", label: "Has duplicates", needsValue: false },
  { value: "missing_required", label: "Missing required", needsValue: false },
  { value: "contains", label: "Contains text", needsValue: true },
  { value: "regex", label: "Matches regex", needsValue: true },
];

function IsometricAuditIllustration({ ruleCount }: { ruleCount: number }) {
  return (
    <div className="flex flex-col items-center justify-center py-4 px-2 space-y-4">
      <svg
        viewBox="0 0 340 230"
        className="w-full max-w-[320px]"
        aria-hidden="true"
      >
        {/* Light Calming White & subtle Maroon isometric platform so white dominates */}
        <polygon points="170,40 310,115 170,190 30,115" fill="#FEFBF3" stroke="#4E0401" strokeOpacity="0.2" strokeWidth="1.2" />
        <polygon points="30,115 170,190 170,202 30,127" fill="#EFE7D8" />
        <polygon points="310,115 170,190 170,202 310,127" fill="#E3D7C3" />

        {/* Desk */}
        <polygon points="120,92 200,50 246,75 166,117" fill="#FFFFFF" stroke="#4E0401" strokeOpacity="0.2" strokeWidth="1" />
        <polygon points="120,92 166,117 166,134 120,109" fill="#4E0401" fillOpacity="0.88" />
        <polygon points="166,117 246,75 246,92 166,134" fill="#6E1410" />

        {/* Monitor screens */}
        <polygon points="154,68 188,50 188,76 154,94" fill="#E88C2B" />
        <polygon points="194,54 226,38 226,64 194,80" fill="#FFFFFF" stroke="#4E0401" strokeWidth="1" />

        {/* Auditor figure */}
        <circle cx="132" cy="112" r="8" fill="#4E0401" />
        <path d="M 122 122 L 142 122 L 146 152 L 118 152 Z" fill="#E88C2B" />

        {/* Floating check sheets */}
        <polygon points="75,112 104,96 122,106 93,122" fill="#FFFFFF" stroke="#4E0401" strokeOpacity="0.2" strokeWidth="1" />
        <polygon points="212,126 242,110 262,120 232,136" fill="#FFFFFF" stroke="#E88C2B" strokeWidth="1.2" />
      </svg>

      <div className="inline-flex items-center gap-2 px-4 py-2 rounded-sm bg-white dark:bg-[#1A0302] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 text-xs text-[#4E0401] dark:text-[#FEFBF3] shadow-sm">
        <ShieldAlert className="h-4 w-4 text-[#E88C2B]" />
        <span>
          <strong>{ruleCount}</strong> active validation rule{ruleCount === 1 ? "" : "s"} queued
        </span>
      </div>
    </div>
  );
}

export function RuleBuilderStep({
  columns,
  rules,
  suggestedRules,
  onChangeRules,
  disabled,
}: Props) {
  const needsValue = (op: RuleOperator) =>
    OPERATORS.find((o) => o.value === op)?.needsValue ?? false;

  const addRule = () => {
    const defaultCol = columns[0] || "amount";
    onChangeRules([
      ...rules,
      {
        id: `rule-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        column: defaultCol,
        operator: "is_blank",
        value: null,
        severity: "medium",
      },
    ]);
  };

  const updateRule = (idx: number, patch: Partial<RuleDefinition>) => {
    const next = rules.map((r, i) => {
      if (i !== idx) return r;
      const merged = { ...r, ...patch };
      if (patch.operator && !needsValue(patch.operator)) {
        merged.value = null;
      }
      if (
        patch.column !== undefined ||
        patch.operator !== undefined ||
        patch.value !== undefined
      ) {
        merged.description = undefined;
      }
      return merged;
    });
    onChangeRules(next);
  };

  const removeRule = (idx: number) => {
    onChangeRules(rules.filter((_, i) => i !== idx));
  };

  const applyPreset = (preset: "auto" | "invoice" | "tasks" | "hygiene") => {
    if (preset === "auto") {
      onChangeRules(suggestedRules.length > 0 ? suggestedRules : []);
      return;
    }
    if (preset === "invoice") {
      onChangeRules([
        { id: "p-inv-1", column: "amount", operator: "gt", value: 10000, severity: "high", description: "amount > 10000" },
        { id: "p-inv-2", column: "due_date", operator: "in_past", severity: "high", description: "due_date in the past" },
        { id: "p-inv-3", column: "status", operator: "is_blank", severity: "medium", description: "status is blank" },
        { id: "p-inv-4", column: "invoice_id", operator: "duplicate", severity: "high", description: "duplicate invoice_id" },
        { id: "p-inv-5", column: "vendor", operator: "missing_required", severity: "medium", description: "missing required vendor" },
      ]);
      return;
    }
    if (preset === "tasks") {
      onChangeRules([
        { id: "p-tsk-1", column: "due_date", operator: "in_past", severity: "high", description: "due_date in the past" },
        { id: "p-tsk-2", column: "estimated_hours", operator: "gt", value: 80, severity: "medium", description: "estimated_hours > 80" },
        { id: "p-tsk-3", column: "status", operator: "is_blank", severity: "medium", description: "status is blank" },
        { id: "p-tsk-4", column: "task_id", operator: "duplicate", severity: "high", description: "duplicate task_id" },
        { id: "p-tsk-5", column: "owner", operator: "missing_required", severity: "high", description: "missing required owner" },
      ]);
      return;
    }
    if (preset === "hygiene") {
      const idCol = columns[0] || "*";
      onChangeRules([
        { id: "p-hyg-1", column: "*", operator: "missing_required", severity: "medium", description: "missing required fields" },
        { id: "p-hyg-2", column: idCol, operator: "duplicate", severity: "high", description: `duplicate ${idCol}` },
      ]);
    }
  };

  return (
    <section
      id="step-rules"
      className="bg-white dark:bg-[#240403] border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/12"
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-18">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          {/* LEFT COLUMN */}
          <div className="lg:col-span-7 space-y-5">
            <div className="space-y-2">
              <p className="text-xs font-bold tracking-[0.2em] uppercase text-[#E88C2B]">
                Step 02
              </p>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-wider uppercase text-[#4E0401] dark:text-[#FEFBF3]">
                Validation Rules
              </h2>
              <p className="text-sm text-[#4E0401]/70 dark:text-[#FEFBF3]/75 leading-relaxed">
                Configure threshold, date, blank, and duplicate checks — or choose a preset below.
                Leave empty to let the agent infer sensible defaults.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-[#4E0401]/65 dark:text-[#FEFBF3]/70 flex items-center gap-1">
                <Wand2 className="h-3.5 w-3.5 text-[#E88C2B]" />
                Presets:
              </span>
              {(
                [
                  ["auto", "Auto-Detect"],
                  ["invoice", "Invoice Audit"],
                  ["tasks", "Task SLA"],
                  ["hygiene", "Data Hygiene"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  disabled={disabled}
                  onClick={() => applyPreset(key)}
                  className="text-xs font-medium px-3 py-1.5 rounded-sm border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-[#FEFBF3] dark:bg-[#1A0302] text-[#4E0401] dark:text-[#FEFBF3] hover:border-[#E88C2B] hover:text-[#E88C2B] transition-colors"
                >
                  {label}
                </button>
              ))}
            </div>

            {rules.length === 0 ? (
              <div className="rounded border border-dashed border-[#4E0401]/20 dark:border-[#FEFBF3]/20 bg-[#FEFBF3] dark:bg-[#1A0302]/60 p-5 text-center text-xs text-[#4E0401]/70 dark:text-[#FEFBF3]/75">
                No explicit rules configured. Sensible defaults will be applied automatically.
              </div>
            ) : (
              <div className="space-y-2">
                {rules.map((rule, idx) => {
                  const showValue = needsValue(rule.operator);
                  const knownCol = rule.column === "*" || columns.includes(rule.column);

                  return (
                    <div
                      key={rule.id || idx}
                      className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-center p-2.5 rounded bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/12 dark:border-[#FEFBF3]/15"
                    >
                      <div className="sm:col-span-3">
                        {columns.length > 0 ? (
                          <select
                            aria-label={`Rule ${idx + 1} column`}
                            value={knownCol ? rule.column : "__custom__"}
                            disabled={disabled}
                            onChange={(e) => {
                              if (e.target.value === "__custom__") {
                                updateRule(idx, { column: "" });
                              } else {
                                updateRule(idx, { column: e.target.value });
                              }
                            }}
                            className="w-full text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] px-2 py-2 text-[#4E0401] dark:text-[#FEFBF3]"
                          >
                            <option value="*">* (Any Column)</option>
                            {columns.map((c) => (
                              <option key={c} value={c}>
                                {c}
                              </option>
                            ))}
                            {!knownCol && rule.column && (
                              <option value="__custom__">{rule.column} (custom)</option>
                            )}
                          </select>
                        ) : (
                          <input
                            type="text"
                            aria-label={`Rule ${idx + 1} column`}
                            value={rule.column}
                            disabled={disabled}
                            placeholder="Column"
                            onChange={(e) => updateRule(idx, { column: e.target.value })}
                            className="w-full text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] px-2 py-2 text-[#4E0401] dark:text-[#FEFBF3]"
                          />
                        )}
                      </div>

                      <div className="sm:col-span-3">
                        <select
                          aria-label={`Rule ${idx + 1} operator`}
                          value={rule.operator}
                          disabled={disabled}
                          onChange={(e) =>
                            updateRule(idx, { operator: e.target.value as RuleOperator })
                          }
                          className="w-full text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] px-2 py-2 text-[#4E0401] dark:text-[#FEFBF3]"
                        >
                          {OPERATORS.map((op) => (
                            <option key={op.value} value={op.value}>
                              {op.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="sm:col-span-3">
                        {showValue ? (
                          <input
                            type="text"
                            aria-label={`Rule ${idx + 1} value`}
                            value={rule.value ?? ""}
                            disabled={disabled}
                            placeholder="Value (e.g. 10000)"
                            onChange={(e) => updateRule(idx, { value: e.target.value })}
                            className="w-full text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] px-2 py-2 text-[#4E0401] dark:text-[#FEFBF3]"
                          />
                        ) : (
                          <div className="text-[11px] text-[#4E0401]/45 dark:text-[#FEFBF3]/45 px-2 py-2 italic">
                            No value needed
                          </div>
                        )}
                      </div>

                      <div className="sm:col-span-2">
                        <select
                          aria-label={`Rule ${idx + 1} severity`}
                          value={rule.severity}
                          disabled={disabled}
                          onChange={(e) =>
                            updateRule(idx, { severity: e.target.value as Severity })
                          }
                          className="w-full text-xs rounded border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 bg-white dark:bg-[#260403] px-2 py-2 text-[#4E0401] dark:text-[#FEFBF3]"
                        >
                          <option value="high">High</option>
                          <option value="medium">Medium</option>
                          <option value="low">Low</option>
                        </select>
                      </div>

                      <div className="sm:col-span-1 flex justify-end">
                        <button
                          type="button"
                          disabled={disabled}
                          onClick={() => removeRule(idx)}
                          aria-label={`Remove rule ${idx + 1}`}
                          className="p-1.5 rounded text-[#4E0401]/45 dark:text-[#FEFBF3]/45 hover:text-[#4E0401] dark:hover:text-[#E88C2B] transition-colors disabled:opacity-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <button
              type="button"
              disabled={disabled}
              onClick={addRule}
              className="inline-flex items-center gap-1.5 text-xs font-semibold px-4 py-2 rounded-sm bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3] disabled:opacity-50 transition-colors shadow-sm"
            >
              <Plus className="h-4 w-4" />
              Add Rule
            </button>
          </div>

          {/* RIGHT COLUMN */}
          <div className="lg:col-span-5 flex justify-center">
            <IsometricAuditIllustration ruleCount={rules.length} />
          </div>
        </div>
      </div>
    </section>
  );
}
