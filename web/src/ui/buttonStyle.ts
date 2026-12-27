// Shared by Button and by links that look like one.
// `primary` is marigold: a screen's one main action. `strong` confirms a step inside a screen.
export const VARIANTS = {
  primary: 'bg-accent text-ink hover:bg-accent-strong',
  strong: 'bg-ink text-white hover:bg-ink/85',
  secondary: 'bg-white text-ink ring-1 ring-inset ring-edge hover:bg-foil',
  quiet: 'text-ink underline underline-offset-4 decoration-edge hover:bg-foil',
  danger: 'text-problem underline underline-offset-4 hover:bg-foil',
}

export const BUTTON_CLASS = 'inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-[10px] px-5 py-2.5 text-center font-semibold leading-tight'
