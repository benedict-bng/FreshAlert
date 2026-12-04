import { useState } from "react";
import Navbar from "../components/Navbar.jsx";
import ExpiryTable from "../components/ExpiryTable.jsx";
import ActionForm from "../components/ActionForm.jsx";
import Modal from "../components/Modal.jsx";
import { useApi } from "../hooks.js";

export default function ExpiryAlerts() {
  const [category, setCategory] = useState("");
  const [hideActioned, setHideActioned] = useState(false);
  const [selected, setSelected] = useState(null);
  const [message, setMessage] = useState("");

  const params = new URLSearchParams();
  if (category) params.set("category", category);
  if (hideActioned) params.set("hide_actioned", "true");
  const query = params.toString();

  const { data: alerts, loading, error, reload } = useApi(`/alerts/${query ? `?${query}` : ""}`);
  const { data: categories } = useApi("/categories/");

  const onDone = (action) => {
    setSelected(null);
    setMessage(`${action.action_label} recorded for ${action.product_name} (${action.batch_number}).`);
    reload();
  };

  return (
    <>
      <Navbar title="Expiry alerts" subtitle="Most urgent first. Expired and expiring batches that still have stock." />

      <div className="card filters">
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {(categories || []).map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <label className="checkbox">
          <input type="checkbox" checked={hideActioned} onChange={(e) => setHideActioned(e.target.checked)} />
          Hide actioned batches
        </label>
      </div>

      {message && <div className="alert alert-success">{message}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <section className="card">{loading && !alerts ? <p className="muted">Loading...</p> : <ExpiryTable batches={alerts || []} onAction={setSelected} />}</section>

      {selected && (
        <Modal title="Take action" onClose={() => setSelected(null)}>
          <ActionForm batch={selected} onDone={onDone} onCancel={() => setSelected(null)} />
        </Modal>
      )}
    </>
  );
}
