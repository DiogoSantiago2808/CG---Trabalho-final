"""
Fase 2 (itens 1.3.2 e 1.3.3) - Materiais de Phong e texturas UV.

Modelo de Phong:
    I = Ka·Ia·cor  +  Σ_luzes [ Kd·cor·I·max(N·L,0)  +  Ks·k_esp(uv)·I·max(R·V,0)^m ]

k_esp(uv) é um MAPA ESPECULAR opcional da textura (ex.: no piso o rejunte é fosco e o
mármore é polido); sem mapa, k_esp = 1.

As texturas são geradas proceduralmente (NumPy + Pillow), sem arquivos externos;
`Textura.de_arquivo` lê qualquer imagem com Pillow, caso se queira trocar pelos
quadros reais. Os quadros são gerados com a MESMA proporção da tela em que são
aplicados (ver `gerar_texturas(proporcoes)`), então não há esticamento.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


# --------------------------------------------------------------------------
# Materiais
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Material:
    nome: str
    cor: tuple                      # albedo RGB 0..1 (multiplica a textura, se houver)
    ka: float                       # coeficiente ambiente
    kd: float                       # coeficiente difuso
    ks: float                       # coeficiente especular
    m: float                        # expoente de brilho
    cor_espec: tuple = (1.0, 1.0, 1.0)   # metais tingem o brilho
    emissao: float = 0.0            # parcela de cor emitida (lâmpada)


MATERIAIS = {
    # Mármore polido das esculturas: especularidade média, brilho alto
    "marmore": Material("marmore", (0.93, 0.92, 0.89), ka=0.30, kd=0.65, ks=0.45, m=70),
    # Piso de mármore: a cor vem da textura; brilho leve e largo (modulado pelo mapa especular)
    "marmore_polido": Material("marmore_polido", (1.0, 1.0, 1.0), ka=0.30, kd=0.70, ks=0.35, m=55),
    # Metal dourado: alta especularidade, brilho tingido
    "ouro":    Material("ouro", (1.00, 0.78, 0.32), ka=0.30, kd=0.45, ks=0.95, m=90,
                        cor_espec=(1.0, 0.86, 0.55)),
    # Pedra fosca: difuso alto, especular quase nulo
    "pedra":   Material("pedra", (0.74, 0.70, 0.64), ka=0.32, kd=0.85, ks=0.03, m=4),
    # Vidro / cristal: especular intenso e concentrado
    "vidro":   Material("vidro", (0.55, 0.80, 1.00), ka=0.55, kd=0.55, ks=1.00, m=220),
    # Tela de pintura: quase fosca
    "tela":    Material("tela", (1.0, 1.0, 1.0), ka=0.45, kd=0.75, ks=0.06, m=10),
    # Plásticos da Pokébola: brilho forte e concentrado
    "plastico_vermelho": Material("plastico_vermelho", (0.82, 0.05, 0.05), ka=0.30, kd=0.70, ks=0.70, m=160),
    "plastico_branco":   Material("plastico_branco", (0.95, 0.95, 0.93), ka=0.33, kd=0.70, ks=0.60, m=150),
    # Borracha preta (faixa da Pokébola, olhos): difuso baixo, brilho largo
    "borracha_preta":    Material("borracha_preta", (0.03, 0.03, 0.035), ka=0.30, kd=0.50, ks=0.40, m=60),
    # Cerâmica esmaltada amarela (estátuas do Pikachu)
    "ceramica_amarela":  Material("ceramica_amarela", (1.00, 0.80, 0.10), ka=0.30, kd=0.80, ks=0.35, m=45),
    # Lâmpada
    "lampada": Material("lampada", (1.0, 0.95, 0.80), ka=1.0, kd=0.0, ks=0.0, m=1, emissao=1.0),
}


# --------------------------------------------------------------------------
# Textura com amostragem bilinear
# --------------------------------------------------------------------------
class Textura:
    """
    modo "repetir": coordenadas fora de [0,1] dão a volta (wrap) - padrões que se
                    repetem (piso, parede).
    modo "borda"  : clamp-to-edge - imagens únicas (quadros, Pokébola). Evita que a
                    interpolação bilinear misture a borda oposta da imagem na moldura.
    especular     : mapa (H, W) opcional que multiplica o Ks do material.
    """

    def __init__(self, imagem: np.ndarray, repeticao=(1, 1), nome="", modo="repetir", especular=None):
        self.img = np.asarray(imagem, np.float32)          # (H, W, 3), 0..1
        self.esp = None if especular is None else np.asarray(especular, np.float32)[..., None]
        self.rep = repeticao
        self.nome = nome
        if modo not in ("repetir", "borda"):
            raise ValueError(modo)
        self.modo = modo

    @classmethod
    def de_arquivo(cls, caminho, repeticao=(1, 1), modo="borda"):
        arr = np.asarray(Image.open(caminho).convert("RGB"), float) / 255.0
        return cls(arr, repeticao, nome=str(caminho), modo=modo)

    @classmethod
    def de_pil(cls, im: Image.Image, repeticao=(1, 1), nome="", modo="repetir", especular=None):
        return cls(np.asarray(im.convert("RGB"), float) / 255.0, repeticao, nome, modo, especular)

    def _bilinear(self, arr, uv):
        H, W = arr.shape[:2]
        u = uv[:, 0] * self.rep[0]
        v = uv[:, 1] * self.rep[1]
        if self.modo == "repetir":
            u, v = u % 1.0, v % 1.0
        else:
            u, v = np.clip(u, 0.0, 1.0), np.clip(v, 0.0, 1.0)
        x = u * W - 0.5
        y = (1.0 - v) * H - 0.5                       # linha 0 da imagem = topo
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = (x - x0)[:, None], (y - y0)[:, None]
        if self.modo == "repetir":
            x0w, x1w = x0 % W, (x0 + 1) % W
            y0w, y1w = y0 % H, (y0 + 1) % H
        else:
            x0w, x1w = np.clip(x0, 0, W - 1), np.clip(x0 + 1, 0, W - 1)
            y0w, y1w = np.clip(y0, 0, H - 1), np.clip(y0 + 1, 0, H - 1)
        c00, c10 = arr[y0w, x0w], arr[y0w, x1w]
        c01, c11 = arr[y1w, x0w], arr[y1w, x1w]
        return (c00 * (1 - fx) * (1 - fy) + c10 * fx * (1 - fy)
                + c01 * (1 - fx) * fy + c11 * fx * fy)

    def amostrar(self, uv: np.ndarray) -> np.ndarray:
        """uv: (N,2) com v para cima. Devolve (N,3)."""
        return self._bilinear(self.img, uv)

    def amostrar_especular(self, uv: np.ndarray) -> np.ndarray:
        """Fator do mapa especular (N,) ou 1 se a textura não tiver mapa."""
        if self.esp is None:
            return np.ones(len(uv))
        return self._bilinear(self.esp, uv)[:, 0]


# --------------------------------------------------------------------------
# Ruído procedural
# --------------------------------------------------------------------------
def _ruido(h, w, escalas=((4, 1.0), (9, 0.5), (20, 0.25)), seed=1):
    """Ruído suave (soma de grades aleatórias ampliadas) normalizado em 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    for n, amp in escalas:
        g = rng.random((n, n)).astype(np.float32)
        im = Image.fromarray(g, mode="F").resize((w, h), Image.BICUBIC)
        out += amp * np.asarray(im)
    out -= out.min()
    return out / max(out.max(), 1e-9)


def _ruido_periodico(h, w, celulas=((128, 1.0), (64, 0.5), (32, 0.25), (16, 0.12)), seed=1):
    """Ruído suave que se repete sem emenda (tile): cada oitava é uma grade aleatória
    com bordas "dando a volta", ampliada por bicúbica. `celulas` = (lado da célula em px,
    amplitude); h e w devem ser múltiplos do lado."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for c, amp in celulas:
        gy, gx = h // c, w // c
        g = np.pad(rng.random((gy, gx)).astype(np.float32), 3, mode="wrap")
        im = Image.fromarray(g, mode="F").resize(((gx + 6) * c, (gy + 6) * c), Image.BICUBIC)
        out += amp * np.asarray(im)[3 * c:3 * c + h, 3 * c:3 * c + w]
    out -= out.min()
    return out / max(out.max(), 1e-9)


# --------------------------------------------------------------------------
# Piso: xadrez de mármore (claro tipo Carrara / escuro tipo Nero Marquina)
# --------------------------------------------------------------------------
def tex_piso_marmore(tam=1024, casas=10, seed=7):
    """Devolve (imagem, mapa_especular). Cada peça tem direção e fase de veios próprias
    (como placas cortadas de blocos diferentes); os veios usam turbulência fractal
    (soma de |ruído|), o que dá curvas naturais em vez de senoides regulares."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:tam, 0:tam].astype(np.float32) / tam
    gx, gy = x * casas, y * casas
    ti, tj = np.floor(gx).astype(int), np.floor(gy).astype(int)
    fx, fy = gx - ti, gy - tj
    escuro = ((ti + tj) % 2 == 1)[..., None]

    oitavas = ((256, 1.0), (128, 0.5), (64, 0.25), (32, 0.12))
    turb = sum(a * np.abs(2 * _ruido_periodico(tam, tam, ((c, 1.0),), seed=seed + i) - 1)
               for i, (c, a) in enumerate(oitavas))
    turb /= turb.max()
    nuvem = _ruido_periodico(tam, tam, ((256, 1.0), (128, 0.7), (64, 0.35), (32, 0.15)), seed=seed + 20)

    ang = rng.uniform(0, np.pi, (casas, casas))[tj, ti]
    fase = rng.uniform(0, 2 * np.pi, (casas, casas))[tj, ti]
    proj = (x * np.cos(ang) + y * np.sin(ang)) * casas
    proj2 = (x * np.cos(ang + 1.1) + y * np.sin(ang + 1.1)) * casas
    onda = 1 - np.abs(np.sin(np.pi * 0.8 * proj + 4.5 * turb + fase))
    veio = 0.55 * onda ** 7 + 0.30 * onda ** 2.5                                  # núcleo + halo difuso
    fino = (1 - np.abs(np.sin(np.pi * 1.9 * proj2 + 6.5 * turb + 2 * fase))) ** 16  # veios secundários
    v = np.clip(veio + 0.22 * fino, 0, 1)[..., None]

    tom = rng.normal(0, 0.015, (casas, casas))[tj, ti][..., None]
    n3 = nuvem[..., None]
    claro = np.array([0.92, 0.91, 0.88]) * (0.90 + 0.12 * n3) + tom
    claro = claro + (np.array([0.58, 0.59, 0.62]) - claro) * (0.48 * v)
    preto = np.array([0.12, 0.14, 0.17]) * (0.80 + 0.40 * n3) + tom
    preto = preto + (np.array([0.66, 0.64, 0.60]) - preto) * (0.42 * v)
    base = np.where(escuro, preto, claro)

    # rejunte fino e nítido + leve chanfro na borda de cada peça
    borda = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
    chanfro = np.clip(borda / 0.03, 0, 1)[..., None]
    base = base * (0.90 + 0.10 * chanfro)
    rejunte = (borda < 0.009)[..., None]
    base = np.where(rejunte, np.array([0.50, 0.49, 0.46]) * (0.9 + 0.2 * n3), base)

    esp = np.where(rejunte[..., 0], 0.08, (0.80 + 0.20 * nuvem) * (0.6 + 0.4 * chanfro[..., 0]))
    esp = np.where(escuro[..., 0], esp * 1.15, esp)                  # o mármore preto parece mais polido
    img = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8))
    return img, esp.astype(np.float32)


# --------------------------------------------------------------------------
# Parede: cantaria de pedra (blocos de comprimentos variados, juntas desencontradas)
# --------------------------------------------------------------------------
PALETA_PEDRA = np.array([                      # arenito, calcário e cinza quente
    (0.72, 0.65, 0.54), (0.66, 0.60, 0.52), (0.76, 0.70, 0.60), (0.61, 0.56, 0.50),
    (0.70, 0.62, 0.50), (0.59, 0.55, 0.50), (0.74, 0.67, 0.55), (0.66, 0.63, 0.58),
])


def tex_parede_pedra(larg=1280, alt=1024, fiadas=12, junta=5, seed=3) -> Image.Image:
    """Cobre 5 m x 4 m (256 px/m) e se repete sem emenda na horizontal.
    Cada bloco tem cor própria (paleta + variação de brilho/matiz), manchas internas
    e chanfro (aresta de cima mais clara, de baixo mais escura). O rejunte tem
    largura fixa de `junta` px, bordas nítidas e sombra logo abaixo do bloco de cima."""
    rng = np.random.default_rng(seed)
    img = np.zeros((alt, larg, 3), np.float32)
    mancha = _ruido_periodico(alt, larg, ((128, 1.0), (64, 0.7), (32, 0.45), (16, 0.3), (8, 0.15)), seed=11)
    grao = _ruido_periodico(alt, larg, ((8, 1.0), (4, 0.6)), seed=12)
    argamassa = np.array([0.47, 0.45, 0.41], np.float32)
    xs = np.arange(larg, dtype=np.float32)
    h_f = alt / fiadas
    for r in range(fiadas):
        y0, y1 = int(round(r * h_f)), int(round((r + 1) * h_f))
        ys = np.arange(y0, y1, dtype=np.float32)[:, None] - y0           # 0 = topo da fiada
        inicio = rng.uniform(0, larg)
        cortes = [0.0]
        while True:
            prox = cortes[-1] + rng.uniform(115, 220)                     # 0.45 a 0.86 m
            if larg - prox < 90:
                break
            cortes.append(prox)
        cortes = np.array(cortes + [larg], np.float32)
        pos = (xs - inicio) % larg
        k = np.searchsorted(cortes, pos, side="right") - 1
        dxl, dxr = pos - cortes[k], cortes[k + 1] - pos                    # distância às juntas verticais
        dyt, dyb = ys, (y1 - y0) - ys
        nb = len(cortes) - 1
        cores = PALETA_PEDRA[rng.integers(0, len(PALETA_PEDRA), nb)]
        cores = cores * rng.uniform(0.84, 1.10, (nb, 1)) * (1 + rng.normal(0, 0.010, (nb, 3)))
        cor = cores[k][None, :, :]                                         # (1, larg, 3)

        e = np.minimum(np.minimum(dxl - junta, dxr)[None, :], np.minimum(dyt - junta, dyb))
        chanfro = np.clip(e / 9.0, 0, 1)[..., None]
        luz_borda = (0.10 * np.clip(1 - (dyt - junta) / 7.0, 0, 1)
                     - 0.16 * np.clip(1 - dyb / 7.0, 0, 1))[..., None]
        m = mancha[y0:y1][..., None]
        g = grao[y0:y1][..., None]
        bloco = cor * (0.80 + 0.32 * m) * (0.93 + 0.10 * g) * (0.80 + 0.20 * chanfro) + luz_borda * chanfro

        eh_junta = (dyt < junta) | (dxl[None, :] < junta)
        sombra = np.where(dyt < junta, 0.70 + 0.30 * (dyt / junta), 0.90)[..., None]   # sob o bloco de cima
        rej = argamassa * (0.85 + 0.25 * g) * sombra
        img[y0:y1] = np.where(eh_junta[..., None], rej, bloco)
    return Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))


# --------------------------------------------------------------------------
# Quadros temáticos (arte original, desenhada com primitivas 2D do Pillow)
# --------------------------------------------------------------------------
def _fonte(tam, negrito=True):
    nomes = (("arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf") if negrito else ()) \
        + ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf")
    for nome in nomes:
        try:
            return ImageFont.truetype(nome, max(6, int(tam)))
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=max(6, int(tam)))
    except TypeError:                                  # Pillow antigo
        return ImageFont.load_default()


class _Pincel:
    """Desenho em coordenadas normalizadas pela ALTURA: y em [0,1], x em [0, w/h].
    Desenha em resolução 2x e reduz no fim (antisserrilhado)."""

    def __init__(self, w, h, fundo=(0, 0, 0), ss=2):
        self.w, self.h, self.ss = w, h, ss
        self.S = h * ss
        self.L = w / h
        self.im = Image.new("RGB", (w * ss, h * ss), fundo)
        self.d = ImageDraw.Draw(self.im)

    def p(self, x, y):
        return (x * self.S, y * self.S)

    def pts(self, lista):
        return [self.p(x, y) for x, y in lista]

    def px(self, v):
        return max(1, int(round(v * self.S)))

    def caixa(self, cx, cy, rx, ry=None):
        ry = rx if ry is None else ry
        return [(cx - rx) * self.S, (cy - ry) * self.S, (cx + rx) * self.S, (cy + ry) * self.S]

    def elipse(self, cx, cy, rx, ry=None, fill=None, outline=None, lw=0.0, d=None):
        (d or self.d).ellipse(self.caixa(cx, cy, rx, ry), fill=fill, outline=outline,
                              width=self.px(lw) if outline else 0)

    def poligono(self, lista, fill=None, outline=None, lw=0.0, d=None):
        (d or self.d).polygon(self.pts(lista), fill=fill)
        if outline:
            pts = self.pts(lista)
            (d or self.d).line(pts + [pts[0]], fill=outline, width=self.px(lw), joint="curve")

    def linha(self, lista, cor, lw, d=None):
        (d or self.d).line(self.pts(lista), fill=cor, width=self.px(lw), joint="curve")

    def texto(self, x, y, txt, tam, cor, contorno=None, lw=0.0, anchor="mm", d=None):
        (d or self.d).text(self.p(x, y), txt, font=_fonte(tam * self.S), fill=cor, anchor=anchor,
                           stroke_width=self.px(lw) if contorno else 0, stroke_fill=contorno)

    def camada(self):
        c = Image.new("RGBA", self.im.size, (0, 0, 0, 0))
        return c, ImageDraw.Draw(c)

    def compor(self, camada, desfoque=0.0):
        if desfoque:
            camada = camada.filter(ImageFilter.GaussianBlur(desfoque * self.S))
        self.im = Image.alpha_composite(self.im.convert("RGBA"), camada).convert("RGB")
        self.d = ImageDraw.Draw(self.im)

    def final(self) -> Image.Image:
        return self.im.resize((self.w, self.h), Image.LANCZOS)


def _bezier(a, c, b, n=14):
    t = np.linspace(0, 1, n)[:, None]
    a, c, b = map(np.asarray, (a, c, b))
    return [tuple(q) for q in (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t ** 2 * b]


def _explosao(p, cx, cy, n, cor1, cor2):
    """Fundo em raios alternados a partir de (cx, cy)."""
    p.d.rectangle([0, 0, *p.im.size], fill=cor1)
    for i in range(n):
        a0, a1 = 2 * np.pi * i / n, 2 * np.pi * (i + 0.5) / n
        p.poligono([(cx, cy), (cx + 4 * np.cos(a0), cy + 4 * np.sin(a0)),
                    (cx + 4 * np.cos(a1), cy + 4 * np.sin(a1))], fill=cor2)


AMARELO_PK = (250, 214, 42)
CONTORNO_PK = (74, 46, 12)


def quadro_pikachu(w=648, h=408) -> Image.Image:
    """Retrato pop-art: rosto do Pikachu sobre raios azuis e retícula."""
    p = _Pincel(w, h)
    cx, cy = p.L / 2, 0.55
    _explosao(p, cx, cy, 30, (34, 92, 196), (62, 132, 228))
    cam, dc = p.camada()                                        # retícula (meio-tom) nos cantos
    for gx in np.arange(0.02, p.L, 0.045):
        for gy in np.arange(0.02, 1.0, 0.045):
            r = 0.004 + 0.012 * min(1.0, np.hypot(gx - cx, gy - cy) / 0.9)
            p.elipse(gx, gy, r, fill=(255, 255, 255, 60), d=dc)
    p.compor(cam)
    cam, dc = p.camada()                                        # brilho atrás da cabeça
    p.elipse(cx, cy, 0.46, 0.40, fill=(255, 250, 200, 150), d=dc)
    p.compor(cam, desfoque=0.06)

    for lado in (-1, 1):                                        # orelhas em forma de folha
        b_int, b_ext = (cx + lado * 0.09, cy - 0.22), (cx + lado * 0.29, cy - 0.10)
        ponta = (cx + lado * 0.56, cy - 0.50)
        lado_a = _bezier(b_int, (cx + lado * 0.25, cy - 0.47), ponta)
        lado_b = _bezier(ponta, (cx + lado * 0.50, cy - 0.20), b_ext)
        p.poligono(lado_a + lado_b, fill=AMARELO_PK, outline=CONTORNO_PK, lw=0.008)
        k = int(len(lado_a) * 0.58)
        p.poligono(lado_a[k:] + lado_b[1:len(lado_b) - k + 1], fill=(28, 22, 18))

    p.elipse(cx, cy, 0.37, 0.30, fill=AMARELO_PK, outline=CONTORNO_PK, lw=0.009)
    for lado in (-1, 1):
        ex, ey = cx + lado * 0.15, cy - 0.04
        p.elipse(ex, ey, 0.056, 0.062, fill=(24, 20, 18))
        p.elipse(ex - 0.016, ey - 0.024, 0.022, fill=(255, 255, 255))
        p.elipse(cx + lado * 0.262, cy + 0.085, 0.072, fill=(226, 52, 40), outline=(150, 30, 20), lw=0.004)
    p.elipse(cx, cy + 0.035, 0.017, 0.011, fill=(30, 22, 18))
    for lado in (-1, 1):                                        # boca em "ω"
        p.d.arc(p.caixa(cx + lado * 0.033, cy + 0.075, 0.033, 0.03), 0, 180,
                fill=CONTORNO_PK, width=p.px(0.007))
    p.d.rectangle([0, p.p(0, 0.885)[1], *p.im.size], fill=(20, 52, 120))
    p.texto(cx, 0.943, "PIKACHU  ·  Nº 025", 0.075, (255, 230, 90), (10, 20, 60), 0.006)
    return p.final()


def _pokebola_2d(p, cx, cy, r, tipo):
    """Desenha uma bola (poke/great/ultra/master) de raio r numa camada recortada pelo círculo."""
    cam, dc = p.camada()
    topo = {"poke": (222, 40, 38), "great": (40, 104, 214), "ultra": (34, 34, 38), "master": (118, 48, 168)}[tipo]
    p.elipse(cx, cy, r, fill=topo + (255,), d=dc)
    if tipo == "great":
        for lado in (-1, 1):
            p.poligono([(cx + lado * 0.25 * r, cy - 1.1 * r), (cx + lado * 0.95 * r, cy - 0.9 * r),
                        (cx + lado * 1.1 * r, cy - 0.25 * r), (cx + lado * 0.6 * r, cy - 0.3 * r)],
                       fill=(226, 48, 44, 255), d=dc)
    elif tipo == "ultra":
        for lado in (-1, 1):
            dc.rectangle(p.caixa(cx + lado * 0.62 * r, cy - 0.6 * r, 0.17 * r, 0.6 * r), fill=(246, 200, 40, 255))
    elif tipo == "master":
        for lado in (-1, 1):
            p.elipse(cx + lado * 0.52 * r, cy - 0.52 * r, 0.2 * r, fill=(236, 92, 168, 255), d=dc)
        p.texto(cx, cy - 0.46 * r, "M", 0.5 * r, (255, 255, 255, 255), d=dc)
    dc.pieslice(p.caixa(cx, cy, r), 0, 180, fill=(246, 246, 242, 255))
    dc.rectangle(p.caixa(cx, cy, r, 0.075 * r), fill=(26, 26, 28, 255))
    p.elipse(cx, cy, 0.30 * r, fill=(26, 26, 28, 255), d=dc)
    p.elipse(cx, cy, 0.21 * r, fill=(250, 250, 248, 255), outline=(150, 150, 150, 255), lw=0.012 * r, d=dc)
    mascara = Image.new("L", p.im.size, 0)
    ImageDraw.Draw(mascara).ellipse(p.caixa(cx, cy, r), fill=255)
    cam.putalpha(Image.fromarray(np.minimum(np.asarray(cam)[..., 3], np.asarray(mascara))))
    p.compor(cam)
    cam, dc = p.camada()                                                  # reflexo (semitransparente)
    p.elipse(cx - 0.40 * r, cy - 0.45 * r, 0.24 * r, 0.15 * r, fill=(255, 255, 255, 120), d=dc)
    p.compor(cam, desfoque=0.004)
    p.elipse(cx, cy, r, outline=(18, 18, 20), lw=0.06 * r)


def quadro_pokebolas(w=648, h=408) -> Image.Image:
    """Coleção de Pokébolas: Poké, Great, Ultra e Master, com sombras e legendas."""
    p = _Pincel(w, h)
    arr = np.linspace(0, 1, p.im.size[1])[:, None, None]
    fundo = np.array([24, 94, 112]) * (1 - arr) + np.array([12, 34, 56]) * arr
    p.im = Image.fromarray(np.repeat(fundo, p.im.size[0], axis=1).astype(np.uint8))
    p.d = ImageDraw.Draw(p.im)
    for gx in np.arange(0.03, p.L, 0.06):
        for gy in np.arange(0.03, 1.0, 0.06):
            p.elipse(gx, gy, 0.004, fill=(60, 140, 150))
    r = 0.165
    nomes = (("poke", "POKÉ"), ("great", "GREAT"), ("ultra", "ULTRA"), ("master", "MASTER"))
    for i, (tipo, rot) in enumerate(nomes):
        cx = p.L * (i + 0.5) / 4
        cam, dc = p.camada()
        p.elipse(cx, 0.66, 0.85 * r, 0.10 * r * 2, fill=(0, 0, 0, 120), d=dc)
        p.compor(cam, desfoque=0.012)
        _pokebola_2d(p, cx, 0.46, r, tipo)
        p.texto(cx, 0.80, rot, 0.07, (250, 240, 200), (8, 20, 30), 0.004)
    p.texto(p.L / 2, 0.11, "COLEÇÃO DE POKÉBOLAS", 0.085, (255, 214, 60), (10, 24, 40), 0.006)
    return p.final()


def _silhueta_dragao(p, ox, oy, s, cor, cor_chama):
    """Silhueta original de um dragão alado (lembra o Charizard). (ox, oy) = centro, s = escala."""
    T = lambda pts: [(ox + x * s, oy + y * s) for x, y in pts]
    for lado in (-1, 1):                                                  # asas atrás do corpo
        asa = [(0.04 * lado, -0.10), (0.20 * lado, -0.30), (0.50 * lado, -0.56), (0.47 * lado, -0.36),
               (0.56 * lado, -0.28), (0.44 * lado, -0.18), (0.50 * lado, -0.06), (0.34 * lado, -0.03),
               (0.30 * lado, 0.06), (0.10 * lado, 0.04)]
        p.poligono(T(asa), fill=cor)
    cauda = _bezier((-0.08, 0.30), (-0.42, 0.42), (-0.40, 0.08), 16)
    cauda2 = _bezier((-0.36, 0.08), (-0.34, 0.34), (-0.02, 0.20), 16)
    p.poligono(T(cauda + cauda2), fill=cor)
    p.poligono(T([(-0.47, 0.10), (-0.43, -0.07), (-0.38, 0.02), (-0.36, -0.12), (-0.31, 0.05), (-0.36, 0.13)]),
               fill=cor_chama)
    p.elipse(ox, oy + 0.12 * s, 0.17 * s, 0.24 * s, fill=cor)                       # corpo
    for lado in (-1, 1):
        p.elipse(ox + 0.10 * lado * s, oy + 0.34 * s, 0.075 * s, 0.11 * s, fill=cor)  # coxas
        p.elipse(ox + 0.12 * lado * s, oy + 0.45 * s, 0.10 * s, 0.035 * s, fill=cor)  # pés
        p.poligono(T([(0.13 * lado, -0.02), (0.27 * lado, 0.06), (0.30 * lado, 0.10),   # braços
                      (0.24 * lado, 0.10), (0.11 * lado, 0.06)]), fill=cor)
    p.poligono(T([(-0.07, -0.06), (0.07, -0.08), (0.10, -0.30), (-0.02, -0.30)]), fill=cor)   # pescoço
    p.elipse(ox + 0.05 * s, oy - 0.36 * s, 0.10 * s, 0.075 * s, fill=cor)                     # cabeça
    p.poligono(T([(0.08, -0.40), (0.25, -0.37), (0.26, -0.33), (0.10, -0.30)]), fill=cor)    # focinho
    p.poligono(T([(-0.02, -0.41), (-0.13, -0.52), (0.02, -0.43)]), fill=cor)                # chifres
    p.poligono(T([(0.03, -0.42), (-0.05, -0.55), (0.08, -0.43)]), fill=cor)


def quadro_quem_e(w=828, h=408) -> Image.Image:
    """"Quem é esse Pokémon?": silhueta sobre explosão de raios."""
    p = _Pincel(w, h)
    cx = 0.30 * p.L
    _explosao(p, cx, 0.5, 26, (30, 108, 214), (86, 168, 244))
    cam, dc = p.camada()
    p.elipse(cx, 0.5, 0.42, fill=(255, 255, 230, 190), d=dc)
    p.compor(cam, desfoque=0.08)
    _silhueta_dragao(p, cx, 0.53, 0.86, (22, 30, 84), (255, 142, 30))
    cam, dc = p.camada()
    tx = 0.73 * p.L
    for i, (txt, tam) in enumerate((("QUEM É", 0.15), ("ESSE", 0.15), ("POKÉMON?", 0.15))):
        p.texto(tx, 0.27 + i * 0.22, txt, tam, (255, 214, 40, 255), (24, 56, 156, 255), 0.014, d=dc)
    p.compor(cam.rotate(6, resample=Image.BICUBIC, center=p.p(tx, 0.5)))
    return p.final()


def quadro_torre(w=828, h=408) -> Image.Image:
    """Torre Pokémon ao anoitecer com um fantasma (lembra o Gastly)."""
    p = _Pincel(w, h)
    arr = np.linspace(0, 1, p.im.size[1])[:, None, None]
    fundo = np.array([24, 16, 64]) * (1 - arr) + np.array([132, 66, 120]) * arr
    p.im = Image.fromarray(np.repeat(fundo, p.im.size[0], axis=1).astype(np.uint8))
    p.d = ImageDraw.Draw(p.im)
    rng = np.random.default_rng(5)
    for _ in range(110):
        p.elipse(rng.uniform(0, p.L), rng.uniform(0, 0.55), rng.uniform(0.002, 0.005), fill=(255, 255, 230))
    p.elipse(0.20, 0.17, 0.075, fill=(250, 245, 215))
    p.elipse(0.225, 0.155, 0.068, fill=(64, 40, 96))                     # lua crescente
    cx = 0.42 * p.L
    andares = [(0.30, 0.60), (0.24, 0.43), (0.18, 0.28), (0.12, 0.15)]
    for i, (lw_, topo) in enumerate(andares):
        p.d.rectangle([*p.p(cx - lw_ / 2, topo), *p.p(cx + lw_ / 2, 1.0)], fill=(30 + i * 5, 22 + i * 4, 48))
    rng_j = np.random.default_rng(9)
    limites = [0.93] + [t for _, t in andares[:-1]]                       # base visível de cada andar
    for (lw_, topo), base in zip(andares, limites):                       # janelas (algumas acesas)
        for jy in np.arange(topo + 0.035, base - 0.05, 0.085):
            for jx in np.arange(-lw_ / 2 + 0.025, lw_ / 2 - 0.03, 0.045):
                if rng_j.random() < 0.4:
                    continue
                p.d.rectangle([*p.p(cx + jx, jy), *p.p(cx + jx + 0.02, jy + 0.035)], fill=(250, 206, 110))
    p.poligono([(cx - 0.08, 0.15), (cx, 0.03), (cx + 0.08, 0.15)], fill=(42, 26, 58))
    p.d.rectangle([*p.p(0, 0.93), *p.im.size], fill=(16, 12, 28))

    gx, gy, r = 0.76 * p.L, 0.40, 0.13                                    # fantasma
    cam, dc = p.camada()
    p.elipse(gx, gy, r * 1.75, r * 1.6, fill=(176, 92, 226, 200), d=dc)
    p.compor(cam, desfoque=0.05)
    p.elipse(gx, gy, r, fill=(30, 22, 40))
    for lado in (-1, 1):
        olho = [(gx + lado * 0.025, gy - 0.05), (gx + lado * 0.095, gy - 0.075), (gx + lado * 0.085, gy - 0.01)]
        p.poligono(olho, fill=(250, 250, 250))
        p.elipse(gx + lado * 0.07, gy - 0.045, 0.014, fill=(20, 16, 24))
    boca = _bezier((gx - 0.085, gy + 0.03), (gx, gy + 0.13), (gx + 0.085, gy + 0.03), 12)
    p.poligono(boca, fill=(196, 46, 92))
    for lado in (-1, 1):
        p.poligono([(gx + lado * 0.055, gy + 0.045), (gx + lado * 0.035, gy + 0.045), (gx + lado * 0.045, gy + 0.075)],
                   fill=(255, 255, 255))
    p.texto(0.84 * p.L, 0.88, "TORRE POKÉMON", 0.06, (226, 200, 255), (30, 14, 50), 0.004)
    return p.final()


CIDADES_KANTO = {
    "Pallet": (0.20, 0.74), "Viridian": (0.20, 0.52), "Pewter": (0.20, 0.22), "Cerulean": (0.64, 0.17),
    "Saffron": (0.64, 0.45), "Celadon": (0.42, 0.45), "Lavender": (0.88, 0.45), "Vermilion": (0.64, 0.66),
    "Fuchsia": (0.48, 0.80), "Cinnabar": (0.20, 0.93),
}


def quadro_mapa(w=648, h=408) -> Image.Image:
    """Mapa estilizado da região de Kanto em pergaminho: mar com ondas, montanhas,
    floresta, rotas e cidades."""
    p = _Pincel(w, h, (234, 218, 178))
    x0, y0, x1, y1 = 0.05, 0.05, p.L - 0.05, 0.95
    M = lambda u, v: (x0 + u * (x1 - x0), y0 + v * (y1 - y0))
    p.d.rectangle([*p.p(x0, y0), *p.p(x1, y1)], fill=(98, 154, 198))
    for i, v in enumerate(np.arange(0.04, 1.0, 0.07)):                     # ondas
        for u in np.arange(0.02 + 0.03 * (i % 2), 1.0, 0.07):
            cx_, cy_ = M(u, v)
            p.d.arc(p.caixa(cx_, cy_, 0.012, 0.006), 200, 340, fill=(150, 196, 226), width=p.px(0.003))
    terra = [(0.07, 0.10), (0.30, 0.04), (0.55, 0.07), (0.80, 0.04), (0.96, 0.14), (0.97, 0.46),
             (0.92, 0.66), (0.80, 0.76), (0.64, 0.86), (0.48, 0.90), (0.34, 0.82), (0.26, 0.84),
             (0.12, 0.80), (0.05, 0.56), (0.09, 0.34)]
    c = np.mean(terra, axis=0)
    praia = [tuple(c + (np.array(q) - c) * 1.03) for q in terra]
    p.poligono([M(*q) for q in praia], fill=(226, 206, 150))
    p.poligono([M(*q) for q in terra], fill=(128, 176, 100), outline=(66, 104, 58), lw=0.004)
    ilha = [(0.15, 0.90), (0.22, 0.88), (0.26, 0.93), (0.21, 0.97), (0.14, 0.95)]
    p.poligono([M(*q) for q in ilha], fill=(150, 160, 110), outline=(66, 104, 58), lw=0.003)
    rng = np.random.default_rng(2)
    for _ in range(40):                                                    # floresta
        u, v = rng.uniform(0.13, 0.28), rng.uniform(0.30, 0.45)
        p.elipse(*M(u, v), 0.012, fill=(52, 110, 56))
    for (u, v, s) in [(0.38, 0.16, 0.06), (0.45, 0.13, 0.05), (0.84, 0.27, 0.05), (0.90, 0.30, 0.04)]:
        a, b, t = M(u - s, v + s * 0.9), M(u + s, v + s * 0.9), M(u, v - s * 0.6)
        p.poligono([a, b, t], fill=(150, 124, 92), outline=(96, 72, 50), lw=0.002)
        p.poligono([t, (t[0] - 0.012, t[1] + 0.02), (t[0] + 0.012, t[1] + 0.02)], fill=(250, 250, 250))
    rotas = [("Pallet", "Viridian"), ("Viridian", "Pewter"), ("Pewter", "Cerulean"), ("Cerulean", "Saffron"),
             ("Saffron", "Vermilion"), ("Saffron", "Celadon"), ("Saffron", "Lavender"), ("Cerulean", "Lavender"),
             ("Lavender", "Vermilion"), ("Vermilion", "Fuchsia"), ("Celadon", "Fuchsia"), ("Viridian", "Celadon")]
    for a, b in rotas:
        p.linha([M(*CIDADES_KANTO[a]), M(*CIDADES_KANTO[b])], (176, 120, 66), 0.008)
    for a, b in (("Pallet", "Cinnabar"), ("Fuchsia", "Cinnabar")):        # rotas marítimas tracejadas
        A, B = np.array(M(*CIDADES_KANTO[a])), np.array(M(*CIDADES_KANTO[b]))
        for t in np.arange(0, 1, 0.08):
            p.linha([tuple(A + (B - A) * t), tuple(A + (B - A) * (t + 0.04))], (240, 240, 250), 0.004)
    for nome, (u, v) in CIDADES_KANTO.items():
        x, y = M(u, v)
        p.d.rectangle(p.caixa(x, y, 0.017), fill=(214, 66, 58), outline=(60, 28, 20), width=p.px(0.003))
        if nome == "Cinnabar":                                            # ilha junto à borda: rótulo ao lado
            p.texto(x + 0.035, y, nome, 0.034, (40, 26, 14), (240, 230, 200), 0.003, anchor="lm")
        else:
            p.texto(x, y + 0.045, nome, 0.034, (40, 26, 14), (240, 230, 200), 0.003)
    bx, by = (x0 + x1) / 2, 0.11
    p.d.rounded_rectangle(p.caixa(bx, by, 0.17, 0.05), radius=p.px(0.02), fill=(236, 214, 160),
                          outline=(96, 64, 34), width=p.px(0.005))
    p.texto(bx, by, "KANTO", 0.07, (88, 46, 18))
    cx_, cy_ = M(0.88, 0.86)                                                # rosa dos ventos
    s = 0.07
    p.poligono([(cx_, cy_ - s), (cx_ + s * 0.25, cy_), (cx_, cy_ + s), (cx_ - s * 0.25, cy_)], fill=(70, 40, 20))
    p.poligono([(cx_ - s, cy_), (cx_, cy_ - s * 0.25), (cx_ + s, cy_), (cx_, cy_ + s * 0.25)], fill=(150, 92, 50))
    p.texto(cx_, cy_ - s - 0.025, "N", 0.035, (70, 40, 20))
    p.d.rectangle([*p.p(x0, y0), *p.p(x1, y1)], outline=(92, 66, 40), width=p.px(0.008))
    return p.final()


def tex_pokebola_esfera(n=256) -> Image.Image:
    """Textura das metades da Pokébola: depende SÓ de v (latitude), por isso não tem emenda
    em u nem 'beliscão' nos polos. Escurece suavemente perto do equador (sulco junto à
    faixa preta). É multiplicada pela cor do material (vermelho / branco)."""
    v = np.linspace(1, 0, n)[:, None]                         # linha 0 = topo (v = 1)
    ao = 1.0 - 0.38 * np.exp(-((v - 0.5) / 0.07) ** 2)
    ao = ao * (0.96 + 0.04 * np.abs(v - 0.5) * 2)
    arr = np.repeat(np.repeat(ao, 4, axis=1)[..., None], 3, axis=2)
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))


# --------------------------------------------------------------------------
# Catálogo
# --------------------------------------------------------------------------
PX_POR_METRO_QUADRO = 300
# (largura, altura) em metros da TELA de cada quadro (área dentro da moldura)
PROPORCOES_PADRAO = {
    "mapa_kanto": (2.16, 1.36), "pikachu": (2.16, 1.36), "pokebolas": (2.16, 1.36),
    "quem_e": (2.76, 1.36), "torre": (2.76, 1.36),
}
QUADROS = {"mapa_kanto": quadro_mapa, "pikachu": quadro_pikachu, "pokebolas": quadro_pokebolas,
           "quem_e": quadro_quem_e, "torre": quadro_torre}


@lru_cache(maxsize=4)
def _gerar(proporcoes: tuple) -> dict:
    prop = dict(proporcoes)
    piso, piso_esp = tex_piso_marmore()
    tex = {
        # piso 10x10 m: 1 tile -> 10x10 peças de 1 m (com mapa especular)
        "xadrez_marmore": Textura.de_pil(piso, (1, 1), "xadrez_marmore", especular=piso_esp),
        # parede 10x4 m: tile de 5x4 m, repetido 2x na horizontal, sem emenda
        "parede_pedra": Textura.de_pil(tex_parede_pedra(), (2, 1), "parede_pedra"),
        "pokebola_esfera": Textura.de_pil(tex_pokebola_esfera(), nome="pokebola_esfera", modo="borda"),
    }
    for nome, f in QUADROS.items():
        lm, hm = prop[nome]
        w, h = int(round(lm * PX_POR_METRO_QUADRO)), int(round(hm * PX_POR_METRO_QUADRO))
        tex[nome] = Textura.de_pil(f(w, h), nome=nome, modo="borda")
    return tex


def gerar_texturas(proporcoes=None) -> dict:
    """Todas as texturas da cena, indexadas pelos nomes usados em ObjetoCena.
    `proporcoes` = {nome_do_quadro: (largura_m, altura_m)} da tela onde ele será aplicado:
    a imagem é gerada com exatamente essa proporção (UV sem distorção)."""
    prop = dict(PROPORCOES_PADRAO)
    prop.update(proporcoes or {})
    return dict(_gerar(tuple(sorted(prop.items()))))
