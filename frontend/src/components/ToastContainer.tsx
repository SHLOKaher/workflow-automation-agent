import { AlertCircle, CheckCircle2, Info, RefreshCw, TriangleAlert, X } from "lucide-react";
import type { ToastMessage } from "../types";

interface Props {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

export function ToastContainer({ toasts, onDismiss }: Props) {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed top-4 right-4 z-50 flex flex-col gap-2.5 w-full max-w-sm pointer-events-none px-4 sm:px-0"
    >
      {toasts.map((toast) => {
        const styles = {
          error:
            "border-[#4E0401] bg-[#4E0401] text-[#FEFBF3]",
          warning:
            "border-[#E88C2B] bg-[#FEFBF3] text-[#4E0401] dark:bg-[#260403] dark:text-[#FEFBF3]",
          success:
            "border-emerald-700 bg-[#FEFBF3] text-[#4E0401] dark:bg-[#260403] dark:text-[#FEFBF3]",
          info:
            "border-[#4E0401]/25 bg-[#FEFBF3] text-[#4E0401] dark:bg-[#260403] dark:text-[#FEFBF3]",
        }[toast.type];

        const Icon = {
          error: AlertCircle,
          warning: TriangleAlert,
          success: CheckCircle2,
          info: Info,
        }[toast.type];

        return (
          <div
            key={toast.id}
            role="alert"
            className={`pointer-events-auto rounded border p-3.5 shadow-lg transition-all ${styles}`}
          >
            <div className="flex items-start gap-2.5">
              <Icon className="h-5 w-5 shrink-0 mt-0.5 text-[#E88C2B]" />
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-semibold">{toast.title}</p>
                  {toast.code && (
                    <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-black/15">
                      {toast.code}
                    </span>
                  )}
                </div>
                <p className="text-xs mt-1 opacity-90 leading-relaxed">{toast.message}</p>
                {toast.onRetry && (
                  <button
                    type="button"
                    onClick={() => {
                      toast.onRetry?.();
                      onDismiss(toast.id);
                    }}
                    className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-sm bg-[#E88C2B] text-[#FEFBF3] hover:bg-[#d87e20]"
                  >
                    <RefreshCw className="h-3 w-3" />
                    Retry
                  </button>
                )}
              </div>
              <button
                type="button"
                aria-label="Dismiss notification"
                onClick={() => onDismiss(toast.id)}
                className="p-1 rounded opacity-70 hover:opacity-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
