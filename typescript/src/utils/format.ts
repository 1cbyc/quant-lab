const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const percent = new Intl.NumberFormat('en-US', {
  style: 'percent',
  minimumFractionDigits: 2,
  signDisplay: 'exceptZero',
});
const wholeDollars = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});
const wholePercent = new Intl.NumberFormat('en-US', { style: 'percent' });
const rate = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 2 });
const lead = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: 'negative',
});
const date = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
});
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

export function formatDollars(value: number): string {
  return dollars.format(value);
}

export function formatPercent(value: number): string {
  return percent.format(value);
}

export function formatDay(timestamp: string): string {
  return day.format(new Date(`${timestamp}Z`));
}

export function formatQuantity(value: number): string {
  return value.toLocaleString('en-US', { maximumFractionDigits: 6 });
}

export function formatTime(timestamp: string): string {
  return `${formatDay(timestamp)} ${timestamp.slice(0, 4)}, ${timestamp.slice(11, 16)}`;
}

export function formatWholeDollars(value: number): string {
  return wholeDollars.format(value);
}

export function formatWholePercent(value: number): string {
  return wholePercent.format(value);
}

export function formatRate(value: number): string {
  return rate.format(value);
}

export function formatLead(value: number): string {
  const shown = lead.format(value);
  return value > 0 && Number(shown) !== 0 ? `+${shown}` : shown;
}

export function formatDate(value: string): string {
  return date.format(new Date(`${value}T00:00:00Z`));
}
