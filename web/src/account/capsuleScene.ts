import {
  CylinderGeometry, DirectionalLight, DoubleSide, Group, Mesh, MeshBasicMaterial, MeshPhysicalMaterial, PerspectiveCamera, PMREMGenerator, RingGeometry, Scene,
  SphereGeometry, WebGLRenderer,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'

const INK = '#1b1b1b'
const MARIGOLD = '#ffb800'
const RADIUS = 0.62
const HALF = 0.85 // of the straight part
const CYCLE_S = 4 // two rings of the phone, then a rest
const RINGS = [0, 0.75] // when each starts
const RING_S = 0.55
const WAVE_S = 1.9

/** How hard the phone is ringing at `t` seconds into the cycle: 0 to 1 and back, for each ring. */
const ringing = (t: number) => Math.max(0, ...RINGS.map((start) => (t > start && t < start + RING_S ? Math.sin(((t - start) / RING_S) * Math.PI) : 0)))

/** The logo's capsule, ringing like a phone, drawn into `box`. Returns what stops it. Throws without WebGL. */
export function capsuleScene(box: HTMLElement, still: boolean): () => void {
  const renderer = new WebGLRenderer({ alpha: true, antialias: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  box.append(renderer.domElement)

  const scene = new Scene()
  const room = new RoomEnvironment()
  const pmrem = new PMREMGenerator(renderer)
  const light = pmrem.fromScene(room, 0.04)
  scene.environment = light.texture
  scene.environmentIntensity = 0.5
  const sun = new DirectionalLight('#ffffff', 1.6)
  sun.position.set(-2, 4, 4)
  scene.add(sun)
  const camera = new PerspectiveCamera(28, 1, 0.1, 30)
  camera.position.z = 8

  const side = new CylinderGeometry(RADIUS, RADIUS, HALF, 64, 1, true)
  const cap = new SphereGeometry(RADIUS, 64, 32, 0, Math.PI * 2, 0, Math.PI / 2)
  const capsule = new Group()
  const materials = [MARIGOLD, INK].map((color, index) => {
    const material = new MeshPhysicalMaterial({ color, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.12 })
    const half = new Group()
    const body = new Mesh(side, material)
    const end = new Mesh(cap, material)
    body.position.y = HALF / 2
    end.position.y = HALF
    half.add(body, end)
    half.rotation.x = index * Math.PI
    capsule.add(half)
    return material
  })
  scene.add(capsule)

  const circle = new RingGeometry(0.965, 1, 96)
  const waves = RINGS.map(() => {
    const wave = new Mesh(circle, new MeshBasicMaterial({ color: MARIGOLD, transparent: true, opacity: 0, side: DoubleSide, depthWrite: false }))
    wave.position.z = -1
    scene.add(wave)
    return wave
  })

  // it leans a little towards the pointer
  const aim = { x: 0, y: 0 }
  const lean = { x: 0, y: 0 }
  const point = (event: PointerEvent) => {
    aim.x = event.clientX / window.innerWidth - 0.5
    aim.y = event.clientY / window.innerHeight - 0.5
  }

  const draw = (ms: number) => {
    const s = ms / 1000
    const t = s % CYCLE_S
    lean.x += (aim.x - lean.x) * 0.06
    lean.y += (aim.y - lean.y) * 0.06
    // tilted like the logo, turning slowly
    capsule.rotation.set(0.25 + lean.y * 0.5 + Math.sin(s * 0.8) * 0.1, lean.x * 0.9 + Math.sin(s * 0.5) * 0.45, -Math.PI / 4 + (still ? 0 : ringing(t) * Math.sin(s * 55) * 0.13))
    capsule.position.y = Math.sin(s * 1.3) * 0.05
    waves.forEach((wave, index) => {
      const age = still ? 0 : (t - RINGS[index]) / WAVE_S
      const on = age > 0 && age < 1
      wave.visible = on
      if (!on) return
      wave.scale.setScalar(1 + (1 - (1 - age) ** 2) * 0.85)
      wave.material.opacity = (1 - age) * 0.9
    })
    renderer.render(scene, camera)
  }

  const fit = () => {
    renderer.setSize(box.clientWidth, box.clientHeight)
    camera.aspect = box.clientWidth / box.clientHeight
    camera.updateProjectionMatrix()
    if (still) draw(0)
  }
  const sized = new ResizeObserver(fit)
  sized.observe(box)
  fit()
  if (!still) {
    window.addEventListener('pointermove', point, { passive: true })
    renderer.setAnimationLoop(draw) // pauses by itself while the tab is hidden
  }

  return () => {
    sized.disconnect()
    window.removeEventListener('pointermove', point)
    renderer.setAnimationLoop(null)
    for (const thing of [side, cap, circle, ...materials, ...waves.map((wave) => wave.material), light, pmrem, room]) thing.dispose()
    renderer.dispose()
    renderer.domElement.remove()
  }
}
