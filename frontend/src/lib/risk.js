export const LEVELS = ['extreme', 'high', 'moderate', 'low', 'unknown'];

export function countLevels(locations) {
  const counts = Object.fromEntries(LEVELS.map((level) => [level, 0]));
  for (const location of locations) counts[location.overall_level] += 1;
  return counts;
}

/** Most severe first, then by place name. */
export function sortAlerts(alerts) {
  return [...alerts].sort(
    (a, b) =>
      LEVELS.indexOf(a.risk_level) - LEVELS.indexOf(b.risk_level) ||
      a.raw_context.location_name.localeCompare(b.raw_context.location_name),
  );
}

export function filterAlerts(alerts, { country, hazard, level }) {
  return alerts.filter(
    (alert) =>
      (!country || alert.raw_context.country === country) &&
      (!hazard || alert.hazard_type === hazard) &&
      (!level || alert.risk_level === level),
  );
}

/** Whole days between a data date such as 2026-12-15 and today. */
export function daysOld(date, today = new Date()) {
  const midnight = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((midnight - Date.parse(`${date}T00:00:00Z`)) / 86400000);
}

/** raised or not_raised while the five days last, then ended; none without a forecast. */
export function outlookState(latest, today = new Date()) {
  if (!latest.flood_outlook_until) return 'none';
  return daysOld(latest.flood_outlook_until, today) > 0 ? 'ended' : latest.flood_outlook;
}
