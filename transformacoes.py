"""
Fase 1 - Núcleo matemático e transformações (itens 1.2 e 1.4)

Convenções
----------
* Coordenadas homogêneas, matrizes 4x4, vetores-coluna:  p' = M @ p
* Sistema destro, Y para cima. O chão é o plano y = 0.
* Ângulos em GRAUS nas funções públicas.
* Ponto  -> (x, y, z, 1)      Vetor/direção -> (x, y, z, 0)

Para Ray Casting a classe `Transformacao` guarda M e M^-1: em vez de
transformar a primitiva, leva-se o RAIO para o espaço local do objeto
(`raio_para_local`), intersecta-se na primitiva canônica e traz-se
ponto e normal de volta (`ponto`, `normal`).
"""
from __future__ import annotations

import numpy as np

EPS = 1e-9


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def normalizar(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    if n < EPS:
        raise ValueError("vetor nulo não pode ser normalizado")
    return v / n


def ponto(x, y, z) -> np.ndarray:
    return np.array([x, y, z, 1.0])


def vetor(x, y, z) -> np.ndarray:
    return np.array([x, y, z, 0.0])


def _rad(graus: float) -> float:
    return np.radians(graus)


# --------------------------------------------------------------------------
# 1.4.1  Translação e escala
# --------------------------------------------------------------------------
def translacao(tx, ty, tz) -> np.ndarray:
    M = np.eye(4)
    M[:3, 3] = [tx, ty, tz]
    return M


def escala(sx, sy, sz) -> np.ndarray:
    return np.diag([sx, sy, sz, 1.0])


# --------------------------------------------------------------------------
# 1.4.2  Rotações nos eixos X, Y, Z
# --------------------------------------------------------------------------
def rotacao_x(graus) -> np.ndarray:
    c, s = np.cos(_rad(graus)), np.sin(_rad(graus))
    M = np.eye(4)
    M[1, 1], M[1, 2] = c, -s
    M[2, 1], M[2, 2] = s, c
    return M


def rotacao_y(graus) -> np.ndarray:
    c, s = np.cos(_rad(graus)), np.sin(_rad(graus))
    M = np.eye(4)
    M[0, 0], M[0, 2] = c, s
    M[2, 0], M[2, 2] = -s, c
    return M


def rotacao_z(graus) -> np.ndarray:
    c, s = np.cos(_rad(graus)), np.sin(_rad(graus))
    M = np.eye(4)
    M[0, 0], M[0, 1] = c, -s
    M[1, 0], M[1, 1] = s, c
    return M


# ==========================================================================
# [REQUISITO] ROTAÇÃO EM EIXO ARBITRÁRIO (1.4.2) - Rodrigues e Quatérnios
#   Eixo k qualquer (normalizado) passando por `pivo`:  M = T(p) · R(k, θ) · T(-p)
#   Usada na cena em: Pokébola inclinada (cena_museu.vitrine_pokebola) e corpo do
#   holofote alinhado ao spot (cena_museu.holofote_fisico); na GUI em
#   app.Aplicacao.rotacionar_eixo.
# ==========================================================================
def _em_torno_do_pivo(R3: np.ndarray, pivo) -> np.ndarray:
    """T(p) · R · T(-p): gira em torno de um eixo que passa por `pivo`."""
    p = np.asarray(pivo, dtype=float)
    R = np.eye(4)
    R[:3, :3] = R3
    return translacao(*p) @ R @ translacao(*(-p))


def rotacao_rodrigues(eixo, graus, pivo=(0, 0, 0)) -> np.ndarray:
    """R = I cosθ + sinθ [k]x + (1-cosθ) k kᵀ"""
    k = normalizar(eixo)
    a = _rad(graus)
    K = np.array([[0, -k[2], k[1]],
                  [k[2], 0, -k[0]],
                  [-k[1], k[0], 0]])
    R3 = np.cos(a) * np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * np.outer(k, k)
    return _em_torno_do_pivo(R3, pivo)


def quat_eixo_angulo(eixo, graus) -> np.ndarray:
    """Quatérnio unitário q = (w, x, y, z)."""
    k = normalizar(eixo)
    h = _rad(graus) / 2
    return np.array([np.cos(h), *(k * np.sin(h))])


def quat_mul(a, b) -> np.ndarray:
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    ])


def quat_para_matriz3(q) -> np.ndarray:
    w, x, y, z = normalizar(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w),     2 * (x * z + y * w)],
        [2 * (x * y + z * w),     1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w),     2 * (y * z + x * w),     1 - 2 * (x * x + y * y)],
    ])


def rotacao_quaternion(eixo, graus, pivo=(0, 0, 0)) -> np.ndarray:
    return _em_torno_do_pivo(quat_para_matriz3(quat_eixo_angulo(eixo, graus)), pivo)


# ==========================================================================
# [REQUISITO] CISALHAMENTO (bônus 1.4.4)
#   x' = x + xy*y + xz*z ;  y' = y + yx*x + yz*z ;  z' = z + zx*x + zy*y
#   Usado na cena em: plinto inclinado (cena_museu.plinto_inclinado) e nos 3
#   segmentos da cauda em forma de raio do Pikachu (cena_museu.estatua_pikachu);
#   na GUI em app.Aplicacao.cisalhar.
# ==========================================================================
def cisalhamento(xy=0.0, xz=0.0, yx=0.0, yz=0.0, zx=0.0, zy=0.0) -> np.ndarray:
    M = np.eye(4)
    M[0, 1], M[0, 2] = xy, xz
    M[1, 0], M[1, 2] = yx, yz
    M[2, 0], M[2, 1] = zx, zy
    return M


# ==========================================================================
# [REQUISITO] ESPELHO EM PLANO ARBITRÁRIO (bônus 1.4.5) - Householder + translação
#   Plano dado por um ponto p0 e uma normal n QUALQUER (não precisa ser eixo):
#   H = I - 2 n nᵀ ;  M = T(p0) · H · T(-p0)      (det = -1: inverte a orientação)
#   Usado na cena em: estátua B = espelho da estátua A num plano vertical OBLÍQUO
#   (cena_museu.PLANO_ESPELHO); na GUI em app.Aplicacao.espelhar (normal livre).
# ==========================================================================
def reflexao_plano(ponto_no_plano, normal) -> np.ndarray:
    n = normalizar(normal)
    H = np.eye(4)
    H[:3, :3] = np.eye(3) - 2.0 * np.outer(n, n)
    p0 = np.asarray(ponto_no_plano, dtype=float)
    return translacao(*p0) @ H @ translacao(*(-p0))


# --------------------------------------------------------------------------
# Classe de transformação composta (M e M^-1) com histórico das operações
# --------------------------------------------------------------------------
def _fmt(v):
    v = np.atleast_1d(np.asarray(v, float))
    txt = ",".join(f"{x:.3g}" for x in v)
    return f"({txt})" if len(v) > 1 else txt


NOMES_OPERACOES = {
    "T": "Translação", "S": "Escala", "Rx": "Rotação X", "Ry": "Rotação Y", "Rz": "Rotação Z",
    "Reixo": "Rotação em eixo arbitrário", "Cis": "Cisalhamento",
    "Esp": "Espelho em plano arbitrário", "M": "Matriz",
}


def descrever_ops(ops) -> str:
    """Texto curto das operações, na ordem de aplicação (translações seguidas são somadas)."""
    partes, acum = [], None
    for tipo, par in list(ops) + [(None, None)]:
        if tipo == "T":
            acum = np.asarray(par, float) if acum is None else acum + np.asarray(par, float)
            continue
        if acum is not None:
            partes.append(f"T{_fmt(acum)}")
            acum = None
        if tipo is None:
            break
        if tipo == "S":
            partes.append(f"S{_fmt(par)}")
        elif tipo in ("Rx", "Ry", "Rz"):
            partes.append(f"{tipo}({par:.3g}°)")
        elif tipo == "Reixo":
            eixo, graus = par
            partes.append(f"RotEixo(k={_fmt(normalizar(eixo))}, {graus:.3g}°)")
        elif tipo == "Cis":
            partes.append("Cis(" + ", ".join(f"{k}={v:.3g}" for k, v in par.items() if v) + ")")
        elif tipo == "Esp":
            p0, n = par
            partes.append(f"Espelho(p0={_fmt(p0)}, n={_fmt(normalizar(n))})")
        else:
            partes.append(str(tipo))
    return " → ".join(partes)


class Transformacao:
    """
    Imutável: cada operação devolve uma nova Transformacao.
    As operações encadeadas são aplicadas NA ORDEM em que são escritas:

        Transformacao().escalar(2,1,1).rotacionar_y(30).transladar(5,0,5)
        # escala primeiro, depois gira, por fim translada  (M = T·R·S)

    `ops` guarda o histórico [(tipo, parâmetros), ...] só para exibição (Pick,
    checklist); a matemática usa apenas M e M^-1.
    """
    __slots__ = ("M", "Minv", "ops")

    def __init__(self, M=None, ops=()):
        self.M = np.eye(4) if M is None else np.array(M, dtype=float)
        self.Minv = np.linalg.inv(self.M)
        self.ops = tuple(ops)

    # -- construção encadeada ------------------------------------------------
    def _depois(self, N: np.ndarray, op) -> "Transformacao":
        return Transformacao(N @ self.M, self.ops + (op,))

    def transladar(self, tx, ty, tz):
        return self._depois(translacao(tx, ty, tz), ("T", (tx, ty, tz)))

    def escalar(self, sx, sy, sz):
        return self._depois(escala(sx, sy, sz), ("S", (sx, sy, sz)))

    def rotacionar_x(self, graus):
        return self._depois(rotacao_x(graus), ("Rx", graus))

    def rotacionar_y(self, graus):
        return self._depois(rotacao_y(graus), ("Ry", graus))

    def rotacionar_z(self, graus):
        return self._depois(rotacao_z(graus), ("Rz", graus))

    def rotacionar_eixo(self, eixo, graus, pivo=(0, 0, 0)):
        """[REQUISITO] rotação em eixo arbitrário (quatérnio)."""
        return self._depois(rotacao_quaternion(eixo, graus, pivo), ("Reixo", (tuple(eixo), graus)))

    def cisalhar(self, **kw):
        """[REQUISITO] cisalhamento."""
        return self._depois(cisalhamento(**kw), ("Cis", dict(kw)))

    def espelhar(self, ponto_no_plano, normal):
        """[REQUISITO] espelho em plano arbitrário (Householder)."""
        return self._depois(reflexao_plano(ponto_no_plano, normal),
                            ("Esp", (tuple(ponto_no_plano), tuple(normal))))

    def aplicar_matriz(self, N, op=("M", None)) -> "Transformacao":
        """Aplica uma matriz 4x4 qualquer depois desta (registrando `op`)."""
        return self._depois(np.asarray(N, float), op)

    def depois(self, outra: "Transformacao") -> "Transformacao":
        """Aplica `outra` depois desta (útil para posicionar grupos)."""
        return Transformacao(outra.M @ self.M, self.ops + outra.ops)

    def tipos(self) -> set:
        return {t for t, _ in self.ops}

    def descricao(self) -> str:
        return descrever_ops(self.ops)
    # -- aplicação -----------------------------------------------------------
    def ponto(self, p) -> np.ndarray:
        p = np.asarray(p, dtype=float)
        return (self.M @ np.append(p[:3], 1.0))[:3]

    def vetor(self, v) -> np.ndarray:
        v = np.asarray(v, dtype=float)
        return (self.M @ np.append(v[:3], 0.0))[:3]

    def normal(self, n_local) -> np.ndarray:
        """N_mundo = (M^-1)ᵀ N_local  (correto mesmo com escala não uniforme)."""
        return normalizar(self.Minv[:3, :3].T @ np.asarray(n_local, dtype=float)[:3])

    def raio_para_local(self, origem, direcao):
        """
        Leva o raio para o espaço canônico do objeto.
        A direção NÃO é normalizada: assim o parâmetro t é o mesmo nos dois
        espaços e o ponto de impacto é simplesmente O + t·D no mundo.
        """
        O = (self.Minv @ np.append(np.asarray(origem, float)[:3], 1.0))[:3]
        D = (self.Minv @ np.append(np.asarray(direcao, float)[:3], 0.0))[:3]
        return O, D

    # -- propriedades --------------------------------------------------------
    @property
    def determinante(self) -> float:
        return float(np.linalg.det(self.M[:3, :3]))

    @property
    def inverte_orientacao(self) -> bool:
        """True com espelho (det<0): a ordem horária/anti-horária dos
        triângulos se inverte, importante ao calcular normais de malhas."""
        return self.determinante < 0

    def __repr__(self):
        return f"Transformacao(\n{np.array2string(self.M, precision=4, suppress_small=True)})"
