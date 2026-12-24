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
        −1.5 and below is extreme. A month that is not finished yet is compared with the same days in
        earlier years, not with full months.
      </p>
      <h3 className="text-xl font-semibold">Flood</h3>
      <p>
        Flood watch uses location-specific rainfall percentiles, not one rainfall threshold for the whole
        region. The score is the share of days in the site's own 1994–2023 record that were lower than the
        latest value. The highest rank of daily rain, 3-day rain, and river discharge sets the class:
        moderate from the 95th percentile, high from the 99th, extreme from the 99.9th. Rain below 10 mm
        never raises a flood watch.
      </p>
      <p>
        River discharge is ignored when the model cell is not a real channel, when its record drifts
        too much to be compared over time, when the upstream model changed, or when the last value is
        more than 10 days old. The site page then says so and only rainfall counts.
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
