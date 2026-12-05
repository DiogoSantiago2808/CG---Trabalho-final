"""
Fase 3 (itens 1.5.x) - Fontes de luz.

Todas devolvem, para pontos P (N,3):
    L     (N,3)  vetor unitário de P em direção à luz
    fator (N,)   atenuação (distância / ângulo); 0 = não ilumina
    dist  (N,)   distância até a luz (inf para a direcional) -> comprimento do shadow ray
"""
from __future__ import annotations

import numpy as np

from transformacoes import normalizar


class Ambiente:
    """Luz ambiente (1.5.4): termo Ka·Ia, sem direção e sem sombra."""
    tipo = "ambiente"

    def __init__(self, cor=(1, 1, 1), intensidade=1.0):
        self.cor = np.asarray(cor, float) * intensidade
        self.ligada = True


class Pontual:
    """Luz pontual (1.5.1) com atenuação 1 / (c0 + c1·d + c2·d²)."""
    tipo = "pontual"

    def __init__(self, posicao, cor=(1, 1, 1), intensidade=1.0, atenuacao=(1.0, 0.0, 0.0)):
        self.pos = np.asarray(posicao, float)
        self.cor = np.asarray(cor, float) * intensidade
        self.atenuacao = atenuacao
        self.ligada = True

    def _dist_L(self, P):
        v = self.pos[None, :] - P
        d = np.linalg.norm(v, axis=1)
        return v / np.maximum(d, 1e-12)[:, None], d

    def amostra(self, P):
        L, d = self._dist_L(P)
        c0, c1, c2 = self.atenuacao
        return L, 1.0 / (c0 + c1 * d + c2 * d * d), d


class Spot(Pontual):
    """Holofote (1.5.2): cone de abertura θ e decaimento cos^e(α)."""
    tipo = "spot"

    def __init__(self, posicao, alvo, abertura_graus=20.0, expoente=10.0, **kw):
        super().__init__(posicao, **kw)
        self.direcao = normalizar(np.asarray(alvo, float) - self.pos)
        self.abertura = abertura_graus
        self.expoente = expoente

    def amostra(self, P):
        L, fat, d = super().amostra(P)
        cos_a = np.einsum("ij,j->i", -L, self.direcao)           # α: eixo do spot x raio luz->P
        dentro = cos_a >= np.cos(np.radians(self.abertura))
        ang = np.where(dentro, np.clip(cos_a, 0, 1) ** self.expoente, 0.0)
        return L, fat * ang, d


class Direcional:
    """Luz direcional / solar (1.5.3): L constante, sem atenuação."""
    tipo = "direcional"

    def __init__(self, direcao_propagacao, cor=(1, 1, 1), intensidade=1.0):
        self.direcao = normalizar(direcao_propagacao)            # sentido em que a luz VIAJA
        self.cor = np.asarray(cor, float) * intensidade
        self.ligada = True

    def amostra(self, P):
        n = len(P)
        L = np.tile(-self.direcao, (n, 1))
        return L, np.ones(n), np.full(n, np.inf)
