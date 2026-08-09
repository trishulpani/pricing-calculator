import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { DocumentDetail } from "../types";

export function PrintPage() {
  const { id } = useParams();
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const data = await api<DocumentDetail>(`/api/documents/${id}`);
        setDoc(data);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load");
      }
    })();
  }, [id]);

  if (error) return <div className="error-banner">{error}</div>;
  if (!doc) return <p className="muted">Loading…</p>;

  return (
    <div className="print-page">
      <div className="no-print print-toolbar">
        <Link to={`/documents/${doc.id}`}>← Back</Link>
        <button type="button" className="btn primary" onClick={() => window.print()}>
          Print
        </button>
      </div>
      <h1>{doc.title}</h1>
      <div className="print-meta">
        <div>Customer: {doc.customer}</div>
        <div>Issue date: {doc.issue_date}</div>
        <div>Status: {doc.status}</div>
      </div>
      <table className="data-table">
        <thead>
          <tr>
            <th>Description</th>
            <th className="num">Qty</th>
            <th className="num">Unit price</th>
            <th className="num">Discount</th>
            <th className="num">Tax</th>
            <th className="num">Line total</th>
          </tr>
        </thead>
        <tbody>
          {doc.lines.map((line) => (
            <tr key={line.id}>
              <td>{line.description}</td>
              <td className="num">{line.quantity}</td>
              <td className="num mono">{line.unit_price}</td>
              <td className="num mono">{line.discount_amount}</td>
              <td className="num mono">{line.tax_amount}</td>
              <td className="num mono">{line.line_total}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="print-totals">
        <div>
          <span>Subtotal</span>
          <span className="mono">{doc.subtotal}</span>
        </div>
        <div>
          <span>Total discount</span>
          <span className="mono">{doc.total_discount}</span>
        </div>
        <div>
          <span>Total tax</span>
          <span className="mono">{doc.total_tax}</span>
        </div>
        <div className="grand">
          <span>Grand total</span>
          <span className="mono">{doc.grand_total}</span>
        </div>
      </div>
    </div>
  );
}
