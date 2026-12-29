import type { CSSProperties, ReactNode } from 'react'

import type { Relation } from '../api'

// Head and shoulders in flat shapes, drawn on a 40×40 circle. What tells them apart at 32px is the
// outline: hair, grey hair, glasses, moustache, plait, and a child's big head on small shoulders.
const SKIN = '#c98f68'
const INK = '#14161a'
const GREY = '#8d949e'
const AMBER = '#ffb800'
const SLATE = '#555b66'
const WHITE = '#fff'

const shoulders = (fill: string) => <path d="M5 40c1-9 7-13 15-13s14 4 15 13z" fill={fill} />
const small = (fill: string) => <path d="M10 40c1-7 5-9.5 10-9.5s9 2.5 10 9.5z" fill={fill} />
const head = <circle cx="20" cy="18" r="8.5" fill={SKIN} />
const childHead = <circle cx="20" cy="21" r="9" fill={SKIN} />
const eyes = (y = 18) => (
  <g className="face-eyes" fill={INK}>
    <circle cx="16.8" cy={y} r="1" />
    <circle cx="23.2" cy={y} r="1" />
  </g>
)
const glasses = (
  <g fill="none" stroke={INK} strokeWidth=".9">
    <circle cx="16.6" cy="18.3" r="2.7" />
    <circle cx="23.4" cy="18.3" r="2.7" />
    <path d="M19.3 18h1.4" />
  </g>
)
const moustache = (fill: string) => <path d="M20 21.3c-2-1.2-4.2 0-4.8 1.8 1.8.6 3.6.4 4.8-.6 1.2 1 3 1.2 4.8.6-.6-1.8-2.8-3-4.8-1.8z" fill={fill} />
// hair lying on the top of the head
const cap = (fill: string) => <path d="M11.3 18c-.7-7 3.2-10.5 8.7-10.5s9.4 3.5 8.7 10.5c-1.2-3.500-2.2-4.500-3-5.500-3 2.200-8 2.700-12 1.200-1 1-1.600 2.3-2.4 4.3z" fill={fill} />

const DRAWN: Record<Relation, ReactNode> = {
  // hair in a low bun, an amber drape over one shoulder
  mother: (
    <>
      <circle cx="29" cy="22" r="5" fill={INK} />
      {shoulders(SLATE)}
      <path d="M8 33c6-3 14-6 24-5l2 4c-9 1-16 4-22 8H6z" fill={AMBER} />
      {head}
      {cap(INK)}
      {eyes()}
    </>
  ),
  // short hair, moustache, a collar
  father: (
    <>
      {shoulders(SLATE)}
      <path d="M15.5 27.5 20 33l4.5-5.5z" fill={WHITE} />
      {head}
      <path d="M11.5 16c0-6 4-8.5 8.5-8.5s8.5 2.5 8.5 8.5c-3-3.5-14-3.5-17 0z" fill={INK} />
      {eyes()}
      {moustache(INK)}
    </>
  ),
  // grey hair with a bun on top, glasses
  grandmother: (
    <>
      <circle cx="20" cy="7" r="4.5" fill={GREY} />
      {shoulders(WHITE)}
      <path d="M8 33c7 0 15 3 20 7H7z" fill={GREY} />
      {head}
      {cap(GREY)}
      {eyes(18.3)}
      {glasses}
    </>
  ),
  // bald on top, grey at the sides, glasses, grey moustache
  grandfather: (
    <>
      {shoulders(WHITE)}
      <path d="M19.5 29h1v11h-1z" fill={GREY} />
      {head}
      <path d="M11 14c-2 2-2 6 0 8l2-1c-.8-2-.8-4 0-6zM29 14c2 2 2 6 0 8l-2-1c.8-2 .8-4 0-6z" fill={GREY} />
      {eyes(18.3)}
      {glasses}
      {moustache(GREY)}
    </>
  ),
  // long hair down to the shoulders
  wife: (
    <>
      <path d="M9 31c1-4 1-9 1-14 0-13 20-13 20 0 0 5 0 10 1 14-3 2-19 2-22 0z" fill={INK} />
      {shoulders(AMBER)}
      {head}
      <path d="M11.5 17c0-10 17-10 17 0-4-1-8-3-9.5-6-1.5 3-4.5 5-7.5 6z" fill={INK} />
      {eyes()}
    </>
  ),
  // side-swept hair and a short beard
  husband: (
    <>
      {shoulders(INK)}
      {head}
      <path d="M11.5 18c.5 6 4 9.5 8.5 9.5s8-3.5 8.5-9.5c-2 3-3 4-4.5 4-2.5-1.5-5.5-1.5-8 0-1.5 0-2.5-1-4.5-4z" fill={INK} />
      <path d="M11.3 17c-1-8 5-10 9.7-9.5 3-2 9 0 8 3 1 2 0 4.5-.3 6.5-1-4-3-5-4-5.5-4 2-9 1-11.5 1.5-1 1-1.4 2.5-1.9 4z" fill={INK} />
      {eyes()}
    </>
  ),
  // a plait over one shoulder
  sister: (
    <>
      {shoulders(AMBER)}
      {head}
      {cap(INK)}
      <g fill={INK}>
        <circle cx="28.5" cy="21" r="3.2" />
        <circle cx="29.5" cy="26" r="3" />
        <circle cx="29" cy="31" r="2.7" />
        <circle cx="28" cy="36.5" r="2" />
      </g>
      <path d="M26.8 33.5h3.8v1.5h-3.8z" fill={WHITE} />
      {eyes()}
    </>
  ),
  // thick tousled hair, a plain tee
  brother: (
    <>
      {shoulders(GREY)}
      {head}
      <path d="M11 18c-2-6 1-9 3-9 0-3 5-4 7-2 3-2 7 0 7 3 2 1 3 4 1 8-1-3-2-4-3-5-3 1-9 1-12 0-1 1-2 3-3 5z" fill={INK} />
      {eyes()}
    </>
  ),
  // a child with two bunches
  daughter: (
    <>
      <g fill={INK}>
        <circle cx="8.5" cy="18" r="4.5" />
        <circle cx="31.5" cy="18" r="4.5" />
      </g>
      {small(AMBER)}
      {childHead}
      <path d="M11 21c-1-13 19-13 18 0-2-4-3-5-4-5.5-4 2-9 0-10-.5-2 1-3 3-4 6z" fill={INK} />
      <g fill={AMBER}>
        <circle cx="11.5" cy="15" r="1.6" />
        <circle cx="28.5" cy="15" r="1.6" />
      </g>
      {eyes(22)}
    </>
  ),
  // a child with a short crop and a tuft
  son: (
    <>
      {small(SLATE)}
      {childHead}
      <path d="M11 20c-1-7 3-9 7-9 0-2 2-4 5-4-1 1-1 3 0 4 4 1 7 3 6 9-2-3-3-4-5-4.5-3 1.5-7 1.5-9 .5-2 1-3 2-4 4z" fill={INK} />
      {eyes(22)}
    </>
  ),
  // no particular anyone
  other: (
    <>
      {shoulders(GREY)}
      {head}
      {cap(SLATE)}
      {eyes()}
    </>
  ),
}

// where the smile sits: lower on a child's bigger head, and under a moustache
const MOUTH_Y: Partial<Record<Relation, number>> = { daughter: 25.6, son: 25.6, father: 24.1, grandfather: 24.1, husband: 22.8 }

/** A person's picture, by how they are related. Give `name` only where it is not written beside it.
 *  It blinks, smiles, waves and answers to the pointer: the movement is in index.css, under "faces". */
export default function Avatar({ relation, name, size }: { relation: Relation; name?: string; size: number }) {
  // each relation starts its blink at its own moment, so a row of them never blinks together
  const mouthY = MOUTH_Y[relation] ?? 22.4
  const style = { '--blink': `${Object.keys(DRAWN).indexOf(relation) * -1.7}s` } as CSSProperties
  return (
    <svg viewBox="0 0 40 40" width={size} height={size} style={style} className="face shrink-0 rounded-full" {...(name ? { role: 'img', 'aria-label': name } : { 'aria-hidden': true })}>
      <circle cx="20" cy="20" r="20" fill="#dfe3e8" />
      <g className="face-person">
        {DRAWN[relation] ?? DRAWN.other}
        <path className="face-smile" d={`M17.6 ${mouthY}q2.4 2 4.8 0`} fill="none" stroke={relation === 'husband' ? WHITE : INK} strokeWidth=".9" strokeLinecap="round" />
      </g>
      {/* a hand that comes up to wave */}
      <g className="face-hand" fill={SKIN}>
        <path d="M6.3 40l.9-10h3.2l1.3 10z" />
        <circle cx="8.7" cy="27.8" r="3.3" />
        <circle cx="11.7" cy="28.8" r="1.3" />
      </g>
    </svg>
  )
}
