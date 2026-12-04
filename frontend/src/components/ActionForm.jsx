import { useState } from "react";
import { api } from "../api.js";
import { ksh } from "../utils.js";

const ACTIONS = [
  { value: "discounted", label: "Discounted", hint: "Lower the selling price to move the stock." },
  { value: "sold", label: "Sold", hint: "Units sold before expiry." },
  { value: "removed", label: "Removed", hint: "Taken off the shelf (counts as waste)." },
  { value: "disposed", label: "Disposed", hint: "Thrown away (counts as waste)." },
  { value: "donated", label: "Donated", hint: "Donated where appropriate and safe to do so." },
];

export default function ActionForm({ batch, onDone, onCancel }) {
  const [type, setType] = useState(batch.status === "expired" ? "disposed" : "discounted");
  const [quantity, setQuantity] = useState(batch.quantity_remaining);
  const [newPrice, setNewPrice] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const isDiscount = type === "discounted";
  const hint = ACTIONS.find((a) => a.value === type)?.hint;

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload = { batch: batch.id, action_type: type, notes };
      if (isDiscount) payload.new_price = newPrice;
      else payload.quantity = Number(quantity);
      const saved = await api.post("/actions/", payload);
      onDone(saved);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="action-form" onSubmit={submit}>
      <div className="batch-summary">
        <strong>{batch.product_name}</strong> <span className="muted">({batch.batch_number})</span>
        <div className="muted small">
          {batch.quantity_remaining} left &middot; current price {ksh(batch.selling_price)} &middot; cost {ksh(batch.cost_per_unit)}
        </div>
      </div>

      <label className="field">
        <span>Action</span>
        <select value={type} onChange={(e) => setType(e.target.value)}>
          {ACTIONS.map((a) => (
            <option key={a.value} value={a.value}>
              {a.label}
            </option>
          ))}
        </select>
        <small className="muted">{hint}</small>
      </label>

      {isDiscount ? (
        <label className="field">
          <span>New selling price (KSh)</span>
          <input type="number" min="0.01" step="0.01" max={Number(batch.selling_price) - 0.01} value={newPrice} onChange={(e) => setNewPrice(e.target.value)} required autoFocus />
        </label>
      ) : (
        <label className="field">
          <span>Quantity</span>
          <input type="number" min="1" max={batch.quantity_remaining} step="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} required />
        </label>
      )}

      <label className="field">
        <span>Notes (optional)</span>
        <input value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={255} />
      </label>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="form-actions">
        {onCancel && (
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancel
          </button>
        )}
        <button className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : "Record action"}
        </button>
      </div>
    </form>
  );
}
