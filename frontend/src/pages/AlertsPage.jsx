import { useEffect, useState } from 'react';
import AlertCard from '../components/AlertCard';
import { getAlerts } from '../api/client';

export default function AlertsPage() {
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    getAlerts().then(setAlerts).catch(() => setError('Could not load alerts.'));
  }, []);

  if (error) return <p className="text-red-800">{error}</p>;

  return (
    <section>
      <h2 className="text-2xl font-semibold mb-4">Regional alerts</h2>
      {alerts.length ? alerts.map((alert) => <AlertCard key={alert.id} alert={alert} />) : <p className="text-stone-500">No alerts in the current snapshot.</p>}
    </section>
  );
}
