"""Testes das Fases 3, 4 e 5 (luzes/sombras, câmera/projeções, pick/aplicação).
python testes_fase3_5.py"""
import numpy as np

from camera import Camera, PRESETS
from luzes import Pontual, Spot, Direcional, Ambiente
from materiais import MATERIAIS
from motor import Cena, Renderer
from cena_museu import ObjetoCena, montar_cena, verificar_primeiro_octante, construir_cena, Y_PISO
from transformacoes import Transformacao
from app import Aplicacao

arr = lambda *v: np.array([v], float)
close = lambda a, b, tol=1e-9: np.allclose(a, b, atol=tol)


# ----------------------------------------------------------------------------- Fase 3
def teste_luz_pontual_atenuacao():
    l = Pontual((0, 4, 0), atenuacao=(1, 0, 0.5))
    L, f, d = l.amostra(arr(0, 0, 0))
    assert close(L, arr(0, 1, 0)) and close(d, [4]) and close(f, [1 / (1 + 0.5 * 16)])


def teste_spot():
    s = Spot((0, 4, 0), (0, 0, 0), abertura_graus=20, expoente=4)
    _, f_eixo, _ = s.amostra(arr(0, 0, 0))                                   # no eixo: fator = só atenuação
    _, f_fora, _ = s.amostra(arr(4, 0, 0))                                   # 45° > 20°: apagado
    _, f_borda, _ = s.amostra(arr(1.2, 0, 0))                                # ~16.7°: dentro, decai
    assert f_eixo[0] > f_borda[0] > 0 and f_fora[0] == 0


def teste_direcional():
    d = Direcional((1, -1, 0))
    L, f, dist = d.amostra(np.zeros((3, 3)))
    assert close(L[0], -np.array([1, -1, 0]) / np.sqrt(2)) and (f == 1).all() and np.isinf(dist).all()


def _cena_mini(luzes, extras=()):
    chao = ObjetoCena("chao", "malha", "pedra",
                      Transformacao().escalar(20, 20, 1).rotacionar_x(-90).transladar(-10, 0, 10),
                      __import__("cena_museu").quad_unitario())
    return Cena(objetos=[chao, *extras], luzes=luzes, texturas={})


def _cam_cima():
    return Camera(eye=(0, 8, 0.01), at=(0, 0, 0), up=(0, 0, 1), d=1, fov=40)


def teste_sombra_pontual():
    esfera = ObjetoCena("bola", "esfera", "pedra", Transformacao().escalar(1, 1, 1).transladar(0, 2, 0))
    luz = Pontual((0, 6, 0), cor=(1, 1, 1))
    com = Renderer(_cena_mini([luz], [esfera]))
    sem = Renderer(_cena_mini([luz]))
    # o chão em (0,0,0) fica sob a esfera: com a esfera a luz é bloqueada
    p = np.array([[0.0, 0.0, 0.0]]); L = np.array([[0.0, 1.0, 0.0]]); dist = np.array([6.0])
    assert com._ocluido(com._preparar(), p, L, dist)[0]
    assert not sem._ocluido(sem._preparar(), p, L, dist)[0]
    # ponto fora da sombra, luz livre
    p2 = np.array([[5.0, 0.0, 0.0]]); v = luz.pos - p2[0]
    assert not com._ocluido(com._preparar(), p2, (v / np.linalg.norm(v))[None], np.array([np.linalg.norm(v)]))[0]


def teste_sombra_nao_conta_objeto_depois_da_luz():
    esfera = ObjetoCena("acima", "esfera", "pedra", Transformacao().transladar(0, 9, 0))
    luz = Pontual((0, 6, 0))
    r = Renderer(_cena_mini([luz], [esfera]))
    assert not r._ocluido(r._preparar(), arr(0, 0, 0), arr(0, 1, 0), np.array([6.0]))[0]   # esfera além da luz


def teste_render_sombra_e_ambiente():
    esfera = ObjetoCena("bola", "esfera", "pedra", Transformacao().transladar(0, 1, 0))
    cena = _cena_mini([Ambiente((1, 1, 1), 0.3), Pontual((0, 8, 0), intensidade=1.0)], [esfera])
    r = Renderer(cena)
    img = r.renderizar(_cam_cima(), 60, 60, gamma=1.0).astype(float)
    centro = img[30, 30].mean()                                                # topo da esfera (iluminado)
    assert centro > 0 and img.min() > 0                                        # ambiente: nada 100% preto
    cena.luzes[1].ligada = False
    escuro = r.renderizar(_cam_cima(), 60, 60, gamma=1.0).astype(float)
    assert escuro[30, 30].mean() < centro                                      # luz desligada escurece


def teste_sombra_direcional_na_cena():
    app = Aplicacao("1pf")
    r = app.renderer
    infos = r._preparar()
    # ponto do piso dentro da mancha de sol (abertura) e ponto sob o teto
    sol = app.cena.luz("direcional")
    P_sol = np.array([[8.0, Y_PISO, 8.2]])       # dentro da mancha de sol, fora da base da estátua B
    P_som = np.array([[8.0, Y_PISO, 10.5]])      # sob o teto
    L = (-sol.direcao)[None, :]
    inf = np.array([np.inf])
    assert not r._ocluido(infos, P_sol + 1e-3 * np.array([[0, 1, 0]]), L, inf)[0]
    assert r._ocluido(infos, P_som + 1e-3 * np.array([[0, 1, 0]]), L, inf)[0]


# ----------------------------------------------------------------------------- Fase 4
def teste_base_camera():
    c = Camera((3, 2, -5), (1, 1, 4), up=(0, 1, 0))
    u, v, w = c.base()
    assert close(u @ v, 0) and close(u @ w, 0) and close(v @ w, 0)
    assert close([np.linalg.norm(x) for x in (u, v, w)], [1, 1, 1])
    assert close(np.cross(u, v), w)                                            # destra
    assert close(w, (c.eye - c.at) / np.linalg.norm(c.eye - c.at))


def teste_raio_central_e_projecao():
    c = PRESETS["2pf"]()
    O, D = c.raio_pixel(249.5, 249.5, 500, 500)                                # centro exato
    assert close(D[0], -c.base()[2], 1e-9)
    for px, py in [(10, 20), (400, 120), (250, 480)]:
        O, D = c.raio_pixel(px, py, 500, 500)
        P = O[0] + 7.3 * D[0]
        col, row = c.projetar(P, 500, 500)
        assert abs(col - px) < 1e-6 and abs(row - py) < 1e-6                   # ida e volta


def teste_zoom():
    c = PRESETS["1pf"]()
    d0, j0 = c.d, c.janela
    c.zoom(2.0)
    assert close(c.d, 2 * d0) and c.janela == j0                               # persp.: altera d, janela fixa
    O, D = c.raio_pixel(0, 250, 500, 500)
    O0, D0 = PRESETS["1pf"]().raio_pixel(0, 250, 500, 500)
    assert np.linalg.norm(D[0] - D0[0]) > 1e-3                                 # raio de borda fica mais fechado
    o = PRESETS["orto"]()
    j = o.janela; o.zoom(2.0)
    assert close(o.janela, [x / 2 for x in j])                                 # orto: janela menor
    assert np.allclose(o.eye, PRESETS["orto"]().eye)                           # câmera fixa


def teste_pontos_de_fuga():
    n = {k: PRESETS[k]().n_pontos_de_fuga() for k in ("1pf", "2pf", "3pf", "orto", "cavaleira", "cabinet")}
    assert n == {"1pf": 1, "2pf": 2, "3pf": 3, "orto": 0, "cavaleira": 0, "cabinet": 0}
    c1 = PRESETS["1pf"]()                                                      # o único PF (eixo z) é o centro
    assert list(c1.pontos_de_fuga(500, 500)) == ["z"]
    assert close(c1.pontos_de_fuga(500, 500)["z"], (249.5, 249.5))
    # Verificação direta: retas paralelas ao eixo X do 2PF convergem para o mesmo pixel
    c2 = PRESETS["2pf"]()
    vp = c2.pontos_de_fuga(500, 500)["x"]
    for base in ([2, 1, 3], [-4, 2.5, 9]):
        far = c2.projetar(np.array(base, float) + np.array([1e7, 0, 0]), 500, 500)
        far2 = c2.projetar(np.array(base, float) - np.array([1e7, 0, 0]), 500, 500)
        pt = far if far else far2
        assert pt is not None and np.allclose(pt, vp, atol=1e-2)
    assert "y" not in c2.pontos_de_fuga(500, 500)                              # verticais continuam verticais
    assert close(c2.up, [0, 1, 0]) and close(PRESETS["3pf"]().up, [0, 1, 0])


def teste_orto_e_obliqua():
    o = PRESETS["orto"]()
    _, D = o.raios(8, 8)
    assert close(D, np.tile(D[0], (64, 1)))                                    # raios paralelos
    assert close(D[0], -o.base()[2])
    for k in ("cavaleira", "cabinet"):
        c = PRESETS[k]()
        _, D = c.raios(8, 8)
        assert close(D, np.tile(D[0], (64, 1)))                                # paralelos
        u, v, w = c.base()
        assert not close(D[0], -w)                                             # inclinados em relação ao plano
    cav, cab = PRESETS["cavaleira"](), PRESETS["cabinet"]()
    # profundidade 1 desloca k·(cosα, sinα) na imagem: cavaleira k=1, cabinet k=0.5
    for c, k in ((cav, 1.0), (cab, 0.5)):
        u, v, w = c.base()
        _, D = c.raios(2, 2)
        d = D[0] / (-(D[0] @ w))                                               # por unidade de profundidade
        desloc = (-d @ u, -d @ v)                                              # deslocamento na imagem
        a = np.radians(c.obl_alpha)
        assert close(desloc, (k * np.cos(a), k * np.sin(a)), 1e-9)


# ----------------------------------------------------------------------------- Fase 5
def teste_resolucao_e_tempo():
    app = Aplicacao("1pf")
    im = app.renderizar(500, 500)
    assert im.size == (500, 500)


def teste_pick():
    app = Aplicacao("1pf")
    app.renderizar(500, 500)
    r = app.pick(250, 400)                                                     # piso
    assert r["nome"] == "piso" and r["tipo"] == "malha" and r["material"] == "marmore_polido"
    assert abs(r["ponto"][1] - Y_PISO) < 1e-6 and close(r["normal"], [0, 1, 0])
    # o ponto devolvido reprojeta no pixel clicado
    col, row = app.camera.projetar(r["ponto"], 500, 500)
    assert abs(col - 250) < 1e-6 and abs(row - 400) < 1e-6
    assert app.pick(250, 100)["nome"].startswith("teto")                  # teto
    # qualquer pixel: o pick bate com o render (objeto da frente)
    r2 = app.pick(*app.camera.projetar(app.cena.objetos[0].transformacao.ponto((0.5, 0.5, 0)), 500, 500))
    assert r2 is not None
    vazio = Aplicacao("orto"); vazio.renderizar(200, 200)
    assert vazio.pick(2, 2) is None                                            # fundo


def teste_pick_objetos_e_transformacoes():
    app = Aplicacao("1pf")
    app.renderizar(500, 500)
    alvo = next(o for o in app.cena.objetos if o.nome == "corpo_A")
    col, row = app.camera.projetar(alvo.transformacao.ponto((0, 0.5, 0)) + [0, 0, -0.4], 500, 500)
    r = app.pick(int(col), int(row))
    assert r["grupo"] == "estatua_A" and app.selecionado == "estatua_A"
    antes = alvo.transformacao.M.copy()
    ant_base = next(o for o in app.cena.objetos if o.nome == "base_A").transformacao.ponto((0, 0, 0))
    app.cisalhar(0.5, "xy")
    assert not close(alvo.transformacao.M, antes)
    base_depois = next(o for o in app.cena.objetos if o.nome == "base_A").transformacao.ponto((0, 0, 0))
    assert close(base_depois, ant_base)                                        # base fica apoiada (pivô na base)
    app.rotacionar_eixo((1, 1, 0), 25)
    app.espelhar("x")
    assert alvo.transformacao.inverte_orientacao is not None
    assert app.cena.luz("pontual") is not None
    app.resetar_cena()
    assert close(alvo.transformacao.M, antes) and app.selecionado is None
    assert verificar_primeiro_octante(construir_cena()) == []
    assert verificar_primeiro_octante(app.cena.objetos) == []                 # inclui holofote e lâmpada


def teste_luzes_ligar_desligar():
    app = Aplicacao("1pf")
    a = np.asarray(app.renderizar(80, 80), float).mean()
    for tipo in ("pontual", "spot", "direcional"):
        app.alternar_luz(tipo, False)
    b = np.asarray(app.renderizar(80, 80), float).mean()
    assert b < a                                                               # só o ambiente: mais escuro
    app.alternar_luz("ambiente", False)
    c = np.asarray(app.renderizar(80, 80), float).mean()
    assert c < b


def teste_selecao_invalida():
    app = Aplicacao("1pf")
    try:
        app.cisalhar(0.3)
    except ValueError:
        return
    raise AssertionError("deveria exigir seleção")


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("teste_"):
            f()
            print("ok  ", nome)
    print("\nFases 3-5: todos os testes passaram.")
