const riskStyles = {
  low: 'bg-emerald-100 text-emerald-900',
  moderate: 'bg-amber-100 text-amber-900',
  high: 'bg-orange-200 text-orange-950',
  extreme: 'bg-red-200 text-red-950',
  unknown: 'bg-stone-200 text-stone-700',
};

export default function RiskBadge({ riskLevel, label }) {
  const level = (riskLevel || 'unknown').toLowerCase();
  const style = riskStyles[level] || riskStyles.unknown;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold uppercase tracking-wide ${style}`}>
      {label ? `${label}: ` : ''}{level}
    </span>
  );
}
