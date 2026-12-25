// Development only: `?view=` jumps to a screen that otherwise needs taps, for screenshots.
// Values: first, schedule, contact, sheet. Always null in production builds.
export const devView: string | null = import.meta.env.DEV ? new URLSearchParams(window.location.search).get('view') : null
