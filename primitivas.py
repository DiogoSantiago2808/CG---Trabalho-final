"""
Fase 2 (item 1.3.1) - Primitivas geométricas: interseção raio x primitiva.

Todas as primitivas vivem no ESPAÇO CANÔNICO (local). A cena leva o raio
para esse espaço com M^-1 (Fase 1) e traz ponto/normal de volta.

Interface (vetorizada: N raios de uma vez, O e D com shape (N,3)):
    intersecta(O, D)        -> (t, parte)   t=inf se não acerta, parte=-1
    normal_uv(P, parte)     -> (N_local, uv)  para os pontos de impacto P

A equação do raio é P(t) = O + t·D, com D NÃO necessariamente unitário.
Só são aceitos t > T_MIN.

Primitivas canônicas
--------------------
Esfera   : centro (0,0,0), raio 1
Cilindro : eixo Y, raio 1, y em [0,1], com tampas (partes 0=lateral, 1=base, 2=topo)
Cone     : eixo Y, base de raio 1 em y=0 (tampada), ápice em y=1 (0=lateral, 1=base)
Malha    : triângulos (parte = índice do triângulo), interseção de Möller-Trumbore
"""
from __future__ import annotations

import numpy as np

T_MIN = 1e-6
INF = np.inf
_ERR = dict(all="ignore")


def _dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def _raizes(a, b, c):
    """Resolve a t² + 2b t + c = 0 (b = metade do coeficiente linear).
    Devolve (t1, t2) com nan onde não há raiz. Trata a≈0 (equação linear)."""
    with np.errstate(**_ERR):
        disc = b * b - a * c
        sq = np.sqrt(np.where(disc >= 0, disc, np.nan))
        t1 = (-b - sq) / a
        t2 = (-b + sq) / a
        linear = np.abs(a) < 1e-12
        t1 = np.where(linear, -c / (2 * b), t1)
        t2 = np.where(linear, np.nan, t2)
    return t1, t2


def _melhor(ts, validos, partes):
    """Entre vários candidatos (t, válido, id da parte), fica com o menor t > T_MIN."""
    with np.errstate(**_ERR):
        T = np.stack([np.where(v & (t > T_MIN), t, INF) for t, v in zip(ts, validos)])
    idx = np.argmin(T, axis=0)
    t = T[idx, np.arange(T.shape[1])]
    parte = np.where(np.isfinite(t), np.asarray(partes)[idx], -1)
    return t, parte


def _angulo_u(x, z):
    return 0.5 + np.arctan2(z, x) / (2 * np.pi)


# --------------------------------------------------------------------------
class Esfera:
    def intersecta(self, O, D):
        ok = np.ones(len(O), bool)
        a, b, c = _dot(D, D), _dot(O, D), _dot(O, O) - 1.0
        t1, t2 = _raizes(a, b, c)
        return _melhor([t1, t2], [ok, ok], [0, 0])

    def normal_uv(self, P, parte):
        x, y, z = P.T
        uv = np.stack([_angulo_u(x, z), 0.5 + np.arcsin(np.clip(y, -1, 1)) / np.pi], 1)
        return P.copy(), uv


# --------------------------------------------------------------------------
class Cilindro:
    def intersecta(self, O, D):
        Ox, Oy, Oz = O.T
        Dx, Dy, Dz = D.T
        a = Dx * Dx + Dz * Dz
        b = Ox * Dx + Oz * Dz
        c = Ox * Ox + Oz * Oz - 1.0
        t1, t2 = _raizes(a, b, c)
        v1 = (Oy + t1 * Dy >= 0) & (Oy + t1 * Dy <= 1)
        v2 = (Oy + t2 * Dy >= 0) & (Oy + t2 * Dy <= 1)
        with np.errstate(**_ERR):
            tb, tt = -Oy / Dy, (1.0 - Oy) / Dy
            vb = (Ox + tb * Dx) ** 2 + (Oz + tb * Dz) ** 2 <= 1.0
            vt = (Ox + tt * Dx) ** 2 + (Oz + tt * Dz) ** 2 <= 1.0
        return _melhor([t1, t2, tb, tt], [v1, v2, vb, vt], [0, 0, 1, 2])

    def normal_uv(self, P, parte):
        x, y, z = P.T
        N = np.zeros_like(P)
        lat = parte == 0
        N[lat, 0], N[lat, 2] = x[lat], z[lat]
        N[parte == 1, 1] = -1.0
        N[parte == 2, 1] = 1.0
        uv = np.stack([np.where(lat, _angulo_u(x, z), (x + 1) / 2),
                       np.where(lat, y, (z + 1) / 2)], 1)
        return N, uv


# --------------------------------------------------------------------------
class Cone:
    """x² + z² = (1-y)², com 0 <= y <= 1, mais a tampa da base."""

    def intersecta(self, O, D):
        Ox, Oy, Oz = O.T
        Dx, Dy, Dz = D.T
        oy, dy = 1.0 - Oy, -Dy                    # altura medida a partir do ápice
        a = Dx * Dx + Dz * Dz - dy * dy
        b = Ox * Dx + Oz * Dz - oy * dy
        c = Ox * Ox + Oz * Oz - oy * oy
        t1, t2 = _raizes(a, b, c)
        v1 = (Oy + t1 * Dy >= 0) & (Oy + t1 * Dy <= 1)
        v2 = (Oy + t2 * Dy >= 0) & (Oy + t2 * Dy <= 1)
        with np.errstate(**_ERR):
            tb = -Oy / Dy
            vb = (Ox + tb * Dx) ** 2 + (Oz + tb * Dz) ** 2 <= 1.0
        return _melhor([t1, t2, tb], [v1, v2, vb], [0, 0, 1])

    def normal_uv(self, P, parte):
        x, y, z = P.T
        N = np.zeros_like(P)
        lat = parte == 0
        N[lat, 0], N[lat, 1], N[lat, 2] = x[lat], 1.0 - y[lat], z[lat]   # ∇(x²+z²-(1-y)²)/2
        N[parte == 1, 1] = -1.0
        uv = np.stack([np.where(lat, _angulo_u(x, z), (x + 1) / 2),
                       np.where(lat, y, (z + 1) / 2)], 1)
        return N, uv


# --------------------------------------------------------------------------
class MalhaTriangulos:
    """Malha poligonal (triângulos), dupla face, com UV interpolado."""

    def __init__(self, vertices, faces, uvs=None):
        V = np.asarray(vertices, float)
        F = np.asarray(faces, int)
        self.v0 = V[F[:, 0]]
        self.e1 = V[F[:, 1]] - self.v0
        self.e2 = V[F[:, 2]] - self.v0
        n = np.cross(self.e1, self.e2)
        self.n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        self.uvs = None if uvs is None else np.asarray(uvs, float)[F]   # (M,3,2)

    LIMITE_PARES = 300_000                    # pares (raio, triângulo) por lote: limita a memória

    def intersecta(self, O, D):
        lote = max(1, self.LIMITE_PARES // len(self.v0))
        if len(O) <= lote:
            return self._intersecta(O, D)
        t = np.full(len(O), INF)
        parte = np.full(len(O), -1)
        for i in range(0, len(O), lote):
            t[i:i + lote], parte[i:i + lote] = self._intersecta(O[i:i + lote], D[i:i + lote])
        return t, parte

    def _intersecta(self, O, D):
        # Möller-Trumbore para todos os pares (raio, triângulo): arrays (N,M)
        Dn, On = D[:, None, :], O[:, None, :]
        pvec = np.cross(Dn, self.e2[None])
        det = np.einsum("nmk,mk->nm", pvec, self.e1)
        with np.errstate(**_ERR):
            inv = 1.0 / det
            tvec = On - self.v0[None]
            u = np.einsum("nmk,nmk->nm", tvec, pvec) * inv
            qvec = np.cross(tvec, self.e1[None])
            v = np.einsum("nmk,nmk->nm", Dn, qvec) * inv
            t = np.einsum("mk,nmk->nm", self.e2, qvec) * inv
            ok = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > T_MIN)
        T = np.where(ok, t, INF)
        idx = np.argmin(T, axis=1)
        tmin = T[np.arange(len(O)), idx]
        return tmin, np.where(np.isfinite(tmin), idx, -1)

    def normal_uv(self, P, parte):
        N = self.n[parte]
        if self.uvs is None:
            return N, np.zeros((len(P), 2))
        e1, e2, p = self.e1[parte], self.e2[parte], P - self.v0[parte]
        d00, d01, d11 = _dot(e1, e1), _dot(e1, e2), _dot(e2, e2)
        d20, d21 = _dot(p, e1), _dot(p, e2)
        den = d00 * d11 - d01 * d01
        b1 = (d11 * d20 - d01 * d21) / den
        b2 = (d00 * d21 - d01 * d20) / den
        uv3 = self.uvs[parte]
        uv = (1 - b1 - b2)[:, None] * uv3[:, 0] + b1[:, None] * uv3[:, 1] + b2[:, None] * uv3[:, 2]
        return N, uv


def criar_primitiva(tipo, malha=None):
    if tipo == "esfera":
        return Esfera()
    if tipo == "cilindro":
        return Cilindro()
    if tipo == "cone":
        return Cone()
    if tipo == "malha":
        return MalhaTriangulos(malha.vertices, malha.faces, malha.uvs)
    raise ValueError(f"primitiva desconhecida: {tipo}")
