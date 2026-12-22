const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const percent = new Intl.NumberFormat('en-US', {
  style: 'percent',
  minimumFractionDigits: 2,
  signDisplay: 'exceptZero',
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
