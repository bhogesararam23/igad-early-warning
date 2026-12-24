import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import RegionMap from '../components/RegionMap';
import RiskBadge from '../components/RiskBadge';
import { getCountries, getOverview } from '../api/client';

export default function OverviewPage() {
  const [overview, setOverview] = useState(null);
  const [geojson, setGeojson] = useState(null);
  const [country, setCountry] = useState('All');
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
    return ['All', ...Array.from(values).sort()];
  }, [overview]);

  const locations = (overview?.locations || []).filter((item) => country === 'All' || item.country === country);

  if (error) {
    return <p className="p-6 text-red-800">{error}</p>;
  }
  if (!overview) {
    return <p className="p-6 text-stone-600">Loading regional snapshot…</p>;
  }

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1.1fr_0.9fr] gap-6">
      <section>
        <div className="flex flex-wrap gap-3 mb-4">
          {Object.entries(overview.counts).map(([level, count]) => (
            <div key={level} className="bg-white/80 border border-sand-200 rounded-xl px-4 py-3 min-w-28">
              <RiskBadge riskLevel={level} />
              <p className="text-2xl font-semibold mt-2">{count}</p>
            </div>
          ))}
        </div>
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
          <select
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            className="px-3 py-2 rounded-lg border border-sand-200 bg-white"
          >
            {countries.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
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
              <div className="flex gap-2 mt-3">
                <RiskBadge riskLevel={location.drought_level} label="Drought" />
                <RiskBadge riskLevel={location.flood_level} label="Flood" />
              </div>
              <p className="text-sm text-stone-600 mt-3">
                SPI-3 {location.spi3 ?? 'n/a'} · 30-day rain {location.rain_30day_mm} mm · as of {location.as_of}
              </p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
