"use client";

/**
 * v/[runId]/page.tsx — Dual-pane Loom-style replay viewer.
 *
 * The trace and screenshots are loaded from /api/runs/<runId>/.
 *
 * The left pane hosts <ReplayPlayer /> and the right pane hosts
 * <ThoughtTimeline />. Both are kept in sync via shared `currentIndex` state.
 */

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import ReplayPlayer from "@/components/ReplayPlayer";
import ThoughtTimeline from "@/components/ThoughtTimeline";
import type { TraceRun } from "@/lib/types";
import { formatDuration, statusColor } from "@/lib/utils";

// ---------------------------------------------------------------------------
// Loading / error states
// ---------------------------------------------------------------------------

function LoadingScreen() {
  return (
    <div className="h-screen bg-al-bg flex items-center justify-center text-al-muted text-sm">
      <div className="text-center">
        <img src="/logo-dark.svg" alt="AgentRecordz" className="h-10 w-auto mx-auto mb-4 animate-pulse" />
        <p>Loading replay…</p>
      </div>
    </div>
  );
}

function ErrorScreen({ message }: { message: string }) {
  return (
    <div className="h-screen bg-al-bg flex items-center justify-center text-al-muted text-sm">
      <div className="text-center max-w-md">
        <div className="text-4xl mb-4">❌</div>
        <p className="text-al-error font-semibold mb-2">Failed to load replay</p>
        <p className="text-al-muted">{message}</p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Header component
// ---------------------------------------------------------------------------

function PlayerHeader({
  trace,
  runId,
}: {
  trace: TraceRun;
  runId: string;
}) {
  const handleDownload = () => {
    const blob = new Blob([JSON.stringify(trace, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}_trace.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusCls = statusColor(trace.status);

  return (
    <header className="flex items-center gap-3 px-4 py-2.5 bg-al-surface border-b border-al-border flex-shrink-0">
      {/* Logo */}
      <Link
        href="/"
        className="flex items-center flex-shrink-0 hover:opacity-80 transition-opacity"
      >
        <img src="/logo-dark.svg" alt="AgentRecordz" className="h-6 w-auto" />
      </Link>

      {/* Divider */}
      <span className="text-al-border text-lg">╱</span>

      {/* Task name */}
      <span className="font-semibold text-sm truncate max-w-xs" title={trace.task_name}>
        {trace.task_name}
      </span>

      {/* Run ID badge */}
      <span className="hidden sm:block text-xs text-al-muted font-mono truncate">
        {runId}
      </span>

      {/* Status */}
      <span className={`hidden sm:block text-xs font-semibold ${statusCls}`}>
        {trace.status}
      </span>

      {/* Duration */}
      {trace.duration_ms != null && (
        <span className="hidden sm:block text-xs text-al-muted">
          {formatDuration(trace.duration_ms)}
        </span>
      )}

      {/* Framework badge */}
      <span className="hidden md:block text-xs px-2 py-0.5 rounded bg-al-border text-al-muted">
        {trace.framework}
      </span>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Download JSON button */}
      <button
        onClick={handleDownload}
        className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-al-accent hover:bg-al-accent-dim text-white text-xs font-semibold transition-colors flex-shrink-0"
        title="Download Raw Trace (JSON)"
      >
        ⬇ <span className="hidden sm:inline">Download Raw Trace (JSON)</span>
      </button>
    </header>
  );
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------

export default function ReplayPage() {
  const params = useParams<{ runId: string }>();
  const runId = params?.runId ?? "";

  const [trace, setTrace] = useState<TraceRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [currentIndex, setCurrentIndex] = useState(0);

  const baseUrl = `/api/runs/${runId}`;

  // ── Fetch trace ──
  useEffect(() => {
    if (!runId) return;

    fetch(`/api/runs/${runId}/trace.json`)
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`);
        return res.json() as Promise<TraceRun>;
      })
      .then((data) => {
        setTrace(data);
        setCurrentIndex(0);
      })
      .catch((err) => {
        setError(err.message ?? "Unknown error");
      });
  }, [runId]);

  const handleStepChange = useCallback((index: number) => {
    setCurrentIndex(index);
  }, []);

  // ── Render ──
  if (error) return <ErrorScreen message={error} />;
  if (!trace) return <LoadingScreen />;

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-al-bg">
      {/* Header */}
      <PlayerHeader trace={trace} runId={runId} />

      {/* Dual-pane layout */}
      <main className="flex flex-col md:flex-row flex-1 overflow-hidden gap-px bg-al-border">
        {/* Left pane — visual player */}
        <div className="flex-[1.4] min-w-0 min-h-0 overflow-hidden bg-al-bg">
          <ReplayPlayer
            trace={trace}
            baseUrl={baseUrl}
            currentIndex={currentIndex}
            onStepChange={handleStepChange}
          />
        </div>

        {/* Right pane — thought timeline */}
        <div className="h-2/5 md:h-auto md:w-[340px] flex-shrink-0 overflow-hidden bg-al-bg">
          <ThoughtTimeline
            trace={trace}
            currentIndex={currentIndex}
            onStepChange={handleStepChange}
          />
        </div>
      </main>
    </div>
  );
}
