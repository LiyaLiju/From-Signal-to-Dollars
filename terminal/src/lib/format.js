export function formatNumber(value, options = {}) {
  if (value === null || value === undefined || value === '' || !Number.isFinite(Number(value))) return '—';
  const settings = typeof options === 'number' ? { maximumFractionDigits: options } : options;
  return new Intl.NumberFormat('en-US', {
    maximumFractionDigits: 2,
    minimumFractionDigits: 0,
    ...settings,
  }).format(Number(value));
}

export function normalizeUnit(unit) {
  const normalized = String(unit || '').toLowerCase();
  if (['percent', 'percentage', 'weight', 'decimal', 'return', 'rate'].includes(normalized) || normalized.startsWith('decimal ')) return normalized.includes('weight') ? 'weight' : 'percent';
  if (['usd_m', 'usd million', 'usd millions'].includes(normalized) || normalized.startsWith('$ millions')) return 'usd_m';
  if (['integer', 'count', 'analysts', '0 or 1'].includes(normalized)) return 'integer';
  return normalized;
}

export function formatValue(value, unit = 'number', options = {}) {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value !== 'number') return String(value);
  if (!Number.isFinite(value)) return '—';
  const normalized = normalizeUnit(unit);
  if (['percent', 'percentage', 'weight', 'decimal', 'return', 'rate'].includes(normalized)) {
    return `${formatNumber(value * 100, { maximumFractionDigits: 2, ...options })}%`;
  }
  if (['usd_m', '$ millions', 'usd million', 'usd millions'].includes(normalized)) {
    return `$${formatNumber(value, { maximumFractionDigits: 2, ...options })}m`;
  }
  if (normalized === 'integer' || normalized === 'count') return formatNumber(value, { maximumFractionDigits: 0, ...options });
  return formatNumber(value, options);
}

export function formatDate(value, short = false) {
  if (!value) return '—';
  const date = new Date(`${String(value).slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', ...(short ? {} : { day: 'numeric' }), year: 'numeric' });
}

export function unitLabel(unit) {
  if (String(unit).startsWith('$ millions')) return String(unit).replace('$ millions', 'USD MILLIONS').toUpperCase();
  if (String(unit).startsWith('index, start')) return 'TOTAL-RETURN INDEX · BASE 100';
  if (unit === 'decimal monthly rate') return 'MONTHLY RATE · %';
  return ({ percent: 'RETURN · %', weight: 'WEIGHT · %', usd_m: 'USD MILLIONS', index: 'INDEX', integer: 'COUNT', count: 'COUNT', number: 'VALUE' })[normalizeUnit(unit)] || String(unit || 'VALUE').toUpperCase();
}
