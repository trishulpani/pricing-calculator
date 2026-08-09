import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { DiscountType, DocumentDetail, LineItemInput } from "../types";

interface EditableLine {
  key: string;
  description: string;
  quantity: string;
  unit_price: string;
  discount_type: DiscountType;
  discount_value: string;
  tax_percent: string;
}

function emptyLine(): EditableLine {
  return {
    key: crypto.randomUUID(),
    description: "",
    quantity: "1",
    unit_price: "0.00",
    discount_type: "none",
    discount_value: "",
    tax_percent: "",
  };
}

function toPayloadLines(lines: EditableLine[]): LineItemInput[] {
  return lines.map((l) => ({
    description: l.description.trim(),
    quantity: Number(l.quantity),
    unit_price: l.unit_price,
    discount_type: l.discount_type,
    discount_value:
      l.discount_type === "none" || !l.discount_value ? null : l.discount_value,
    tax_percent: l.tax_percent ? l.tax_percent : null,
  }));
}

export function DocumentEditorPage() {
  const { id } = useParams();
  const isNew = !id || id === "new";
  const navigate = useNavigate();

  const [title, setTitle] = useState("");
  const [customer, setCustomer] = useState("");
  const [issueDate, setIssueDate] = useState(
    () => new Date().toISOString().slice(0, 10)
  );
  const [status, setStatus] = useState<"draft" | "finalized">("draft");
  const [lines, setLines] = useState<EditableLine[]>([emptyLine()]);
  const [doc, setDoc] = useState<DocumentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(!isNew);

  const readOnly = status === "finalized";

  useEffect(() => {
    if (isNew) return;
    void (async () => {
      try {
        const data = await api<DocumentDetail>(`/api/documents/${id}`);
        setDoc(data);
        setTitle(data.title);
        setCustomer(data.customer);
        setIssueDate(data.issue_date);
        setStatus(data.status);
        setLines(
          data.lines.length
            ? data.lines.map((l) => ({
                key: String(l.id),
                description: l.description,
                quantity: String(l.quantity),
                unit_price: l.unit_price,
                discount_type: l.discount_type,
                discount_value: l.discount_value ?? "",
                tax_percent: l.tax_percent ?? "",
              }))
            : [emptyLine()]
        );
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Failed to load document");
      } finally {
        setLoading(false);
      }
    })();
  }, [id, isNew]);

  function updateLine(key: string, patch: Partial<EditableLine>) {
    setLines((prev) => prev.map((l) => (l.key === key ? { ...l, ...patch } : l)));
  }

  async function save(e?: FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError(null);
    const body = {
      title: title.trim(),
      customer: customer.trim(),
      issue_date: issueDate,
      lines: toPayloadLines(lines),
    };
    try {
      if (isNew) {
        const created = await api<DocumentDetail>("/api/documents", {
          method: "POST",
          body: JSON.stringify(body),
        });
        navigate(`/documents/${created.id}`, { replace: true });
      } else {
        const updated = await api<DocumentDetail>(`/api/documents/${id}`, {
          method: "PATCH",
          body: JSON.stringify(body),
        });
        setDoc(updated);
        setStatus(updated.status);
      }
    } catch (err) {
      setError(formatError(err));
    } finally {
      setBusy(false);
    }
  }

  async function finalize() {
    if (!id || isNew) return;
    if (!confirm("Finalize this document? It will become read-only.")) return;
    setBusy(true);
    setError(null);
    const body = {
      title: title.trim(),
      customer: customer.trim(),
      issue_date: issueDate,
      lines: toPayloadLines(lines),
    };
    try {
      await api<DocumentDetail>(`/api/documents/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      const finalized = await api<DocumentDetail>(`/api/documents/${id}/finalize`, {
        method: "POST",
      });
      setDoc(finalized);
      setStatus("finalized");
    } catch (err) {
      setError(formatError(err));
    } finally {
      setBusy(false);
    }
  }

  if (loading) return <p className="muted">Loading…</p>;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>{isNew ? "New document" : title || "Document"}</h1>
          <p className="muted">
            Totals are computed on the server.{" "}
            {readOnly ? "This document is finalized and read-only." : "Edit freely while draft."}
          </p>
        </div>
        <div className="header-actions">
          {!isNew && (
            <Link className="btn ghost" to={`/documents/${id}/print`}>
              Printable view
            </Link>
          )}
          {!readOnly && (
            <button type="button" className="btn primary" disabled={busy} onClick={() => void save()}>
              {busy ? "Saving…" : "Save"}
            </button>
          )}
          {!isNew && !readOnly && (
            <button type="button" className="btn accent" disabled={busy} onClick={() => void finalize()}>
              Finalize
            </button>
          )}
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <form className="stack" onSubmit={(e) => void save(e)}>
        <div className="form-grid">
          <label>
            Title
            <input
              required
              disabled={readOnly}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </label>
          <label>
            Customer
            <input
              required
              disabled={readOnly}
              value={customer}
              onChange={(e) => setCustomer(e.target.value)}
            />
          </label>
          <label>
            Issue date
            <input
              type="date"
              required
              disabled={readOnly}
              value={issueDate}
              onChange={(e) => setIssueDate(e.target.value)}
            />
          </label>
          <label>
            Status
            <input disabled value={status} />
          </label>
        </div>

        <div className="section-head">
          <h2>Line items</h2>
          {!readOnly && (
            <button
              type="button"
              className="btn ghost"
              onClick={() => setLines((prev) => [...prev, emptyLine()])}
            >
              Add line
            </button>
          )}
        </div>

        <div className="lines-table-wrap">
          <table className="data-table lines">
            <thead>
              <tr>
                <th>Description</th>
                <th>Qty</th>
                <th>Unit price</th>
                <th>Discount type</th>
                <th>Discount value</th>
                <th>Tax %</th>
                {!readOnly && <th></th>}
              </tr>
            </thead>
            <tbody>
              {lines.map((line) => (
                <tr key={line.key}>
                  <td>
                    <input
                      disabled={readOnly}
                      required
                      value={line.description}
                      onChange={(e) => updateLine(line.key, { description: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      disabled={readOnly}
                      required
                      inputMode="numeric"
                      value={line.quantity}
                      onChange={(e) => updateLine(line.key, { quantity: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      disabled={readOnly}
                      required
                      value={line.unit_price}
                      onChange={(e) => updateLine(line.key, { unit_price: e.target.value })}
                    />
                  </td>
                  <td>
                    <select
                      disabled={readOnly}
                      value={line.discount_type}
                      onChange={(e) =>
                        updateLine(line.key, {
                          discount_type: e.target.value as DiscountType,
                          discount_value:
                            e.target.value === "none" ? "" : line.discount_value,
                        })
                      }
                    >
                      <option value="none">None</option>
                      <option value="percent">Percent</option>
                      <option value="fixed">Fixed $</option>
                    </select>
                  </td>
                  <td>
                    <input
                      disabled={readOnly || line.discount_type === "none"}
                      placeholder={line.discount_type === "percent" ? "e.g. 10" : "e.g. 20.00"}
                      value={line.discount_value}
                      onChange={(e) => updateLine(line.key, { discount_value: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      disabled={readOnly}
                      placeholder="optional"
                      value={line.tax_percent}
                      onChange={(e) => updateLine(line.key, { tax_percent: e.target.value })}
                    />
                  </td>
                  {!readOnly && (
                    <td>
                      <button
                        type="button"
                        className="linkish danger"
                        onClick={() =>
                          setLines((prev) =>
                            prev.length === 1 ? prev : prev.filter((l) => l.key !== line.key)
                          )
                        }
                      >
                        Remove
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </form>

      {doc && (
        <div className="totals-panel">
          <h2>Server totals</h2>
          <div className="totals-grid">
            <div>
              <span>Subtotal</span>
              <strong className="mono">{doc.subtotal}</strong>
            </div>
            <div>
              <span>Total discount</span>
              <strong className="mono">{doc.total_discount}</strong>
            </div>
            <div>
              <span>Total tax</span>
              <strong className="mono">{doc.total_tax}</strong>
            </div>
            <div className="grand">
              <span>Grand total</span>
              <strong className="mono">{doc.grand_total}</strong>
            </div>
          </div>
          {doc.lines.length > 0 && (
            <table className="data-table compact">
              <thead>
                <tr>
                  <th>Line</th>
                  <th className="num">Subtotal</th>
                  <th className="num">Discount</th>
                  <th className="num">Tax</th>
                  <th className="num">Total</th>
                </tr>
              </thead>
              <tbody>
                {doc.lines.map((l) => (
                  <tr key={l.id}>
                    <td>{l.description}</td>
                    <td className="num mono">{l.subtotal}</td>
                    <td className="num mono">{l.discount_amount}</td>
                    <td className="num mono">{l.tax_amount}</td>
                    <td className="num mono">{l.line_total}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

function formatError(err: unknown): string {
  if (!(err instanceof ApiError)) return "Request failed";
  if (Array.isArray(err.detail)) {
    return err.detail
      .map((d) => {
        if (typeof d === "string") return d;
        if (d && typeof d === "object" && "msg" in d) {
          const loc = "loc" in d ? (d as { loc: unknown[] }).loc?.slice(-1)[0] : "";
          return `${loc ? `${loc}: ` : ""}${(d as { msg: string }).msg}`;
        }
        return JSON.stringify(d);
      })
      .join("; ");
  }
  return err.message;
}
