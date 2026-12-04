import StatusBadge from "./StatusBadge.jsx";
import { daysLabel, formatDate, ksh } from "../utils.js";

export default function ExpiryTable({ batches, onAction }) {
  if (!batches.length) return <p className="empty">Nothing needs attention right now.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Product</th>
            <th>Batch</th>
            <th>Expiry</th>
            <th className="num">Qty left</th>
            <th className="num">Value at risk</th>
            <th>Status</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {batches.map((b) => (
            <tr key={b.id} className={`row-${b.status}`}>
              <td>
                {b.product_name}
                <div className="muted small">{b.category_name}</div>
              </td>
              <td>{b.batch_number}</td>
              <td>
                <strong>{daysLabel(b.days_remaining)}</strong>
                <div className="muted small">{formatDate(b.expiry_date)}</div>
              </td>
              <td className="num">{b.quantity_remaining}</td>
              <td className="num">{ksh(b.at_risk_value)}</td>
              <td>
                <StatusBadge status={b.status} />
                {b.is_actioned && <span className="badge badge-done">Actioned</span>}
              </td>
              <td className="num">
                {onAction && (
                  <button className="btn btn-small" onClick={() => onAction(b)}>
                    Take action
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
