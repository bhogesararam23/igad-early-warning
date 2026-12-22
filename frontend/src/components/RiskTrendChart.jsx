import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

export default function RiskTrendChart({ title, data, lines }) {
  return (
    <section className="p-4 bg-white/80 rounded-2xl border border-sand-200 shadow-sm">
      <h3 className="text-lg font-semibold text-sand-900 mb-4">{title}</h3>
      {data?.length ? (
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
              <XAxis dataKey="label" stroke="#78716c" minTickGap={24} />
              <YAxis stroke="#78716c" />
              <Tooltip />
              <Legend />
              {lines.map((line) => (
                <Line
                  key={line.key}
                  type="monotone"
                  dataKey={line.key}
                  name={line.name}
                  stroke={line.color}
                  strokeWidth={2}
                  dot={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="text-stone-500 py-8">No series available for this location.</p>
      )}
    </section>
  );
}
