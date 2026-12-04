import { useState } from "react";
import Navbar from "../components/Navbar.jsx";
import ActionForm from "../components/ActionForm.jsx";
import Modal from "../components/Modal.jsx";
import { useApi } from "../hooks.js";
import { formatDate, ksh } from "../utils.js";

function describe(a) {
  if (a.action_type === "discounted") return `${ksh(a.previous_price)} to ${ksh(a.new_price)}`;
  return `${a.quantity} unit${a.quantity === 1 ? "" : "s"}`;
}

export default function Actions() {
  const history = useApi("/actions/");
  const batches = useApi("/batches/");
  const [batchId, setBatchId] = useState("");
  const [open, setOpen] = useState(null);
  const [message, setMessage] = useState("");

  const choose = () => {
    const b = (batches.data || []).find((x) => String(x.id) === batchId);
    if (b) setOpen(b);
  };

  const onDone = (a) => {
    setOpen(null);
    setBatchId("");
    setMessage(`${a.action_label} recorded for ${a.product_name} (${a.batch_number}).`);
    history.reload();
    batches.reload();
  };

  return (
    <>
      <Navbar title="Actions & waste" subtitle="What was done with stock at risk of expiring" />

      <section className="card filters">
        <select value={batchId} onChange={(e) => setBatchId(e.target.value)}>
          <option value="">Select a batch to act on...</option>
          {(batches.data || [])
            .slice()
            .sort((a, b) => a.days_remaining - b.days_remaining)
            .map((b) => (
              <option key={b.id} value={b.id}>
                {b.product_name} ({b.batch_number}) &middot; {b.quantity_remaining} left &middot; {b.status === "safe" ? `${b.days_remaining}d` : b.status}
              </option>
            ))}
        </select>
        <button className="btn btn-primary" disabled={!batchId} onClick={choose}>
          Record action
        </button>
      </section>

      {message && <div className="alert alert-success">{message}</div>}
      {history.error && <div className="alert alert-error">{history.error}</div>}

      <section className="card">
        <h2>History</h2>
        {history.data && history.data.length === 0 && <p className="empty">No actions recorded yet.</p>}
        {history.data && history.data.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Product</th>
                  <th>Batch</th>
                  <th>Action</th>
                  <th>Detail</th>
                  <th className="num">Cost value</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {history.data.map((a) => (
                  <tr key={a.id}>
                    <td>{formatDate(a.created_at.slice(0, 10))}</td>
                    <td>{a.product_name}</td>
                    <td>{a.batch_number}</td>
                    <td>
                      <span className={`badge badge-action-${a.action_type}`}>{a.action_label}</span>
                    </td>
                    <td>{describe(a)}</td>
                    <td className="num">{a.action_type === "discounted" || a.action_type === "sold" ? "-" : ksh(a.cost_value)}</td>
                    <td className="muted">{a.notes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {open && (
        <Modal title="Record action" onClose={() => setOpen(null)}>
          <ActionForm batch={open} onDone={onDone} onCancel={() => setOpen(null)} />
        </Modal>
      )}
    </>
  );
}
