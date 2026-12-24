import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import AlertCard from '../components/AlertCard';
import RiskBadge from '../components/RiskBadge';
import RiskTrendChart from '../components/RiskTrendChart';
import { getAlerts, getLocationAnalysis } from '../api/client';

const RIVER_NOTES = {
  no_series: 'No river series',
  weak_channel: 'Not used: no real channel in the model',
  unstable_record: 'Not used: model record is unreliable',
  stale: 'Not used: no recent value',
};

export default function LocationPage() {
  const { locationId } = useParams();
  const [payload, setPayload] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    setPayload(null);
    setError(null);
    Promise.all([getLocationAnalysis(locationId), getAlerts(locationId)])
      .then(([analysis, alertData]) => {
        setPayload(analysis);
        setAlerts(alertData);
      })
      .catch(() => setError('Could not load this location.'));
  }, [locationId]);

  if (error) return <p className="text-red-800">{error}</p>;
  if (!payload) return <p className="text-stone-600">Loading location analysis…</p>;

  const { location, latest, daily_recent: daily, spi } = payload;
  const rainSeries = daily.map((row) => ({
    label: row.date.slice(5),
    precipitation_mm: row.precipitation_mm,
    rain_3day_mm: row.rain_3day_mm,
    river_discharge_m3s: row.river_discharge_m3s,
  }));
  const spiSeries = spi.map((row) => ({
    label: `${row.year}-${String(row.month).padStart(2, '0')}`,
    spi1: row.spi1,
    spi3: row.spi3,
    precipitation_mm: row.precipitation_mm,
  }));

  return (
    <div className="space-y-6">
      <Link to="/" className="text-sm text-clay-700 hover:underline">Back to regional overview</Link>
      <div className="bg-white/85 border border-sand-200 rounded-2xl p-5">
        <div className="flex flex-wrap justify-between items-start gap-3">
          <div>
            <h2 className="text-3xl font-semibold">{location.name}</h2>
            <p className="text-stone-600">{location.region}, {location.country} · {location.livelihood}</p>
          </div>
          <RiskBadge riskLevel={latest.overall_level} />
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-5">
          <Stat label="Drought" value={<RiskBadge riskLevel={latest.drought_level} />} />
          <Stat label="Flood" value={<RiskBadge riskLevel={latest.flood_level} />} />
          <Stat label="SPI-3" value={latest.spi3 ?? 'n/a'} />
          <Stat label="Dry days" value={latest.consecutive_dry_days} />
          <Stat label="Daily rain" value={`${latest.precipitation_mm} mm`} />
          <Stat label="3-day rain" value={`${latest.rain_3day_mm} mm`} />
          <Stat label="30-day rain" value={`${latest.rain_30day_mm} mm`} />
          <Stat label="River flow" value={latest.river_discharge_m3s != null ? `${latest.river_discharge_m3s} m³/s (${latest.river_discharge_date})` : RIVER_NOTES[latest.river_status] ?? RIVER_NOTES.no_series} />
        </div>
        <p className="text-sm text-stone-600 mt-4">Assessment date {latest.as_of}. All values come from the vendored open archive.</p>
      </div>
      <RiskTrendChart
        title="Rainfall and river discharge, last 12 months"
        data={rainSeries}
        lines={[
          { key: 'precipitation_mm', name: 'Daily rain (mm)', color: '#0369a1' },
          { key: 'rain_3day_mm', name: '3-day rain (mm)', color: '#b45309' },
          { key: 'river_discharge_m3s', name: 'Discharge (m³/s)', color: '#0f766e' },
        ]}
      />
      <RiskTrendChart
        title="Standardized Precipitation Index"
        data={spiSeries}
        lines={[
          { key: 'spi3', name: 'SPI-3', color: '#9a3412' },
          { key: 'spi1', name: 'SPI-1', color: '#a16207' },
        ]}
      />
      <section>
        <h3 className="text-xl font-semibold mb-3">Local alerts</h3>
        {alerts.length ? alerts.map((alert) => <AlertCard key={alert.id} alert={alert} />) : <p className="text-stone-500">No moderate or higher alerts for this site.</p>}
      </section>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="bg-sand-50 rounded-xl p-3">
      <p className="text-xs uppercase tracking-wide text-stone-500">{label}</p>
      <div className="mt-1 font-semibold">{value}</div>
    </div>
  );
}
