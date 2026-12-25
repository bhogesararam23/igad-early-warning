const percent = (value) => `${Math.round(value * 100)}%`;
const range = (values) => values.map((value) => value.toFixed(2)).join(' to ');
const PERIODS = [
  ['chosen_on', 'Floods to 2019, used to choose the method'],
  ['checked_on', 'Floods since 2021, used once to check it'],
];

export default function OutlookTable({ result }) {
  return (
    <figure className="bg-white/80 border border-sand-200 rounded-xl p-4 overflow-x-auto">
      <figcaption className="font-semibold mb-2">Flood outlook against recorded floods</figcaption>
      <table className="w-full text-left text-sm">
        <thead className="text-stone-500">
          <tr>
            <th className="py-1 font-medium">Measure</th>
            {PERIODS.map(([period, label]) => (
              <th key={period} className="py-1 font-medium">{label} ({result[period].events})</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[
            ['Separation score', (row) => `${row.separation.toFixed(2)} (${range(row.separation_range)})`],
            ['Today’s flood score, same dates', (row) => row.current_separation.toFixed(2)],
            ['Raised before a flood', (row) => percent(row.raised.caught)],
            ['Raised on the same dates, other years', (row) => percent(row.raised.ordinary)],
          ].map(([name, show]) => (
            <tr key={name} className="border-t border-sand-200">
              <th className="py-1 pr-4 font-medium">{name}</th>
              {PERIODS.map(([period]) => <td key={period} className="py-1">{show(result[period])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-sm text-stone-600 mt-2">
        0.50 is a coin toss and 1.00 is perfect. Floods can also follow when the outlook is not raised.
      </p>
    </figure>
  );
}
