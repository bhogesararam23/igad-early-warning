import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import RegionMap from '../components/RegionMap';
import ConfirmationNote from '../components/ConfirmationNote';
import OutlookNote from '../components/OutlookNote';
import RiskBadge from '../components/RiskBadge';
import Select from '../components/Select';
import { getCountries, getOverview } from '../api/client';
import { countLevels, daysOld, outlookState } from '../lib/risk';

// Daily data normally arrives within a week.
const EXPECTED_DELAY_DAYS = 7;

export default function OverviewPage() {
  const [overview, setOverview] = useState(null);
  const [geojson, setGeojson] = useState(null);
  const [country, setCountry] = useState('');
  const [selectedId, setSelectedId] = useState(null);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    Promise.all([getOverview(), getCountries()])
      .then(([overviewData, geoData]) => {
        setOverview(overviewData);
        setGeojson(geoData);
      })
      .catch(() => setError('Could not load the offline early-warning snapshot. Start the API and confirm processed data is present.'));
  }, []);

  const countries = useMemo(() => {
    const values = new Set((overview?.locations || []).map((item) => item.country));
    return Array.from(values).sort();
  }, [overview]);

  const locations = (overview?.locations || []).filter((item) => !country || item.country === country);

  if (error) {
    return <p className="p-6 text-red-800">{error}</p>;
  }
  if (!overview) {
    return <p className="p-6 text-stone-600">Loading regional snapshot…</p>;
  }

  const counts = countLevels(locations);
  const outlooks = locations.filter((item) => ['raised', 'not_raised'].includes(outlookState(item)));
  const raised = outlooks.filter((item) => item.flood_outlook === 'raised');
  const age = daysOld(overview.locations.map((item) => item.as_of).sort()[0]);

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1.1fr_0.9fr] gap-6">
      {age > EXPECTED_DELAY_DAYS && (
        <p className="xl:col-span-2 bg-amber-100 text-amber-950 border border-amber-300 rounded-xl px-4 py-3">
          The oldest site data shown here ended {age} days ago. Do not read it as today's situation.
        </p>
      )}
      <section>
        <div className="flex flex-wrap gap-3 mb-4">
          {Object.entries(counts).filter(([level, count]) => level !== 'unknown' || count).map(([level, count]) => (
            <div key={level} className="bg-white/80 border border-sand-200 rounded-xl px-4 py-3 min-w-28">
              <RiskBadge riskLevel={level} />
              <p className="text-2xl font-semibold mt-2">{count}</p>
            </div>
          ))}
        </div>
        <p className="bg-white/80 border border-sand-200 rounded-xl px-4 py-3 mb-4">
          <strong>Flood outlook:</strong>{' '}
          {outlooks.length
            ? `raised at ${raised.length} of ${outlooks.length} sites for the five days to ${outlooks[0].flood_outlook_until}.`
            : locations.some((item) => outlookState(item) === 'ended')
              ? 'no current forecast. The last one has ended.'
              : 'no recent forecast.'}
        </p>
        <RegionMap
          geojson={geojson}
          locations={locations}
          selectedId={selectedId}
          onSelect={(id) => {
            setSelectedId(id);
            navigate(`/locations/${id}`);
          }}
        />
      </section>
      <section>
        <div className="flex items-center justify-between mb-4 gap-3">
          <h2 className="text-xl font-semibold">Monitoring sites</h2>
          <Select label="Country" value={country} onChange={setCountry} options={countries} />
        </div>
        <div className="space-y-3 max-h-[760px] overflow-auto pr-1">
          {locations.map((location) => (
            <Link
              key={location.id}
              to={`/locations/${location.id}`}
              onMouseEnter={() => setSelectedId(location.id)}
              className="block bg-white/85 border border-sand-200 rounded-xl p-4 hover:border-clay-600"
            >
              <div className="flex justify-between items-start gap-3">
                <div>
                  <h3 className="font-semibold">{location.name}</h3>
                  <p className="text-sm text-stone-500">{location.region}, {location.country}</p>
                </div>
                <RiskBadge riskLevel={location.overall_level} />
              </div>
              <div className="flex flex-wrap items-center gap-2 mt-3">
                <RiskBadge riskLevel={location.drought_level} label="Drought" />
                <RiskBadge riskLevel={location.flood_level} label="Flood" />
                <ConfirmationNote confirmation={location.flood_confirmation} />
                <OutlookNote latest={location} />
              </div>
              <p className="text-sm text-stone-600 mt-3">
                SPI-3 {location.spi3 ?? 'n/a'} for the three months to {location.drought_month ?? 'n/a'} · flood data to {location.as_of}
              </p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
