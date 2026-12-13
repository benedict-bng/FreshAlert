import { useState } from "react";
import { api } from "../api.js";
import { formatDate, ksh } from "../utils.js";

export default function StockBatchEditForm({ batch, onSaved, onCancel }) {
  const [costPerUnit, setCostPerUnit] = useState(batch.cost_per_unit);
  const [sellingPrice, setSellingPrice] = useState(batch.selling_price);
  const [expiryDate, setExpiryDate] = useState(batch.expiry_date);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    setError("");

    if (
      Number(sellingPrice) < Number(costPerUnit) &&
      !window.confirm("Selling price is below cost. Save anyway?")
    ) {
      return;
    }

    setSaving(true);
    try {
      const saved = await api.patch(`/batches/${batch.id}/`, {
        cost_per_unit: costPerUnit,
        selling_price: sellingPrice,
        expiry_date: expiryDate,
      });
      onSaved(saved);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={submit}>
      <div className="batch-summary">
        <strong>{batch.product_name}</strong> <span className="muted">({batch.batch_number})</span>
        <div className="muted small">
          Current cost {ksh(batch.cost_per_unit)} &middot; selling price {ksh(batch.selling_price)} &middot; expires {formatDate(batch.expiry_date)}
        </div>
      </div>

      <label className="field">
        <span>Cost per unit (KSh)</span>
        <input
          type="number"
          min="0"
          step="0.01"
          value={costPerUnit}
          onChange={(event) => setCostPerUnit(event.target.value)}
          required
        />
      </label>

      <label className="field">
        <span>Selling price (KSh)</span>
        <input
          type="number"
          min="0"
          step="0.01"
          value={sellingPrice}
          onChange={(event) => setSellingPrice(event.target.value)}
          required
        />
      </label>

      <label className="field">
        <span>Expiry date</span>
        <input
          type="date"
          min={batch.date_received}
          value={expiryDate}
          onChange={(event) => setExpiryDate(event.target.value)}
          required
        />
      </label>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="form-actions">
        <button type="button" className="btn btn-ghost" onClick={onCancel}>
          Cancel
        </button>
        <button className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : "Save changes"}
        </button>
      </div>
    </form>
  );
}
