import {
  CanvasTexture, CylinderGeometry, DirectionalLight, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, PerspectiveCamera, PlaneGeometry,
  PMREMGenerator, RingGeometry, Scene, SphereGeometry, SRGBColorSpace, WebGLRenderer,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'

/** resting: the capsule turns slowly. greeting: it rings now and then. ringing: a phone vibrates, with waves. talking: the phone, soft waves. */
export type Mood = 'resting' | 'greeting' | 'ringing' | 'talking'

const INK = '#1b1b1b'
const MARIGOLD = '#ffb800'
const RADIUS = 0.62
const HALF = 0.85 // of the straight part
const CYCLE_S = { greeting: 4, ringing: 2.6, talking: 2.6 }
const STARTS = [0, 0.75] // two rings in each cycle
const RING_S = 0.55
const WAVE_S = 1.8

const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches

// One scene for the page's life, moved to wherever it is shown: making one again would stutter.
// Without WebGL this throws, so the import fails and nothing is shown.
const renderer = new WebGLRenderer({ alpha: true, antialias: true })
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
const canvas = renderer.domElement
const scene = new Scene()
const camera = new PerspectiveCamera(28, 1, 0.1, 30)
camera.position.z = 8
scene.environment = new PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture
scene.environmentIntensity = 0.5
const sun = new DirectionalLight('#ffffff', 1.6)
sun.position.set(-2, 4, 4)
scene.add(sun)

const capsule = new Group()
const side = new CylinderGeometry(RADIUS, RADIUS, HALF, 64, 1, true)
const cap = new SphereGeometry(RADIUS, 64, 32, 0, Math.PI * 2, 0, Math.PI / 2)
for (const [index, color] of [MARIGOLD, INK].entries()) {
  const material = new MeshPhysicalMaterial({ color, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.12 })
  const half = new Group()
  const body = new Mesh(side, material)
  const end = new Mesh(cap, material)
  body.position.y = HALF / 2
  end.position.y = HALF
  half.add(body, end)
  half.rotation.x = index * Math.PI
  capsule.add(half)
}
scene.add(capsule)

// A phone, shown while one is being rung. Its screen is drawn once: an incoming call.
function callScreen() {
  const [w, h] = [256, 544]
  const page = document.createElement('canvas')
  page.width = w
  page.height = h
  const c = page.getContext('2d')!
  const glass = c.createLinearGradient(0, 0, 0, h)
  glass.addColorStop(0, '#2c2c2a')
  glass.addColorStop(1, '#0d0d0d')
  c.fillStyle = glass
  c.beginPath()
  c.roundRect(0, 0, w, h, 38)
  c.fill()
  c.fillStyle = '#000'
  c.beginPath()
  c.roundRect(w / 2 - 36, 16, 72, 20, 10)
  c.fill()
  c.fillStyle = MARIGOLD
  c.beginPath()
  c.arc(w / 2, 178, 50, 0, Math.PI * 2)
  c.fill()
  // the logo's capsule on it
  c.save()
  c.translate(w / 2, 178)
  c.rotate(-Math.PI / 4)
  c.fillStyle = INK
  c.beginPath()
  c.roundRect(-34, -15, 68, 30, 15)
  c.fill()
  c.fillStyle = '#fff'
  c.beginPath()
  c.roundRect(0, -15, 34, 30, [0, 15, 15, 0])
  c.fill()
  c.restore()
  c.textAlign = 'center'
  c.fillStyle = '#fff'
  c.font = '600 30px system-ui, sans-serif'
  c.fillText('Dose Call', w / 2, 284)
  c.fillStyle = '#a3a39f'
  c.font = '20px system-ui, sans-serif'
  c.fillText('calling…', w / 2, 316)
  for (const [x, color] of [[70, '#dc2626'], [186, '#16a34a']] as const) {
    c.fillStyle = color
    c.beginPath()
    c.arc(x, 452, 34, 0, Math.PI * 2)
    c.fill()
  }
  const texture = new CanvasTexture(page)
  texture.colorSpace = SRGBColorSpace
  texture.anisotropy = 4
  return texture
}

const phone = new Group()
const glass = new MeshBasicMaterial({ map: callScreen(), transparent: true })
const display = new Mesh(new PlaneGeometry(0.98, 2.08), glass)
display.position.z = 0.071
phone.add(new Mesh(new RoundedBoxGeometry(1.08, 2.18, 0.14, 6, 0.07), new MeshPhysicalMaterial({ color: '#232323', roughness: 0.3, metalness: 0.6, clearcoat: 1, clearcoatRoughness: 0.15 })), display)
phone.visible = false
scene.add(phone)

const circle = new RingGeometry(0.965, 1, 96)
const waves = STARTS.map(() => {
  const wave = new Mesh(circle, new MeshBasicMaterial({ color: MARIGOLD, transparent: true, side: DoubleSide, depthWrite: false }))
  wave.position.z = -1
  scene.add(wave)
  return wave
})

// it leans a little towards the pointer
const aim = { x: 0, y: 0 }
const lean = { x: 0, y: 0 }
if (!still) {
  window.addEventListener(
    'pointermove',
    (event) => {
      aim.x = event.clientX / window.innerWidth - 0.5
      aim.y = event.clientY / window.innerHeight - 0.5
    },
    { passive: true },
  )
}

let mood: Mood = 'resting'
let since = 0 // when the mood began, so a call's first ring comes at once
let asPhone = 0 // 0 the capsule, 1 the phone, and between them while one gives way to the other
let frame = 0

/** How hard it shakes `t` seconds into a cycle: 0 to 1 and back, for each ring. */
const shake = (t: number) => Math.max(0, ...STARTS.map((start) => (t > start && t < start + RING_S ? Math.sin(((t - start) / RING_S) * Math.PI) : 0)))

function draw(ms: number) {
  // at rest it only turns slowly: half the frames are plenty, and kinder to a phone's battery
  if (mood === 'resting' && asPhone === 0 && frame++ % 2) return
  const s = ms / 1000
  const t = still || mood === 'resting' ? -1 : ((ms - since) / 1000) % CYCLE_S[mood] // -1: between rings
  lean.x += (aim.x - lean.x) * 0.06
  lean.y += (aim.y - lean.y) * 0.06
  // tilted like the logo
  const buzz = mood === 'talking' ? 0 : shake(t)
  const onCall = mood === 'ringing' || mood === 'talking' ? 1 : 0
  asPhone = still || Math.abs(onCall - asPhone) < 0.01 ? onCall : asPhone + (onCall - asPhone) * 0.22
  capsule.visible = asPhone < 0.99
  phone.visible = asPhone > 0.01
  capsule.scale.setScalar(1 - asPhone)
  capsule.rotation.set(0.25 + lean.y * 0.5 + Math.sin(s * 0.8) * 0.1, lean.x * 0.9 + Math.sin(s * 0.5) * 0.45, -Math.PI / 4 + buzz * Math.sin(s * 55) * 0.13)
  capsule.position.y = Math.sin(s * 1.3) * 0.05
  // a phone buzzes sideways more than it turns
  phone.scale.setScalar(asPhone * 1.18)
  phone.rotation.set(0.1 + lean.y * 0.4, lean.x * 0.8 + Math.sin(s * 0.9) * 0.4, -0.1 + buzz * Math.sin(s * 62) * 0.07)
  phone.position.set(buzz * Math.sin(s * 78) * 0.05, Math.sin(s * 1.3) * 0.04, 0)
  glass.color.setScalar(mood === 'talking' ? 1 : 0.72 + buzz * 0.28) // the screen lights with each ring
  waves.forEach((wave, index) => {
    const age = (t - STARTS[index]) / WAVE_S
    wave.visible = age > 0 && age < 1
    if (!wave.visible) return
    wave.scale.setScalar(1 + (1 - (1 - age) ** 2) * 0.85)
    wave.material.opacity = (1 - age) * 0.9
  })
  renderer.render(scene, camera)
}

export function setMood(next: Mood) {
  if (next === mood) return
  mood = next
  since = performance.now()
  if (still && canvas.isConnected) draw(0)
}

/** Shows the capsule in `box`. Returns what takes it out again. */
// One canvas, so one place at a time: the newest box has it, and gets it back when a newer one goes.
const boxes: HTMLElement[] = []
let leave = () => {}

export function show(box: HTMLElement): () => void {
  boxes.push(box)
  leave()
  leave = place(box)
  return () => {
    boxes.splice(boxes.indexOf(box), 1)
    leave()
    const last = boxes.at(-1)
    leave = last ? place(last) : () => {}
  }
}

function place(box: HTMLElement): () => void {
  const fit = () => {
    if (!box.clientWidth) return
    renderer.setSize(box.clientWidth, box.clientHeight)
    camera.aspect = box.clientWidth / box.clientHeight
    camera.updateProjectionMatrix()
    draw(still ? 0 : performance.now())
  }
  box.append(canvas)
  fit()
  const sized = new ResizeObserver(fit)
  sized.observe(box)
  if (!still) renderer.setAnimationLoop(draw) // pauses by itself while the tab is hidden
  return () => {
    sized.disconnect()
    if (canvas.parentElement !== box) return // already shown elsewhere
    renderer.setAnimationLoop(null)
    canvas.remove()
  }
}
