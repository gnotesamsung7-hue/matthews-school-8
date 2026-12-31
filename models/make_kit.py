"""Builds every prop and character for Matthew's School 8 in Blender (bpy). Smooth, rounded shapes only.
Run: python3 make_kit.py  ->  kit.glb, kit.blend, kit.json (compact copy that goes inside the game)."""
import bpy, math, json, base64, random, sys
import numpy as np
from math import pi, sin, cos
from mathutils import Euler, Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
MODELS = {}; CUR = None; PART = None

def model(n):
    global CUR, PART
    CUR = MODELS[n] = {}; part('body')
def part(n, piv=(0, 0, 0)):
    global PART
    PART = CUR.setdefault(n, {'piv': piv, 'm': {}})
def put(V, N, F, col, cls):
    """V, N per corner-vertex, F triangles"""
    PART['m'].setdefault((col, cls), []).append((np.asarray(V, float) - PART['piv'], np.asarray(N, float), np.asarray(F, int)))
def take(ob, col, cls):
    ob.data.polygons.foreach_set('use_smooth', [True] * len(ob.data.polygons)); ob.data.update()
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh(); me.calc_loop_triangles()
    mw = np.array(ob.matrix_world); co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    nl = len(me.loops); vi = np.empty(nl, int); me.loops.foreach_get('vertex_index', vi)
    nr = np.empty(nl * 3); me.corner_normals.foreach_get('vector', nr); nr = nr.reshape(-1, 3)
    tr = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', tr)
    v = co[vi] @ mw[:3, :3].T + mw[:3, 3]; n = nr @ np.linalg.inv(mw[:3, :3]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    put(v, n, tr.reshape(-1, 3), col, cls); ev.to_mesh_clear(); d = ob.data; bpy.data.objects.remove(ob); bpy.data.meshes.remove(d)
def mesh(V, F, loc=(0, 0, 0), rot=(0, 0, 0)):
    me = bpy.data.meshes.new('t'); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update()
    ob = bpy.data.objects.new('t', me); bpy.context.collection.objects.link(ob); ob.location = loc; ob.rotation_euler = rot
    bpy.context.view_layer.update(); return ob
def bev(ob, r, seg):
    b = ob.modifiers.new('b', 'BEVEL'); b.width = r; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = .6; b.harden_normals = True
def rb(w, d, h, x, y, z, col, r=.04, cls='m', rot=(0, 0, 0), seg=2):
    a, b, c = w / 2, d / 2, h / 2; r = min(r, .98 * min(a, b, c))
    ob = mesh([(sx * a, sy * b, sz * c) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], (x, y, z), rot)
    bev(ob, r, seg); take(ob, col, cls)
def slab(pts, th, x, y, z, col, r=.02, cls='m', rot=(0, 0, 0), seg=2):
    """flat outline (x,z) pushed th thick along y, edges rounded"""
    n = len(pts); V = [(p[0], -th / 2, p[1]) for p in pts] + [(p[0], th / 2, p[1]) for p in pts]
    ob = mesh(V, [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], (x, y, z), rot)
    bev(ob, r, seg); take(ob, col, cls)
def smoothpts(P, k, cyc=False):
    P = np.array(P, float); n = len(P); out = []
    for i in range(n if cyc else n - 1):
        g = lambda j: P[j % n] if cyc else P[min(max(j, 0), n - 1)]
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for t in np.arange(k) / k: out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not cyc: out.append(P[-1])
    return np.array(out)
def rot3(V, r): return V @ np.array(Euler(r).to_matrix()).T
def grid(R, col, cls, cyc, loc=(0, 0, 0), rot=(0, 0, 0)):
    """R: rings x points x 3 (points wrap round)"""
    m, n = R.shape[:2]; du = np.roll(R, -1, 1) - np.roll(R, 1, 1)
    dv = (np.roll(R, -1, 0) - np.roll(R, 1, 0)) if cyc else np.gradient(R, axis=0)
    N = np.cross(du, dv); L = np.linalg.norm(N, axis=2, keepdims=True); ax = R - R.mean(1, keepdims=True)
    bad = L[..., 0] < 1e-9
    N = N / (L + 1e-12)
    if bad.any():
        d = R[1:].mean((0, 1)) - R[0].mean(0)
        for i in range(m):
            if bad[i].any(): v = R[i].mean(0) - R[1 if i == 0 else m - 2].mean(0); N[i] = v / (np.linalg.norm(v) + 1e-9)
    if (N * ax).sum() < 0: N = -N; flip = True
    else: flip = False
    F = []
    for i in range(m if cyc else m - 1):
        for j in range(n):
            a, b, c, d = i * n + j, i * n + (j + 1) % n, ((i + 1) % m) * n + (j + 1) % n, ((i + 1) % m) * n + j
            F += [(a, c, b), (a, d, c)] if flip else [(a, b, c), (a, c, d)]
    V = R.reshape(-1, 3); F = np.array(F); A = V[F]; ar = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); F = F[ar > 1e-10]
    put(rot3(V, rot) + loc, rot3(N.reshape(-1, 3), rot), F, col, cls)
def lathe(prof, col, x=0, y=0, z=0, cls='m', n=22, k=3, rot=(0, 0, 0)):
    """profile (radius, height) spun round z; k = smoothing between the points"""
    p = smoothpts(prof, k) if k > 1 else np.array(prof, float); p[:, 0] = np.maximum(p[:, 0], 0); a = np.arange(n) * 2 * pi / n; m = len(p)
    q = np.vstack([p, [0, p[-1, 1]], [0, p[0, 1]]]); area = (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()
    if area < 0: p = p[::-1]
    # each band gets its own normals where the profile turns sharply, and shares them where it is smooth
    d = np.diff(p, axis=0); L = np.linalg.norm(d, axis=1); keep = L > 1e-7; d = d / (L[:, None] + 1e-12); sn = np.stack([d[:, 1], -d[:, 0]], 1); idx = np.where(keep)[0]
    V, N, F = [], [], []; C, S_ = np.cos(a), np.sin(a)
    for w, i in enumerate(idx):
        pr = idx[w - 1] if w else i; nx = idx[w + 1] if w + 1 < len(idx) else i
        for j, o in ((i, pr), (i + 1, nx)):
            v = sn[i] + sn[o] if sn[i] @ sn[o] > .55 else sn[i]; v = v / np.linalg.norm(v)
            V.append(np.stack([p[j, 0] * C, p[j, 0] * S_, np.full(n, p[j, 1])], 1)); N.append(np.stack([v[0] * C, v[0] * S_, np.full(n, v[1])], 1))
        b = w * 2 * n
        for j in range(n):
            j2 = (j + 1) % n
            if p[i, 0] > 1e-6: F.append((b + j, b + j2, b + n + j2))
            if p[i + 1, 0] > 1e-6: F.append((b + j, b + n + j2, b + n + j))
    put(rot3(np.concatenate(V), rot) + (x, y, z), rot3(np.concatenate(N), rot), np.array(F), col, cls)
def ball(rx, ry, rz, x, y, z, col, cls='m', n=18, rot=(0, 0, 0)):
    t = np.linspace(-pi / 2, pi / 2, n // 2 + 1); a = np.arange(n) * 2 * pi / n
    c = np.cos(t); c[0] = c[-1] = 0; U = np.stack([np.outer(c, np.cos(a)), np.outer(c, np.sin(a)), np.repeat(np.sin(t)[:, None], n, 1)], 2)
    s = np.array([rx, ry, rz]); V = (U * s).reshape(-1, 3); N = (U / s).reshape(-1, 3); N /= np.linalg.norm(N, axis=1, keepdims=True); m = len(t); F = []
    for i in range(m - 1):
        for j in range(n):
            a_, b, c_, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j
            if i > 0: F.append((a_, b, c_))
            if i < m - 2: F.append((a_, c_, d))
            elif i == m - 2 and i == 0: F.append((a_, c_, d))
    put(rot3(V, rot) + (x, y, z), rot3(N, rot), F, col, cls)
def tube(P, r, col, cls='m', cyc=False, n=10, k=5):
    """round pipe through points; r = one radius or a list"""
    p = smoothpts(P, k, cyc) if k > 1 else np.array(P, float); m = len(p)
    rr = np.full(m, r, float) if np.isscalar(r) else np.interp(np.linspace(0, 1, m), np.linspace(0, 1, len(r)), r)
    T = (np.roll(p, -1, 0) - np.roll(p, 1, 0)) if cyc else np.gradient(p, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    u = np.cross(T[0], (0, 0, 1) if abs(T[0][2]) < .9 else (1, 0, 0)); u /= np.linalg.norm(u); R = []; a = np.arange(n) * 2 * pi / n
    for i in range(m):
        u = u - T[i] * (u @ T[i]); u /= np.linalg.norm(u); v = np.cross(T[i], u); R.append(p[i] + rr[i] * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v)))
    grid(np.array(R), col, cls, cyc)
    if not cyc:
        for i in (0, m - 1): ball(rr[i], rr[i], rr[i], *p[i], col, cls, n=n)
def ring(R, r, x, y, z, col, cls='m', rot=(0, 0, 0), n=28, m=10):
    a = np.arange(n) * 2 * pi / n; b = np.arange(m) * 2 * pi / m
    grid(np.stack([np.outer(np.cos(a), R + r * np.cos(b)), np.outer(np.sin(a), R + r * np.cos(b)), np.repeat(r * np.sin(b)[None], n, 0)], 2), col, cls, True, (x, y, z), rot)
def blob(L, col, vox=.03, cls='m', tris=1600, sm=6):
    """balls melted into one smooth body (Blender voxel remesh)"""
    import bmesh
    bm = bmesh.new()
    for (x, y, z, rx, ry, rz) in L:
        g = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        for v in g['verts']: v.co = Vector((x + v.co.x * rx, y + v.co.y * ry, z + v.co.z * rz))
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new('b', me); bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new('r', 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = vox; m.use_smooth_shade = True
    m = ob.modifiers.new('s', 'SMOOTH'); m.factor = .5; m.iterations = sm
    bpy.context.view_layer.update(); n = len(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) * 2
    if n > tris: m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = tris / n
    take(ob, col, cls)
def eyes(x, y, z, r=.05, dx=.09, look=(0, -1, 0)):
    for s in (-1, 1):
        ball(r, r * .7, r, x + s * dx, y, z, 'white', 'g', 14); ball(r * .55, r * .5, r * .6, x + s * dx, y - r * .5, z, 'ink', 'g', 12); ball(r * .18, r * .15, r * .18, x + s * dx + r * .18, y - r * .95, z + r * .25, 'white', 'e', 8)
def leg4(w, d, h, r, col, cls='k', splay=.05):
    for sx in (-1, 1):
        for sy in (-1, 1): tube([(sx * w, sy * d, h), (sx * (w + splay), sy * (d + splay), .02)], r, col, cls, k=1, n=8)
def circ(r, n=16, sx=1, sy=1): return [(cos(i * 2 * pi / n) * r * sx, sin(i * 2 * pi / n) * r * sy) for i in range(n)]
rnd = random.Random(8)

# ================= 0 SCHOOL HALLWAY =================
for nm, c in (('lockersA', 'blue'), ('lockersB', 'sky')):
    model(nm)
    rb(2.4, .5, .12, 0, 0, .06, 'navy', .03)
    for i in range(4):
        x = -.9 + i * .6
        rb(.57, .5, 2.05, x, 0, 1.17, c, .05, 'g'); rb(.47, .06, 1.84, x, -.25, 1.17, c + '2', .03, 'g')
        for k in range(3): rb(.24, .03, .035, x, -.285, 1.86 - k * .08, 'navy', .012, seg=1)
        ball(.035, .03, .07, x + .16, -.3, 1.15, 'steel', 'k', 10)
model('fountain')
lathe([(0, .5), (.12, .5), (.16, .62), (.3, .78), (.34, .9), (.3, .92), (.24, .86), (0, .82)], 'steel', cls='k'); lathe([(.16, 0), (.1, .06), (.09, .5), (0, .52)], 'white', cls='g')
tube([(0, .16, .86), (0, .17, 1.0), (0, .08, 1.06), (0, .04, 1.02)], .022, 'steel', 'k')
model('fishtank')
rb(1.5, .5, .75, 0, 0, .375, 'wood', .07); rb(1.52, .56, .05, 0, 0, .77, 'wood2', .02)
for x in (-.36, .36): rb(.62, .03, .5, x, -.25, .4, 'wood2', .04); ball(.03, .03, .03, x + (.2 if x < 0 else -.2), -.29, .42, 'gold', 'k', 8)
rb(1.36, .46, .1, 0, 0, .86, 'sand', .04); rb(1.4, .5, .06, 0, 0, 1.6, 'navy', .025, 'g')
for x, h, c in ((-.45, .4, 'leaf'), (-.36, .28, 'leaf2'), (.42, .45, 'leaf'), (.5, .3, 'leaf2')): tube([(x, .05, .9), (x + .05, .05, .9 + h * .5), (x - .03, .05, .9 + h)], [.03, .035, .008], c)
ball(.13, .1, .09, .1, .06, .93, 'coral'); rb(1.4, .5, .72, 0, 0, 1.23, 'glass', .03, 't')
model('fish'); blob([(0, 0, 0, .2, .1, .13), (-.14, 0, 0, .1, .05, .07)], 'orange', .02, 'g', 700)
ball(.03, .03, .03, .11, -.08, .04, 'white', 'g', 10); ball(.018, .018, .018, .12, -.1, .04, 'ink', 'g', 8); ball(.03, .03, .03, .11, .08, .04, 'white', 'g', 10); ball(.018, .018, .018, .12, .1, .04, 'ink', 'g', 8)
slab(circ(.1, 10, .9, .5), .02, .02, 0, .13, 'orange2', .008, 'g'); part('tail', (-.2, 0, 0)); slab([(-.2, .02), (-.36, .13), (-.32, 0), (-.36, -.13), (-.2, -.02)], .025, 0, 0, 0, 'orange2', .008, 'g')
model('backpack'); blob([(0, 0, .3, .2, .13, .24), (0, 0, .5, .15, .1, .12), (0, -.04, .18, .2, .13, .14)], 'red', .025, tris=1000); blob([(0, -.13, .2, .15, .08, .13)], 'red2', .02, tris=400)
tube([(-.05, .02, .6), (-.03, .02, .67), (.03, .02, .67), (.05, .02, .6)], .015, 'navy'); tube([(-.11, -.205, .28), (0, -.222, .29), (.11, -.205, .28)], .01, 'gold', 'k')
for s in (-1, 1): tube([(s * .1, .1, .56), (s * .13, .2, .4), (s * .13, .12, .12)], .025, 'navy')
model('pendant'); tube([(0, 0, 0), (0, 0, -.55)], .012, 'navy', k=1, n=6); lathe([(.03, -.5), (.1, -.52), (.2, -.6), (.36, -.72), (.4, -.8), (.37, -.8), (.3, -.74), (0, -.62)], 'yellow', cls='g'); ball(.16, .16, .16, 0, 0, -.76, 'bulb', 'e')
model('trophies')
for z in (.1, .85, 1.6): rb(1.7, .42, .06, 0, 0, z, 'wood2', .02)
for x in (-.85, .85): rb(.07, .44, 1.62, x, 0, .86, 'wood', .03)
rb(1.7, .04, 1.55, 0, .2, .85, 'wood', .015); slab([(-.88, 0), (-.7, .16), (0, .24), (.7, .16), (.88, 0)], .44, 0, 0, 1.62, 'wood', .03)
for z in (.13, .88):
    for x, c, s in ((-.52, 'gold', 1), (0, 'steel', .8), (.5, 'gold', .9)):
        lathe([(.12 * s, 0), (.12 * s, .05 * s), (.03 * s, .1 * s), (.03 * s, .2 * s), (.12 * s, .3 * s), (.15 * s, .47 * s), (.13 * s, .47 * s), (0, .3 * s)], c, x, 0, z, 'k', 16)
        for q in (-1, 1): tube([(x + q * .13 * s, 0, z + .42 * s), (x + q * .22 * s, 0, z + .4 * s), (x + q * .2 * s, 0, z + .3 * s), (x + q * .1 * s, 0, z + .26 * s)], .014, c, 'k', n=6)
model('flag'); slab([(-.2, 0), (.2, 0), (.03, -.36), (-.03, -.36)], .02, 0, 0, 0, 'tint', .012)

# ================= 1 CLASSROOM =================
model('desk'); rb(.62, .46, .05, 0, 0, .7, 'maple', .025); rb(.54, .4, .1, 0, .02, .62, 'mint', .04)
for s in (-1, 1): tube([(s * .27, -.18, .03), (s * .27, -.2, .5), (s * .27, 0, .62), (s * .27, .2, .5), (s * .27, .2, .03)], .02, 'steel', 'k')
rb(.2, .15, .012, -.1, -.05, .732, 'white', .004, seg=1); tube([(.12, -.1, .735), (.2, .06, .735)], .01, 'orange', k=1, n=6)
model('chair'); rb(.4, .38, .05, 0, 0, .44, 'tint', .024, 'g'); slab([(-.18, 0), (.18, 0), (.2, .2), (.12, .28), (-.12, .28), (-.2, .2)], .04, 0, .2, .56, 'tint', .018, 'g', (-.12, 0, 0))
for s in (-1, 1): tube([(s * .17, -.17, .02), (s * .16, -.15, .42)], .016, 'steel', 'k', k=1, n=8); tube([(s * .18, .2, .02), (s * .16, .16, .42), (s * .14, .22, .72)], .016, 'steel', 'k', n=8)
model('globe'); lathe([(.2, 0), (.2, .03), (.05, .07), (.03, .16), (0, .17)], 'wood2'); tube([(0, .02, .15), (.27, 0, .3), (.27, 0, .55), (.1, 0, .74)], .016, 'gold', 'k'); part('ball', (0, 0, .46)); ball(.23, .23, .23, 0, 0, .46, 'sea', 'g', 24)
for a, z, w, h in ((0, .52, .12, .09), (.9, .42, .09, .12), (2.2, .5, .14, .08), (3.4, .4, .1, .1), (4.6, .54, .13, .09), (5.5, .38, .08, .07)):
    q = math.sqrt(max(.23 ** 2 - (z - .46) ** 2, .01)) * .9; ball(w, .045, h, q * cos(a), q * sin(a), z, 'leaf', 'g', 12, rot=(0, 0, a + pi / 2))
model('easel')
for s in (-1, 1): tube([(s * .45, -.12, .02), (s * .3, 0, 1.6)], .025, 'maple', k=1)
tube([(0, .4, .02), (0, .03, 1.5)], .025, 'maple', k=1); rb(1.0, .04, .8, 0, -.07, 1.15, 'maple', .02, rot=(-.08, 0, 0)); rb(.9, .03, .7, 0, -.1, 1.15, 'white', .012, rot=(-.08, 0, 0)); rb(.9, .1, .04, 0, -.13, .72, 'maple', .018)
ball(.1, .012, .1, .25, -.115, 1.32, 'yellow'); slab([(-.18, 0), (0, .16), (.18, 0)], .015, -.15, -.13, 1.1, 'red', .006); rb(.26, .015, .2, -.15, -.13, 1.0, 'sky', .006); tube([(.12, -.13, .98), (.25, -.13, 1.03), (.38, -.13, .98)], .018, 'leaf', n=6)
model('cubby'); rb(1.8, .4, .9, 0, 0, .47, 'white', .06, 'g')
for i in range(3):
    for j in range(2): rb(.5, .06, .34, -.57 + i * .57, -.19, .27 + j * .4, ['coral', 'yellow', 'mint', 'sky', 'pink', 'orange'][i + j * 3], .05); ball(.05, .03, .02, -.57 + i * .57, -.23, .3 + j * .4, 'white', 'g', 10)
model('crayons'); lathe([(0, 0), (.09, 0), (.1, .1), (.1, .2), (.085, .2), (.085, .05), (0, .04)], 'sky', cls='g', n=16)
for i, c in enumerate(('red', 'yellow', 'leaf', 'purple', 'orange')): a = i * 1.26; tube([(.03 * cos(a), .03 * sin(a), .05), (.07 * cos(a), .07 * sin(a), .3)], .017, c, k=1, n=8); lathe([(.016, 0), (.004, .04), (0, .042)], c, .071 * cos(a), .071 * sin(a), .3, n=8, k=1)
model('apple'); blob([(-.05, 0, .13, .12, .13, .13), (.05, 0, .13, .12, .13, .13)], 'red', .02, 'g', 700); tube([(0, 0, .24), (.02, 0, .31)], .012, 'bark', n=6); ball(.06, .03, .012, .07, 0, .29, 'leaf', 'g', 10, (0, -.4, 0))
model('turtle'); lathe([(.3, .1), (.31, .16), (.26, .28), (.14, .36), (0, .38)], 'leaf2', cls='g'); ring(.29, .035, 0, 0, .13, 'sand')
for a in range(6): ball(.075, .075, .03, .17 * cos(a * pi / 3), .17 * sin(a * pi / 3), .3, 'leaf', 'g', 10, (sin(a * pi / 3) * -.55, cos(a * pi / 3) * .55, 0))
ball(.08, .08, .03, 0, 0, .375, 'leaf', 'g', 10)
for sx in (-1, 1):
    for sy in (-1, 1): ball(.09, .1, .08, sx * .22, sy * .2, .08, 'lime', n=12)
part('head', (0, -.26, .15)); blob([(0, -.3, .17, .06, .1, .06), (0, -.42, .24, .12, .12, .11)], 'lime', .02, tris=600); eyes(0, -.51, .27, .04, .055); tube([(-.05, -.525, .19), (0, -.54, .175), (.05, -.525, .19)], .008, 'ink', n=6)
model('plane'); slab([(0, .45), (.05, .1), (.4, -.3), (0, -.18), (-.4, -.3), (-.05, .1)], .02, 0, 0, 0, 'tint', .006, rot=(pi / 2, 0, 0)); slab([(0, .4), (.14, -.24), (0, -.2)], .015, 0, 0, 0, 'white', .005, rot=(pi / 2, pi / 2, 0))

# ================= 2 GRAND STAIRCASE =================
model('step'); rb(5.0, .62, .3, 0, 0, -.15, 'stone', .05); rb(2.6, .64, .03, 0, 0, .012, 'velvet', .014)
model('baluster'); lathe([(.09, 0), (.09, .06), (.05, .1), (.045, .16), (.085, .32), (.06, .48), (.035, .62), (.06, .7), (.085, .76), (.085, .8), (0, .8)], 'cream', cls='g', n=14, k=2)
model('newel'); rb(.34, .34, .9, 0, 0, .45, 'wood', .06); rb(.42, .42, .1, 0, 0, .93, 'wood2', .04); ball(.19, .19, .19, 0, 0, 1.14, 'gold', 'k')
model('column'); lathe([(.42, 0), (.44, .12), (.34, .2), (.36, .28), (.28, .36), (.26, 2.4), (.24, 4.6), (.3, 4.72), (.42, 4.95), (.46, 5.1), (0, 5.1)], 'cream', k=2, n=26)
for a in range(10): tube([(.27 * cos(a * pi / 5), .27 * sin(a * pi / 5), .5), (.235 * cos(a * pi / 5), .235 * sin(a * pi / 5), 4.5)], .022, 'stone', k=1, n=6)
model('chandelier'); tube([(0, 0, 0), (0, 0, -1.2)], .02, 'gold', 'k', k=1, n=6); lathe([(.03, -1.1), (.12, -1.2), (.08, -1.4), (.16, -1.6), (.05, -1.78), (0, -1.82)], 'gold', cls='k', n=16)
for i in range(8):
    a = i * pi / 4; c, s = cos(a), sin(a); tube([(.1 * c, .1 * s, -1.55), (.45 * c, .45 * s, -1.72), (.8 * c, .8 * s, -1.6), (.82 * c, .82 * s, -1.42)], .022, 'gold', 'k', n=6); lathe([(.09, 0), (.1, .03), (.03, .05), (.03, .16), (0, .16)], 'cream', .82 * c, .82 * s, -1.42, n=10, k=1); ball(.035, .035, .07, .82 * c, .82 * s, -1.19, 'bulb', 'e', 10)
    lathe([(0, -.1), (.03, -.05), (.012, 0), (0, .02)], 'ice', .6 * c, .6 * s, -1.78, 'g', 8, 2)
model('fern'); lathe([(0, 0), (.2, 0), (.26, .2), (.3, .42), (.33, .44), (.28, .46), (.24, .4), (0, .38)], 'terra', cls='g', n=18, k=2)
for i in range(13):
    a = i * 2.4; l = .5 + .25 * rnd.random(); h = .5 + .5 * rnd.random(); c, s = cos(a), sin(a)
    P = smoothpts([(0, 0, .42), (l * .4 * c, l * .4 * s, .42 + h * .75), (l * c, l * s, .42 + h * .7), (l * 1.35 * c, l * 1.35 * s, .42 + h * .3)], 3); tube(P, [.012, .008, .004], 'leaf2', k=1, n=5)
    for j in range(2, len(P)):
        w = .15 * sin(pi * j / len(P)) + .03
        for q in (-1, 1): ball(w * .55, .05, .012, P[j][0] - q * s * w * .45, P[j][1] + q * c * w * .45, P[j][2], 'leaf', n=6, rot=(0, 0, a + pi / 2))
model('cat'); blob([(0, .1, .2, .2, .24, .2), (0, 0, .36, .15, .16, .2), (-.12, -.1, .08, .06, .1, .07), (.12, -.1, .08, .06, .1, .07), (0, -.04, .5, .1, .1, .1)], 'ginger', .022, tris=1500); ball(.09, .06, .12, 0, -.13, .35, 'cream', n=12)
part('head', (0, -.04, .56)); blob([(0, -.06, .66, .17, .15, .14), (-.05, -.18, .61, .05, .05, .04), (.05, -.18, .61, .05, .05, .04)], 'ginger', .02, tris=1000)
for s in (-1, 1):
    lathe([(.065, 0), (.045, .07), (0, .13)], 'ginger', s * .1, -.04, .75, n=12, rot=(0, s * .25, 0)); lathe([(.04, 0), (.028, .05), (0, .09)], 'pink', s * .1, -.065, .76, n=8, rot=(0, s * .25, 0))
    for k in (-1, 0, 1): tube([(s * .08, -.21, .61 + k * .012), (s * .22, -.2, .62 + k * .035)], .003, 'white', k=1, n=4)
eyes(0, -.185, .69, .036, .065); ball(.02, .015, .015, 0, -.235, .635, 'pink', 'g', 8)
part('tail', (0, .3, .1)); tube([(0, .3, .1), (.2, .42, .12), (.34, .3, .25), (.3, .2, .42)], [.05, .05, .045, .035], 'ginger')
model('gclock'); rb(.62, .4, 1.9, 0, 0, .95, 'wood', .06); rb(.76, .5, .16, 0, 0, .08, 'wood2', .05); rb(.76, .5, .62, 0, 0, 2.15, 'wood2', .09); slab([(-.36, 0), (-.2, .18), (0, .26), (.2, .18), (.36, 0)], .42, 0, 0, 2.44, 'wood', .04); rb(.36, .05, 1.1, 0, -.2, 1.05, 'ink', .03)
lathe([(0, 0), (.24, 0), (.24, .02), (0, .03)], 'cream', 0, -.25, 2.15, rot=(pi / 2, 0, 0), k=1); ring(.24, .025, 0, -.26, 2.15, 'gold', 'k', (pi / 2, 0, 0)); ball(.02, .02, .02, 0, -.29, 2.15, 'ink', n=8)
part('hands', (0, -.285, 2.15)); tube([(0, -.285, 2.15), (0, -.285, 2.33)], .012, 'ink', k=1, n=6); tube([(0, -.285, 2.15), (.1, -.285, 2.09)], .014, 'ink', k=1, n=6)
part('pend', (0, -.235, 1.5)); tube([(0, -.235, 1.5), (0, -.235, .85)], .01, 'gold', 'k', k=1, n=6); ball(.1, .02, .1, 0, -.24, .8, 'gold', 'k', 16)

# ================= 3 CAFETERIA =================
model('ctable'); lathe([(.34, 0), (.3, .05), (.06, .1), (.06, .66), (.2, .7), (.72, .71), (.74, .74), (.72, .77), (0, .77)], 'white', cls='g', n=28, k=2); ring(.73, .022, 0, 0, .74, 'red', 'g', n=32, m=8)
for i in range(4): a = i * pi / 2 + pi / 4; c, s = cos(a), sin(a); lathe([(.14, 0), (.12, .03), (.035, .06), (.035, .38), (.1, .4), (.18, .42), (.19, .46), (.16, .5), (0, .5)], 'tint', .95 * c, .95 * s, 0, 'g', 16, 2)
model('counter'); rb(3.0, .8, .9, 0, 0, .46, 'teal', .1, 'g'); rb(3.12, .92, .07, 0, 0, .94, 'steel', .03, 'k')
for i in range(6): lathe([(0, 0), (.16, 0), (.16, .02), (0, .03)], ['yellow', 'white'][i % 2], -1.25 + i * .5, -.4, .48, 'g', 18, 1, (pi / 2, 0, 0))
tube([(-1.4, .1, .95), (-1.4, .05, 1.35), (-1.4, -.25, 1.5)], .02, 'steel', 'k'); tube([(1.4, .1, .95), (1.4, .05, 1.35), (1.4, -.25, 1.5)], .02, 'steel', 'k'); rb(2.9, .03, .36, 0, -.12, 1.42, 'glass', .012, 't', (-1.0, 0, 0))
model('burger'); lathe([(0, 0), (.22, 0), (.25, .05), (.24, .1), (0, .1)], 'bun', cls='g', k=2); lathe([(0, .1), (.25, .1), (.27, .14), (.25, .18), (0, .18)], 'choc', k=2)
a = np.arange(48) * 2 * pi / 48; tube([(cos(q) * .25, sin(q) * .25, .2 + .02 * sin(q * 8)) for q in a[::1]], .025, 'lime', cyc=True, n=6, k=1); slab([(-.24, -.24), (.24, -.24), (.24, .24), (-.24, .24)], .02, 0, 0, .22, 'yellow', .008, 'g', (pi / 2, .5, 0)); lathe([(.23, 0), (.26, .05), (.22, .15), (.1, .2), (0, .205)], 'bun', 0, 0, .22, 'g')
for i in range(12): q = i * 2.4; r_ = .05 + .012 * i; ball(.012, .02, .008, r_ * cos(q), r_ * sin(q), .425 - r_ * r_ * 1.6, 'cream', n=6)
model('pizza'); lathe([(0, 0), (.42, 0), (.47, .03), (.44, .07), (.38, .05), (0, .05)], 'bun', k=2, n=32); lathe([(0, .055), (.38, .055), (.39, .045)], 'cheese', cls='g', k=1, n=32)
for i in range(7): q = i * .9; r_ = .27 if i else 0; lathe([(0, 0), (.065, 0), (.065, .015), (0, .02)], 'red', r_ * cos(q), r_ * sin(q), .055, 'g', 12, 1)
for i in range(6): q = i * 1.05 + .4; ball(.035, .015, .01, .17 * cos(q), .17 * sin(q), .065, 'leaf', n=6, rot=(0, 0, q))
model('milk'); rb(.2, .2, .3, 0, 0, .15, 'white', .025, 'g'); slab([(-.095, 0), (.095, 0), (.02, .13), (-.02, .13)], .18, 0, 0, .29, 'white', .015, 'g'); rb(.05, .19, .05, 0, 0, .43, 'sky', .012, 'g'); rb(.202, .202, .1, 0, 0, .1, 'sky', .02, 'g'); eyes(0, -.1, .22, .028, .045)
for s in (-1, 1): part('leg' + 'LR'[s > 0], (s * .05, 0, .02)); ball(.04, .055, .025, s * .05, -.02, -.02, 'blue', 'g', 10)
model('donutlamp'); tube([(0, 0, 0), (0, 0, -.7)], .012, 'choc', k=1, n=6)
for s in (-1, 1): tube([(0, 0, -.65), (s * .3, 0, -.95)], .01, 'choc', k=1, n=6)
ring(.32, .16, 0, 0, -1.05, 'bun', 'g', n=32, m=14); ring(.32, .165, 0, 0, -1.035, 'tint', 'g', n=32, m=14)
for i in range(22): q = i * 2.4; b_ = rnd.uniform(-2.4, -.7); r_ = .32 + .17 * cos(b_); ball(.028, .009, .009, r_ * cos(q), r_ * sin(q), -1.04 + .17 * sin(b_), ['yellow', 'sky', 'white', 'lime'][i % 4], 'e', 6, (0, 0, q * 3))
model('pot'); lathe([(0, 0), (.3, 0), (.34, .06), (.34, .38), (.37, .4), (.33, .42), (.3, .36), (0, .33)], 'steel', cls='k', k=2); ball(.29, .29, .04, 0, 0, .33, 'orange', 'g', 20)
for s in (-1, 1): tube([(s * .33, -.08, .28), (s * .43, 0, .3), (s * .33, .08, .28)], .02, 'ink', n=8)
model('chef'); lathe([(0, 0), (.3, 0), (.36, .25), (.34, .6), (.24, .85), (.12, .95), (0, .96)], 'white', cls='g'); slab([(-.2, .75), (.2, .75), (.27, .2), (-.27, .2)], .04, 0, -.33, 0, 'red', .015, rot=(.05, 0, 0)); ring(.17, .05, 0, 0, .93, 'red')
part('head', (0, 0, .95)); blob([(0, 0, 1.13, .22, .2, .22), (0, -.17, 1.08, .12, .08, .08)], 'skin', .025, tris=1000); ball(.05, .05, .045, 0, -.24, 1.13, 'peach', 'g', 12); eyes(0, -.185, 1.2, .035, .08)
for s in (-1, 1): tube([(0, -.24, 1.08), (s * .08, -.25, 1.05), (s * .17, -.2, 1.09)], [.035, .035, .012], 'choc', n=8); ball(.04, .03, .05, s * .22, 0, 1.13, 'skin', n=10)
lathe([(.18, 0), (.19, .12), (.2, .14)], 'white', 0, 0, 1.27, 'g'); blob([(0, 0, 1.52, .22, .22, .13), (.14, .05, 1.5, .13, .13, .12), (-.14, .05, 1.5, .13, .13, .12), (0, -.14, 1.5, .13, .13, .12)], 'white', .03, 'g', 900)
part('arm', (.28, -.05, .75)); tube([(.27, -.03, .75), (.42, -.18, .62), (.3, -.42, .68)], [.09, .075, .06], 'white', 'g'); ball(.075, .075, .07, .29, -.45, .69, 'skin', n=12); tube([(.28, -.47, .98), (.27, -.47, .3)], .016, 'maple', k=1, n=8)
part('armL', (-.28, 0, .75)); tube([(-.27, -.03, .75), (-.44, -.05, .55), (-.32, -.2, .42)], [.09, .075, .06], 'white', 'g'); ball(.075, .075, .07, -.31, -.23, .41, 'skin', n=12)

# ================= 4 PLAYGROUND =================
def tree(nm, seed, H, crown, c1, c2):
    model(nm); r = random.Random(seed); tube([(0, 0, -.1), (.04, .02, H * .4), (-.05, .03, H * .75), (.02, 0, H)], [.26, .17, .13, .08], 'bark', n=12)
    for i in range(5): a = i * 1.26 + .3; tube([(.12 * cos(a), .12 * sin(a), .16), (.3 * cos(a), .3 * sin(a), .03), (.45 * cos(a), .45 * sin(a), -.06)], [.09, .07, .03], 'bark', n=8)
    tips = []
    for i in range(6):
        a = i * 2.4 + seed; z0 = H * (.45 + .08 * i); l = crown * (1.0 - .07 * i); e = (l * cos(a), l * sin(a), z0 + .75 + .1 * r.random()); m_ = (e[0] * .5, e[1] * .5, z0 + .22)
        tube([(0, 0, z0), m_, e], [.09, .06, .03], 'bark', n=8); f = (m_[0] + .35 * cos(a + 1), m_[1] + .35 * sin(a + 1), z0 + .75); tube([m_, ((m_[0] + f[0]) / 2, (m_[1] + f[1]) / 2, z0 + .42), f], [.05, .035, .02], 'bark', n=6); tips += [e, f]
    part('leaves')
    for i, (x, y, z) in enumerate(tips + [(0, 0, H + .45)]):
        s = .42 + .2 * r.random(); blob([(x, y, z + .12, s, s, s * .7), (x + .25, y + .1, z + .02, s * .6, s * .6, s * .5), (x - .2, y - .18, z + .05, s * .62, s * .6, s * .5)], [c1, c2][i % 2], .09, tris=230, sm=3)
tree('treeA', 1, 2.5, 1.05, 'leaf', 'leaf2'); tree('treeB', 5, 1.9, .85, 'lime', 'leaf')
model('swing')
for x in (-1.3, 1.3):
    for s in (-1, 1): tube([(x, s * .7, 0), (x, 0, 2.5)], .05, 'red', 'g', k=1)
tube([(-1.4, 0, 2.5), (1.4, 0, 2.5)], .055, 'yellow', 'g', k=1)
for i, x in ((0, -.6), (1, .6)):
    part('s%d' % i, (x, 0, 2.5))
    for s in (-1, 1): tube([(x + s * .2, 0, 2.5), (x + s * .2, 0, .55)], .012, 'steel', 'k', k=1, n=6)
    rb(.5, .22, .05, x, 0, .53, ['sky', 'orange'][i], .024, 'g')
model('slide')
for x in (-.5, .5):
    for y in (-.5, .5): tube([(x, y + .9, 0), (x, y + .9, 2.7)], .06, 'purple', 'g', k=1)
rb(1.2, 1.2, .1, 0, .9, 1.55, 'yellow', .04, 'g'); lathe([(.95, 0), (.5, .4), (.15, .8), (0, .92)], 'coral', 0, .9, 2.65, 'g', 24)
for i in range(5): tube([(-.3, 1.55 + .05 * (4 - i), .3 + i * .28), (.3, 1.55 + .05 * (4 - i), .3 + i * .28)], .03, 'steel', 'k', k=1, n=8)
P = smoothpts([(0, .4, 1.62), (0, -.1, 1.5), (0, -.8, .8), (0, -1.5, .3), (0, -2.0, .24)], 6); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); R = []
for p, t in zip(P, T):
    up = np.cross((1, 0, 0), t); up = up if up[2] > 0 else -up; q = [(-.4, .24), (-.36, .25), (-.3, .05), (0, 0), (.3, .05), (.36, .25), (.4, .24), (.36, .0), (0, -.06), (-.36, .0)]; R.append([p + np.array((u, 0, 0)) + up * v for u, v in q])
grid(np.array(R), 'sky', 'g', False)
model('seesaw'); lathe([(.35, 0), (.3, .1), (.12, .4), (0, .46)], 'purple', cls='g'); part('plank', (0, 0, .46)); rb(2.6, .28, .07, 0, 0, .5, 'yellow', .033, 'g')
for s in (-1, 1): tube([(s * .85, -.13, .52), (s * .85, -.13, .74), (s * .85, .13, .74), (s * .85, .13, .52)], .022, 'red', 'g', k=3); ball(.19, .15, .05, s * 1.12, 0, .55, 'red', 'g', 14)
model('climber')
for i in range(6): a = i * pi / 6; tube([(1.1 * cos(a) * cos(t), 1.1 * sin(a) * cos(t), 1.3 * sin(t)) for t in np.linspace(0, pi, 11)], .035, ['red', 'sky', 'yellow'][i % 3], 'g', n=8, k=2)
for z in (.45, .9): ring(1.1 * math.sqrt(1 - (z / 1.3) ** 2), .03, 0, 0, z, 'orange', 'g', n=30, m=8)
model('sandbox'); ring(1.0, .13, 0, 0, .1, 'wood', n=30); lathe([(0, .14), (.5, .16), (.95, .1)], 'sand', k=2)
for x, y, h in ((0, 0, .45), (.32, .1, .3), (-.3, .12, .32), (.05, -.32, .24)): lathe([(.17, 0), (.14, h), (.17, h + .03), (.17, h + .08), (0, h + .08)], 'sand2', x, y, .12, n=16, k=1); lathe([(.12, 0), (0, .16)], 'coral', x, y, .2 + h, n=12, k=1)
tube([(.5, -.4, .16), (.6, -.5, .5)], .02, 'red', 'g', k=1, n=8); ball(.08, .03, .1, .49, -.39, .16, 'red', 'g', 10)
model('cloud'); blob([(0, 0, 0, 1.1, .6, .6), (.9, 0, -.12, .75, .5, .42), (-.95, 0, -.14, .7, .5, .4), (.35, 0, .4, .7, .5, .5), (-.4, 0, .3, .6, .5, .45)], 'white', .09, 'e', 1200)
model('sun'); ball(1, 1, 1, 0, 0, 0, 'sunny', 'e', 28)
for i in range(12): a = i * pi / 6; tube([(1.2 * cos(a), 0, 1.2 * sin(a)), (1.65 * cos(a), 0, 1.65 * sin(a))], [.12, .05], 'sunny', 'e', k=1, n=10)
for s in (-1, 1): ball(.1, .06, .14, s * .33, -.92, .22, 'ink', n=12); ball(.14, .05, .09, s * .56, -.8, -.12, 'coral', 'e', 12)
tube([(-.35, -.93, -.14), (0, -.98, -.36), (.35, -.93, -.14)], .04, 'ink', n=8)
model('shades')
for s in (-1, 1): slab([(-.32, .16), (.32, .2), (.3, -.1), (.12, -.24), (-.14, -.24), (-.3, -.08)] if s > 0 else [(.32, .16), (.3, -.08), (.14, -.24), (-.12, -.24), (-.3, -.1), (-.32, .2)], .08, s * .4, -1.03, .2, 'ink', .035, 'g')
tube([(-.15, -1.05, .32), (.15, -1.05, .32)], .05, 'ink', 'g', k=1)
model('puppy'); blob([(0, .1, .3, .16, .26, .16), (0, -.12, .36, .13, .13, .15), (0, .3, .3, .14, .1, .14)] + [(sx * .1, y, .13, .055, .06, .15) for sx in (-1, 1) for y in (-.12, .28)], 'cream', .024, tris=1600); ring(.115, .025, 0, -.16, .45, 'red', 'g', (.5, 0, 0)); ball(.035, .02, .035, 0, -.29, .38, 'gold', 'k', 10); ball(.1, .13, .08, .06, .2, .4, 'choc', n=12)
part('head', (0, -.18, .48)); blob([(0, -.22, .6, .16, .15, .14), (0, -.36, .55, .08, .1, .07)], 'cream', .02, tris=1000); eyes(0, -.345, .65, .034, .065); ball(.035, .025, .025, 0, -.46, .58, 'ink', 'g', 10); ball(.03, .04, .012, 0, -.43, .485, 'pink', 'g', 10)
for s in (-1, 1): blob([(s * .16, -.2, .62, .04, .07, .06), (s * .19, -.2, .53, .035, .07, .09)], 'choc', .018, tris=260)
part('tail', (0, .36, .36)); tube([(0, .36, .36), (0, .47, .46), (0, .46, .6)], [.045, .04, .02], 'cream')
model('picket')
for i in range(5): slab([(-.09, 0), (.09, 0), (.09, .85), (.05, .97), (0, 1.0), (-.05, .97), (-.09, .85)], .05, -.8 + i * .4, 0, 0, 'white', .02, 'g')
for z in (.3, .7): rb(2.0, .05, .09, 0, .045, z, 'white', .02, 'g')
model('mushroom'); lathe([(.12, 0), (.09, .15), (.08, .3)], 'cream', n=14); lathe([(.05, .28), (.28, .28), (.3, .34), (.2, .5), (0, .56)], 'red', cls='g')
for a, r_, z in ((0, 0, .55), (.4, .2, .48), (2.2, .2, .48), (4.2, .21, .475)): ball(.05, .05, .02, r_ * cos(a), r_ * sin(a), z, 'white', 'g', 10)

# ================= 5 LIBRARY =================
model('bookcase'); rb(1.9, .46, .16, 0, 0, .08, 'wood2', .05); slab([(-1, 0), (1, 0), (1, .12), (.7, .28), (0, .42), (-.7, .28), (-1, .12)], .5, 0, 0, 2.95, 'wood2', .04)
for x in (-.92, .92): rb(.09, .46, 2.9, x, 0, 1.5, 'wood', .035); ball(.09, .09, .11, x, -.05, 3.2, 'gold', 'k', 12)
rb(1.8, .04, 2.85, 0, .2, 1.5, 'wood2', .015, seg=1); BC = ['red', 'teal', 'gold2', 'purple', 'leaf2', 'blue', 'coral', 'cream', 'orange']
for k in range(5):
    z = .2 + k * .55; rb(1.8, .42, .05, 0, 0, z, 'wood', .02, seg=1); x = -.84
    while x < .74:
        w = rnd.uniform(.055, .11); h = rnd.uniform(.32, .45)
        if rnd.random() < .08: x += .1; continue
        rb(w, .27, h, x + w / 2, -.04, z + .03 + h / 2, rnd.choice(BC), .018, seg=1, rot=(0, rnd.choice([0, 0, 0, .06]), 0)); x += w + .008
model('ladder')
for s in (-1, 1): tube([(s * .24, -.75, .05), (s * .22, 0, 2.7)], .032, 'maple', k=1)
for i in range(8): z = .35 + i * .3; y = -.75 + .75 * (z - .05) / 2.65; tube([(-.23, y, z), (.23, y, z)], .022, 'maple', k=1, n=8)
model('armchair'); blob([(0, .02, .3, .36, .34, .16), (0, .32, .62, .36, .13, .42), (-.4, .02, .4, .12, .34, .24), (.4, .02, .4, .12, .34, .24)], 'velvet', .035, tris=1700); blob([(0, -.05, .47, .28, .26, .08)], 'velvet2', .03, tris=400)
for x in (-.1, .1):
    for z in (.62, .82): ball(.02, .015, .02, x, .19, z, 'gold', 'k', 8)
for s in (-1, 1):
    for y in (-.22, .28): lathe([(.03, 0), (.045, .06), (.03, .14)], 'wood2', s * .32, y, 0, n=10)
model('readlamp'); lathe([(.18, 0), (.16, .03), (.03, .06), (0, .07)], 'gold', cls='k'); tube([(0, 0, .05), (.02, 0, .9), (0, 0, 1.5)], .018, 'gold', 'k'); lathe([(.14, 1.72), (.2, 1.6), (.3, 1.42), (.28, 1.42), (.12, 1.7)], 'leaf2', cls='g'); ball(.1, .1, .1, 0, 0, 1.5, 'bulb', 'e', 14)
model('openbook')
rb(.5, .36, .03, 0, 0, 0, 'tint', .012, seg=1)
part('L', (0, 0, .02)); ball(.125, .165, .035, -.12, 0, .03, 'cream', n=14)
part('R', (0, 0, .02)); ball(.125, .165, .035, .12, 0, .03, 'cream', n=14)
model('bookstack'); z = 0
for i, c in enumerate(('teal', 'coral', 'gold2', 'purple')): rb(.42 - .03 * i, .3, .09, .02 * (i % 2), 0, z + .045, c, .025, rot=(0, 0, .2 * (i % 3 - 1))); rb(.4 - .03 * i, .27, .06, .02 * (i % 2) + .02, -.02, z + .045, 'cream', .01, seg=1, rot=(0, 0, .2 * (i % 3 - 1))); z += .092
model('candle'); lathe([(.12, 0), (.13, .02), (.04, .05), (.05, .09), (0, .09)], 'gold', cls='k', n=14); lathe([(.045, .08), (.045, .3), (0, .3)], 'cream', n=12, k=1); tube([(.03, -.03, .3), (.047, -.03, .22)], .012, 'cream', n=6, k=1); part('flame', (0, 0, .31)); lathe([(0, 0), (.032, .03), (.028, .07), (0, .14)], 'tint', 0, 0, .31, 'e', 12)
model('owl'); blob([(0, 0, .28, .2, .17, .28), (0, .12, .1, .12, .12, .06)], 'choc', .025, tris=1000); ball(.14, .08, .2, 0, -.115, .26, 'cream', n=16)
for i in range(3):
    for j in range(3 - i % 2): ball(.03, .012, .025, (j - (1 - i % 2 * .5)) * .075, -.188 + .008 * i, .2 + i * .065, 'bun', n=8)
for s in (-1, 1): ball(.05, .13, .2, s * .19, .02, .27, 'wood2', n=14, rot=(.15, 0, 0)); [ball(.018, .045, .018, s * .07 + k * .03, -.13, .015, 'orange', 'g', 8) for k in (-1, 0, 1)]
part('head', (0, 0, .52)); blob([(0, 0, .6, .2, .17, .16), (-.13, 0, .73, .04, .04, .07), (.13, 0, .73, .04, .04, .07)], 'choc', .022, tris=900)
for s in (-1, 1): ball(.1, .03, .1, s * .085, -.14, .61, 'bun', n=16); ball(.065, .03, .065, s * .085, -.165, .61, 'gold2', 'g', 14); ball(.036, .025, .036, s * .085, -.185, .61, 'ink', 'g', 12); ball(.012, .01, .012, s * .085 + .015, -.207, .625, 'white', 'e', 6)
lathe([(.03, 0), (0, .07)], 'orange', 0, -.17, .565, 'g', 10, 1, (2.4, 0, 0))
model('ghost'); blob([(0, 0, .75, .32, .3, .35), (0, 0, .4, .34, .32, .35), (-.22, 0, .1, .12, .14, .14), (.22, 0, .1, .12, .14, .14), (0, -.1, .1, .12, .12, .14), (-.36, -.06, .55, .1, .1, .08), (.36, -.06, .55, .1, .1, .08)], 'ice', .035, 'g', 1700); eyes(0, -.28, .85, .06, .11); ball(.06, .03, .07, 0, -.305, .67, 'ink', n=12)
for s in (-1, 1): ball(.05, .015, .03, s * .19, -.265, .73, 'pink', n=10)

# ================= 6 ARCADE =================
model('cabinet'); S = [(-.42, 0), (.38, 0), (.42, .1), (.42, 1.9), (.3, 2.0), (-.1, 2.0), (-.22, 1.86), (-.2, 1.72), (.08, 1.6), (.02, 1.12), (-.36, 1.0), (-.42, .86), (-.3, .74), (-.36, .1)]
slab(S, .84, 0, 0, 0, 'tint', .05, 'g', (0, 0, pi / 2), 3)
for s in (-1, 1): slab([(a * 1.03, b * 1.012) for a, b in S], .05, s * .44, 0, 0, 'ink', .022, 'g', (0, 0, pi / 2))
rb(.7, .06, .56, 0, .02, 1.36, 'ink', .04, 'g', (-.12, 0, 0)); tube([(-.18, -.22, 1.05), (-.18, -.24, 1.2)], .014, 'steel', 'k', k=1, n=8); ball(.05, .05, .05, -.18, -.245, 1.22, 'red', 'g', 14)
for i, c in enumerate(('yellow', 'lime', 'sky')): lathe([(.045, 0), (.045, .03), (0, .04)], c, .04 + i * .12, -.2 - .03 * (i % 2), 1.06, 'e', 12, 1)
rb(.2, .03, .26, 0, -.36, .45, 'ink', .012); rb(.06, .03, .09, .0, -.385, .5, 'coral', .012, 'e')
model('claw'); rb(1.2, 1.1, .8, 0, 0, .4, 'pink', .1, 'g', seg=3); rb(1.24, 1.14, .3, 0, 0, 2.15, 'purple', .1, 'g', seg=3)
for x in (-.54, .54):
    for y in (-.49, .49): tube([(x, y, .75), (x, y, 2.05)], .04, 'steel', 'k', k=1, n=8)
rb(1.08, .98, 1.26, 0, 0, 1.4, 'glass', .03, 't'); rb(.4, .06, .3, -.25, -.55, .32, 'ink', .05); rb(.6, .2, .06, .15, -.6, .78, 'ink', .025); tube([(.05, -.62, .8), (.05, -.64, .93)], .014, 'steel', 'k', k=1, n=8); ball(.045, .045, .045, .05, -.645, .95, 'red', 'g', 12); lathe([(.045, 0), (.045, .03), (0, .04)], 'lime', .3, -.62, .81, 'e', 12, 1)
for i in range(13):
    x, y = rnd.uniform(-.38, .38), rnd.uniform(-.34, .34); c = ['yellow', 'sky', 'lime', 'coral', 'orange'][i % 5]; z = .9 + .12 * (i % 3); ball(.13, .13, .13, x, y, z, c, n=12)
    for s in (-1, 1): ball(.045, .03, .045, x + s * .08, y, z + .11, c, n=8); ball(.018, .012, .02, x + s * .04, y - .125, z + .03, 'ink', 'g', 6)
part('claw', (0, 0, 2.0)); tube([(0, 0, 2.0), (0, 0, 1.68)], .015, 'steel', 'k', k=1, n=6); lathe([(.03, 1.7), (.09, 1.66), (.09, 1.6), (0, 1.57)], 'gold', cls='k', n=14)
for i in range(3): a = i * 2.094; tube([(.06 * cos(a), .06 * sin(a), 1.6), (.17 * cos(a), .17 * sin(a), 1.5), (.13 * cos(a), .13 * sin(a), 1.38), (.05 * cos(a), .05 * sin(a), 1.34)], .016, 'steel', 'k', n=6)
model('bear'); blob([(0, 0, .3, .26, .22, .28), (-.25, -.05, .4, .09, .1, .14), (.25, -.05, .4, .09, .1, .14), (-.16, -.2, .1, .11, .16, .11), (.16, -.2, .1, .11, .16, .11)], 'bun', .03, tris=1300); ball(.17, .08, .18, 0, -.18, .3, 'cream', n=14)
for s in (-1, 1): ball(.07, .03, .07, s * .16, -.35, .1, 'pink', n=10)
part('head', (0, 0, .52)); blob([(0, -.02, .7, .23, .2, .2), (-.18, 0, .87, .08, .05, .08), (.18, 0, .87, .08, .05, .08)], 'bun', .025, tris=1000); ball(.1, .08, .075, 0, -.2, .65, 'cream', n=14); ball(.035, .025, .028, 0, -.275, .68, 'ink', 'g', 10); eyes(0, -.2, .76, .036, .085)
for s in (-1, 1): ball(.045, .02, .045, s * .18, -.045, .87, 'pink', n=8)
model('hockey'); rb(1.2, 2.2, .3, 0, 0, .75, 'blue', .12, 'g', seg=3); rb(1.02, 2.0, .05, 0, 0, .9, 'white', .02, 'g'); ring(.25, .012, 0, 0, .927, 'red', 'e', n=24, m=6); rb(1.0, .03, .01, 0, 0, .928, 'red', .004, 'e', seg=1); leg4(.42, .85, .62, .06, 'ink', 'g')
for y, c in ((-.65, 'red'), (.6, 'lime')): lathe([(.1, 0), (.1, .03), (.035, .05), (.035, .1), (0, .12)], c, .1, y, .925, 'g', 16, 2)
ball(.055, .055, .015, -.15, .2, .935, 'yellow', 'e', 14)
model('disco'); tube([(0, 0, 0), (0, 0, -.5)], .012, 'steel', 'k', k=1, n=6); part('ball', (0, 0, -.85)); ball(.36, .36, .36, 0, 0, -.85, 'steel', 'k', 26)
for i in range(1, 9):
    t = -pi / 2 + i * pi / 9; m_ = max(6, int(20 * cos(t)))
    for j in range(m_): a = j * 2 * pi / m_ + i * .3; ball(.04, .04, .012, .355 * cos(t) * cos(a), .355 * cos(t) * sin(a), -.85 + .355 * sin(t), ['ice', 'pink', 'sky', 'yellow'][(i + j) % 4], 'e', 6, (0, pi / 2 - t, a))
model('jukebox'); slab([(-.45, 0), (.45, 0), (.45, 1.0), (.38, 1.3), (.2, 1.5), (0, 1.56), (-.2, 1.5), (-.38, 1.3), (-.45, 1.0)], .5, 0, 0, 0, 'wood', .07, 'g', seg=3)
for q, c in ((1, 'pink'), (.84, 'yellow'), (.68, 'sky')): tube([(-.42 * q, -.27, .1), (-.42 * q, -.27, .95), (-.3 * q, -.27, .95 + .38 * q), (0, -.27, .95 + .52 * q), (.3 * q, -.27, .95 + .38 * q), (.42 * q, -.27, .95), (.42 * q, -.27, .1)], .03, c, 'e', n=8)
for i in range(4): rb(.4, .03, .05, 0, -.27, .25 + i * .12, 'gold', .015, 'k')
model('stool'); lathe([(.2, 0), (.18, .03), (.03, .06), (.03, .6), (.16, .62), (.2, .66), (.19, .74), (0, .76)], 'tint', cls='g', n=18, k=2); ring(.13, .014, 0, 0, .28, 'steel', 'k', n=20, m=6)

# ================= 7 SPACE HANGAR =================
model('rocket'); lathe([(0, .35), (.34, .35), (.5, .7), (.55, 1.4), (.5, 2.1), (.36, 2.7), (.14, 3.15), (0, 3.28)], 'white', cls='g', n=28, k=3); lathe([(.375, 2.66), (.24, 2.98), (.1, 3.22), (0, 3.36)], 'red', cls='g', n=28); ring(.53, .035, 0, 0, .95, 'red', 'g'); lathe([(.2, .36), (.26, .2), (.36, .02), (.3, .02), (.18, .3)], 'steel', cls='k')
ring(.2, .045, 0, -.5, 1.75, 'gold', 'k', (pi / 2, 0, 0)); ball(.18, .06, .18, 0, -.5, 1.75, 'sky', 'g', 18)
for i in range(3): slab([(.45, .5), (.85, .1), (.95, 0), (.95, .35), (.75, .9), (.5, 1.25)], .09, 0, 0, 0, 'red', .04, 'g', (0, 0, i * 2.094 + .5))
model('pod'); lathe([(0, 0), (.3, 0), (.36, .08), (.36, .72), (.3, .8), (0, .82)], 'tint', cls='g', n=24, k=2)
for z in (.22, .58): ring(.365, .025, 0, 0, z, 'steel', 'k', n=24, m=8)
ball(.08, .03, .08, 0, -.35, .4, 'cyan', 'e', 12)
model('console'); rb(1.3, .5, .75, 0, .05, .38, 'steel2', .1, 'g', seg=3); rb(1.36, .62, .1, 0, -.05, .85, 'white', .045, 'g', (.35, 0, 0)); rb(1.1, .06, .55, 0, .25, 1.3, 'ink', .05, 'g', (-.12, 0, 0))
for i in range(8): lathe([(.035, 0), (.035, .02), (0, .03)], ['red', 'yellow', 'lime', 'cyan'][i % 4], -.48 + (i % 4) * .14, -.18 + .14 * (i // 4), .87 + .05 * (i // 4), 'e', 10, 1, (.35, 0, 0))
tube([(.35, -.1, .9), (.35, -.14, 1.08)], .015, 'steel', 'k', k=1, n=8); ball(.05, .05, .05, .35, -.145, 1.1, 'red', 'g', 12)
model('crate'); rb(.86, .86, .86, 0, 0, 0, 'orange', .14, 'g', seg=4)
for s in (-1, 1): rb(.9, .9, .1, 0, 0, s * .24, 'steel2', .045, 'k'); rb(.3, .04, .16, 0, s * .43, 0, 'white', .02, 'g')
model('porthole'); ring(.72, .1, 0, 0, 0, 'white', 'g', (pi / 2, 0, 0), 36, 12)
for i in range(10): a = i * pi / 5; ball(.035, .04, .035, .72 * cos(a), -.09, .72 * sin(a), 'steel', 'k', 8)
model('satellite'); blob([(0, 0, 0, .3, .3, .36)], 'gold', .05, 'g', 500); [rb(.9, .03, .42, s * .85, 0, 0, 'blue', .02, 'g') for s in (-1, 1)]; tube([(-.45, 0, 0), (.45, 0, 0)], .025, 'steel', 'k', k=1, n=8); lathe([(0, 0), (.16, .04), (.28, .14), (.26, .14), (.14, .06), (0, .03)], 'white', 0, 0, .34, 'g'); tube([(0, 0, .36), (0, 0, .58)], .012, 'steel', 'k', k=1, n=6); ball(.03, .03, .03, 0, 0, .6, 'red', 'e', 8)
model('planet'); ball(1, 1, 1, 0, 0, 0, 'tint', 'e', 28); ring(1.5, .1, 0, 0, 0, 'cheese', 'e', (.4, .3, 0), 40, 6)

# ================= doors: each hall has its own shape =================
def doorset(nm, out, extra=None):
    model(nm); part('frame'); k = 1.0; cx = np.array(out); c = np.array([0, 1.4]); f = [(p[0] * 1.17, (p[1] - 0) * 1.075 if p[1] > .05 else 0) for p in out]
    slab(f, .2, 0, .12, 0, 'tint', .07, 'g', seg=3); part('panel'); slab(out, .14, 0, 0, .02, 'door', .05, 'g', seg=3)
    part('knob'); ball(.075, .075, .075, .52, -.12, 1.25, 'gold', 'k', 16); lathe([(.09, 0), (.09, .02), (0, .03)], 'gold', .52, -.06, 1.25, 'k', 14, 1, (pi / 2, 0, 0))
arc = lambda a0, a1, n, rx, rz, z0: [(rx * cos(t), z0 + rz * sin(t)) for t in np.linspace(a0, a1, n)]
doorset('door0', [(-.8, 0), (.8, 0), (.8, 2.65), (.74, 2.78), (-.74, 2.78), (-.8, 2.65)])
doorset('door1', [(-.8, 0), (.8, 0), (.8, 2.1), (0, 2.85), (-.8, 2.1)])
doorset('door2', [(-.85, 0), (.85, 0)] + arc(0, pi, 15, .85, .95, 1.95))
doorset('door3', [(-.95, 0), (.95, 0)] + arc(-.1, pi + .1, 15, 1.0, 1.0, 1.75))
PUF = lambda cx, cz, r_, a0, a1: [(cx + r_ * cos(t), cz + r_ * sin(t)) for t in np.linspace(a0, a1, 9)]
doorset('door4', [(-.72, 0), (.72, 0)] + PUF(.6, .62, .42, -.95, .95) + PUF(.62, 1.42, .44, -.85, .95) + PUF(.5, 2.15, .42, -.7, 1.5) + PUF(0, 2.42, .46, .5, pi - .5) + PUF(-.5, 2.15, .42, pi - 1.5, pi + .7) + PUF(-.62, 1.42, .44, pi - .95, pi + .85) + PUF(-.6, .62, .42, pi - .95, pi + .95))
doorset('door5', [(-.85, 0), (.85, 0), (.85, 1.7), (.7, 2.15), (.38, 2.55), (0, 2.95), (-.38, 2.55), (-.7, 2.15), (-.85, 1.7)])
doorset('door6', [(-.75, 0), (.75, 0), (1.0, .4), (1.0, 2.4), (.75, 2.8), (-.75, 2.8), (-1.0, 2.4), (-1.0, .4)])
doorset('door7', arc(-pi / 2 + .32, 1.5 * pi - .32, 26, 1.35, 1.42, 1.35))

# ================= write files =================
PAL = dict(white='f7f9fc', ink='1c2230', navy='23365c', blue='2f7fe0', blue2='4a95ef', sky='3fb6ee', sky2='66c8f5', steel='b9c4d0', steel2='5b6b80', wood='8a5530', wood2='6b3f22', maple='d79c5c', sand='ecd29a', sand2='dbb872', leaf='56b34a', leaf2='2f8f4e', lime='9bd64a', coral='ff7d6b', orange='ff9736', orange2='ffb95e', red='e8433f', red2='c93230', yellow='ffd23f', bulb='fff3c4', gold='e9b949', gold2='d9a02c', mint='8fdcc0', sea='3d9be0', pink='ff9ec4', purple='8d5be0', bark='7a4f30', stone='cfc8ba', velvet='a3243b', velvet2='c43c50', cream='fff1d6', terra='c96f43', ice='cfefff', ginger='f0913d', teal='1fa7a0', bun='dd9a4e', choc='7a4528', cheese='ffcf5a', skin='e8b48c', peach='f09a80', cyan='35e6ff', sunny='ffd94d', glass='bfe9ff', tint='ffffff', door='ffffff')
hexc = lambda h: [int(h[i:i + 2], 16) for i in (0, 2, 4)]
buf = bytearray(); man = {}; tot = 0; rep = []
for name, parts in MODELS.items():
    e = {}; mt = 0
    for pn, P_ in parts.items():
        L = []
        for (col, cls), chunks in P_['m'].items():
            assert col in PAL, col
            V = np.concatenate([c[0] for c in chunks]); N = np.concatenate([c[1] for c in chunks]); o = 0; F = []
            for c in chunks: F.append(c[2] + o); o += len(c[0])
            F = np.concatenate(F); V = V[:, [0, 2, 1]] * (1, 1, -1); N = N[:, [0, 2, 1]] * (1, 1, -1)       # Blender z-up -> game y-up
            q = np.concatenate([np.round(V * 1000), np.clip(np.round(N * 100), -100, 100)], 1).astype(np.int16)
            u, inv = np.unique(q, axis=0, return_inverse=True); F = inv.reshape(-1)[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
            assert len(u) < 65536 and np.abs(q).max() < 32700
            while len(buf) % 2: buf.append(0)
            off = len(buf); buf += u[:, :3].astype('<i2').tobytes() + F.astype('<u2').tobytes() + u[:, 3:].astype('i1').tobytes(); L.append([col, cls, off, len(u), len(F)]); mt += len(F)
        p = P_['piv']; e[pn] = [[round(p[0], 4), round(p[2], 4), round(-p[1], 4)], L]
    man[name] = e; tot += mt; rep.append((mt, name))
json.dump({'pal': PAL, 'man': man, 'bin': base64.b64encode(bytes(buf)).decode()}, open(__file__.replace('make_kit.py', 'kit.json'), 'w'), separators=(',', ':'))
print('models', len(man), 'triangles', tot); print('biggest', sorted(rep)[-12:])
# same models as .glb and .blend for Blender
mats = {}
def mat(col, cls):
    if (col, cls) in mats: return mats[col, cls]
    m = bpy.data.materials.new(col + '_' + cls); m.use_nodes = True; b = m.node_tree.nodes.get('Principled BSDF') or m.node_tree.nodes.new('ShaderNodeBsdfPrincipled'); c = [(x / 255) ** 2.2 for x in hexc(PAL[col])] + [1]
    b.inputs['Base Color'].default_value = c; b.inputs['Roughness'].default_value = {'m': .8, 'g': .3, 'k': .3, 'e': .6, 't': .1}[cls]; b.inputs['Metallic'].default_value = .7 if cls == 'k' else 0
    if cls == 'e': b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = 1
    if cls == 't': b.inputs['Alpha'].default_value = .25
    m.diffuse_color = c; mats[col, cls] = m; return m
for i, (name, parts) in enumerate(MODELS.items()):
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root); root.location = ((i % 10) * 4, (i // 10) * 5, 0)
    for pn, P_ in parts.items():
        V, F, M, ms, o = [], [], [], [], 0
        for (k, chunks) in P_['m'].items():
            ms.append(k)
            for c in chunks: V.append(c[0]); F.append(c[2] + o); M += [len(ms) - 1] * len(c[2]); o += len(c[0])
        if not V: continue
        me = bpy.data.meshes.new(name + '_' + pn); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(F).tolist())
        for k in ms: me.materials.append(mat(*k))
        me.polygons.foreach_set('material_index', M); me.polygons.foreach_set('use_smooth', [True] * len(M)); me.update()
        ob = bpy.data.objects.new(name + '_' + pn, me); ob.parent = root; ob.location = P_['piv']; bpy.context.collection.objects.link(ob)
bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath('//kit.blend') if bpy.data.filepath else __file__.replace('make_kit.py', 'kit.blend'), compress=True)
bpy.ops.export_scene.gltf(filepath=__file__.replace('make_kit.py', 'kit.glb'), export_format='GLB')
