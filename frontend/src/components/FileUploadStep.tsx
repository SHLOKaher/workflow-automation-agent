import { useRef, useState } from "react";
import {
  AlertTriangle,
  Database,
  FileSpreadsheet,
  FileUp,
  Layers,
  RefreshCw,
  Table2,
  UploadCloud,
} from "lucide-react";
import type { SampleDatasetInfo, UploadPreviewResponse } from "../types";

interface Props {
  upload: UploadPreviewResponse | null;
  samples: SampleDatasetInfo[];
  isUploading: boolean;
  uploadError: string | null;
  onFileSelected: (file: File, sheetName?: string) => void;
  onLoadSample: (filename: string) => void;
  onSheetChange: (sheetName: string) => void;
}

function AuditRingIllustration() {
  return (
    <div className="flex flex-col items-center justify-center py-6 px-4">
      <svg
        viewBox="0 0 320 220"
        className="w-full max-w-[300px] drop-shadow-sm"
        aria-hidden="true"
      >
        <polyline points="52,48 82,48 104,72" fill="none" stroke="#4E0401" strokeOpacity="0.35" strokeWidth="1.2" />
        <text x="16" y="44" fill="#4E0401" className="dark:fill-[#FEFBF3]" fontSize="10" fontWeight="700">CSV</text>
        <text x="16" y="57" fill="#E88C2B" fontSize="9" fontWeight="600">10MB MAX</text>

        <polyline points="268,54 238,54 218,76" fill="none" stroke="#4E0401" strokeOpacity="0.35" strokeWidth="1.2" />
        <text x="272" y="51" fill="#4E0401" className="dark:fill-[#FEFBF3]" fontSize="10" fontWeight="700">XLSX</text>
        <text x="272" y="64" fill="#E88C2B" fontSize="9" fontWeight="600">SHEETS</text>

        <polyline points="264,172 226,172 204,148" fill="none" stroke="#4E0401" strokeOpacity="0.35" strokeWidth="1.2" />
        <text x="268" y="169" fill="#4E0401" className="dark:fill-[#FEFBF3]" fontSize="10" fontWeight="700">SCHEMA</text>
        <text x="268" y="182" fill="#E88C2B" fontSize="9" fontWeight="600">TYPED</text>

        <ellipse cx="160" cy="126" rx="76" ry="44" fill="#4E0401" fillOpacity="0.08" />

        <path
          d="M 84 110 A 76 42 0 0 0 236 110 L 236 124 A 76 42 0 0 1 84 124 Z"
          fill="#4E0401"
        />
        <ellipse cx="160" cy="110" rx="76" ry="42" fill="#6E1410" />
        <path
          d="M 160 68 A 76 42 0 0 1 234 118 L 198 114 A 40 22 0 0 0 160 88 Z"
          fill="#E88C2B"
        />
        <path
          d="M 234 118 A 76 42 0 0 1 182 150 L 172 131 A 40 22 0 0 0 198 114 Z"
          fill="#F4DEC2"
        />
        <ellipse cx="160" cy="112" rx="40" ry="22" className="fill-[#FEFBF3] dark:fill-[#1A0302]" />
      </svg>
      <p className="text-xs text-[#4E0401]/60 dark:text-[#FEFBF3]/60 text-center mt-1">
        Upload a file or select a sample dataset to inspect columns &amp; rows here.
      </p>
    </div>
  );
}

export function FileUploadStep({
  upload,
  samples,
  isUploading,
  uploadError,
  onFileSelected,
  onLoadSample,
  onSheetChange,
}: Props) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [lastFile, setLastFile] = useState<File | null>(null);

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    setLastFile(file);
    onFileSelected(file);
  };

  return (
    <section
      id="step-upload"
      className="bg-[#FEFBF3] dark:bg-[#1A0302] border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/12"
    >
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-18">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          {/* LEFT COLUMN */}
          <div className="lg:col-span-6 order-2 lg:order-1">
            {isUploading ? (
              <div className="space-y-3 animate-pulse p-4 rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403]">
                <div className="h-7 bg-[#4E0401]/10 dark:bg-[#FEFBF3]/10 rounded w-1/2" />
                <div className="h-44 bg-[#4E0401]/10 dark:bg-[#FEFBF3]/10 rounded w-full" />
              </div>
            ) : !upload ? (
              <AuditRingIllustration />
            ) : (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5 rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403]">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <FileUp className="h-4 w-4 text-[#E88C2B]" />
                    <span className="font-semibold text-[#4E0401] dark:text-[#FEFBF3]">
                      {upload.filename}
                    </span>
                    <span className="px-2 py-0.5 rounded-sm bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/15 dark:border-[#FEFBF3]/20 text-[#4E0401] dark:text-[#FEFBF3] font-mono text-[11px]">
                      {upload.total_rows} rows × {upload.columns.length} cols
                    </span>
                  </div>

                  {upload.sheet_names.length > 1 && (
                    <div className="flex items-center gap-1.5">
                      <Layers className="h-3.5 w-3.5 text-[#E88C2B]" />
                      <select
                        id="sheet-select"
                        aria-label="Worksheet"
                        value={upload.active_sheet || upload.sheet_names[0]}
                        onChange={(e) => onSheetChange(e.target.value)}
                        className="text-xs rounded border border-[#4E0401]/20 dark:border-[#FEFBF3]/25 bg-[#FEFBF3] dark:bg-[#1A0302] px-2 py-1 text-[#4E0401] dark:text-[#FEFBF3]"
                      >
                        {upload.sheet_names.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>

                {upload.warnings.length > 0 && (
                  <div className="rounded border border-[#E88C2B]/45 bg-white dark:bg-[#260403] px-3.5 py-2 text-xs text-[#4E0401] dark:text-[#FEFBF3] space-y-1">
                    {upload.warnings.map((w, idx) => (
                      <p key={idx} className="flex items-center gap-2">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#E88C2B]" />
                        <span>{w}</span>
                      </p>
                    ))}
                  </div>
                )}

                <div className="rounded border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 bg-white dark:bg-[#260403] overflow-hidden shadow-sm">
                  <div className="px-3.5 py-2 bg-[#FEFBF3] dark:bg-[#2E0604] border-b border-[#4E0401]/10 dark:border-[#FEFBF3]/15 flex items-center justify-between text-xs text-[#4E0401]/80 dark:text-[#FEFBF3]/80">
                    <span className="flex items-center gap-1.5 font-semibold">
                      <Table2 className="h-3.5 w-3.5 text-[#E88C2B]" />
                      Preview ({upload.preview_rows.length} of {upload.total_rows} rows)
                    </span>
                  </div>
                  <div className="overflow-x-auto max-h-60">
                    <table className="w-full text-left text-xs border-collapse">
                      <thead className="sticky top-0 bg-white dark:bg-[#260403] text-[#4E0401] dark:text-[#FEFBF3] border-b border-[#4E0401]/12 dark:border-[#FEFBF3]/15">
                        <tr>
                          <th className="px-2.5 py-2 font-mono text-[10px] opacity-55 w-8">#</th>
                          {upload.columns.map((col) => (
                            <th key={col} className="px-2.5 py-2 font-semibold whitespace-nowrap">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#4E0401]/8 dark:divide-[#FEFBF3]/10">
                        {upload.preview_rows.map((row, rIdx) => (
                          <tr
                            key={rIdx}
                            className="hover:bg-[#FEFBF3] dark:hover:bg-[#2E0604] transition-colors"
                          >
                            <td className="px-2.5 py-1.5 font-mono text-[10px] opacity-50">
                              {rIdx + 1}
                            </td>
                            {upload.columns.map((col) => {
                              const val = row[col];
                              const isEmpty =
                                val === null || val === undefined || String(val).trim() === "";
                              return (
                                <td
                                  key={col}
                                  className={`px-2.5 py-1.5 whitespace-nowrap max-w-[160px] truncate ${
                                    isEmpty
                                      ? "bg-[#E88C2B]/12 text-[#A85A0A] dark:text-[#E88C2B] italic"
                                      : "text-[#4E0401]/85 dark:text-[#FEFBF3]/85"
                                  }`}
                                >
                                  {isEmpty ? "blank" : String(val)}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* RIGHT COLUMN */}
          <div className="lg:col-span-6 order-1 lg:order-2 space-y-5">
            <div className="space-y-2">
              <p className="text-xs font-bold tracking-[0.2em] uppercase text-[#E88C2B]">
                Step 01
              </p>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-wider uppercase text-[#4E0401] dark:text-[#FEFBF3]">
                Upload Spreadsheet
              </h2>
              <p className="text-sm text-[#4E0401]/70 dark:text-[#FEFBF3]/75 leading-relaxed max-w-lg">
                Ingest any <code className="font-mono">.csv</code> or{" "}
                <code className="font-mono">.xlsx</code> ledger, invoice sheet, or task tracker up
                to 10 MB. Columns, data types, and malformed lines are profiled automatically.
              </p>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                handleFiles(e.dataTransfer.files);
              }}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  inputRef.current?.click();
                }
              }}
              aria-label="Upload spreadsheet dropzone"
              className={`rounded border-2 border-dashed p-5 text-center cursor-pointer transition-all ${
                isDragging
                  ? "border-[#E88C2B] bg-white"
                  : "border-[#4E0401]/20 dark:border-[#FEFBF3]/20 hover:border-[#E88C2B] bg-white dark:bg-[#260403]"
              }`}
            >
              <input
                ref={inputRef}
                type="file"
                accept=".csv,.xlsx"
                className="hidden"
                onChange={(e) => handleFiles(e.target.files)}
              />
              <div className="flex flex-col items-center gap-2">
                <div className="h-10 w-10 rounded-sm bg-[#FEFBF3] dark:bg-[#1A0302] border border-[#4E0401]/12 dark:border-[#FEFBF3]/15 text-[#E88C2B] flex items-center justify-center">
                  {isUploading ? (
                    <RefreshCw className="h-5 w-5 animate-spin" />
                  ) : (
                    <UploadCloud className="h-5 w-5" />
                  )}
                </div>
                <p className="text-sm font-medium text-[#4E0401] dark:text-[#FEFBF3]">
                  {isUploading
                    ? "Profiling spreadsheet..."
                    : "Drop your spreadsheet here, or click to browse"}
                </p>
                <p className="text-xs text-[#4E0401]/55 dark:text-[#FEFBF3]/55">
                  CSV &amp; Excel (.xlsx) supported
                </p>
              </div>
            </div>

            {uploadError && !isUploading && (
              <div className="rounded border border-[#4E0401]/25 bg-white dark:bg-[#260403] p-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs text-[#4E0401] dark:text-[#FEFBF3]">
                  <AlertTriangle className="h-4 w-4 text-[#E88C2B] shrink-0" />
                  <span>{uploadError}</span>
                </div>
                {lastFile && (
                  <button
                    type="button"
                    onClick={() => onFileSelected(lastFile)}
                    className="inline-flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-sm bg-[#E88C2B] text-[#FEFBF3] hover:bg-[#d87e20]"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Retry
                  </button>
                )}
              </div>
            )}

            {samples.length > 0 && (
              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <span className="text-xs font-medium text-[#4E0401]/70 dark:text-[#FEFBF3]/70 flex items-center gap-1.5">
                  <Database className="h-3.5 w-3.5 text-[#E88C2B]" />
                  Try Sample:
                </span>
                {samples.map((s, idx) => (
                  <button
                    key={s.filename}
                    type="button"
                    disabled={isUploading}
                    onClick={() => onLoadSample(s.filename)}
                    className={`inline-flex items-center gap-1.5 text-xs font-semibold px-4 py-2 rounded-sm disabled:opacity-50 transition-colors ${
                      idx === 0
                        ? "bg-[#E88C2B] hover:bg-[#d87e20] text-[#FEFBF3] shadow-sm"
                        : "bg-white dark:bg-[#260403] border border-[#4E0401]/20 dark:border-[#FEFBF3]/25 text-[#4E0401] dark:text-[#FEFBF3] hover:border-[#E88C2B] hover:text-[#E88C2B]"
                    }`}
                  >
                    <FileSpreadsheet className="h-3.5 w-3.5" />
                    {s.filename}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
