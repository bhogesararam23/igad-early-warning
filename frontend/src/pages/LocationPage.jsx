import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import AlertCard from '../components/AlertCard';
import ConfirmationNote from '../components/ConfirmationNote';
import OutlookNote from '../components/OutlookNote';
import RiskBadge from '../components/RiskBadge';
import RiskTrendChart from '../components/RiskTrendChart';
import { getAlerts, getLocationAnalysis } from '../api/client';
import { outlookState } from '../lib/risk';

const RIVER_NOTES = {
  no_series: 'No river series',
  weak_channel: 'Not used: no real channel in the model',
  unstable_record: 'Not used: model record is unreliable',
  stale: 'Not used: no recent value',
};

const VEGETATION_NOTES = {
  below: 'below normal',
  normal: 'near normal',
  above: 'above normal',
};

const AREA_RAIN_NOTES = {
  unusual: 'unusual',
  ordinary: 'not unusual',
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
    spi3: row.spi3,
    spi12: row.spi12,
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
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3 mt-5">
          <Stat label="Drought" value={<RiskBadge riskLevel={latest.drought_level} />} />
          <Stat label="Flood" value={<><RiskBadge riskLevel={latest.flood_level} /><ConfirmationNote confirmation={latest.flood_confirmation} /></>} />
          <Stat label={latest.flood_outlook_from ? `Flood outlook, ${latest.flood_outlook_from} to ${latest.flood_outlook_until}` : 'Flood outlook'} value={<Outlook latest={latest} />} />
          <Stat label="3-month rain" value={latest.rain_3month_mm != null ? `${latest.rain_3month_mm} mm (normal ${latest.rain_3month_normal_mm})` : 'n/a'} />
          <Stat label="SPI-3 / 6 / 12" value={[latest.spi3, latest.spi6, latest.spi12].map((value) => value?.toFixed(1) ?? 'n/a').join(' / ')} />
          <Stat label="Vegetation" value={latest.vegetation_percent != null ? `${latest.vegetation_percent}%, ${VEGETATION_NOTES[latest.vegetation_status]}` : 'No data for this district'} />
          <Stat label="Dry days" value={latest.consecutive_dry_days} />
          <Stat label="Latest daily rain" value={`${latest.precipitation_mm} mm`} />
          <Stat label="3-day rain" value={`${latest.rain_3day_mm} mm`} />
          <Stat label="Second rain source, 3 days" value={AREA_RAIN_NOTES[latest.area_rain_status] ? `${latest.area_rain_3day_mm ?? 'n/a'} mm within 100 km, ${AREA_RAIN_NOTES[latest.area_rain_status]}` : 'No recent data'} />
          <Stat label="River flow" value={latest.river_discharge_m3s != null ? `${latest.river_discharge_m3s} m³/s (${latest.river_discharge_date})` : RIVER_NOTES[latest.river_status] ?? RIVER_NOTES.no_series} />
        </div>
        <p className="text-sm text-stone-600 mt-4">Drought covers the three months to {latest.drought_month ?? 'n/a'}; flood values are for {latest.as_of}. Vegetation and the second rain source are second opinions, and the flood outlook is a forecast. None of them changes a level. All values come from the vendored open archive.</p>
      </div>
      <RiskTrendChart
        title="Rainfall, last 12 months (mm)"
        data={rainSeries}
        lines={[
          { key: 'precipitation_mm', name: 'Daily rain', color: '#0369a1' },
          { key: 'rain_3day_mm', name: '3-day rain', color: '#b45309' },
        ]}
      />
      {rainSeries.some((row) => row.river_discharge_m3s != null) && (
        <RiskTrendChart
          title={`${location.river_name} discharge, last 12 months (m³/s)`}
          data={rainSeries}
          lines={[{ key: 'river_discharge_m3s', name: 'Discharge', color: '#0f766e' }]}
        />
      )}
      <RiskTrendChart
        title="Rainfall index by month (below −1 is dry, above 1 is wet)"
        data={spiSeries}
        lines={[
          { key: 'spi3', name: 'SPI-3', color: '#9a3412' },
          { key: 'spi12', name: 'SPI-12', color: '#0369a1' },
        ]}
      />
      <section>
        <h3 className="text-xl font-semibold mb-3">Local alerts</h3>
        {alerts.length ? alerts.map((alert) => <AlertCard key={alert.id} alert={alert} />) : <p className="text-stone-500">No moderate or higher alerts for this site.</p>}
      </section>
    </div>
  );
}

function Outlook({ latest }) {
  const state = outlookState(latest);
  if (state === 'none') return 'No recent forecast';
  if (state === 'ended') return 'Ended, a new forecast is needed';
  const rain = `${latest.forecast_rain_mm} mm expected`;
  return state === 'raised' ? <><OutlookNote latest={latest} /> {rain}</> : `Not raised, ${rain}`;
}

function Stat({ label, value }) {
  return (
    <div className="bg-sand-50 rounded-xl p-3">
      <p className="text-xs uppercase tracking-wide text-stone-500">{label}</p>
      <div className="mt-1 font-semibold">{value}</div>
    </div>
  );
}
