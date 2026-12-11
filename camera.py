"""
Fase 4 (itens 2 e 3) - Câmera e projeções.

Base ortonormal da câmera (destra, Y para cima):
    w = (Eye - At) / |Eye - At|        (aponta PARA TRÁS; a câmera olha para -w)
    u = (Up × w) / |Up × w|            (direita da imagem)
    v = w × u                          (cima da imagem)

Janela de projeção no plano z_cam = -d, com limites (xmin, xmax, ymin, ymax).

Projeções
---------
perspectiva : O = Eye ; D = (-d·w + x·u + y·v) normalizado
ortografica : O = Eye + x·u + y·v ; D = -w                    (raios paralelos)
obliqua     : D = -w - k·(cosα·u + sinα·v), com o plano de projeção passando por At
              (a profundidade é desenhada na direção (cosα, sinα) da imagem)
              k=1 -> cavaleira ; k=0.5 -> cabinet

Pontos de fuga: com Up=(0,1,0) o nº de eixos do mundo NÃO paralelos ao plano da
imagem (|e·w| > 0) é o nº de pontos de fuga:  1 (visada ∥ a um eixo),
2 (girada na horizontal), 3 (inclinada para cima/baixo).
"""
from __future__ import annotations

import copy

import numpy as np

from transformacoes import normalizar

EIXOS = np.eye(3)


class Camera:
    def __init__(self, eye, at, up=(0, 1, 0), d=1.0, janela=None, fov=60.0,
                 modo="perspectiva", obl_alpha=45.0, obl_k=0.5, nome=""):
        self.eye = np.asarray(eye, float)
        self.at = np.asarray(at, float)
        self.up = np.asarray(up, float)
        self.d = float(d)
        if janela is None:                                   # janela quadrada a partir do FOV
            meia = self.d * np.tan(np.radians(fov) / 2)
            janela = (-meia, meia, -meia, meia)
        self.janela = tuple(float(x) for x in janela)
        self.modo = modo
        self.obl_alpha = obl_alpha
        self.obl_k = obl_k
        self.nome = nome

    # -- base -----------------------------------------------------------------
    def base(self):
        w = normalizar(self.eye - self.at)
        u = normalizar(np.cross(self.up, w))
        v = np.cross(w, u)
        return u, v, w

    def copia(self):
        return copy.deepcopy(self)

    def configurar(self, eye=None, at=None, up=None, d=None, janela=None, up_como_ponto=False):
        """Atualiza Eye, At, Up (vetor ou ponto), distância focal d e janela (xmin, xmax, ymin, ymax),
        validando todos os parâmetros antes de aplicar."""
        novo_eye = self.eye if eye is None else np.asarray(eye, float)
        novo_at = self.at if at is None else np.asarray(at, float)
        novo_up = self.up if up is None else np.asarray(up, float)
        if up_como_ponto:
            novo_up = novo_up - novo_eye
        novo_d = self.d if d is None else float(d)
        nova_jan = self.janela if janela is None else tuple(float(x) for x in janela)

        if novo_eye.shape != (3,) or novo_at.shape != (3,) or novo_up.shape != (3,):
            raise ValueError("Eye, At e Up devem ter 3 coordenadas (x, y, z)")
        if novo_d <= 1e-6:
            raise ValueError("distância focal d deve ser positiva")
        if len(nova_jan) != 4 or nova_jan[0] >= nova_jan[1] or nova_jan[2] >= nova_jan[3]:
            raise ValueError("janela inválida: exige xmin < xmax e ymin < ymax")

        try:
            w = normalizar(novo_eye - novo_at)
        except ValueError:
            raise ValueError("Eye e At não podem ser iguais")
        try:
            u_vec = normalizar(novo_up)
            normalizar(np.cross(u_vec, w))
        except ValueError:
            raise ValueError("Up inválido ou colinear à direção de visada (Eye - At)")

        self.eye = novo_eye.copy()
        self.at = novo_at.copy()
        self.up = u_vec if up_como_ponto else novo_up.copy()
        self.d = novo_d
        self.janela = nova_jan

    # -- zoom (3.1.1) ----------------------------------------------------------
    def zoom(self, fator):
        """fator > 1 aproxima. Perspectiva: altera d com a janela fixa.
        Ortográfica/oblíqua: reduz a janela."""
        if self.modo == "perspectiva":
            self.d *= fator
        else:
            self.janela = tuple(x / fator for x in self.janela)

    def zoom_janela(self, fator):
        """Alternativa: escala (xmin,xmax,ymin,ymax) mantendo d (fator > 1 aproxima)."""
        self.janela = tuple(x / fator for x in self.janela)

    # -- movimento -------------------------------------------------------------
    def direcoes_horizontais(self):
        """(frente, direita) unitários no plano XZ - usados no modo passeio."""
        f = self.at - self.eye
        f = np.array([f[0], 0.0, f[2]])
        if np.linalg.norm(f) < 1e-9:                       # olhando na vertical: usa o Up
            f = -np.array([self.up[0], 0.0, self.up[2]])
        f = normalizar(f)
        return f, np.cross(f, np.array([0.0, 1.0, 0.0]))   # direita = frente x Y (= u da câmera)

    def transladar(self, delta):
        """Move Eye e At juntos (a direção de visada não muda)."""
        delta = np.asarray(delta, float)
        self.eye = self.eye + delta
        self.at = self.at + delta

    def girar(self, guinada_graus=0.0, arfagem_graus=0.0, arfagem_max=80.0):
        """Gira o At AO REDOR DO EYE (olhar em volta, 1ª pessoa).
        guinada > 0 vira para a DIREITA; arfagem > 0 olha para CIMA (limitada a ±arfagem_max)."""
        f = self.at - self.eye
        dist = np.linalg.norm(f)
        yaw = np.arctan2(f[0], f[2]) - np.radians(guinada_graus)   # direita = yaw decrescente
        pitch = np.arcsin(np.clip(f[1] / dist, -1, 1)) + np.radians(arfagem_graus)
        pitch = np.clip(pitch, -np.radians(arfagem_max), np.radians(arfagem_max))
        self.at = self.eye + dist * np.array([np.cos(pitch) * np.sin(yaw), np.sin(pitch),
                                              np.cos(pitch) * np.cos(yaw)])

    def orbitar(self, dazimute_graus=0.0, delevacao_graus=0.0):
        """Gira o Eye em torno de At (a câmera continua olhando para At)."""
        r = self.eye - self.at
        dist = np.linalg.norm(r)
        az = np.arctan2(r[0], r[2]) + np.radians(dazimute_graus)
        el = np.arcsin(np.clip(r[1] / dist, -1, 1)) + np.radians(delevacao_graus)
        el = np.clip(el, np.radians(-85), np.radians(85))
        self.eye = self.at + dist * np.array([np.cos(el) * np.sin(az), np.sin(el), np.cos(el) * np.cos(az)])

    # -- raios -----------------------------------------------------------------
    def raios(self, W, H):
        """Raios de todos os pixels (linha a linha). Devolve O, D com shape (H*W, 3)."""
        xmin, xmax, ymin, ymax = self.janela
        xs = xmin + (np.arange(W) + 0.5) / W * (xmax - xmin)
        ys = ymax - (np.arange(H) + 0.5) / H * (ymax - ymin)
        X, Y = np.meshgrid(xs, ys)
        return self._raios_de(X.ravel(), Y.ravel())

    def raio_pixel(self, px, py, W, H):
        """Um único raio (função Pick)."""
        xmin, xmax, ymin, ymax = self.janela
        x = xmin + (px + 0.5) / W * (xmax - xmin)
        y = ymax - (py + 0.5) / H * (ymax - ymin)
        O, D = self._raios_de(np.array([x]), np.array([y]))
        return O, D

    def _raios_de(self, x, y):
        u, v, w = self.base()
        plano = x[:, None] * u[None, :] + y[:, None] * v[None, :]
        n = len(x)
        if self.modo == "perspectiva":
            D = -self.d * w[None, :] + plano
            D = D / np.linalg.norm(D, axis=1, keepdims=True)
            O = np.tile(self.eye, (n, 1))
        else:
            O = self.eye[None, :] + plano
            if self.modo == "ortografica":
                d = -w
            elif self.modo == "obliqua":
                # Plano de projeção = plano por At (perpendicular a w). Pontos mais fundos
                # que ele são deslocados na imagem por k·(cosα, sinα) por unidade de profundidade.
                a = np.radians(self.obl_alpha)
                lat = np.cos(a) * u + np.sin(a) * v
                d_un = -w - self.obl_k * lat
                s0 = np.linalg.norm(self.eye - self.at)
                O = O + s0 * self.obl_k * lat[None, :]       # o raio passa pelo ponto do plano de At
                d = normalizar(d_un)
            else:
                raise ValueError(self.modo)
            D = np.tile(d, (n, 1))
        return O, D

    # -- projeção direta (mundo -> pixel), para testes e pontos de fuga -------
    def projetar(self, P, W, H):
        """Só perspectiva. Devolve (col, row) ou None se estiver atrás da câmera."""
        u, v, w = self.base()
        q = np.asarray(P, float) - self.eye
        zc = -(q @ w)
        if zc <= 1e-9:
            return None
        x, y = self.d * (q @ u) / zc, self.d * (q @ v) / zc
        xmin, xmax, ymin, ymax = self.janela
        return ((x - xmin) / (xmax - xmin) * W - 0.5, (ymax - y) / (ymax - ymin) * H - 0.5)

    def pontos_de_fuga(self, W, H, eps=1e-6):
        """{'x'|'y'|'z': (col,row)} dos eixos do mundo que têm ponto de fuga finito."""
        if self.modo != "perspectiva":
            return {}
        u, v, w = self.base()
        xmin, xmax, ymin, ymax = self.janela
        pf = {}
        for nome, e in zip("xyz", EIXOS):
            dw = e @ w
            if abs(dw) > eps:
                x, y = -self.d * (e @ u) / dw, -self.d * (e @ v) / dw
                pf[nome] = ((x - xmin) / (xmax - xmin) * W - 0.5, (ymax - y) / (ymax - ymin) * H - 0.5)
        return pf

    def n_pontos_de_fuga(self, eps=1e-6):
        _, _, w = self.base()
        return int(sum(abs(e @ w) > eps for e in EIXOS)) if self.modo == "perspectiva" else 0


# --------------------------------------------------------------------------
# Presets da apresentação (cena já deslocada de (1,1,1): sala em x,z ∈ [1,11], y ∈ [1,5])
# --------------------------------------------------------------------------
def preset_1_ponto_fuga():
    """Visada ∥ ao eixo Z: só as linhas em Z convergem (centro da imagem)."""
    return Camera(eye=(6.0, 2.9, -2.0), at=(6.0, 2.9, 6.0), d=1.0, fov=66,
                  nome="1 ponto de fuga")


def preset_2_pontos_fuga():
    """Câmera girada na horizontal olhando a quina fundo/esquerda, Up=(0,1,0)."""
    eye = np.array([9.0, 2.9, -0.3])
    at = np.array([4.6, 2.9, 8.0])          # mesma altura: sem inclinação vertical
    return Camera(eye=eye, at=at, d=1.0, fov=72, nome="2 pontos de fuga")


def preset_3_pontos_fuga():
    """Câmera inclinada para cima (vista de baixo para a estátua/Pokébola)."""
    return Camera(eye=(8.6, 1.35, 1.5), at=(5.4, 3.5, 6.3), d=1.0, fov=75,
                  nome="3 pontos de fuga")


def preset_ortografica():
    """Ortográfica: planta isométrica de 'casa de bonecas' (o telhado é descartado por face)."""
    return Camera(eye=(15.5, 13.0, -5.0), at=(6.0, 2.2, 6.0), d=1.0,
                  janela=(-8.2, 8.2, -7.6, 8.8), modo="ortografica", nome="Ortográfica")


def preset_obliqua_cavaleira():
    return Camera(eye=(6.0, 3.0, -3.2), at=(6.0, 3.0, 6.0), d=1.0, janela=(-8.6, 8.6, -8.0, 9.2),
                  modo="obliqua", obl_alpha=45, obl_k=1.0, nome="Oblíqua cavaleira")


def preset_obliqua_cabinet():
    return Camera(eye=(6.0, 3.0, -3.2), at=(6.0, 3.0, 6.0), d=1.0, janela=(-7.4, 7.4, -6.4, 8.4),
                  modo="obliqua", obl_alpha=30, obl_k=0.5, nome="Oblíqua cabinet")


def preset_passeio():
    """Início do modo passeio: na entrada da sala, altura dos olhos 1,6 m, olhando a Pokébola."""
    return Camera(eye=(6.0, 2.6, 1.6), at=(6.0, 2.6, 6.0), d=1.0, fov=70,
                  nome="Passeio (1ª pessoa)")


PRESETS = {
    "1pf": preset_1_ponto_fuga,
    "2pf": preset_2_pontos_fuga,
    "3pf": preset_3_pontos_fuga,
    "orto": preset_ortografica,
    "cavaleira": preset_obliqua_cavaleira,
    "cabinet": preset_obliqua_cabinet,
}
# o passeio não entra em PRESETS (main.py renderiza todos os PRESETS na folha de apresentação)
PRESET_PASSEIO = preset_passeio
