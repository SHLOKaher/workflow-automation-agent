import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiRequestError,
  clearRunHistory,
  deleteRunById,
  fetchHealth,
  fetchRunDetail,
  fetchRunHistory,
  fetchSamples,
  loadSampleDataset,
  startAgentRun,
  uploadSpreadsheet,
} from "./api";
import { AgentTracePanel } from "./components/AgentTracePanel";
import { FileUploadStep } from "./components/FileUploadStep";
import { Header } from "./components/Header";
import { HeroBanner } from "./components/HeroBanner";
import { ResultsDashboard } from "./components/ResultsDashboard";
import { RuleBuilderStep } from "./components/RuleBuilderStep";
import { RunHistoryPage } from "./components/RunHistoryPage";
import { ToastContainer } from "./components/ToastContainer";
import type {
  HealthResponse,
  RuleDefinition,
  RunDetailResponse,
  RunSummaryItem,
  SampleDatasetInfo,
  ToastMessage,
  ToolTraceItem,
  UploadPreviewResponse,
} from "./types";

export function App() {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("sheetpulse-theme");
    if (saved === "light" || saved === "dark") return saved;
    return "light";
  });

  const [activeTab, setActiveTab] = useState<"workspace" | "history">("workspace");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [samples, setSamples] = useState<SampleDatasetInfo[]>([]);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const [upload, setUpload] = useState<UploadPreviewResponse | null>(null);
  const [lastUploadedFile, setLastUploadedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [rules, setRules] = useState<RuleDefinition[]>([]);

  const [demoMode, setDemoMode] = useState(true);
  const [isRunning, setIsRunning] = useState(false);
  const [progressText, setProgressText] = useState("");
  const [activeToolName, setActiveToolName] = useState<string | null>(null);
  const [trace, setTrace] = useState<ToolTraceItem[]>([]);
  const [runError, setRunError] = useState<string | null>(null);
  const [currentRun, setCurrentRun] = useState<RunDetailResponse | null>(null);

  const [history, setHistory] = useState<RunSummaryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") root.classList.add("dark");
    else root.classList.remove("dark");
    localStorage.setItem("sheetpulse-theme", theme);
  }, [theme]);

  const addToast = useCallback((toast: Omit<ToastMessage, "id">) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { ...toast, id }]);
    if (toast.type !== "error") {
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 4500);
    }
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const items = await fetchRunHistory();
      setHistory(items);
    } catch {
      // Non-blocking
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setHealth(h);
        setDemoMode(h.demo_mode_default);
      })
      .catch(() => {
        addToast({
          type: "warning",
          title: "Backend unreachable",
          message: "Could not reach the FastAPI server on /api/health. Ensure uvicorn is running.",
        });
      });

    fetchSamples()
      .then(setSamples)
      .catch(() => {});

    refreshHistory();
  }, [addToast, refreshHistory]);

  useEffect(() => {
    return () => {
      eventSourceRef.current?.close();
    };
  }, []);

  const handleFileSelected = async (file: File, sheetName?: string) => {
    setLastUploadedFile(file);
    setIsUploading(true);
    setUploadError(null);
    setCurrentRun(null);
    setTrace([]);
    setRunError(null);
    setProgressText("");

    try {
      const res = await uploadSpreadsheet(file, sheetName);
      setUpload(res);
      setRules(res.suggested_rules || []);
      addToast({
        type: "success",
        title: "Spreadsheet loaded",
        message: `${res.filename} (${res.total_rows} rows, ${res.columns.length} columns)`,
      });
    } catch (err) {
      const msg =
        err instanceof ApiRequestError
          ? err.message
          : "Failed to upload and parse spreadsheet.";
      const code = err instanceof ApiRequestError ? err.code : "UPLOAD_FAILED";
      setUploadError(msg);
      addToast({
        type: "error",
        title: "Upload failed",
        message: msg,
        code,
        onRetry: () => handleFileSelected(file, sheetName),
      });
    } finally {
      setIsUploading(false);
    }
  };

  const handleLoadSample = async (filename: string) => {
    setIsUploading(true);
    setUploadError(null);
    setLastUploadedFile(null);
    setCurrentRun(null);
    setTrace([]);
    setRunError(null);
    setProgressText("");

    try {
      const res = await loadSampleDataset(filename);
      setUpload(res);
      setRules(res.suggested_rules || []);
      addToast({
        type: "success",
        title: "Sample dataset ready",
        message: `Loaded ${res.filename} with ${res.suggested_rules.length} suggested rules.`,
      });
    } catch (err) {
      const msg = err instanceof ApiRequestError ? err.message : "Could not load sample file.";
      setUploadError(msg);
      addToast({
        type: "error",
        title: "Sample load failed",
        message: msg,
        onRetry: () => handleLoadSample(filename),
      });
    } finally {
      setIsUploading(false);
    }
  };

  const handleSheetChange = async (sheetName: string) => {
    if (lastUploadedFile) {
      await handleFileSelected(lastUploadedFile, sheetName);
    }
  };

  const handleRunAgent = async () => {
    if (!upload) return;
    eventSourceRef.current?.close();

    setIsRunning(true);
    setRunError(null);
    setCurrentRun(null);
    setTrace([]);
    setActiveToolName(null);
    setProgressText("Initializing workflow agent...");

    try {
      const started = await startAgentRun({
        file_id: upload.file_id,
        rules,
        sheet_name: upload.active_sheet,
        demo_mode: demoMode,
      });

      const es = new EventSource(`/api/runs/${encodeURIComponent(started.run_id)}/stream`);
      eventSourceRef.current = es;

      es.addEventListener("run_started", (evt) => {
        const data = JSON.parse((evt as MessageEvent).data);
        setProgressText(`Started audit for ${data.filename} (${data.mode} mode)...`);
      });

      es.addEventListener("agent_status", (evt) => {
        const data = JSON.parse((evt as MessageEvent).data);
        setProgressText(data.message);
      });

      es.addEventListener("agent_thinking", (evt) => {
        const data = JSON.parse((evt as MessageEvent).data);
        setProgressText(`Agent reasoning (iteration ${data.iteration}/${data.max_iterations})...`);
      });

      es.addEventListener("tool_start", (evt) => {
        const data = JSON.parse((evt as MessageEvent).data);
        setActiveToolName(data.tool_name);
        setProgressText(`Executing tool ${data.tool_name}()...`);
      });

      es.addEventListener("tool_end", (evt) => {
        const item = JSON.parse((evt as MessageEvent).data) as ToolTraceItem;
        setActiveToolName(null);
        setTrace((prev) => {
          const exists = prev.some((t) => t.step === item.step);
          return exists ? prev : [...prev, item];
        });
      });

      es.addEventListener("run_completed", (evt) => {
        const detail = JSON.parse((evt as MessageEvent).data) as RunDetailResponse;
        es.close();
        setIsRunning(false);
        setActiveToolName(null);
        setProgressText("Audit complete — StatusReport validated.");
        setTrace(detail.trace);
        setCurrentRun(detail);
        refreshHistory();
        addToast({
          type: "success",
          title: "Audit complete",
          message: `Overall status: ${detail.report?.overall_status.toUpperCase()} (${detail.report?.exceptions_count ?? 0} exceptions)`,
        });
        setTimeout(() => {
          document.getElementById("step-results")?.scrollIntoView({ behavior: "smooth" });
        }, 120);
      });

      es.addEventListener("run_error", (evt) => {
        const err = JSON.parse((evt as MessageEvent).data);
        es.close();
        setIsRunning(false);
        setActiveToolName(null);
        setProgressText("");
        setRunError(err.message || "Agent execution failed.");
        refreshHistory();
        addToast({
          type: "error",
          title: "Agent execution failed",
          message: err.message || "An error occurred during execution.",
          code: err.code,
          onRetry: handleRunAgent,
        });
      });

      es.onerror = async () => {
        es.close();
        try {
          const detail = await fetchRunDetail(started.run_id);
          if (detail.status === "completed") {
            setIsRunning(false);
            setTrace(detail.trace);
            setCurrentRun(detail);
            setProgressText("Audit complete — StatusReport validated.");
            refreshHistory();
          } else if (detail.status === "failed") {
            setIsRunning(false);
            const msg = detail.error?.message || "Agent run failed.";
            setRunError(msg);
            addToast({
              type: "error",
              title: "Agent execution failed",
              message: msg,
              code: detail.error?.code,
              onRetry: handleRunAgent,
            });
          }
        } catch {
          setIsRunning(false);
          setRunError("Lost connection while streaming agent progress.");
        }
      };
    } catch (err) {
      setIsRunning(false);
      const msg = err instanceof ApiRequestError ? err.message : "Failed to start agent run.";
      const code = err instanceof ApiRequestError ? err.code : "RUN_START_ERROR";
      setRunError(msg);
      addToast({
        type: "error",
        title: "Could not start run",
        message: msg,
        code,
        onRetry: handleRunAgent,
      });
    }
  };

  const handleClearHistory = async () => {
    try {
      await clearRunHistory();
      setHistory([]);
      addToast({
        type: "success",
        title: "History cleared",
        message: "All recorded audit runs were removed.",
      });
    } catch (err) {
      const msg = err instanceof ApiRequestError ? err.message : "Failed to clear run history.";
      addToast({ type: "error", title: "Clear failed", message: msg });
    }
  };

  const handleDeleteRun = async (runId: string) => {
    try {
      await deleteRunById(runId);
      setHistory((prev) => prev.filter((r) => r.run_id !== runId));
      if (currentRun?.run_id === runId) {
        setCurrentRun(null);
      }
      addToast({
        type: "info",
        title: "Run deleted",
        message: `Removed run ${runId}.`,
      });
    } catch (err) {
      const msg = err instanceof ApiRequestError ? err.message : "Failed to delete run.";
      addToast({ type: "error", title: "Delete failed", message: msg });
    }
  };

  const handleInspectHistoryRun = async (runId: string) => {
    try {
      const detail = await fetchRunDetail(runId);
      setCurrentRun(detail);
      setTrace(detail.trace);
      setRunError(detail.error?.message || null);
      setProgressText(
        detail.status === "completed"
          ? `Viewing historical run ${detail.run_id}`
          : `Run ${detail.run_id} (${detail.status})`
      );
      setActiveTab("workspace");
      setTimeout(() => {
        document.getElementById("step-results")?.scrollIntoView({ behavior: "smooth" });
      }, 100);
    } catch (err) {
      const msg = err instanceof ApiRequestError ? err.message : "Failed to load run details.";
      addToast({ type: "error", title: "Load failed", message: msg });
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#FEFBF3] dark:bg-[#1A0302] text-[#4E0401] dark:text-[#FEFBF3] transition-colors">
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />

      <Header
        activeTab={activeTab}
        onTabChange={setActiveTab}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
        health={health}
        historyCount={history.length}
      />

      <main className="flex-1">
        {activeTab === "history" ? (
          <RunHistoryPage
            runs={history}
            loading={historyLoading}
            onRefresh={refreshHistory}
            onClearHistory={handleClearHistory}
            onDeleteRun={handleDeleteRun}
            onSelectRun={handleInspectHistoryRun}
          />
        ) : (
          <>
            <HeroBanner
              onGetStarted={() =>
                document.getElementById("step-upload")?.scrollIntoView({ behavior: "smooth" })
              }
            />

            <FileUploadStep
              upload={upload}
              samples={samples}
              isUploading={isUploading}
              uploadError={uploadError}
              onFileSelected={handleFileSelected}
              onLoadSample={handleLoadSample}
              onSheetChange={handleSheetChange}
            />

            <RuleBuilderStep
              columns={upload?.columns ?? []}
              rules={rules}
              suggestedRules={upload?.suggested_rules ?? []}
              onChangeRules={setRules}
              disabled={isRunning}
            />

            <AgentTracePanel
              canRun={!!upload && !isUploading}
              isRunning={isRunning}
              demoMode={demoMode}
              geminiConfigured={health?.gemini_configured ?? false}
              onToggleDemoMode={setDemoMode}
              onRunAgent={handleRunAgent}
              progressText={progressText}
              trace={trace}
              activeToolName={activeToolName}
              runError={runError}
            />

            {currentRun && currentRun.report && <ResultsDashboard run={currentRun} />}
          </>
        )}
      </main>
    </div>
  );
}

export default App;
