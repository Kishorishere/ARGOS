import { useCallback, useEffect, useRef, useState } from "react";
import type { JournalRecord } from "../types/record";

export interface NodeEvent {
  node: string;
  delta: Record<string, unknown> | null;
  round: number | null;
}

export type RunStatus = "idle" | "connecting" | "running" | "done" | "error";

export interface RunState {
  status: RunStatus;
  nodes: NodeEvent[];
  record: JournalRecord | null;
  journalPath: string | null;
  persisted: boolean;
  error: string | null;
}

const INITIAL: RunState = {
  status: "idle",
  nodes: [],
  record: null,
  journalPath: null,
  persisted: false,
  error: null,
};

/**
 * Consumes the backend SSE stream (`GET /api/runs/{id}/stream`).
 * The server replays history on connect, so a reconnect/refresh resumes
 * exactly where it left off — we reset local state on each (re)open.
 */
export function useRunStream(runId: string | null) {
  const [state, setState] = useState<RunState>(INITIAL);
  const [live, setLive] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!runId) return;
    setState({ ...INITIAL, status: "connecting" });
    const es = new EventSource(`/api/runs/${runId}/stream`);
    esRef.current = es;

    const onNode = (ev: MessageEvent) => {
      setLive(true);
      try {
        const data = JSON.parse(ev.data) as NodeEvent;
        setState((s) => ({ ...s, status: "running", nodes: [...s.nodes, data] }));
      } catch {
        /* malformed event — ignore */
      }
    };
    const onStarted = () => setState((s) => ({ ...s, status: "running" }));
    const onDone = (ev: MessageEvent) => {
      try {
        const data = JSON.parse(ev.data) as {
          record: JournalRecord;
          journal_path: string | null;
          persisted: boolean;
        };
        setState((s) => ({
          ...s,
          status: "done",
          record: data.record,
          journalPath: data.journal_path,
          persisted: data.persisted,
        }));
      } catch {
        setState((s) => ({ ...s, status: "done" }));
      }
      // Server has replayed everything and finished. If we don't close,
      // EventSource auto-reconnects on the server's graceful close and
      // we loop forever — see the backend log flooding /stream + /calibration.
      es.close();
      esRef.current = null;
      setLive(false);
    };
    const onError = (ev: MessageEvent) => {
      let message = "stream error";
      try {
        message = (JSON.parse(ev.data) as { message?: string }).message ?? message;
      } catch {
        /* keep default */
      }
      setState((s) => (s.status === "done" ? s : { ...s, status: "error", error: message }));
      // A done run already closed; for a real error stop retrying too —
      // the user can hit re-analyze to open a fresh run.
      es.close();
      esRef.current = null;
      setLive(false);
    };

    es.addEventListener("node", onNode as EventListener);
    es.addEventListener("started", onStarted as EventListener);
    es.addEventListener("done", onDone as EventListener);
    es.addEventListener("error", onError as EventListener);
    es.onopen = () => setLive(true);

    return () => {
      es.removeEventListener("node", onNode as EventListener);
      es.removeEventListener("started", onStarted as EventListener);
      es.removeEventListener("done", onDone as EventListener);
      es.removeEventListener("error", onError as EventListener);
      es.close();
      esRef.current = null;
      setLive(false);
    };
  }, [runId]);

  const close = useCallback(() => esRef.current?.close(), []);
  return { state, live, close };
}
