import React from "react";
import { AlertTriangle, ArrowRight, X } from "lucide-react";

export interface AppNotification {
  id: string;
  tone: "warning" | "info" | "reroute";
  title: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

interface NotificationToastProps {
  notification: AppNotification | null;
  onDismiss: () => void;
}

export const NotificationToast: React.FC<NotificationToastProps> = ({
  notification,
  onDismiss,
}) => {
  if (!notification) return null;

  const toneStyle =
    notification.tone === "reroute"
      ? "border-blue-300 bg-blue-50 text-blue-950 dark:border-blue-700 dark:bg-blue-950/90 dark:text-blue-100"
      : notification.tone === "warning"
        ? "border-amber-300 bg-amber-50 text-amber-950 dark:border-amber-700 dark:bg-amber-950/90 dark:text-amber-100"
        : "border-slate-200 bg-white text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100";

  return (
    <div
      role="status"
      className={`absolute left-1/2 top-4 z-30 flex w-[92%] max-w-lg -translate-x-1/2 items-start gap-3 rounded-xl border p-3 shadow-lg ${toneStyle}`}
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="flex-1 text-xs">
        <div className="font-bold">{notification.title}</div>
        <p className="mt-0.5 opacity-90">{notification.message}</p>
        {notification.actionLabel && notification.onAction && (
          <button
            type="button"
            onClick={notification.onAction}
            className="mt-2 inline-flex items-center gap-1 rounded-md bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-700"
          >
            {notification.actionLabel}
            <ArrowRight className="h-3 w-3" />
          </button>
        )}
      </div>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="rounded p-0.5 opacity-70 hover:opacity-100"
      >
        <X className="h-4 w-4" />
      </button>
    </div>
  );
};
