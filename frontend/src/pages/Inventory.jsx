import { useState } from "react";
import { Link } from "react-router-dom";
import Navbar from "../components/Navbar.jsx";
import InventoryTable from "../components/InventoryTable.jsx";
import Modal from "../components/Modal.jsx";
import StockBatchEditForm from "../components/StockBatchEditForm.jsx";
import { useApi, useDebounced } from "../hooks.js";

export default function Inventory() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [editingBatch, setEditingBatch] = useState(null);
  const [message, setMessage] = useState("");
  const debouncedSearch = useDebounced(search);

  const params = new URLSearchParams();
  if (debouncedSearch.trim()) params.set("search", debouncedSearch.trim());
  if (category) params.set("category", category);
  if (status) params.set("status", status);
  const query = params.toString();

  const { data: batches, loading, error, reload } = useApi(`/batches/${query ? `?${query}` : ""}`);
  const { data: categories } = useApi("/categories/");

  const onBatchSaved = (saved) => {
    setEditingBatch(null);
    setMessage(`${saved.product_name} (${saved.batch_number}) updated.`);
    reload();
  };

  return (
    <>
      <Navbar title="Inventory" subtitle="Every stock batch still on hand">
        <Link className="btn btn-primary" to="/add-stock">
          + Add stock
        </Link>
      </Navbar>

      {message && <div className="alert alert-success">{message}</div>}
      <div className="card filters">
        <input type="search" placeholder="Search product or batch number..." value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {(categories || []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          <option value="safe">Safe</option>
          <option value="soon">Expiring soon</option>
          <option value="today">Expires today</option>
          <option value="expired">Expired</option>
        </select>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      <section className="card">
        {loading && !batches ? <p className="muted">Loading...</p> : <InventoryTable batches={batches || []} onEdit={setEditingBatch} />}
        {batches && <p className="muted small">{batches.length} batch{batches.length === 1 ? "" : "es"} shown</p>}
      </section>

      {editingBatch && (
        <Modal title="Edit stock batch" onClose={() => setEditingBatch(null)}>
          <StockBatchEditForm
            batch={editingBatch}
            onSaved={onBatchSaved}
            onCancel={() => setEditingBatch(null)}
          />
        </Modal>
      )}
    </>
  );
}
