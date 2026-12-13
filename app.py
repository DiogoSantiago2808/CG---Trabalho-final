"""
Fase 5 - Controlador da aplicação (sem dependência de interface gráfica).

Reúne cena, renderer e câmera, e expõe as ações usadas pela interface Tkinter
(`gui_tk.py`), pelo `main.py` e pelo `checklist.py`: presets de câmera, zoom, órbita,
modo passeio (1ª pessoa com colisão), liga/desliga luzes, Pick (com destaque do objeto)
e transformações no objeto (grupo) selecionado.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from PIL import Image

from camera import PRESETS, PRESET_PASSEIO, Camera
from cena_museu import montar_cena, verificar_primeiro_octante
from motor import Renderer, formatar_pick
from passeio import Passeio
from transformacoes import (translacao, escala, rotacao_x, rotacao_y, rotacao_z, cisalhamento,
                            reflexao_plano, rotacao_quaternion, normalizar)

LUZES = ("pontual", "spot", "direcional", "ambiente")
GRUPOS_FIXOS = {"sala", "lampada", "holofote"}          # não faz sentido transformar
COR_DESTAQUE = (40, 230, 255)
TIPOS_CISALHAMENTO = ("xy", "xz", "yx", "yz", "zx", "zy")


@dataclass
class Quadro:
    """Resultado de um render: imagem, índice do objeto em cada pixel e a câmera usada
    (o Pick usa essa câmera, então ele bate com a imagem exibida)."""
    imagem: Image.Image
    ids: np.ndarray
    camera: Camera
    W: int
    H: int
    tempo: float
    sombras: bool = True


class Aplicacao:
    def __init__(self, preset="1pf"):
        self.cena = montar_cena()
        self.renderer = Renderer(self.cena)
        self._original = {o.nome: o.transformacao for o in self.cena.objetos}   # imutáveis
        self.preset_atual = preset
        self.camera = PRESETS[preset]()
        self.selecionado = None                           # nome do grupo escolhido via Pick
        self.destaque = set()                             # nomes dos objetos realçados na imagem
        self.ultimo_W = self.ultimo_H = None
        self.ultima_camera = None
        self.passeio = Passeio(self.cena.objetos)

    # -- câmera ------------------------------------------------------------
    def aplicar_preset(self, nome):
        self.preset_atual = nome
        self.camera = PRESETS[nome]() if nome in PRESETS else PRESET_PASSEIO()

    def zoom(self, fator):
        self.camera.zoom(fator)

    def orbitar(self, az=0.0, el=0.0):
        self.camera.orbitar(az, el)

    def configurar_camera(self, eye, at, up, d, janela, up_como_ponto=False) -> str:
        """[REQUISITO 2.1 / 2.2] Especifica Eye, At, Up (vetor ou ponto), d e janela (xmin..ymax)."""
        self.camera.configurar(eye=eye, at=at, up=up, d=d, janela=janela,
                               up_como_ponto=up_como_ponto)
        return self.descricao_camera()

    def descricao_camera(self) -> str:
        c = self.camera
        f = lambda v: "(" + ", ".join(f"{x:.2f}" for x in v) + ")"
        xmin, xmax, ymin, ymax = c.janela
        return (f"{c.nome} | Eye={f(c.eye)} At={f(c.at)} Up={f(c.up)} "
                f"d={c.d:.2f} jan=[{xmin:.2f},{xmax:.2f}]×[{ymin:.2f},{ymax:.2f}]")

    # -- modo passeio (walkthrough) -----------------------------------------
    def iniciar_passeio(self, forcar=False) -> bool:
        """Prepara a câmera para andar. Se ela não for perspectiva ou estiver fora da área
        de passeio (ex.: presets ortográfico/oblíquos), vai para a entrada da sala.
        Devolve True se a câmera foi reposicionada."""
        if forcar or not self.passeio.posicao_valida(self.camera):
            self.camera = PRESET_PASSEIO()
            self.preset_atual = "passeio"
            return True
        if self.preset_atual != "passeio":
            self.preset_atual = "passeio"
            self.camera.nome = "Passeio (1ª pessoa)"
        return False

    def andar(self, frente=0.0, lado=0.0, vertical=0.0, dt=0.0, passo=None) -> bool:
        return self.passeio.mover(self.camera, frente, lado, vertical, dt, passo)

    def girar_visao(self, guinada=0.0, arfagem=0.0) -> bool:
        return self.passeio.girar(self.camera, guinada, arfagem)

    # -- luzes -------------------------------------------------------------
    def luz_ligada(self, tipo):
        return self.cena.luz(tipo).ligada

    def alternar_luz(self, tipo, estado=None):
        luz = self.cena.luz(tipo)
        luz.ligada = (not luz.ligada) if estado is None else bool(estado)
        return luz.ligada

    # -- render / pick -----------------------------------------------------
    def renderizar_quadro(self, W=500, H=500, camera=None, progresso=None, bloco=None,
                          sombras=True) -> Quadro:
        """Renderiza com uma CÓPIA da câmera (seguro para rodar em outra thread enquanto a
        interface continua movendo a câmera)."""
        cam = (camera or self.camera).copia()
        t0 = time.perf_counter()
        arr = self.renderer.renderizar(cam, W, H, progresso=progresso, bloco=bloco, sombras=sombras)
        return Quadro(Image.fromarray(arr), self.renderer.ids_buffer, cam, W, H,
                      time.perf_counter() - t0, sombras)

    def renderizar(self, W=500, H=500, progresso=None) -> Image.Image:
        q = self.renderizar_quadro(W, H, progresso=progresso)
        self.ultimo_W, self.ultimo_H, self.ultima_camera = W, H, q.camera
        return q.imagem

    def pick(self, px, py, W=None, H=None, camera=None):
        """Pick: UM raio pelo pixel (px, py) da imagem W x H vista pela câmera dada
        (padrão: a do último render). Seleciona o grupo para as transformações."""
        W, H = W or self.ultimo_W, H or self.ultimo_H
        cam = camera or self.ultima_camera or self.camera
        r = self.renderer.pick(cam, px, py, W, H)
        if r is None:
            self.selecionado, self.destaque = None, set()
        elif r["grupo"] in GRUPOS_FIXOS:
            self.selecionado, self.destaque = None, {r["nome"]}
        else:
            self.selecionado = r["grupo"]
            self.destaque = {o.nome for o in self._membros(r["grupo"])}
        return r

    @staticmethod
    def formatar(r):
        return formatar_pick(r)

    def imagem_destacada(self, q: Quadro) -> Image.Image:
        """Imagem do quadro com o objeto do Pick realçado (contorno ciano + leve tinta),
        feito em 2D a partir do buffer de IDs: não precisa renderizar de novo."""
        if not self.destaque or q.ids is None:
            return q.imagem
        idx = [k for k, o in enumerate(self.cena.objetos) if o.nome in self.destaque]
        mask = np.isin(q.ids, idx)
        if not mask.any():
            return q.imagem
        p = np.pad(mask, 1)
        viz = [p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]]
        dilat = mask | viz[0] | viz[1] | viz[2] | viz[3]
        erosao = mask & viz[0] & viz[1] & viz[2] & viz[3]
        arr = np.asarray(q.imagem).astype(np.float32)
        cor = np.array(COR_DESTAQUE, np.float32)
        arr[mask] = arr[mask] * 0.78 + cor * 0.22
        arr[dilat & ~erosao] = cor
        return Image.fromarray(arr.astype(np.uint8))

    # -- transformações no grupo selecionado ------------------------------
    def _membros(self, grupo):
        return [o for o in self.cena.objetos if (o.grupo or o.nome) == grupo]

    def _pivo(self, grupo):
        """Centro da base do grupo: transformar ali mantém a peça apoiada no chão."""
        caixas = [o.bbox_mundo() for o in self._membros(grupo)]
        lo = np.min([c[0] for c in caixas], axis=0)
        hi = np.max([c[1] for c in caixas], axis=0)
        return np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])

    def _aplicar(self, N, op, grupo=None) -> str:
        """Aplica a matriz N (definida em torno da origem) no grupo, em torno do pivô:
        M' = T(p) · N · T(-p) · M. Devolve uma mensagem (inclui aviso de 1º octante)."""
        grupo = grupo or self.selecionado
        if grupo is None:
            raise ValueError("nenhum objeto selecionado (use o Pick)")
        piv = self._pivo(grupo)
        Mp = translacao(*piv) @ N @ translacao(*(-piv))
        for o in self._membros(grupo):
            o.transformacao = o.transformacao.aplicar_matriz(Mp, op)
        self.passeio.atualizar_obstaculos(self.cena.objetos)
        fora = verificar_primeiro_octante(self._membros(grupo))
        aviso = f"  AVISO: {len(fora)} peça(s) saíram do 1º octante" if fora else ""
        return f"{grupo}: {self._nome_op(op)}{aviso}"

    @staticmethod
    def _nome_op(op):
        from transformacoes import descrever_ops
        return descrever_ops([op])

    def transladar(self, dx=0.0, dy=0.0, dz=0.0):
        return self._aplicar(translacao(dx, dy, dz), ("T", (dx, dy, dz)))

    def escalar(self, sx=1.0, sy=None, sz=None):
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        if min(abs(sx), abs(sy), abs(sz)) < 1e-6:
            raise ValueError("escala nula não é inversível")
        return self._aplicar(escala(sx, sy, sz), ("S", (sx, sy, sz)))

    def rotacionar(self, eixo="y", graus=30.0):
        """Rotação em torno de um eixo X, Y ou Z que passa pelo pivô."""
        R = {"x": rotacao_x, "y": rotacao_y, "z": rotacao_z}[eixo](graus)
        return self._aplicar(R, ("R" + eixo, graus))

    def rotacionar_eixo(self, eixo=(0, 1, 0), graus=30.0):
        """[REQUISITO] Rotação em EIXO ARBITRÁRIO (quatérnio) passando pelo pivô."""
        normalizar(eixo)                                  # erro claro se o eixo for nulo
        return self._aplicar(rotacao_quaternion(eixo, graus), ("Reixo", (tuple(eixo), graus)))

    def cisalhar(self, k=0.4, tipo="xy"):
        """[REQUISITO] CISALHAMENTO. tipo 'ab' = a coordenada a desloca k vezes a b
        (ex.: 'xy': x' = x + k·y, o topo se desloca em x)."""
        if tipo not in TIPOS_CISALHAMENTO:
            raise ValueError(f"tipo de cisalhamento inválido: {tipo}")
        return self._aplicar(cisalhamento(**{tipo: k}), ("Cis", {tipo: k}))

    def espelhar(self, normal="x"):
        """[REQUISITO] ESPELHO EM PLANO ARBITRÁRIO: plano pelo pivô do grupo com normal
        QUALQUER (vetor) ou alinhada a um eixo ('x', 'y', 'z')."""
        if isinstance(normal, str):
            normal = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[normal]
        n = tuple(float(c) for c in normalizar(normal))
        grupo = self.selecionado
        piv = tuple(self._pivo(grupo)) if grupo else (0, 0, 0)
        return self._aplicar(reflexao_plano((0, 0, 0), n), ("Esp", (piv, n)))

    def resetar_cena(self):
        for o in self.cena.objetos:
            o.transformacao = self._original[o.nome]
        self.selecionado = None
        self.destaque = set()
        self.passeio.atualizar_obstaculos(self.cena.objetos)
