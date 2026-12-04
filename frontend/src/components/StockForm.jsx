import { useState } from "react";
import { api } from "../api.js";
import { todayISO } from "../utils.js";

const EMPTY = {
  product_name: "",
  category: "",
  batch_number: "",
  quantity_received: "",
  cost_per_unit: "",
  selling_price: "",
  date_received: todayISO(),
  expiry_date: "",
};

export default function StockForm({ categories, products, onSaved }) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const set = (field) => (e) => setForm((f) => ({ ...f, [field]: e.target.value }));

  // If the typed name matches an existing product, reuse it and lock its category.
  const existing = products.find((p) => p.name.toLowerCase() === form.product_name.trim().toLowerCase());

  const submit = async (e) => {
    e.preventDefault();
    setError("");

    if (Number(form.selling_price) < Number(form.cost_per_unit) && !window.confirm("Selling price is below cost. Save anyway?")) {
      return;
    }

    const payload = {
      batch_number: form.batch_number.trim(),
      quantity_received: Number(form.quantity_received),
      cost_per_unit: form.cost_per_unit,
      selling_price: form.selling_price,
      date_received: form.date_received,
      expiry_date: form.expiry_date,
    };
    if (existing) payload.product = existing.id;
    else {
      payload.new_product_name = form.product_name.trim();
      payload.new_product_category = form.category ? Number(form.category) : undefined;
    }

    setSaving(true);
    try {
      const saved = await api.post("/batches/", payload);
      setForm({ ...EMPTY, date_received: todayISO() });
      onSaved(saved);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="card form-grid" onSubmit={submit}>
      <label className="field span-2">
        <span>Product name</span>
        <input list="product-options" value={form.product_name} onChange={set("product_name")} placeholder="e.g. Brookside Milk 500ml" required />
        <datalist id="product-options">
          {products.map((p) => (
            <option key={p.id} value={p.name} />
          ))}
        </datalist>
        {existing && <small className="muted">Existing product in {existing.category_name}. This will be a new batch.</small>}
        {!existing && form.product_name.trim() && <small className="muted">New product. It will be registered with this batch.</small>}
      </label>

      <label className="field">
        <span>Category</span>
        <select value={existing ? existing.category : form.category} onChange={set("category")} required={!existing} disabled={!!existing}>
          <option value="">Select category</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>Batch number</span>
        <input value={form.batch_number} onChange={set("batch_number")} placeholder="e.g. MIL-024" required />
      </label>

      <label className="field">
        <span>Quantity received</span>
        <input type="number" min="1" step="1" value={form.quantity_received} onChange={set("quantity_received")} required />
      </label>

      <label className="field">
        <span>Cost per unit (KSh)</span>
        <input type="number" min="0" step="0.01" value={form.cost_per_unit} onChange={set("cost_per_unit")} required />
      </label>

      <label className="field">
        <span>Selling price (KSh)</span>
        <input type="number" min="0" step="0.01" value={form.selling_price} onChange={set("selling_price")} required />
      </label>

      <label className="field">
        <span>Date received</span>
        <input type="date" value={form.date_received} onChange={set("date_received")} required />
      </label>

      <label className="field">
        <span>Expiry date</span>
        <input type="date" value={form.expiry_date} min={form.date_received} onChange={set("expiry_date")} required />
      </label>

      {error && <div className="alert alert-error span-2">{error}</div>}

      <div className="span-2 form-actions">
        <button className="btn btn-primary" disabled={saving}>
          {saving ? "Saving..." : "Save stock batch"}
        </button>
      </div>
    </form>
  );
}
