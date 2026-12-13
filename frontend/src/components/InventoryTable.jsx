import StatusBadge from "./StatusBadge.jsx";
import { daysLabel, formatDate, ksh } from "../utils.js";

export default function InventoryTable({ batches, onEdit }) {
  if (!batches.length) return <p className="empty">No stock batches match your search.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Product</th>
            <th>Category</th>
            <th>Batch</th>
            <th className="num">Qty left</th>
            <th className="num">Cost</th>
            <th className="num">Price</th>
            <th>Expiry</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {batches.map((b) => (
            <tr key={b.id}>
              <td>{b.product_name}</td>
              <td>{b.category_name}</td>
              <td>{b.batch_number}</td>
              <td className="num">
                {b.quantity_remaining}
                <span className="muted"> / {b.quantity_received}</span>
              </td>
              <td className="num">{ksh(b.cost_per_unit)}</td>
              <td className="num">{ksh(b.selling_price)}</td>
              <td>
                {formatDate(b.expiry_date)}
                <div className="muted small">{daysLabel(b.days_remaining)}</div>
              </td>
              <td>
                <StatusBadge status={b.status} />
              </td>
              <td>
                <button className="btn btn-small" onClick={() => onEdit(b)}>
                  Edit
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
