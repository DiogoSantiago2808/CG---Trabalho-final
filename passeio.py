"""
Modo passeio (walkthrough) em 1ª pessoa, sem dependência de interface gráfica.

Controles (mapeados em gui_tk.py):
    W / S        andar para frente / para trás no plano horizontal (XZ)
    A / D        andar de lado (strafe) para a esquerda / direita
    Q / E        subir / descer a altura da câmera
    ← / →        girar a visão (At gira AO REDOR do Eye)   |  ↑ / ↓ olhar para cima / baixo
    arrastar     o mesmo que as setas, com o mouse

Colisão simples (a câmera é tratada como uma esfera de raio RAIO):
  * paredes, piso e teto: o Eye é limitado à caixa interna da sala (com folga RAIO).
    O lado z = 1 da sala é aberto (é o "quarto lado" da maquete): dá para recuar
    até RECUO_MAX metros para fora e ver a sala inteira, mas sempre dentro da faixa
    x da sala, então só se entra nela pela abertura;
  * objetos (estátuas, pedestal, colunas, plinto): caixa envolvente de cada um,
    alargada de RAIO. O movimento é resolvido eixo a eixo, então a câmera "desliza"
    ao longo do obstáculo em vez de parar de vez.
"""
from __future__ import annotations

import numpy as np

from cena_museu import LARGURA, ALTURA, PROFUNDIDADE, X0, Y0, Z0

GRUPOS_SEM_COLISAO = {"sala", "lampada", "holofote"}


class Passeio:
    VELOCIDADE = 2.2           # m/s  (W/S, A/D)
    VEL_VERTICAL = 1.4         # m/s  (Q/E)
    VEL_GIRO = 80.0            # graus/s (setas)
    RAIO = 0.30                # "corpo" da câmera
    ALTURA_MIN = 0.35          # olho no mínimo 35 cm acima do piso
    FOLGA_TETO = 0.25
    RECUO_MAX = 6.0            # quanto se pode sair pelo lado aberto da sala (m)
    SUBPASSO = 0.10            # movimentos maiores são divididos (não "pula" obstáculos)

    def __init__(self, objetos=()):
        self.obstaculos = []
        self.atualizar_obstaculos(objetos)

    # -- limites e obstáculos --------------------------------------------------
    def limites(self):
        """(lo, hi) permitidos para o Eye no mundo."""
        r = self.RAIO
        lo = np.array([X0 + r, Y0 + self.ALTURA_MIN, Z0 - self.RECUO_MAX])
        hi = np.array([X0 + LARGURA - r, Y0 + ALTURA - self.FOLGA_TETO, Z0 + PROFUNDIDADE - r])
        return lo, hi

    def atualizar_obstaculos(self, objetos):
        """Caixas (alargadas de RAIO) dos objetos que bloqueiam a câmera."""
        r = np.array([self.RAIO, 0.10, self.RAIO])
        caixas = []
        for o in objetos:
            if (o.grupo or o.nome) in GRUPOS_SEM_COLISAO:
                continue
            lo, hi = o.bbox_mundo()
            caixas.append((lo - r, hi + r))
        self.obstaculos = caixas

    def dentro_dos_limites(self, p, folga=1e-6):
        lo, hi = self.limites()
        return bool(np.all(p >= lo - folga) and np.all(p <= hi + folga))

    def _dentro(self, p, caixa):
        lo, hi = caixa
        return bool(np.all(p > lo) and np.all(p < hi))

    def colide(self, novo, atual=None):
        """True se `novo` entra numa caixa em que `atual` ainda não estava (se a câmera
        já começou dentro de um obstáculo, ela pode sair dele)."""
        for c in self.obstaculos:
            if self._dentro(novo, c) and (atual is None or not self._dentro(atual, c)):
                return True
        return False

    # -- movimento -------------------------------------------------------------
    def mover(self, camera, frente=0.0, lado=0.0, vertical=0.0, dt=0.0, passo=None) -> bool:
        """Move a câmera. frente/lado/vertical em {-1, 0, 1} (ou intermediários); dt em s.
        `passo` (m) substitui VELOCIDADE*dt. Devolve True se a câmera se moveu."""
        f, d = camera.direcoes_horizontais()
        passo_h = self.VELOCIDADE * dt if passo is None else passo
        passo_v = self.VEL_VERTICAL * dt if passo is None else passo
        delta = passo_h * (frente * f + lado * d) + passo_v * vertical * np.array([0.0, 1.0, 0.0])
        if not np.any(delta):
            return False
        lo, hi = self.limites()
        atual = camera.eye.copy()
        pos = atual.copy()
        n = max(1, int(np.ceil(np.linalg.norm(delta) / self.SUBPASSO)))   # evita atravessar obstáculos
        for _ in range(n):
            for eixo in (0, 2, 1):                      # resolve eixo a eixo: desliza na parede
                cand = pos.copy()
                cand[eixo] = np.clip(cand[eixo] + delta[eixo] / n, lo[eixo], hi[eixo])
                if not self.colide(cand, pos):
                    pos = cand
        if np.allclose(pos, atual):
            return False
        camera.transladar(pos - atual)
        return True

    def girar(self, camera, guinada=0.0, arfagem=0.0) -> bool:
        """Gira a visão (graus): At ao redor do Eye. guinada > 0 = direita, arfagem > 0 = cima."""
        if not guinada and not arfagem:
            return False
        camera.girar(guinada, arfagem)
        return True

    def posicao_valida(self, camera) -> bool:
        """Câmera em perspectiva, dentro da área de passeio e fora dos obstáculos."""
        return (camera.modo == "perspectiva" and self.dentro_dos_limites(camera.eye)
                and not self.colide(camera.eye))
