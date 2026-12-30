type Pane = { is_this_session?: boolean; focused?: boolean }
type Layout = {
  main_window?: { panes?: Pane[] }
  this_session?: { on_screen?: boolean }
}

/**
 * Whether the app has this session selected, from its own window layout report: on screen and, in
 * a split view, the pane in use. Undefined when the report does not say.
 */
export const isSelected = (report: string): boolean | undefined => {
  let layout: Layout
  try {
    layout = JSON.parse(report) as Layout
  } catch {
    return undefined
  }
  const isOnScreen = layout?.this_session?.on_screen
  if (typeof isOnScreen !== 'boolean') return undefined
  if (!isOnScreen) return false
  // On screen but not in the main window: it has a window of its own.
  const own = layout.main_window?.panes?.filter(pane => pane.is_this_session) ?? []
  return own.length === 0 || own.some(pane => pane.focused !== false)
}
