export function csvText(rows: Record<string, unknown>[], columns: string[]) {
  function cell(value: unknown) {
    let text = value == null ? '' : String(value)
    // Protect spreadsheet users without altering the source research records.
    if (/^[=+@\-\t\r]/.test(text)) text = "'" + text
    return '"' + text.replaceAll('"', '""') + '"'
  }
  return [columns.map(cell).join(','), ...rows.map(row => columns.map(column => cell(row[column])).join(','))].join('\r\n')
}
export function downloadCsv(rows: Record<string, unknown>[], columns: string[], filename: string) {
  if (rows.length > 5000) throw new Error('Please narrow the selection to 5,000 records or fewer before exporting.')
  const url = URL.createObjectURL(new Blob(['\uFEFF', csvText(rows, columns)], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
