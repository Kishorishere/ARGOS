/* "Preview delivery (dry run)" — asks the server to compose exactly what
   Telegram/email would receive, without sending or storing anything. */
import { useState } from "react";
import { api, errorText } from "../lib/api";
import { BTN } from "../lib/desk";
import type { AlertRunResponse } from "../types/brief";
import Modal from "./Modal";

export default function DryRunPreview({ label = "preview delivery (dry run)" }: { label?: string }) {
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<AlertRunResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function run() {
    setBusy(true);
    setErr(null);
    try {
      setRes(await api.alertsDryRun());
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className={`${BTN} min-w-[210px]`} onClick={run} disabled={busy}>
        {busy ? "composing…" : label}
      </button>
      {err && <span className="ml-2 text-[11px] text-bear">{err}</span>}
      {res && (
        <Modal title="delivery preview · dry run (nothing sent or stored)" onClose={() => setRes(null)} width="max-w-2xl">
          {res.ran ? (
            <>
              <div className="mb-2 text-[11px] text-dim tabular-nums">
                session {res.session_date} · {res.n_alerts} alerts · {res.n_new} new since last delivery
              </div>
              <pre className="max-h-[60vh] overflow-auto whitespace-pre-wrap border border-hairline bg-panel-2 p-3 text-[12px] leading-relaxed text-ink">
                {res.message}
              </pre>
            </>
          ) : (
            <div className="text-[12px] text-dim">Nothing to run: {res.reason}</div>
          )}
        </Modal>
      )}
    </>
  );
}
