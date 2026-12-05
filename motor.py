"""
Fases 3 e 5 - Motor de Ray Casting: interseção com a cena, Phong, sombras, Pick.

Pipeline (tudo vetorizado em NumPy, em blocos):
  1. câmera -> raios (O, D) de todos os pixels
  2. aceleração por BVH (hierarquia de caixas alinhadas aos eixos): um lote de raios só
     desce num nó se atravessar a caixa dele, e só os raios que chegam a uma folha são
     testados contra os objetos dela. As cascas da sala (piso, teto, paredes) são
     testadas à parte, porque as caixas delas englobam a sala inteira.
  3. no objeto: o raio vai ao espaço local (M^-1) e é intersectado na primitiva
     canônica; t é o mesmo nos dois espaços (D não é renormalizado)
  4. impacto mais próximo -> P, normal (M^-1)ᵀ N_local, uv, textura (+ mapa especular)
  5. Phong por luz; para cada luz um SHADOW RAY de P+εN até a luz
     (pontual/spot: t_max = distância; direcional: t_max = ∞), também pela BVH
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from primitivas import criar_primitiva, T_MIN
from materiais import MATERIAIS
from transformacoes import descrever_ops

INF = np.inf
EPS_SOMBRA = 1e-3
BLOCO = 40000                 # raios por lote ao intersectar UM objeto
BLOCO_PIXELS = 160000         # pixels por lote do render (menor = cancelamento mais rápido)
FUNDO_TOPO = np.array([0.020, 0.025, 0.050])
FUNDO_BASE = np.array([0.060, 0.070, 0.120])


class RenderCancelado(Exception):
    """O callback de progresso devolveu False (a interface pediu para cancelar)."""


@dataclass
class Cena:
    objetos: list
    luzes: list                                   # Ambiente, Pontual, Spot, Direcional
    texturas: dict = field(default_factory=dict)
    materiais: dict = field(default_factory=lambda: dict(MATERIAIS))

    def luz(self, tipo):
        return next((l for l in self.luzes if l.tipo == tipo), None)


class _Info:
    """Dados pré-calculados de um objeto para um render."""
    __slots__ = ("obj", "prim", "A", "b", "AT", "lo", "hi", "mat", "tex", "dupla", "sombra")


class _No:
    """Nó da BVH: caixa (lo, hi) e dois filhos, ou uma folha com índices de objetos."""
    __slots__ = ("lo", "hi", "filhos", "itens")


class _Preparo(list):
    """Lista de _Info (uma por objeto, na ordem da cena) + estruturas de aceleração."""
    planos: list                 # testados sempre (cascas da sala)
    bvh: object                  # todos os demais objetos
    bvh_sombra: object           # só os que projetam sombra


def _inverso(D):
    """1/D por componente (D=0 vira 1e30: o teste slab continua válido)."""
    return 1.0 / np.where(D == 0.0, 1e-30, D)


def _caixa_raios(lo, hi, O3, I3, tmax):
    """Teste slab vetorizado. O3, I3: (3, n) = origem e 1/D por componente."""
    with np.errstate(all="ignore"):
        t1 = (lo[0] - O3[0]) * I3[0]
        t2 = (hi[0] - O3[0]) * I3[0]
        tn, tf = np.minimum(t1, t2), np.maximum(t1, t2)
        for e in (1, 2):
            t1 = (lo[e] - O3[e]) * I3[e]
            t2 = (hi[e] - O3[e]) * I3[e]
            np.maximum(tn, np.minimum(t1, t2), out=tn)
            np.minimum(tf, np.maximum(t1, t2), out=tf)
    return (tf >= np.maximum(tn, 0.0)) & (tn <= tmax)


def _construir_bvh(infos, ids, folha=2):
    """BVH por divisão na mediana do eixo mais longo dos centros das caixas."""
    if not ids:
        return None
    no = _No()
    no.lo = np.min([infos[i].lo for i in ids], axis=0)
    no.hi = np.max([infos[i].hi for i in ids], axis=0)
    if len(ids) <= folha:
        no.itens, no.filhos = tuple(ids), ()
        return no
    centros = np.array([(infos[i].lo + infos[i].hi) / 2 for i in ids])
    eixo = int(np.argmax(centros.max(0) - centros.min(0)))
    ordem = [ids[j] for j in np.argsort(centros[:, eixo], kind="stable")]
    meio = len(ordem) // 2
    no.itens = ()
    no.filhos = (_construir_bvh(infos, ordem[:meio], folha), _construir_bvh(infos, ordem[meio:], folha))
    return no


def _percorrer(raiz, O3, I3, idx, tmax_de, visita, filtro=None):
    """Desce a BVH com o lote `idx` de raios; chama visita(k, idx_que_chegou) nas folhas."""
    pilha = [(raiz, idx)]
    while pilha:
        no, idx = pilha.pop()
        if filtro is not None:
            idx = filtro(idx)
        if len(idx) == 0:
            continue
        idx = idx[_caixa_raios(no.lo, no.hi, O3[:, idx], I3[:, idx], tmax_de(idx))]
        if len(idx) == 0:
            continue
        if no.itens:
            for k in no.itens:
                visita(k, idx)
        else:
            pilha.append((no.filhos[1], idx))
            pilha.append((no.filhos[0], idx))


class Renderer:
    def __init__(self, cena: Cena, usar_bvh: bool = True):
        self.cena = cena
        self.usar_bvh = usar_bvh          # False = força bruta (usado nos testes de regressão)
        self._prims = {}
        self.ids_buffer = None            # (H, W) índice do objeto visto em cada pixel (-1 = fundo)

    # ------------------------------------------------------------------
    def _preparar(self) -> _Preparo:
        infos = _Preparo()
        for o in self.cena.objetos:
            i = _Info()
            i.obj = o
            chave = ("malha", id(o.malha)) if o.tipo == "malha" else o.tipo
            if chave not in self._prims:
                self._prims[chave] = criar_primitiva(o.tipo, o.malha)
            i.prim = self._prims[chave]
            Minv = o.transformacao.Minv
            i.A, i.b = Minv[:3, :3], Minv[:3, 3]
            i.AT = i.A.T
            lo, hi = o.bbox_mundo()
            i.lo, i.hi = lo - 1e-4, hi + 1e-4
            i.mat = self.cena.materiais[o.material]
            i.tex = self.cena.texturas.get(o.textura) if o.textura else None
            i.dupla = o.dupla_face
            i.sombra = o.projeta_sombra
            infos.append(i)
        if self.usar_bvh:
            infos.planos = [k for k, i in enumerate(infos) if not i.dupla]
            resto = [k for k, i in enumerate(infos) if i.dupla]
        else:
            infos.planos, resto = list(range(len(infos))), []
        infos.bvh = _construir_bvh(infos, resto)
        infos.bvh_sombra = _construir_bvh(infos, [k for k in resto if infos[k].sombra])
        return infos

    # ------------------------------------------------------------------
    @staticmethod
    def _mascara_caixa(info, O, D, tmax):
        return _caixa_raios(info.lo, info.hi, O.T, _inverso(D).T, tmax)

    def _t_objeto(self, info, O, D, tmax=INF):
        """Menor t > T_MIN do raio contra o objeto (inf se errar ou passar de tmax)."""
        n = len(O)
        t_out = np.full(n, INF)
        parte_out = np.full(n, -1)
        tmax = np.broadcast_to(np.asarray(tmax, float), (n,))
        idx = np.nonzero(self._mascara_caixa(info, O, D, tmax))[0]
        for ini in range(0, len(idx), BLOCO):
            sel = idx[ini:ini + BLOCO]
            Ol = O[sel] @ info.AT + info.b          # M^-1 · O
            Dl = D[sel] @ info.AT                   # M^-1 · D   (sem normalizar)
            t, parte = info.prim.intersecta(Ol, Dl)
            if not info.dupla:                      # casca da sala: só face voltada ao raio
                ok = np.isfinite(t)
                if ok.any():
                    P = Ol[ok] + t[ok, None] * Dl[ok]
                    Nl, _ = info.prim.normal_uv(P, parte[ok])
                    frente = np.einsum("ij,ij->i", Nl, Dl[ok]) < 0
                    tt = t[ok]
                    tt[~frente] = INF
                    t[ok] = tt
            t = np.where(t <= tmax[sel], t, INF)
            t_out[sel] = t
            parte_out[sel] = np.where(np.isfinite(t), parte, -1)
        return t_out, parte_out

    # ------------------------------------------------------------------
    def _primeiro_impacto(self, infos, O, D):
        n = len(O)
        melhor_t = np.full(n, INF)
        melhor_i = np.full(n, -1)
        melhor_p = np.full(n, -1)

        def visita(k, idx):
            t, parte = self._t_objeto(infos[k], O[idx], D[idx], melhor_t[idx])
            m = t < melhor_t[idx]
            if m.any():
                s = idx[m]
                melhor_t[s], melhor_i[s], melhor_p[s] = t[m], k, parte[m]

        todos = np.arange(n)
        for k in infos.planos:
            visita(k, todos)
        if infos.bvh is not None:
            _percorrer(infos.bvh, O.T.copy(), _inverso(D).T.copy(), todos,
                       lambda idx: melhor_t[idx], visita)
        return melhor_t, melhor_i, melhor_p

    def _ocluido(self, infos, P, L, dist):
        """Shadow ray: True onde algum objeto (que projeta sombra) bloqueia antes da luz."""
        n = len(P)
        bloq = np.zeros(n, bool)
        lim = np.asarray(dist, float) - 1e-4

        def livres(idx):
            return idx[~bloq[idx]]

        def visita(k, idx):
            info = infos[k]
            if not info.sombra:
                return
            idx = livres(idx)
            if len(idx):
                t, _ = self._t_objeto(info, P[idx], L[idx], lim[idx])
                bloq[idx[np.isfinite(t)]] = True

        todos = np.arange(n)
        for k in infos.planos:
            visita(k, todos)
        if infos.bvh_sombra is not None:
            _percorrer(infos.bvh_sombra, P.T.copy(), _inverso(L).T.copy(), todos,
                       lambda idx: lim[idx], visita, filtro=livres)
        return bloq

    # ------------------------------------------------------------------
    def _geometria(self, infos, O, D, t, ids, partes):
        """P, N (voltada ao observador), uv, albedo e fator especular (mapa) dos impactos."""
        n = len(O)
        P = O + t[:, None] * D
        N = np.zeros((n, 3))
        albedo = np.zeros((n, 3))
        k_esp = np.ones(n)
        for k in np.unique(ids):
            m = ids == k
            info = infos[k]
            Pl = P[m] @ info.AT + info.b
            Nl, uv = info.prim.normal_uv(Pl, partes[m])
            Nw = Nl @ info.A                          # (M^-1)ᵀ · N_local
            Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-12)
            N[m] = Nw
            cor = np.asarray(info.mat.cor)[None, :]
            if info.tex is not None:
                albedo[m] = cor * info.tex.amostrar(uv)
                if info.tex.esp is not None:
                    k_esp[m] = info.tex.amostrar_especular(uv)
            else:
                albedo[m] = cor
        vira = np.einsum("ij,ij->i", N, D) > 0
        N[vira] *= -1
        return P, N, albedo, k_esp

    def _sombrear(self, infos, O, D, t, ids, partes, sombras=True):
        P, N, albedo, k_esp = self._geometria(infos, O, D, t, ids, partes)
        V = -D
        mats = np.array([[i.mat.ka, i.mat.kd, i.mat.ks, i.mat.m, i.mat.emissao] for i in infos])[ids]
        esp = np.array([i.mat.cor_espec for i in infos])[ids]
        ka, kd, ks, m, em = mats.T
        ks = ks * k_esp                                       # mapa especular (ex.: rejunte fosco)
        cor = np.zeros_like(P)
        for luz in self.cena.luzes:
            if not luz.ligada:
                continue
            if luz.tipo == "ambiente":
                cor += (ka[:, None] * luz.cor[None, :]) * albedo
                continue
            L, fator, dist = luz.amostra(P)
            ndl = np.einsum("ij,ij->i", N, L)
            ativo = (ndl > 0) & (fator > 1e-6)
            if not ativo.any():
                continue
            a = np.nonzero(ativo)[0]
            if sombras:                                        # sombra: sem difuso nem especular
                a = a[~self._ocluido(infos, P[a] + EPS_SOMBRA * N[a], L[a], dist[a])]
            if len(a) == 0:
                continue
            R = 2.0 * ndl[a, None] * N[a] - L[a]
            rv = np.clip(np.einsum("ij,ij->i", R, V[a]), 0, None)
            I = luz.cor[None, :] * fator[a, None]
            dif = (kd[a] * ndl[a])[:, None] * albedo[a]
            spec = (ks[a] * rv ** m[a])[:, None] * esp[a]
            cor[a] += I * (dif + spec)
        cor += em[:, None] * albedo
        return cor

    # ------------------------------------------------------------------
    @staticmethod
    def _ceu(dy):
        t = np.clip(dy * 1.6, 0, 1)[:, None]
        return np.array([0.70, 0.82, 1.00]) * (1 - t) + np.array([0.30, 0.52, 0.92]) * t

    @staticmethod
    def _fundo(n_linhas, W):
        t = np.linspace(0, 1, n_linhas)[:, None, None]
        return np.broadcast_to(FUNDO_TOPO * (1 - t) + FUNDO_BASE * t, (n_linhas, W, 3)).copy()

    def renderizar(self, camera, W=500, H=500, gamma=2.2, progresso=None, bloco=None,
                   sombras=True) -> np.ndarray:
        """Devolve imagem uint8 (H, W, 3) e guarda em self.ids_buffer o objeto de cada pixel.
        `progresso(fração)` é chamado a cada lote; se devolver False o render é cancelado.
        sombras=False pula os shadow rays (só para o preview em movimento)."""
        infos = self._preparar()
        O, D = camera.raios(W, H)
        img = self._fundo(H, W).reshape(-1, 3)
        ceu = D[:, 1] > 0.0                       # raio que sobe e escapa: vê o céu (claraboia)
        img[ceu] = self._ceu(D[ceu, 1])
        ids_img = np.full(len(O), -1)
        total = len(O)
        bloco = bloco or BLOCO_PIXELS
        for ini in range(0, total, bloco):
            fim = min(total, ini + bloco)
            o, d = O[ini:fim], D[ini:fim]
            t, ids, partes = self._primeiro_impacto(infos, o, d)
            hit = ids >= 0
            ids_img[ini:fim] = ids
            if hit.any():
                img[ini:fim][hit] = self._sombrear(infos, o[hit], d[hit], t[hit], ids[hit], partes[hit], sombras)
            if progresso is not None and progresso(fim / total) is False:
                raise RenderCancelado()
        self.ids_buffer = ids_img.reshape(H, W)
        img = np.clip(img.reshape(H, W, 3), 0, 1) ** (1.0 / gamma)
        return (img * 255 + 0.5).astype(np.uint8)

    # ------------------------------------------------------------------
    def pick(self, camera, px, py, W, H):
        """5.1 - UM raio pelo pixel (px,py). Devolve dict ou None se atingir o fundo."""
        infos = self._preparar()
        O, D = camera.raio_pixel(px, py, W, H)
        t, ids, partes = self._primeiro_impacto(infos, O, D)
        if ids[0] < 0:
            return None
        P, N, _, _ = self._geometria(infos, O, D, t, ids, partes)
        info = infos[ids[0]]
        o = info.obj
        _, uv = info.prim.normal_uv((P @ info.AT + info.b), partes)
        return {
            "nome": o.nome,
            "indice": int(ids[0]),
            "grupo": o.grupo or o.nome,
            "tipo": o.tipo,
            "material": o.material,
            "textura": o.textura,
            "ponto": P[0],
            "normal": N[0],
            "distancia": float(t[0] * np.linalg.norm(D[0])),
            "uv": uv[0],
            "pixel": (int(round(px)), int(round(py))),
            "resolucao": (int(W), int(H)),
            "historico": descrever_ops(o.transformacao.ops),
            "espelhado": o.transformacao.inverte_orientacao,
        }


def formatar_pick(r) -> str:
    if r is None:
        return "Pick: nenhum objeto neste pixel (fundo)."
    x, y, z = r["ponto"]
    nx, ny, nz = r["normal"]
    W, H = r.get("resolucao", ("?", "?"))
    esp = "   [det(M) < 0: espelhado]" if r.get("espelhado") else ""
    return (f"Pick pixel {r['pixel']} da imagem {W}x{H}\n"
            f"  objeto    : {r['nome']}   (grupo: {r['grupo']})\n"
            f"  primitiva : {r['tipo']}\n"
            f"  material  : {r['material']}   textura: {r['textura'] or '-'}\n"
            f"  impacto   : ({x:.3f}, {y:.3f}, {z:.3f})   distância {r['distancia']:.3f}\n"
            f"  normal    : ({nx:.3f}, {ny:.3f}, {nz:.3f})   uv=({r['uv'][0]:.3f}, {r['uv'][1]:.3f})\n"
            f"  transformações (ordem): {r.get('historico') or '-'}{esp}")
