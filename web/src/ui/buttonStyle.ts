// Shared by Button and by links that look like one.
// `primary` is a screen's one main action. `quiet` is an action in a line of text or a toolbar.
export const VARIANTS = {
  primary: 'bg-ink text-white hover:bg-ink/85',
  strong: 'bg-ink text-white hover:bg-ink/85',
  secondary: 'bg-white text-ink ring-1 ring-inset ring-line hover:bg-foil',
  quiet: 'text-muted hover:bg-foil hover:text-ink',
  danger: 'text-problem hover:bg-problem-soft',
}

export const BUTTON_CLASS = 'inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-[10px] px-5 py-2.5 text-center font-medium leading-tight active:scale-[0.985]'
