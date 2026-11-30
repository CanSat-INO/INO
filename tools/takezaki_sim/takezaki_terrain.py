"""Sample elevations from the Takezaki collision OBJ."""
import numpy as np
from scipy.spatial import cKDTree

def terrain(mesh):
    vertices, faces = [], []
    for line in mesh.read_text().splitlines():
        data = line.split()
        if data[0] == 'v':
            vertices.append(list(map(float, data[1:4])))
        elif data[0] == 'f':
            faces.append([int(p.split('/')[0])-1 for p in data[1:4]])
    triangles = np.array(vertices)[faces]
    search = cKDTree(triangles[:, :, :2].mean(axis=1))
    def sample(xy):
        _, candidates = search.query(xy, k=12)
        t = triangles[candidates]
        a, b, c = t[:,:,0], t[:,:,1]-t[:,:,0], t[:,:,2]-t[:,:,0]
        d = xy[:,None,:]-a[:,:,:2]
        det = b[:,:,0]*c[:,:,1]-b[:,:,1]*c[:,:,0]
        u = (d[:,:,0]*c[:,:,1]-d[:,:,1]*c[:,:,0])/det
        v = (b[:,:,0]*d[:,:,1]-b[:,:,1]*d[:,:,0])/det
        valid = (u>=-1e-7)&(v>=-1e-7)&(u+v<=1.0000001)
        assert valid.any(axis=1).all()
        return (a[:,:,2]+u*b[:,:,2]+v*c[:,:,2])[np.arange(len(xy)), valid.argmax(axis=1)]
    return sample
