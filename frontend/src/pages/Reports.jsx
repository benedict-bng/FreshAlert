import Navbar from "../components/Navbar.jsx";
import { ExpiryDistributionChart, MonthlyWasteChart, WasteByCategoryChart } from "../components/AnalyticsCharts.jsx";
import { useApi } from "../hooks.js";
import { ksh } from "../utils.js";

export default function Reports() {
  const { data, loading, error } = useApi("/reports/");

  return (
    <>
      <Navbar title="Reports & analytics" subtitle="How at-risk stock is trending and what it is costing" />
      {error && <div className="alert alert-error">{error}</div>}
      {loading && !data && <p className="muted">Loading...</p>}
      {data && (
        <>
          <section className="cards">
            <div className="card stat stat-danger">
              <span className="stat-label">Expired stock value</span>
              <span className="stat-value">{ksh(data.summary.expired_stock_value)}</span>
            </div>
            <div className="card stat stat-warn">
              <span className="stat-label">Batches approaching expiry</span>
              <span className="stat-value">{data.summary.batches_approaching_expiry}</span>
            </div>
            <div className="card stat stat-danger">
              <span className="stat-label">Recorded waste</span>
              <span className="stat-value">{ksh(data.summary.waste_value)}</span>
              <span className="muted small">{data.summary.units_wasted} units removed or disposed</span>
            </div>
            <div className="card stat stat-neutral">
              <span className="stat-label">Batches discounted</span>
              <span className="stat-value">{data.summary.batches_discounted}</span>
              <span className="muted small">{data.summary.units_donated} units donated</span>
            </div>
          </section>

          <div className="grid-2">
            <section className="card">
              <h2>Expiry distribution</h2>
              <ExpiryDistributionChart data={data.distribution} />
            </section>
            <section className="card">
              <h2>Waste by category</h2>
              <WasteByCategoryChart data={data.waste_by_category} />
            </section>
          </div>

          <section className="card">
            <h2>Monthly waste value</h2>
            <MonthlyWasteChart data={data.monthly_waste} />
          </section>

          <section className="card">
            <h2>At-risk batches by category</h2>
            {data.expiry_by_category.length === 0 ? (
              <p className="empty">Nothing at risk right now.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th className="num">Expired or expiring batches</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.expiry_by_category.map((r) => (
                      <tr key={r.category}>
                        <td>{r.category}</td>
                        <td className="num">{r.value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
