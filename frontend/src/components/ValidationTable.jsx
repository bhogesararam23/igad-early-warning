const percent = (share) => `${Math.round(share * 100)}%`;

// Below 0.7 a level says little about a single event.
function verdict(separation) {
  if (separation >= 0.8) return 'Strong match';
  if (separation >= 0.7) return 'Fair match';
  return 'Weak match: do not rely on this level alone';
}

export default function ValidationTable({ title, eventLabel, ordinaryLabel, unit, result }) {
  return (
    <figure className="bg-white/85 border border-sand-200 rounded-xl p-4">
      <figcaption className="font-semibold mb-2">{title}</figcaption>
      <table className="w-full text-sm text-left">
        <thead className="text-stone-500">
          <tr>
            <th className="py-1 font-medium">Level reached</th>
            <th className="py-1 font-medium">{eventLabel}</th>
            <th className="py-1 font-medium">{ordinaryLabel}</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(result.levels).map(([level, shares]) => (
            <tr key={level} className="border-t border-sand-200">
              <th className="py-1 font-medium first-letter:uppercase">{level === 'extreme' ? level : `${level} or worse`}</th>
              <td className="py-1">{percent(shares.caught)}</td>
              <td className="py-1">{percent(shares.ordinary)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-sm text-stone-600 mt-2">
        <strong>{verdict(result.separation)}.</strong> Based on {result.events} {unit}. Separation score {result.separation.toFixed(2)} (likely range{' '}
        {result.separation_range.map((value) => value.toFixed(2)).join(' to ')}), where 0.50 is a coin toss and 1.00 is perfect.
      </p>
    </figure>
  );
}
