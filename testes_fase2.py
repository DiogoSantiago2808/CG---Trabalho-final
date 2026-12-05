"""Testes da Fase 2 (primitivas, materiais, texturas).  python testes_fase2.py"""
import numpy as np

from primitivas import Esfera, Cilindro, Cone, MalhaTriangulos
from materiais import MATERIAIS, Textura, gerar_texturas
from cena_museu import quad_unitario, cubo_unitario

arr = lambda *v: np.array([v], float)
close = lambda a, b, tol=1e-9: np.allclose(a, b, atol=tol)


def teste_esfera():
    e = Esfera()
    t, _ = e.intersecta(arr(0, 0, -5), arr(0, 0, 1))
    assert close(t, [4.0])
    t, _ = e.intersecta(arr(0, 0, 0), arr(0, 0, 1))                 # origem dentro: sai em t=1
    assert close(t, [1.0])
    t, _ = e.intersecta(arr(0, 2, -5), arr(0, 0, 1))                # erra
    assert np.isinf(t[0])
    N, uv = e.normal_uv(arr(0, 0, -1), np.array([0]))
    assert close(N, arr(0, 0, -1)) and (0 <= uv).all() and (uv <= 1).all()


def teste_cilindro():
    c = Cilindro()
    t, p = c.intersecta(arr(-5, 0.5, 0), arr(1, 0, 0))             # lateral
    assert close(t, [4.0]) and p[0] == 0
    t, p = c.intersecta(arr(0, 5, 0), arr(0, -1, 0))               # tampa de cima
    assert close(t, [4.0]) and p[0] == 2
    t, p = c.intersecta(arr(0.5, -5, 0), arr(0, 1, 0))             # tampa de baixo
    assert close(t, [5.0]) and p[0] == 1
    t, _ = c.intersecta(arr(-5, 1.5, 0), arr(1, 0, 0))             # acima do cilindro
    assert np.isinf(t[0])
    N, _ = c.normal_uv(arr(1, 0.5, 0), np.array([0]))
    assert close(N, arr(1, 0, 0))


def teste_cone():
    c = Cone()
    t, p = c.intersecta(arr(-5, 0, 0), arr(1, 0, 0))               # na base: raio 1
    assert close(t, [4.0], 1e-7)
    t, p = c.intersecta(arr(-5, 0.5, 0), arr(1, 0, 0))             # a meia altura: raio 0.5
    assert close(t, [4.5], 1e-7) and p[0] == 0
    t, p = c.intersecta(arr(0, -3, 0), arr(0, 1, 0))               # por baixo: tampa da base
    assert close(t, [3.0]) and p[0] == 1
    t, _ = c.intersecta(arr(-5, 1.2, 0), arr(1, 0, 0))             # acima do ápice
    assert np.isinf(t[0])
    N, _ = c.normal_uv(arr(0.5, 0.5, 0), np.array([0]))            # normal ∝ (x, 1-y, z)
    assert close(N / np.linalg.norm(N), arr(1, 1, 0) / np.sqrt(2))


def teste_malha_e_uv():
    q = MalhaTriangulos(*[getattr(quad_unitario(), a) for a in ("vertices", "faces", "uvs")])
    t, p = q.intersecta(arr(0.25, 0.75, -2), arr(0, 0, 1))
    assert close(t, [2.0]) and p[0] >= 0
    _, uv = q.normal_uv(arr(0.25, 0.75, 0), p)
    assert close(uv, arr(0.25, 0.75))                              # UV interpolado = (x, y)
    t, _ = q.intersecta(arr(1.5, 0.5, -2), arr(0, 0, 1))
    assert np.isinf(t[0])
    cubo = cubo_unitario()
    m = MalhaTriangulos(cubo.vertices, cubo.faces)
    t, p = m.intersecta(arr(-1, 0.5, 0.5), arr(1, 0, 0))
    N, _ = m.normal_uv(arr(0, 0.5, 0.5), p)
    assert close(t, [1.0]) and close(N, arr(-1, 0, 0))             # face -x, normal para fora


def teste_vetorizacao():
    """N raios de uma vez == um a um."""
    rng = np.random.default_rng(1)
    O = rng.normal(size=(50, 3)) * 3
    D = -O + rng.normal(size=(50, 3)) * 0.4
    for prim in (Esfera(), Cilindro(), Cone()):
        tv, _ = prim.intersecta(O, D)
        for i in range(50):
            ti, _ = prim.intersecta(O[i:i + 1], D[i:i + 1])
            assert (np.isinf(tv[i]) and np.isinf(ti[0])) or np.isclose(tv[i], ti[0])


def teste_materiais():
    assert len([m for m in MATERIAIS.values() if m.emissao == 0]) >= 4
    chaves = {(m.ka, m.kd, m.ks, m.m) for m in MATERIAIS.values()}
    assert len(chaves) == len(MATERIAIS)                           # coeficientes distintos
    assert MATERIAIS["pedra"].ks < 0.1 < MATERIAIS["marmore"].ks < MATERIAIS["ouro"].ks
    assert MATERIAIS["vidro"].m > MATERIAIS["marmore"].m           # brilho mais concentrado


def teste_texturas():
    tx = gerar_texturas()
    assert {"xadrez_marmore", "parede_pedra", "mapa_kanto", "pikachu", "pokebolas", "quem_e", "torre",
            "pokebola_esfera"} <= set(tx)
    img = np.zeros((2, 2, 3)); img[0, 0] = 1                       # canto superior esquerdo branco
    t = Textura(img)
    topo_esq = t.amostrar(np.array([[0.25, 0.75]]))                # v para cima
    base_dir = t.amostrar(np.array([[0.75, 0.25]]))
    assert close(topo_esq, [[1, 1, 1]]) and close(base_dir, [[0, 0, 0]])
    meio = t.amostrar(np.array([[0.5, 0.5]]))                      # bilinear: média
    assert close(meio, [[0.25, 0.25, 0.25]])
    rep = Textura(img, repeticao=(2, 2))
    assert close(rep.amostrar(np.array([[0.125, 0.875]])), [[1, 1, 1]])         # repetição 2x2: tile se repete
    assert close(rep.amostrar(np.array([[0.625, 0.875]])), [[1, 1, 1]])
    for nome, textura in tx.items():                               # nada de NaN, valores válidos
        a = textura.amostrar(np.random.default_rng(0).random((200, 2)))
        assert np.isfinite(a).all() and a.min() >= 0 and a.max() <= 1


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("teste_"):
            f()
            print("ok  ", nome)
    print("\nFase 2: todos os testes passaram.")
