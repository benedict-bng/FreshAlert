import { useState } from "react";
import { Link } from "react-router-dom";
import Navbar from "../components/Navbar.jsx";
import StockForm from "../components/StockForm.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { useApi } from "../hooks.js";
import { daysLabel, formatDate } from "../utils.js";

export default function AddStock() {
  const categories = useApi("/categories/");
  const products = useApi("/products/");
  const [saved, setSaved] = useState(null);

  const onSaved = (batch) => {
    setSaved(batch);
    products.reload(); // a brand-new product should appear in the suggestions
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <>
      <Navbar title="Add stock" subtitle="Record a new delivery. Expiry is tracked per batch, not per product." />

      {saved && (
        <div className="alert alert-success">
          Saved <strong>{saved.product_name}</strong> batch {saved.batch_number}: {saved.quantity_received} units, expires {formatDate(saved.expiry_date)} ({daysLabel(saved.days_remaining)}) <StatusBadge status={saved.status} />{" "}
          <Link to="/inventory">View inventory</Link>
        </div>
      )}

      {(categories.error || products.error) && <div className="alert alert-error">{categories.error || products.error}</div>}
      {categories.data && products.data && (
        <>
          {categories.data.length === 0 && (
            <div className="alert alert-error">
              No categories yet. <Link to="/settings">Create one in Settings</Link> first.
            </div>
          )}
          <StockForm categories={categories.data} products={products.data} onSaved={onSaved} />
        </>
      )}
    </>
  );
}
