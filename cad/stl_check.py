"""Bounding-box + mesh sanity check for every exported STL (Elegoo Neptune 4 Max: 420 x 420 x 480 mm)."""
import glob, os, struct

LIMIT_XY = 410.0  # 420 mm printable X/Y minus 10 mm brim margin
LIMIT_Z  = 470.0  # 480 mm printable Z minus 10 mm headroom

def triangles(path):
    b = open(path, 'rb').read()
    tris = []
    if b[:5] == b'solid' and b'facet' in b[:200]:
        cur = []
        for line in b.decode().splitlines():
            p = line.split()
            if p and p[0] == 'vertex':
                cur.append(tuple(float(c) for c in p[1:4]))
                if len(cur) == 3:
                    tris.append(cur); cur = []
    else:
        n = struct.unpack('<I', b[80:84])[0]
        for i in range(n):
            t = struct.unpack('<12f', b[84+i*50:84+i*50+48])
            tris.append([tuple(t[3+3*j:6+3*j]) for j in range(3)])
    return tris

print(f"{'file':36s} {'tris':>6s} {'X':>8s} {'Y':>8s} {'Z':>8s}  fits-N4Max  closed-mesh")
ok_all = True
for f in sorted(glob.glob('stl/*.stl')):
    tris = triangles(f)
    if not tris:
        print(os.path.basename(f), 'EMPTY'); ok_all = False; continue
    edges = {}
    verts = []
    for tri in tris:
        tri = [tuple(round(c, 4) for c in v) for v in tri]
        verts += tri
        for j in range(3):
            e = tuple(sorted((tri[j], tri[(j+1) % 3])))
            edges[e] = edges.get(e, 0) + 1
    xs, ys, zs = zip(*verts)
    size = (max(xs)-min(xs), max(ys)-min(ys), max(zs)-min(zs))
    fits = (size[0] <= LIMIT_XY and size[1] <= LIMIT_XY and size[2] <= LIMIT_Z)
    manifold = all(c == 2 for c in edges.values())
    ok_all &= (fits and manifold)
    print(f"{os.path.basename(f):36s} {len(tris):6d} {size[0]:8.2f} {size[1]:8.2f} {size[2]:8.2f}  {'YES' if fits else 'NO '}         {'yes' if manifold else 'no'}")
print('ALL PARTS FIT ELEGOO NEPTUNE 4 MAX (420x420x480 mm) AND ARE MANIFOLD' if ok_all else 'PROBLEM FOUND')
