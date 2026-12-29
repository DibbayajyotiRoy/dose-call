import {
  CylinderGeometry, DirectionalLight, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, PerspectiveCamera, PMREMGenerator, RingGeometry, Scene,
  SphereGeometry, WebGLRenderer,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'

/** resting: turns slowly. ringing: shakes, with waves. greeting: the same with longer rests. talking: soft waves. */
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

/** How hard it shakes `t` seconds into a cycle: 0 to 1 and back, for each ring. */
const shake = (t: number) => Math.max(0, ...STARTS.map((start) => (t > start && t < start + RING_S ? Math.sin(((t - start) / RING_S) * Math.PI) : 0)))

function draw(ms: number) {
  const s = ms / 1000
  const t = still || mood === 'resting' ? -1 : ((ms - since) / 1000) % CYCLE_S[mood] // -1: between rings
  lean.x += (aim.x - lean.x) * 0.06
  lean.y += (aim.y - lean.y) * 0.06
  // tilted like the logo
  const turn = mood === 'talking' ? 0 : shake(t) * Math.sin(s * 55) * 0.13
  capsule.rotation.set(0.25 + lean.y * 0.5 + Math.sin(s * 0.8) * 0.1, lean.x * 0.9 + Math.sin(s * 0.5) * 0.45, -Math.PI / 4 + turn)
  capsule.position.y = Math.sin(s * 1.3) * 0.05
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
}

/** Shows the capsule in `box`. Returns what takes it out again. */
export function show(box: HTMLElement): () => void {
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
