import { useEffect, useState } from "react";
import Navbar from "../components/Navbar.jsx";
import { api, getToken, getUser } from "../api.js";
import { useApi } from "../hooks.js";

export default function Settings() {
  const settings = useApi("/settings/");
  const categories = useApi("/categories/");

  const [shopName, setShopName] = useState("");
  const [warningDays, setWarningDays] = useState(7);
  const [newCategory, setNewCategory] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (settings.data) {
      setShopName(settings.data.shop_name);
      setWarningDays(settings.data.warning_days);
    }
  }, [settings.data]);

  const flash = (msg) => {
    setError("");
    setMessage(msg);
  };
  const fail = (err) => {
    setMessage("");
    setError(err.message);
  };

  const saveSettings = async (e) => {
    e.preventDefault();
    try {
      const saved = await api.put("/settings/", { shop_name: shopName, warning_days: Number(warningDays) });
      // keep the sidebar name in sync
      const user = getUser();
      localStorage.setItem("freshalert_user", JSON.stringify({ ...user, shop_name: saved.shop_name }));
      flash("Settings saved.");
    } catch (err) {
      fail(err);
    }
  };

  const addCategory = async (e) => {
    e.preventDefault();
    if (!newCategory.trim()) return;
    try {
      await api.post("/categories/", { name: newCategory.trim() });
      setNewCategory("");
      categories.reload();
      flash("Category added.");
    } catch (err) {
      fail(err);
    }
  };

  const removeCategory = async (c) => {
    const productCount = c.product_count || 0;
    const impact = productCount
      ? ` This will also permanently delete ${productCount} product${productCount === 1 ? "" : "s"}, their stock and action history. M-Pesa payment records will be kept.`
      : "";
    if (!window.confirm(`Delete category "${c.name}"?${impact}`)) return;
    try {
      await api.delete(`/categories/${c.id}/`);
      categories.reload();
      flash("Category deleted.");
    } catch (err) {
      fail(err);
    }
  };

  return (
    <>
      <Navbar title="Settings" subtitle="Shop details, expiry warning period and product categories" />
      {message && <div className="alert alert-success">{message}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid-2">
        <form className="card" onSubmit={saveSettings}>
          <h2>Shop &amp; alerts</h2>
          <label className="field">
            <span>Shop name</span>
            <input value={shopName} onChange={(e) => setShopName(e.target.value)} required />
          </label>
          <label className="field">
            <span>Warn when expiry is within (days)</span>
            <input type="number" min="1" max="60" value={warningDays} onChange={(e) => setWarningDays(e.target.value)} required />
            <small className="muted">Batches with 1 to this many days left show as "Expiring soon".</small>
          </label>
          <div className="form-actions">
            <button className="btn btn-primary">Save settings</button>
          </div>
          <p className="muted small">Signed in as {getUser()?.username}{getToken() ? "" : ""}. User accounts are managed in the Django admin.</p>
        </form>

        <section className="card">
          <h2>Categories</h2>
          <form className="inline-form" onSubmit={addCategory}>
            <input placeholder="New category, e.g. Frozen" value={newCategory} onChange={(e) => setNewCategory(e.target.value)} />
            <button className="btn btn-primary">Add</button>
          </form>
          <ul className="plain-list">
            {(categories.data || []).map((c) => (
              <li key={c.id}>
                <span>
                  {c.name} <span className="muted small">({c.product_count} product{c.product_count === 1 ? "" : "s"})</span>
                </span>
                <button className="btn btn-small btn-ghost" onClick={() => removeCategory(c)}>
                  Delete
                </button>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}
