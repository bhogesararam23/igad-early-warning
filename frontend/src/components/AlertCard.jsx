import RiskBadge from './RiskBadge';

export default function AlertCard({ alert }) {
  const formatDate = (dateString) => new Date(dateString).toLocaleString('en-GB', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <article className="p-4 bg-white/80 rounded-xl shadow-sm mb-3 border border-sand-200">
      <div className="flex justify-between items-start gap-3 mb-2">
        <div className="flex gap-2 items-center">
          <RiskBadge riskLevel={alert.risk_level} />
          <span className="text-xs uppercase tracking-wide text-stone-500">{alert.hazard_type}</span>
        </div>
        <span className="text-xs text-stone-500">{formatDate(alert.created_at)}</span>
      </div>
      <p className="text-sm text-stone-800 leading-6">{alert.generated_message}</p>
    </article>
  );
}
