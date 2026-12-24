import { useEffect, useMemo, useState } from 'react';
import AlertCard from '../components/AlertCard';
import Select from '../components/Select';
import { getAlerts } from '../api/client';
import { filterAlerts, sortAlerts } from '../lib/risk';

export default function AlertsPage() {
  const [alerts, setAlerts] = useState(null);
  const [filters, setFilters] = useState({ country: '', hazard: '', level: '' });
  const [error, setError] = useState(null);

  useEffect(() => {
    getAlerts().then((data) => setAlerts(sortAlerts(data))).catch(() => setError('Could not load alerts.'));
  }, []);

  const countries = useMemo(
    () => [...new Set((alerts || []).map((alert) => alert.raw_context.country))].sort(),
    [alerts],
  );

  if (error) return <p className="text-red-800">{error}</p>;
  if (!alerts) return <p className="text-stone-600">Loading alerts…</p>;

  const shown = filterAlerts(alerts, filters);
  const set = (name) => (value) => setFilters((current) => ({ ...current, [name]: value }));

  return (
    <section>
      <h2 className="text-2xl font-semibold mb-4">Regional alerts</h2>
      <div className="flex flex-wrap items-end gap-3 mb-4">
        <Select label="Country" value={filters.country} onChange={set('country')} options={countries} />
        <Select label="Hazard" value={filters.hazard} onChange={set('hazard')} options={['drought', 'flood']} />
        <Select label="Level" value={filters.level} onChange={set('level')} options={['extreme', 'high', 'moderate']} />
        <p className="text-sm text-stone-600 py-2" role="status">{shown.length} of {alerts.length} alerts, most severe first</p>
      </div>
      {shown.length ? shown.map((alert) => <AlertCard key={alert.id} alert={alert} />) : (
        <p className="text-stone-500">{alerts.length ? 'No alerts match these filters.' : 'No alerts in the current snapshot.'}</p>
      )}
    </section>
  );
}
