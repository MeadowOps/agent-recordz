/**
 * types.ts — Shared TypeScript types mirroring the trace.json schema.
 * Keep in sync with packages/sdk-python/agentrecordz/schema.py
 */

export type StepType =
  | "navigation"
  | "click"
  | "fill"
  | "press"
  | "scroll"
  | "select"
  | "hover"
  | "thought"
  | "tool_call"
  | "error"
  | "custom";

export type RunStatus = "running" | "success" | "error" | "cancelled";
export type AgentFramework =
  | "playwright"
  | "browser_use"
  | "langchain"
  | "langgraph"
  | "custom";

export interface CursorPosition {
  x: number;
  y: number;
}

export interface Viewport {
  width: number;
  height: number;
}

export interface VisualCapture {
  screenshot_file?: string | null;
  viewport: Viewport;
  cursor?: CursorPosition | null;
}

export interface ActionData {
  name: string;
  url?: string | null;
  selector?: string | null;
  text?: string | null;
  key?: string | null;
  coordinates?: CursorPosition | null;
  [key: string]: unknown;
}

export interface ToolCall {
  tool_name: string;
  arguments: Record<string, unknown>;
  result?: unknown;
  error?: string | null;
}

export interface TraceStep {
  step_index: number;
  timestamp_ms: number;
  type: StepType;
  thought?: string | null;
  action?: ActionData | null;
  tool_call?: ToolCall | null;
  visual?: VisualCapture | null;
  metadata?: Record<string, unknown> | null;
}

export interface TraceRun {
  version: string;
  run_id: string;
  task_name: string;
  framework: AgentFramework;
  status: RunStatus;
  started_at: string;
  ended_at?: string | null;
  duration_ms?: number | null;
  tags: string[];
  steps: TraceStep[];
  error_message?: string | null;
}
