import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ksh } from "../utils.js";

export const STATUS_COLORS = { safe: "#2f9e44", soon: "#f08c00", expired: "#e03131" };

export function ExpiryDistributionChart({ data }) {
  const total = data.reduce((s, d) => s + d.value, 0);
  if (!total) return <p className="empty">No stock registered yet.</p>;
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={2}>
          {data.map((d) => (
            <Cell key={d.key} fill={STATUS_COLORS[d.key]} />
          ))}
        </Pie>
        <Tooltip formatter={(v, name) => [`${v} batch${v === 1 ? "" : "es"}`, name]} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}

export function WasteByCategoryChart({ data }) {
  if (!data.length) return <p className="empty">No waste recorded yet.</p>;
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="category" />
        <YAxis tickFormatter={(v) => `${v}`} />
        <Tooltip formatter={(v) => [ksh(v), "Waste value"]} />
        <Bar dataKey="value" fill="#e03131" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function MonthlyWasteChart({ data }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="month" />
        <YAxis />
        <Tooltip formatter={(v) => [ksh(v), "Waste value"]} />
        <Line type="monotone" dataKey="value" stroke="#e03131" strokeWidth={2} dot />
      </LineChart>
    </ResponsiveContainer>
  );
}
