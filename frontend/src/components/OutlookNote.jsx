import { outlookState } from '../lib/risk';

/** Shown only while a raised outlook is still current. */
export default function OutlookNote({ latest }) {
  if (outlookState(latest) !== 'raised') return null;
  return (
    <span
      title={`The five days to ${latest.flood_outlook_until} look unusually wet for this site`}
      className="text-xs font-semibold text-sky-950 bg-sky-100 border border-sky-300 rounded-full px-2 py-0.5 whitespace-nowrap"
    >
      Flood outlook raised
    </span>
  );
}
