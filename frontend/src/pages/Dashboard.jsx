import { Link } from "react-router-dom";
import Navbar from "../components/Navbar.jsx";
import DashboardCards from "../components/DashboardCards.jsx";
import ExpiryTable from "../components/ExpiryTable.jsx";
import { ExpiryDistributionChart } from "../components/AnalyticsCharts.jsx";
import { useApi } from "../hooks.js";

export default function Dashboard() {
  const { data, loading, error } = useApi("/dashboard/");

  return (
    <>
      <Navbar title="Dashboard" subtitle="Where your stock stands today" />
      {error && <div className="alert alert-error">{error}</div>}
      {loading && !data && <p className="muted">Loading...</p>}
      {data && (
        <>
          <DashboardCards data={data} />
          <div className="grid-2">
            <section className="card">
              <div className="section-head">
                <h2>Most urgent</h2>
                <Link to="/alerts">See all alerts</Link>
              </div>
              <ExpiryTable batches={data.urgent} />
            </section>
            <section className="card">
              <h2>Expiry distribution</h2>
              <ExpiryDistributionChart data={data.distribution} />
            </section>
          </div>
        </>
      )}
    </>
  );
}
