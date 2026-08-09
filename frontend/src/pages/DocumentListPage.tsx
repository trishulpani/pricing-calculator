import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { DocumentSummary } from "../types";

export function DocumentListPage() {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void (async () => {
      try {
        const data = await api<DocumentSummary[]>("/api/documents");
        setDocs(data);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load documents");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  async function onDuplicate(id: number) {
    try {
      const copy = await api<DocumentSummary>(`/api/documents/${id}/duplicate`, {
        method: "POST",
      });
      setDocs((prev) => [copy as DocumentSummary, ...prev]);
      // reload for accurate list shape
      const data = await api<DocumentSummary[]>("/api/documents");
      setDocs(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Duplicate failed");
    }
  }

  async function onDelete(id: number) {
    if (!confirm("Delete this draft document?")) return;
    try {
      await api(`/api/documents/${id}`, { method: "DELETE" });
      setDocs((prev) => prev.filter((d) => d.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Delete failed");
    }
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Documents</h1>
          <p className="muted">Create drafts, finalize when ready, and run reports.</p>
        </div>
        <Link className="btn primary" to="/documents/new">
          New document
        </Link>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {loading ? (
        <p className="muted">Loading…</p>
      ) : docs.length === 0 ? (
        <div className="empty-state">
          <p>No documents yet.</p>
          <Link className="btn primary" to="/documents/new">
            Create your first document
          </Link>
        </div>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Title</th>
              <th>Customer</th>
              <th>Issue date</th>
              <th>Status</th>
              <th className="num">Grand total</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {docs.map((doc) => (
              <tr key={doc.id}>
                <td>
                  <Link to={`/documents/${doc.id}`}>{doc.title}</Link>
                </td>
                <td>{doc.customer}</td>
                <td>{doc.issue_date}</td>
                <td>
                  <span className={`badge ${doc.status}`}>{doc.status}</span>
                </td>
                <td className="num mono">{doc.grand_total}</td>
                <td className="row-actions">
                  <Link to={`/documents/${doc.id}/print`}>Print</Link>
                  <button type="button" className="linkish" onClick={() => void onDuplicate(doc.id)}>
                    Duplicate
                  </button>
                  {doc.status === "draft" && (
                    <button type="button" className="linkish danger" onClick={() => void onDelete(doc.id)}>
                      Delete
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
