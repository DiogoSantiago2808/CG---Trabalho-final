"""
Fase 1 - Cena: galeria Pokémon (sala de museu com quadros, estátuas e Pokébola).

A sala 10 x 4 x 10 (X x Y x Z) é montada em coordenadas LOCAIS da sala: chão em y = 0,
parede de fundo em z = 10, lado z = 0 aberto para a câmera. No fim, TODA a cena é
transladada por DESLOCAMENTO = (1, 1, 1), então qualquer ponto de qualquer objeto fica
com x, y, z >= 1 > 0 (1º octante ESTRITO). `mundo(x, y, z)` converte coordenadas
locais da sala em coordenadas do mundo.

Nesta fase só se constrói e se posiciona a geometria (primitivas canônicas
+ Transformacao). Interseção/shading ficam no motor.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

import numpy as np

from transformacoes import Transformacao, EPS, normalizar

LARGURA, ALTURA, PROFUNDIDADE = 10.0, 4.0, 10.0
# [REQUISITO] 1º OCTANTE: a sala inteira é transladada de (1, 1, 1) -> x, y, z >= 1 > 0
DESLOCAMENTO = (1.0, 1.0, 1.0)
X0, Y0, Z0 = DESLOCAMENTO
Y_PISO = Y0                              # altura do piso no mundo


def mundo(x, y, z):
    """Coordenadas locais da sala -> coordenadas do mundo."""
    return (x + X0, y + Y0, z + Z0)


# --------------------------------------------------------------------------
# Malhas canônicas
# --------------------------------------------------------------------------
@dataclass
class Malha:
    vertices: np.ndarray                  # (N,3)
    faces: np.ndarray                     # (M,3) índices, anti-horário visto de fora
    uvs: Optional[np.ndarray] = None      # (N,2)


def quad_unitario() -> Malha:
    """Quadrado [0,1]x[0,1] em z=0, normal +Z, com UV = (x,y)."""
    v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    f = np.array([[0, 1, 2], [0, 2, 3]])
    return Malha(v, f, uvs=v[:, :2].copy())


def cubo_unitario() -> Malha:
    """Cubo [0,1]^3, 12 triângulos com normais para fora."""
    v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
                  [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    f = np.array([[0, 3, 2], [0, 2, 1],     # -z
                  [4, 5, 6], [4, 6, 7],     # +z
                  [0, 4, 7], [0, 7, 3],     # -x
                  [1, 2, 6], [1, 6, 5],     # +x
                  [0, 1, 5], [0, 5, 4],     # -y
                  [3, 7, 6], [3, 6, 2]])    # +y
    return Malha(v, f)


# Malhas compartilhadas (o Renderer guarda uma primitiva por malha)
QUAD = quad_unitario()
CUBO = cubo_unitario()

MOLDURA_LARG = 0.12                      # largura da moldura (m)
MOLDURA_PROF = 0.10                      # quanto a moldura avança da parede (m)
TELA_RECUO = 0.02                        # a tela fica afundada dentro da moldura


def malha_moldura(W, H, b=MOLDURA_LARG, p=MOLDURA_PROF) -> Malha:
    """Moldura 3D de W x H com perfil entalhado: lateral externa, filete plano, degrau,
    chanfro descendo até a tela e lateral interna. Cada "anel" do perfil é um retângulo
    (recuo, profundidade); anéis vizinhos são ligados por quadriláteros (2 triângulos)
    nos 4 lados, o que dá cantos em meia-esquadria automaticamente. 6 faixas x 4 lados
    x 2 = 48 triângulos."""
    perfil = [(0.0, 0.0), (0.0, p), (0.30 * b, p), (0.40 * b, 0.80 * p),
              (0.78 * b, 0.80 * p), (b, 0.35 * p), (b, 0.0)]
    verts = []
    for off, z in perfil:
        verts += [(off, off, z), (W - off, off, z), (W - off, H - off, z), (off, H - off, z)]
    faces = []
    for i in range(len(perfil) - 1):
        a, c = 4 * i, 4 * (i + 1)
        for s in range(4):
            s2 = (s + 1) % 4
            faces += [(a + s, a + s2, c + s2), (a + s, c + s2, c + s)]
    return Malha(np.array(verts, float), np.array(faces))


_MOLDURAS = {}


def _moldura(W, H) -> Malha:
    if (W, H) not in _MOLDURAS:
        _MOLDURAS[(W, H)] = malha_moldura(W, H)
    return _MOLDURAS[(W, H)]


# --------------------------------------------------------------------------
# Objeto de cena
# --------------------------------------------------------------------------
# Primitivas canônicas (espaço local):
#   esfera   : centro na origem, raio 1
#   cilindro : eixo Y, raio 1, y in [0,1], com tampas
#   cone     : eixo Y, base raio 1 em y=0, ápice em y=1
#   malha    : triângulos
_BBOX_LOCAL = {
    "esfera":   (np.array([-1, -1, -1.]), np.array([1, 1, 1.])),
    "cilindro": (np.array([-1, 0, -1.]),  np.array([1, 1, 1.])),
    "cone":     (np.array([-1, 0, -1.]),  np.array([1, 1, 1.])),
}


@dataclass
class ObjetoCena:
    nome: str
    tipo: str                             # esfera | cilindro | cone | malha
    material: str
    transformacao: Transformacao
    malha: Optional[Malha] = None
    textura: Optional[str] = None
    grupo: str = ""                  # peças do mesmo grupo se transformam juntas (Pick)
    dupla_face: bool = True          # False: casca da sala, só visível por dentro
    projeta_sombra: bool = True

    def bbox_local(self):
        if self.tipo == "malha":
            return self.malha.vertices.min(0), self.malha.vertices.max(0)
        return _BBOX_LOCAL[self.tipo]

    def bbox_mundo(self):
        """AABB (conservativa) dos 8 cantos da caixa local transformados."""
        lo, hi = self.bbox_local()
        cantos = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0])
                                          for y in (lo[1], hi[1])
                                          for z in (lo[2], hi[2])])
        w = (cantos @ self.transformacao.M.T)[:, :3]
        return w.min(0), w.max(0)


def colocar(objetos, T: Transformacao, sufixo: str = "", grupo: Optional[str] = None):
    """Aplica T (mundo) a um grupo definido em espaço próprio."""
    return [replace(o, nome=o.nome + sufixo, transformacao=o.transformacao.depois(T),
                    grupo=grupo if grupo is not None else o.grupo)
            for o in objetos]


# --------------------------------------------------------------------------
# Sala
# --------------------------------------------------------------------------
# Luz solar (sentido em que a luz VIAJA) e claraboia no teto por onde ela entra.
SOL_DIRECAO = np.array([0.35, -1.0, 0.25])
SOL_ALVO_PISO = (7.0, 0.0, 6.2)             # (x, z) no espaço local da sala: onde a mancha de sol cai
CLARABOIA_TAMANHO = (2.4, 2.4)


def _claraboia():
    """Retângulo (x0,x1,z0,z1) do teto aberto, calculado para a mancha cair em SOL_ALVO_PISO."""
    d = SOL_DIRECAO / -SOL_DIRECAO[1]                    # deslocamento horizontal por unidade de descida
    cx = SOL_ALVO_PISO[0] - d[0] * ALTURA
    cz = SOL_ALVO_PISO[2] - d[2] * ALTURA
    w, h = CLARABOIA_TAMANHO
    return cx - w / 2, cx + w / 2, cz - h / 2, cz + h / 2


def _faixa_teto(x0, x1, z0, z1):
    """Retângulo horizontal do teto (y = ALTURA), normal para baixo."""
    return Transformacao().escalar(x1 - x0, z1 - z0, 1).rotacionar_x(90).transladar(x0, ALTURA, z0)


def construir_sala():
    L, H, P = LARGURA, ALTURA, PROFUNDIDADE
    x0, x1, z0, z1 = _claraboia()
    casca = dict(dupla_face=False)
    teto = [("teto_frente", (0, L, 0, z0)), ("teto_fundo", (0, L, z1, P)),
            ("teto_esq", (0, x0, z0, z1)), ("teto_dir", (x1, L, z0, z1))]
    return [
        ObjetoCena("piso", "malha", "marmore_polido",
                   Transformacao().escalar(L, P, 1).rotacionar_x(-90).transladar(0, 0, P),
                   QUAD, textura="xadrez_marmore", grupo="sala", **casca),
        *[ObjetoCena(n, "malha", "pedra", _faixa_teto(*r), QUAD, grupo="sala", **casca)
          for n, r in teto],
        ObjetoCena("parede_fundo", "malha", "pedra",
                   Transformacao().escalar(L, H, 1).rotacionar_y(180).transladar(L, 0, P),
                   QUAD, textura="parede_pedra", grupo="sala", **casca),
        ObjetoCena("parede_esquerda", "malha", "pedra",
                   Transformacao().escalar(P, H, 1).rotacionar_y(90).transladar(0, 0, P),
                   QUAD, textura="parede_pedra", grupo="sala", **casca),
        ObjetoCena("parede_direita", "malha", "pedra",
                   Transformacao().escalar(P, H, 1).rotacionar_y(-90).transladar(L, 0, 0),
                   QUAD, textura="parede_pedra", grupo="sala", **casca),
    ]


# --------------------------------------------------------------------------
# Quadros com moldura 3D
# --------------------------------------------------------------------------
# (grupo, textura, parede, posição ao longo da parede, largura, altura, altura da base)
QUADROS = [
    ("quadro_kanto",     "mapa_kanto", "fundo",    0.8, 2.4, 1.6, 1.4),
    ("quadro_pikachu",   "pikachu",    "fundo",    3.8, 2.4, 1.6, 1.4),
    ("quadro_pokebolas", "pokebolas",  "fundo",    6.8, 2.4, 1.6, 1.4),
    ("quadro_quem_e",    "quem_e",     "esquerda", 3.5, 3.0, 1.6, 1.4),
    ("quadro_torre",     "torre",      "direita",  3.5, 3.0, 1.6, 1.4),
]


def proporcoes_quadros():
    """{textura: (largura, altura) da tela em metros}: as imagens são geradas com essa
    proporção exata, então o UV (0..1 na tela) não estica a arte."""
    b = MOLDURA_LARG
    return {tex: (w - 2 * b, h - 2 * b) for _, tex, _, _, w, h, _ in QUADROS}


def pintura(nome, largura, altura, parede, pos, y0, textura):
    """Quadro (moldura 3D + tela) pendurado em 'fundo' | 'esquerda' | 'direita'.
    `pos` é a coordenada ao longo da parede (x no fundo, z nas laterais)."""
    b = MOLDURA_LARG
    moldura = ObjetoCena(f"{nome}_moldura", "malha", "ouro", Transformacao(), _moldura(largura, altura))
    tela = ObjetoCena(f"{nome}_tela", "malha", "tela",
                      Transformacao().escalar(largura - 2 * b, altura - 2 * b, 1)
                                     .transladar(b, b, TELA_RECUO),
                      QUAD, textura=textura)
    if parede == "fundo":
        T = Transformacao().rotacionar_y(180).transladar(pos + largura, y0, PROFUNDIDADE)
    elif parede == "esquerda":
        T = Transformacao().rotacionar_y(90).transladar(0, y0, pos + largura)
    elif parede == "direita":
        T = Transformacao().rotacionar_y(-90).transladar(LARGURA, y0, pos)
    else:
        raise ValueError(parede)
    return colocar([moldura, tela], T, grupo=nome)


# --------------------------------------------------------------------------
# Estátuas do Pikachu
# --------------------------------------------------------------------------
CABECA_C = np.array([0.0, 1.13, -0.02])          # centro e raios do elipsoide da cabeça
CABECA_R = np.array([0.29, 0.26, 0.26])


def _na_face(a, b, recuo=0.0):
    """Ponto da face frontal (-z) do elipsoide da cabeça na direção (a, b, -√(1-a²-b²)),
    afundado `recuo` ao longo da normal, e a normal ali."""
    d = np.array([a, b, -np.sqrt(max(0.0, 1 - a * a - b * b))])
    n = normalizar(d / CABECA_R)
    return CABECA_C + CABECA_R * d - recuo * n, n


def estatua_pikachu():
    """Estátua de cerâmica do Pikachu (espaço próprio: base em y=0, centro em x=z=0,
    rosto voltado para -z). Assimétrica de propósito (braço direito acenando, cauda
    saindo pela esquerda) para que o espelho fique evidente.

    Primitivas: cilindros (base), esferas/elipsoides (corpo, cabeça, olhos, bochechas,
    patas), cones (orelhas e pontas pretas) e malhas cisalhadas (cauda em raio)."""
    T = Transformacao
    am, pr, vm, br = "ceramica_amarela", "borracha_preta", "plastico_vermelho", "plastico_branco"
    o = [
        ObjetoCena("base", "cilindro", "marmore", T().escalar(0.48, 0.22, 0.48)),
        ObjetoCena("base_friso", "cilindro", "ouro", T().escalar(0.50, 0.04, 0.50).transladar(0, 0.19, 0)),
        ObjetoCena("corpo", "esfera", am, T().escalar(0.30, 0.36, 0.27).transladar(0, 0.59, 0)),
        ObjetoCena("cabeca", "esfera", am, T().escalar(*CABECA_R).transladar(*CABECA_C)),
    ]
    for lado, s in ((1, "dir"), (-1, "esq")):
        o.append(ObjetoCena(f"pe_{s}", "esfera", am,
                            T().escalar(0.11, 0.055, 0.15).transladar(lado * 0.13, 0.26, -0.07)))
        # Orelha (cone) e ponta preta (cone menor com o MESMO ápice), montadas no espaço
        # da orelha e posicionadas pela mesma transformação.
        coloca = T().rotacionar_x(8).rotacionar_z(-lado * 26).transladar(lado * 0.14, 1.30, 0.0)
        r, h, k = 0.075, 0.46, 0.36
        o.append(ObjetoCena(f"orelha_{s}", "cone", am, T().escalar(r, h, r).depois(coloca)))
        o.append(ObjetoCena(f"ponta_orelha_{s}", "cone", pr,
                            T().escalar(r * k * 1.08, h * k + 0.004, r * k * 1.08)
                               .transladar(0, h * (1 - k), 0).depois(coloca)))
        P, n = _na_face(lado * 0.40, 0.18, recuo=0.018)
        o.append(ObjetoCena(f"olho_{s}", "esfera", pr, T().escalar(0.042, 0.042, 0.042).transladar(*P)))
        Q = P + 0.034 * normalizar(n + np.array([-0.3, 0.6, 0.0]))
        o.append(ObjetoCena(f"brilho_olho_{s}", "esfera", br, T().escalar(0.014, 0.014, 0.014).transladar(*Q)))
        P, _ = _na_face(lado * 0.66, -0.28, recuo=0.035)
        o.append(ObjetoCena(f"bochecha_{s}", "esfera", vm, T().escalar(0.068, 0.068, 0.068).transladar(*P)))
    P, _ = _na_face(0.0, 0.02, recuo=0.004)
    o.append(ObjetoCena("nariz", "esfera", pr, T().escalar(0.016, 0.012, 0.012).transladar(*P)))
    o.append(ObjetoCena("braco_acenando", "esfera", am,
                        T().escalar(0.065, 0.17, 0.065).rotacionar_z(-40).transladar(0.34, 0.98, -0.04)))
    o.append(ObjetoCena("braco_apoiado", "esfera", am,
                        T().escalar(0.06, 0.15, 0.06).rotacionar_x(60).rotacionar_z(15)
                           .transladar(-0.22, 0.70, -0.20)))
    # [REQUISITO] CISALHAMENTO: cada segmento da cauda em raio é um cubo cisalhado (x desloca
    # com a altura, xy = k), o que transforma o retângulo num paralelogramo inclinado.
    cauda = [(0.10, 0.20, -1.3, -0.10, 0.36),          # (largura, altura, k, x0, y0)
             (0.10, 0.17, +1.2, -0.38, 0.55),
             (0.27, 0.36, -0.95, -0.25, 0.71)]
    for i, (w, h, k, x0, y0) in enumerate(cauda, 1):
        o.append(ObjetoCena(f"cauda_{i}", "malha", am,
                            T().escalar(w, h, 0.055).cisalhar(xy=k).transladar(x0, y0, 0.25), CUBO))
    return o


# Estátua A e o plano do espelho que gera a estátua B (coordenadas locais da sala)
POS_ESTATUA_A = (2.7, 0.0, 6.0)
GIRO_ESTATUA_A = -20.0
ESCALA_ESTATUA = 1.15
# [REQUISITO] ESPELHO EM PLANO ARBITRÁRIO: plano vertical OBLÍQUO (normal girada 10° em
# relação ao eixo X) passando pelo centro da Pokébola. A estátua B é a imagem da A.
PLANO_ESPELHO = ((5.0, 0.0, 5.0), (float(np.cos(np.radians(-10))), 0.0, float(np.sin(np.radians(-10)))))


# --------------------------------------------------------------------------
# Pokébola no pedestal central
# --------------------------------------------------------------------------
R_POKEBOLA = 0.34
Y_POKEBOLA = 1.41                                 # altura do centro (local da sala)
# [REQUISITO] ROTAÇÃO EM EIXO ARBITRÁRIO: eixo k (não alinhado a X, Y ou Z) e ângulo
EIXO_POKEBOLA = (0.35, 0.25, -1.0)
ANGULO_POKEBOLA = 28.0


def pokebola():
    """Pokébola (espaço próprio: centro na origem, equador em y=0, botão voltado para -z).
    As metades são DUAS ESFERAS de raio R deslocadas ±δ no eixo Y: na união, a de cima
    prevalece no hemisfério norte (vermelha) e a de baixo no sul (branca); a emenda no
    equador fica sob a faixa preta (cilindro). O botão é feito de 4 cilindros concêntricos.
    A textura 'pokebola_esfera' só depende de v (latitude): UV sem emenda nem distorção."""
    R, d = R_POKEBOLA, 0.004
    T = Transformacao
    eixo_z = lambda r, comp, z0: T().escalar(r, comp, r).rotacionar_x(-90).transladar(0, 0, z0)  # cilindro ao longo de -z
    return [
        ObjetoCena("pokebola_metade_vermelha", "esfera", "plastico_vermelho",
                   T().escalar(R, R, R).transladar(0, d, 0), textura="pokebola_esfera"),
        ObjetoCena("pokebola_metade_branca", "esfera", "plastico_branco",
                   T().escalar(R, R, R).transladar(0, -d, 0), textura="pokebola_esfera"),
        ObjetoCena("pokebola_faixa", "cilindro", "borracha_preta",
                   T().escalar(R * 1.012, 0.05, R * 1.012).transladar(0, -0.025, 0)),
        ObjetoCena("pokebola_aro_botao", "cilindro", "borracha_preta", eixo_z(0.115, 0.060, -(R - 0.03))),
        ObjetoCena("pokebola_botao", "cilindro", "plastico_branco", eixo_z(0.080, 0.072, -(R - 0.03))),
        ObjetoCena("pokebola_botao_contorno", "cilindro", "borracha_preta", eixo_z(0.050, 0.076, -(R - 0.03))),
        ObjetoCena("pokebola_botao_centro", "cilindro", "plastico_branco", eixo_z(0.040, 0.082, -(R - 0.03))),
    ]


def vitrine_pokebola():
    """Pedestal de mármore com friso de ouro, suporte e a Pokébola inclinada."""
    T = Transformacao
    pedestal = [
        ObjetoCena("pedestal_base", "cilindro", "marmore", T().escalar(0.72, 0.12, 0.72)),
        ObjetoCena("pedestal", "cilindro", "marmore", T().escalar(0.52, 0.86, 0.52).transladar(0, 0.12, 0)),
        ObjetoCena("pedestal_topo", "cilindro", "ouro", T().escalar(0.64, 0.08, 0.64).transladar(0, 0.98, 0)),
        ObjetoCena("suporte_pokebola", "cilindro", "ouro", T().escalar(0.20, 0.05, 0.20).transladar(0, 1.06, 0)),
    ]
    # [REQUISITO] ROTAÇÃO EM EIXO ARBITRÁRIO: a Pokébola inteira gira ANGULO_POKEBOLA graus em
    # torno de EIXO_POKEBOLA (quatérnio) e depois sobe até o suporte.
    inclinacao = T().rotacionar_eixo(EIXO_POKEBOLA, ANGULO_POKEBOLA).transladar(0, Y_POKEBOLA, 0)
    return pedestal + colocar(pokebola(), inclinacao)


# --------------------------------------------------------------------------
# Outras peças
# --------------------------------------------------------------------------
def plinto_inclinado():
    """Suporte de exibição com CISALHAMENTO (topo deslocado em x) e uma "Pedra Água"
    de vidro (dois cones base com base) apoiada no topo."""
    T = Transformacao
    # [REQUISITO] CISALHAMENTO: x' = x + 0.5·y -> as faces laterais ficam inclinadas
    plinto = ObjetoCena("plinto_inclinado", "malha", "pedra", T().escalar(0.8, 1.2, 0.8).cisalhar(xy=0.5), CUBO)
    cx, cy, cz = 0.8 * 0.5 + 0.5 * 1.2, 1.2, 0.4          # centro do topo cisalhado
    return [
        plinto,
        ObjetoCena("pedra_agua_topo", "cone", "vidro",
                   T().escalar(0.15, 0.20, 0.15).rotacionar_y(30).transladar(cx, cy + 0.14, cz)),
        ObjetoCena("pedra_agua_base", "cone", "vidro",
                   T().escalar(0.15, 0.14, 0.15).rotacionar_x(180).rotacionar_y(30).transladar(cx, cy + 0.14, cz)),
    ]


def colunas():
    """Duas colunas de mármore com capitel e base de ouro, junto à parede do fundo."""
    out = []
    for lado, x in (("esq", 0.45), ("dir", LARGURA - 0.45)):
        z = PROFUNDIDADE - 0.5
        out += [
            ObjetoCena(f"coluna_{lado}_fuste", "cilindro", "marmore",
                       Transformacao().escalar(0.26, ALTURA - 0.4, 0.26).transladar(x, 0.2, z), grupo=f"coluna_{lado}"),
            ObjetoCena(f"coluna_{lado}_base", "cilindro", "ouro",
                       Transformacao().escalar(0.36, 0.2, 0.36).transladar(x, 0, z), grupo=f"coluna_{lado}"),
            ObjetoCena(f"coluna_{lado}_capitel", "cilindro", "ouro",
                       Transformacao().escalar(0.36, 0.2, 0.36).transladar(x, ALTURA - 0.2, z), grupo=f"coluna_{lado}"),
        ]
    return out


def construir_cena():
    objs = construir_sala()

    for grupo, tex, parede, pos, w, h, y0 in QUADROS:
        objs += pintura(grupo, w, h, parede, pos, y0, tex)

    # Estátua A e sua imagem B pelo espelho em plano arbitrário (oblíquo)
    TA = (Transformacao().escalar(ESCALA_ESTATUA, ESCALA_ESTATUA, ESCALA_ESTATUA)
          .rotacionar_y(GIRO_ESTATUA_A).transladar(*POS_ESTATUA_A))
    TB = TA.espelhar(*PLANO_ESPELHO)                  # [REQUISITO] espelho em plano arbitrário
    objs += colocar(estatua_pikachu(), TA, "_A", grupo="estatua_A")
    objs += colocar(estatua_pikachu(), TB, "_B_espelho", grupo="estatua_B_espelho")

    objs += colocar(vitrine_pokebola(), Transformacao().transladar(5, 0, 5), grupo="vitrine_central")
    objs += colunas()
    objs += colocar(plinto_inclinado(), Transformacao().transladar(1, 0, 2), grupo="plinto_inclinado")

    # [REQUISITO] 1º OCTANTE: todo o conjunto é transladado de DESLOCAMENTO = (1, 1, 1)
    return colocar(objs, Transformacao().transladar(*DESLOCAMENTO))


# --------------------------------------------------------------------------
# [REQUISITO] Verificação do 1º octante (estrito)
# --------------------------------------------------------------------------
def verificar_primeiro_octante(objetos, eps=1e-9):
    """Devolve [(nome, canto_min)] dos objetos que NÃO estão com x > 0, y > 0 e z > 0.
    Usa a caixa envolvente no mundo (conservativa): se o canto mínimo é positivo, todo
    ponto do objeto também é."""
    fora = []
    for o in objetos:
        lo, _ = o.bbox_mundo()
        if (lo <= eps).any():
            fora.append((o.nome, lo))
    return fora


# --------------------------------------------------------------------------
# Cena completa: objetos + materiais + texturas + luzes  (Fases 2 e 3)
# --------------------------------------------------------------------------
POS_LAMPADA = mundo(5.0, 3.6, 5.0)                 # luz pontual sobre a Pokébola
POS_SPOT = mundo(2.0, Y_POKEBOLA, 1.4)                    # holofote no teto
ALVO_SPOT = mundo(5.0, Y_POKEBOLA+4, 5.0)            # centro da Pokébola


def holofote_fisico():
    """Corpo do holofote: cilindro alinhado ao eixo do spot (rotação em eixo arbitrário)
    com um cone atrás (suporte). Não projeta sombra para não bloquear a própria luz."""
    pos, alvo = np.array(POS_SPOT), np.array(ALVO_SPOT)
    d = (alvo - pos) / np.linalg.norm(alvo - pos)
    Y = np.array([0.0, 1.0, 0.0])
    eixo = np.cross(Y, d)
    ang = np.degrees(np.arccos(np.clip(Y @ d, -1, 1)))
    # [REQUISITO] ROTAÇÃO EM EIXO ARBITRÁRIO: eixo = Y × d leva o eixo Y do cilindro até d
    corpo = (Transformacao().escalar(0.16, 0.5, 0.16).rotacionar_eixo(eixo, ang)
             .transladar(*(pos - d * 0.5)))
    suporte = (Transformacao().escalar(0.16, 0.35, 0.16).rotacionar_eixo(eixo, ang + 180)
               .transladar(*(pos - d * 0.5)))
    return [
        ObjetoCena("holofote_corpo", "cilindro", "ouro", corpo, grupo="holofote", projeta_sombra=False),
        ObjetoCena("holofote_suporte", "cone", "pedra", suporte, grupo="holofote", projeta_sombra=False),
        ObjetoCena("lampada", "esfera", "lampada",
                   Transformacao().escalar(0.13, 0.13, 0.13).transladar(*POS_LAMPADA),
                   grupo="lampada", projeta_sombra=False),
    ]


def montar_cena():
    """Cena pronta para o Renderer: ambiente frio azulado, lâmpada pontual quente,
    holofote dourado na Pokébola e luz solar pela claraboia."""
    from motor import Cena
    from materiais import MATERIAIS, gerar_texturas
    from luzes import Ambiente, Pontual, Spot, Direcional

    objs = construir_cena() + holofote_fisico()
    luzes = [
        Ambiente(cor=(0.55, 0.66, 1.0), intensidade=0.55),
        Pontual(POS_LAMPADA, cor=(1.0, 0.93, 0.80), intensidade=0.75, atenuacao=(1.0, 0.04, 0.012)),
        Spot(POS_SPOT, ALVO_SPOT, abertura_graus=25, expoente=14,
             cor=(1.0, 0.86, 0.55), intensidade=2.6, atenuacao=(1.0, 0.02, 0.004)),
        Direcional(SOL_DIRECAO, cor=(1.0, 0.95, 0.82), intensidade=0.95),
    ]
    return Cena(objetos=objs, luzes=luzes, texturas=gerar_texturas(proporcoes_quadros()),
                materiais=dict(MATERIAIS))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(errors="replace")
    cena = construir_cena() + holofote_fisico()
    print(f"{'objeto':34s}{'tipo':10s}{'material':18s}  bbox_mundo (min -> max)")
    for o in cena:
        lo, hi = o.bbox_mundo()
        espelho = "  [det<0]" if o.transformacao.inverte_orientacao else ""
        print(f"{o.nome:34s}{o.tipo:10s}{o.material:18s}  "
              f"{np.round(lo, 2)} -> {np.round(hi, 2)}{espelho}")
    fora = verificar_primeiro_octante(cena)
    print("\n1º octante (x>0, y>0, z>0):", "OK, todos os objetos" if not fora else f"VIOLAÇÕES: {fora}")
    print(f"{len(cena)} objetos")
