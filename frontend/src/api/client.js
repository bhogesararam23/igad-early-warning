const API_BASE_URL = '/api';

export async function fetchApi(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `API Error: ${response.statusText}`);
  }
  return response.json();
}

export function getHealth() {
  return fetchApi('/health');
}

export function getOverview() {
  return fetchApi('/overview');
}

export function getCountries() {
  return fetchApi('/geo/countries');
}

export function getSources() {
  return fetchApi('/sources');
}

export function getValidation() {
  return fetchApi('/validation');
}

export function getLocations() {
  return fetchApi('/locations');
}

export function getLocationAnalysis(locationId) {
  return fetchApi(`/locations/${locationId}/analysis`);
}

export function getAlerts(locationId) {
  return locationId ? fetchApi(`/locations/${locationId}/alerts`) : fetchApi('/alerts?limit=200');
}
