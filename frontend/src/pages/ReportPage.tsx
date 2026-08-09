import { FormEvent, useState } from "react";
import { api, ApiError } from "../api/client";
import type { ReportSummary } from "../types";

function today() {
  return new Date().toISOString().slice(0, 10);
}

function thirtyDaysAgo() {
  const d = new Date();
  d.setDate(d.getDate() - 30);
  return d.toISOString().slice(0, 10);
}

export function ReportPage() {
  const [from, setFrom] = useState(thirtyDaysAgo);
  const [to, setTo] = useState(today);
  const [report, setReport] = useState<ReportSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ from, to });
      const data = await api<ReportSummary>(`/api/reports/summary?${qs}`);
      setReport(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Report failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Summary report</h1>
          <p className="muted">
            Aggregates <strong>finalized</strong> documents by issue date range. Drafts are excluded.
          </p>
        </div>
      </div>

      <form className="report-form" onSubmit={(e) => void onSubmit(e)}>
        <label>
          From
          <input type="date" required value={from} onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label>
          To
          <input type="date" required value={to} onChange={(e) => setTo(e.target.value)} />
        </label>
        <button className="btn primary" type="submit" disabled={busy}>
          {busy ? "Loading…" : "Run report"}
        </button>
      </form>

      {error && <div className="error-banner">{error}</div>}

      {report && (
        <div className="kpi-grid">
          <div className="kpi">
            <span>Documents</span>
            <strong>{report.document_count}</strong>
          </div>
          <div className="kpi">
            <span>Sum of grand totals</span>
            <strong className="mono">{report.sum_grand_total}</strong>
          </div>
          <div className="kpi">
            <span>Sum of total tax</span>
            <strong className="mono">{report.sum_total_tax}</strong>
          </div>
          <div className="kpi">
            <span>Sum of total discount</span>
            <strong className="mono">{report.sum_total_discount}</strong>
          </div>
        </div>
      )}
    </div>
  );
}
