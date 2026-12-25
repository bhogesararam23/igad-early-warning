import { useEffect, useState } from 'react';
import ConfirmationTable from '../components/ConfirmationTable';
import OutlookTable from '../components/OutlookTable';
import ValidationTable from '../components/ValidationTable';
import { getSources, getValidation } from '../api/client';

export default function MethodologyPage() {
  const [sources, setSources] = useState(null);
  const [validation, setValidation] = useState(null);

  useEffect(() => {
    getSources().then(setSources).catch(() => setSources({ sources: [] }));
    getValidation().then(setValidation).catch(() => setValidation(null));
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
        Drought uses monthly rainfall from CHIRPS, which combines satellites with rain gauges. A gamma
        distribution is fitted to each calendar month over the 1994–2023 climatology, including the
        observed frequency of dry months. SPI-3 compares the last three complete months with the same
        months in those years. At or below −1.0 is high drought stress; −1.5 and below is extreme.
        SPI-6 and SPI-12 show longer dry spells but do not set the level.
      </p>
      <p>
        Vegetation seen by satellite is shown as a second opinion. It is measured separately from
        rainfall, so agreement makes a drought warning more credible. It never changes the level.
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
      <p>
        A rain warning is then checked against a second rain source, the NOAA rainfall archive averaged
        within 100 km. It is marked confirmed when that source also saw unusual rain in the last three
        days. The mark never changes the level, but an unconfirmed warning deserves a local check first.
      </p>
      <h3 className="text-xl font-semibold">Flood outlook</h3>
      <p>
        The outlook looks five days ahead. It adds the rain that the NOAA ensemble forecast expects within
        50 km to a measure of how wet the ground already is. It is raised when the sum is higher than in 95%
        of the site's past forecasts. It never changes a level and sends no alert. When its five days are
        over, the dashboard says so.
      </p>
      {validation && (
        <>
          <h3 className="text-xl font-semibold">How well it matches real events</h3>
          <p>
            Past levels were compared with recorded floods, declared droughts, and measured vegetation. A
            useful level is reached often in the first column and rarely in the second.
          </p>
          <ValidationTable
            title="Drought level against stressed vegetation"
            eventLabel="Vegetation stressed"
            ordinaryLabel="Vegetation not stressed"
            unit="months of stressed vegetation at 29 sites"
            result={validation.drought_vegetation}
          />
          <ValidationTable
            title="Drought level against declared drought emergencies"
            eventLabel="Before a declaration"
            ordinaryLabel="Other times"
            unit="declarations"
            result={validation.drought_emergencies}
          />
          <ValidationTable
            title="Flood level against recorded floods"
            eventLabel="Around a recorded flood"
            ordinaryLabel="Same weeks, other years"
            unit="floods"
            result={validation.flood}
          />
          {validation.flood_confirmation && <ConfirmationTable result={validation.flood_confirmation} />}
          {validation.flood_outlook && <OutlookTable result={validation.flood_outlook} />}
        </>
      )}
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
