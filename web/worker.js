// Calcule les images en Python, dans le navigateur (Pyodide) : les fichiers
// asciis/*.py sont servis tels quels et exécutés ici, à côté de la page.
// Messages reçus  : start {id, cols, rows, aspect} · input {batch} · stop · sync
// Messages envoyés : list {list} · frame {data} · error {message}
const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const FPS = 30;

const BOOT = `
import sys, json
sys.path.insert(0, "/app")
import asciis

_s = {}

def listing():
    return json.dumps([{"id": i, "interactive": asciis.interactive(m), "cursor": getattr(m, "CURSOR", None)}
                       for i, m in asciis.discover()])

def start(ident, cols, rows, aspect):
    _s.clear()
    _s.update(ident=ident, mod=asciis.get(ident), ctl=asciis.Control(), cols=cols, rows=rows, aspect=aspect)

def events(batch):
    ctl = _s.get("ctl")
    if ctl is not None:
        for k, x, y in json.loads(batch):
            ctl.event(str(k), float(x), float(y))

def frame(t):
    s = _s
    cols, rows = s["cols"], s["rows"]
    try:
        grid = asciis.call_render(s["mod"], t, cols, rows, s["aspect"], s["ctl"])
    except Exception as e:
        grid = {k: (ch, (255, 90, 90)) for k, ch in enumerate(f"erreur dans {s['ident']}: {e!r}"[:cols])}
    return asciis.frame_json(grid, cols, rows, s["ctl"].pop_vibrate())
`;

let py, fn, timer = 0, t0 = 0;
const mtimes = {};

// Copie asciis/*.py du serveur dans le système de fichiers de Pyodide (seulement ce qui a changé).
async function sync() {
  const files = await (await fetch('/api/files', { cache: 'no-store' })).json();
  const names = new Set(files.map(f => f.name));
  for (const n of Object.keys(mtimes)) if (!names.has(n)) { py.FS.unlink('/app/asciis/' + n); delete mtimes[n]; }
  await Promise.all(files.filter(f => mtimes[f.name] !== f.mtime).map(async f => {
    const src = await (await fetch('/asciis/' + f.name, { cache: 'no-store' })).text();
    const path = '/app/asciis/' + f.name;
    py.FS.writeFile(path, src);
    py.FS.utime(path, f.mtime * 1000, f.mtime * 1000);  // discover() recharge selon la date
    mtimes[f.name] = f.mtime;
  }));
  postMessage({ type: 'list', list: JSON.parse(fn.listing()) });
}

function stop() { clearTimeout(timer); timer = 0; }
function tick() {
  const a = performance.now();
  postMessage({ type: 'frame', data: fn.frame((a - t0) / 1000) });
  timer = setTimeout(tick, Math.max(0, 1000 / FPS - (performance.now() - a)));
}

async function boot() {
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs');
  py = await loadPyodide({ indexURL: PYODIDE });
  await py.loadPackage('numpy');
  py.FS.mkdirTree('/app/asciis');
  const files = await (await fetch('/api/files', { cache: 'no-store' })).json();
  // __init__.py d'abord : sync() a besoin de listing()
  for (const f of files) {
    const src = await (await fetch('/asciis/' + f.name, { cache: 'no-store' })).text();
    py.FS.writeFile('/app/asciis/' + f.name, src);
    py.FS.utime('/app/asciis/' + f.name, f.mtime * 1000, f.mtime * 1000);
    mtimes[f.name] = f.mtime;
  }
  py.runPython(BOOT);
  const g = py.globals;
  fn = { listing: g.get('listing'), start: g.get('start'), events: g.get('events'), frame: g.get('frame') };
  postMessage({ type: 'list', list: JSON.parse(fn.listing()) });
}

// Les messages sont traités dans l'ordre, une fois Python prêt.
let chain = boot().catch(e => postMessage({ type: 'error', message: String(e) }));
onmessage = ({ data: m }) => {
  chain = chain.then(async () => {
    if (!fn) return;
    if (m.type === 'start') { stop(); fn.start(m.id, m.cols, m.rows, m.aspect); t0 = performance.now(); tick(); }
    else if (m.type === 'input') fn.events(m.batch);
    else if (m.type === 'stop') stop();
    else if (m.type === 'sync') await sync();
  }).catch(e => postMessage({ type: 'error', message: String(e) }));
};
