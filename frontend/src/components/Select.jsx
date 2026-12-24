export default function Select({ label, value, onChange, options }) {
  return (
    <label className="text-sm text-stone-600">
      <span className="block mb-1">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="px-3 py-2 rounded-lg border border-sand-200 bg-white text-stone-900 capitalize"
      >
        <option value="">All</option>
        {options.map((item) => (
          <option key={item} value={item}>{item}</option>
        ))}
      </select>
    </label>
  );
}
