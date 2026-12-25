const NOTES = {
  confirmed: ['Confirmed', 'A second rain source also shows unusual rain'],
  not_confirmed: ['Not confirmed', 'A second rain source does not show unusual rain'],
  river: ['River flow', 'River flow sets this level, so rain data cannot confirm it'],
  no_data: ['Not checked', 'The second rain source has no recent data'],
};

export default function ConfirmationNote({ confirmation }) {
  const note = NOTES[confirmation];
  if (!note) return null;
  return (
    <span title={note[1]} className="text-xs text-stone-700 border border-sand-200 rounded-full px-2 py-0.5 ml-1 whitespace-nowrap">
      {note[0]}
    </span>
  );
}
