const KEY = 'showThinkingSummaries'

/** settings.json with the one line changed and every other character kept; throws if it is not JSON. */
export const withSummaries = (raw: string, isOn: boolean): string => {
  const before = JSON.parse(raw) as Record<string, unknown>
  const newline = raw.includes('\r\n') ? '\r\n' : '\n'
  const changed =
    KEY in before
      ? raw.replace(new RegExp(`("${KEY}"\\s*:\\s*)(?:true|false)`), `$1${isOn}`)
      : raw.replace('{', `{${newline}  "${KEY}": ${isOn}${Object.keys(before).length ? ',' : newline}`)
  const after = JSON.parse(changed) as Record<string, unknown>
  if (JSON.stringify({ ...after, [KEY]: 0 }) !== JSON.stringify(KEY in before ? { ...before, [KEY]: 0 } : { [KEY]: 0, ...before }))
    throw new Error('the settings file has an unexpected shape')
  if (after[KEY] !== isOn) throw new Error('the setting did not change')
  return changed
}
