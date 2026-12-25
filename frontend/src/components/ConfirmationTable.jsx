const PERIODS = [
  ['developed_on', 'Floods before 2020'],
  ['checked_on', 'Floods since 2020'],
];
const STATES = [
  ['confirmed', 'Confirmed'],
  ['not_confirmed', 'Not confirmed'],
];

const percent = (share) => `${Math.round(share * 100)}%`;

export default function ConfirmationTable({ result }) {
  return (
    <figure className="bg-white/85 border border-sand-200 rounded-xl p-4">
      <figcaption className="font-semibold mb-2">Confirmed and unconfirmed rain warnings</figcaption>
      <table className="w-full text-sm text-left">
        <thead className="text-stone-500">
          <tr>
            <th className="py-1 font-medium">Warning</th>
            <th className="py-1 font-medium">Around a recorded flood</th>
            <th className="py-1 font-medium">Same weeks, other years</th>
            <th className="py-1 font-medium">Times as common (likely range)</th>
          </tr>
        </thead>
        {PERIODS.map(([period, label]) => (
          <tbody key={period}>
            <tr className="border-t border-sand-200">
              <th colSpan={4} className="py-1 font-medium text-stone-500">{label} ({result[period].events})</th>
            </tr>
            {STATES.map(([state, name]) => {
              const row = result[period][state];
              return (
                <tr key={state}>
                  <th className="py-1 font-medium">{name}</th>
                  <td className="py-1">{percent(row.caught)}</td>
                  <td className="py-1">{percent(row.ordinary)}</td>
                  <td className="py-1">{row.ratio.toFixed(1)} ({row.ratio_range.map((value) => value.toFixed(1)).join(' to ')})</td>
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
      <p className="text-sm text-stone-600 mt-2">
        A confirmed rain warning is about twice as common around a flood as in an ordinary week. An unconfirmed one is
        about equally common in both, so on its own it says little.
      </p>
    </figure>
  );
}
