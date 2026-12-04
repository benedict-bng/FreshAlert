import { ksh } from "../utils.js";

export default function DashboardCards({ data }) {
  const cards = [
    { label: "Total stock batches", value: data.total_batches, tone: "neutral" },
    { label: `Expiring within ${data.warning_days} days`, value: data.expiring_soon, tone: "warn" },
    { label: "Already expired", value: data.already_expired, tone: "danger" },
    { label: "At-risk stock value", value: ksh(data.at_risk_value), tone: "danger" },
  ];
  return (
    <section className="cards">
      {cards.map((c) => (
        <div key={c.label} className={`card stat stat-${c.tone}`}>
          <span className="stat-label">{c.label}</span>
          <span className="stat-value">{c.value}</span>
        </div>
      ))}
    </section>
  );
}
