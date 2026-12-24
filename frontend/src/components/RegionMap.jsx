const BOUNDS = { minLon: 21, maxLon: 52, minLat: -5, maxLat: 24 };

function project(lon, lat, width, height) {
  const x = ((lon - BOUNDS.minLon) / (BOUNDS.maxLon - BOUNDS.minLon)) * width;
  const y = ((BOUNDS.maxLat - lat) / (BOUNDS.maxLat - BOUNDS.minLat)) * height;
  return [x, y];
}

function ringToPath(ring, width, height) {
  return ring
    .map((coord, index) => {
      const [x, y] = project(coord[0], coord[1], width, height);
      return `${index === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ') + ' Z';
}

function geometryToPath(geometry, width, height) {
  if (!geometry) return '';
  if (geometry.type === 'Polygon') {
    return geometry.coordinates.map((ring) => ringToPath(ring, width, height)).join(' ');
  }
  if (geometry.type === 'MultiPolygon') {
    return geometry.coordinates
      .map((polygon) => polygon.map((ring) => ringToPath(ring, width, height)).join(' '))
      .join(' ');
  }
  return '';
}

const LEVEL_FILL = {
  low: '#047857',
  moderate: '#d97706',
  high: '#c2410c',
  extreme: '#b91c1c',
  unknown: '#78716c',
};

export default function RegionMap({ geojson, locations, selectedId, onSelect }) {
  const width = 640;
  const height = 720;
  return (
    <div className="bg-sand-900 rounded-2xl p-3 shadow-inner">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto" role="group" aria-label="Risk map of the IGAD region">
        <rect width={width} height={height} fill="#1c1917" />
        {(geojson?.features || []).map((feature) => (
          <path
            key={feature.properties.name}
            d={geometryToPath(feature.geometry, width, height)}
            fill={feature.properties.igad_member ? '#3f2e1f' : '#292524'}
            stroke="#a8a29e"
            strokeWidth="0.8"
          />
        ))}
        {(locations || []).map((location) => {
          const [x, y] = project(location.longitude, location.latitude, width, height);
          const selected = location.id === selectedId;
          return (
            <g
              key={location.id}
              role="link"
              tabIndex={0}
              aria-label={`${location.name}, ${location.country}: ${location.overall_level} risk`}
              onClick={() => onSelect(location.id)}
              onKeyDown={(event) => event.key === 'Enter' && onSelect(location.id)}
              className="map-site cursor-pointer"
            >
              <circle
                cx={x}
                cy={y}
                r={selected ? 8 : 5.5}
                fill={LEVEL_FILL[location.overall_level] || LEVEL_FILL.unknown}
                stroke={selected ? '#fef3c7' : '#fff7ed'}
                strokeWidth={selected ? 2.5 : 1}
              />
              <title>{`${location.name}, ${location.country}: ${location.overall_level}`}</title>
            </g>
          );
        })}
      </svg>
    </div>
  );
}
