import { useEffect, useState } from 'react';
import { getSources } from '../api/client';

export default function MethodologyPage() {
  const [sources, setSources] = useState(null);

  useEffect(() => {
    getSources().then(setSources).catch(() => setSources({ sources: [] }));
  }, []);

  return (
    <article className="space-y-5 max-w-3xl">
      <h2 className="text-2xl font-semibold">How the warning is computed</h2>
      <p>
        The dashboard runs entirely from files stored in this repository. Climate and river series were
        downloaded from open services, then frozen so the application does not need a network connection
        or an API key.
      </p>
      <h3 className="text-xl font-semibold">Drought</h3>
      <p>
        Daily rainfall is aggregated to months. A gamma distribution is fitted to each calendar month
        over the 1994–2023 climatology, including the observed frequency of dry months. SPI-1 and SPI-3
        are the standardized anomalies from that fit. SPI-3 at or below −1.0 is high drought stress;
        −1.5 and below is extreme.
      </p>
      <h3 className="text-xl font-semibold">Flood</h3>
      <p>
        Flood watch uses location-specific rainfall percentiles, not one rainfall threshold for the whole
        region. Daily rain and 3-day rain are compared with the local 95th and 99th percentiles. Where a
        GloFAS river cell could be snapped to a real channel, discharge percentiles are included and the
        higher of the rainfall and river scores sets the flood class.
      </p>
      <h3 className="text-xl font-semibold">Alerts</h3>
      <p>
        Alert text is generated locally from the assessment numbers and a recommended action. No hosted
        language model is required.
      </p>
      <h3 className="text-xl font-semibold">Open sources</h3>
      <ul className="list-disc pl-5 space-y-2">
        {(sources?.sources || []).map((source) => (
          <li key={source.id}>
            <strong>{source.name}.</strong> {source.citation} License: {source.license}.
          </li>
        ))}
      </ul>
    </article>
  );
}
