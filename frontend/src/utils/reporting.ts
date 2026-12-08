const stationDate = new Intl.DateTimeFormat('en-IN', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata',
})

export function formatReportDate(value: string) {
  return `${stationDate.format(new Date(value))} IST`
}

export function formatReportLabel(value: string) {
  const label = value.replace(/-/g, ' ')
  return label.charAt(0).toUpperCase() + label.slice(1)
}
