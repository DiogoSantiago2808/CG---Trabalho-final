"""Testes das melhorias: BVH, 1º octante estrito, histórico de transformações, espelho em
plano arbitrário, texturas (clamp, mapa especular, proporção), modo passeio, Pick com
destaque e cancelamento do render.   python testes_extras.py"""
import numpy as np

from app import Aplicacao, COR_DESTAQUE
from camera import PRESETS, PRESET_PASSEIO
from cena_museu import (construir_cena, montar_cena, verificar_primeiro_octante, ObjetoCena, PLANO_ESPELHO,
                        mundo, proporcoes_quadros, LARGURA, ALTURA, PROFUNDIDADE, X0, Y0, Z0, Y_POKEBOLA)
from materiais import Textura, gerar_texturas, PX_POR_METRO_QUADRO
from motor import Renderer, RenderCancelado
from passeio import Passeio
from transformacoes import Transformacao, reflexao_plano

close = lambda a, b, tol=1e-9: np.allclose(a, b, atol=tol)
CENA = montar_cena()


def _obj(nome):
    return next(o for o in CENA.objetos if o.nome == nome)


# ----------------------------------------------------------------------------- motor
def teste_bvh_igual_forca_bruta():
    cam = PRESETS["2pf"]()
    a = Renderer(CENA).renderizar(cam, 96, 96)
    r = Renderer(CENA, usar_bvh=False)
    b = r.renderizar(cam, 96, 96)
    difere = np.any(np.abs(a.astype(int) - b.astype(int)) > 2, axis=2).mean()
    assert difere < 0.002, difere                                        # só empates numéricos


def teste_cancelamento_do_render():
    r = Renderer(CENA)
    try:
        r.renderizar(PRESETS["1pf"](), 120, 120, progresso=lambda f: False, bloco=3000)
    except RenderCancelado:
        return
    raise AssertionError("o render deveria ter sido cancelado")


def teste_sem_sombras_nao_escurece():
    r = Renderer(CENA)
    com = r.renderizar(PRESETS["1pf"](), 64, 64).astype(float)
    sem = r.renderizar(PRESETS["1pf"](), 64, 64, sombras=False).astype(float)
    assert sem.mean() > com.mean()


# ----------------------------------------------------------------------------- cena
def teste_primeiro_octante_estrito():
    assert verificar_primeiro_octante(CENA.objetos) == []
    mins = np.min([o.bbox_mundo()[0] for o in CENA.objetos], axis=0)
    assert (mins > 0).all()
    no_chao = ObjetoCena("teste", "esfera", "pedra", Transformacao().transladar(5, 0.5, 5))  # y < 0 embaixo
    assert [n for n, _ in verificar_primeiro_octante([no_chao])] == ["teste"]


def teste_historico_de_transformacoes():
    bola = _obj("pokebola_metade_vermelha")
    assert "Reixo" in bola.transformacao.tipos() and "RotEixo" in bola.transformacao.descricao()
    assert "Cis" in next(o for o in CENA.objetos if o.nome == "plinto_inclinado").transformacao.tipos()
    assert "Cis" in _obj("cauda_3_A").transformacao.tipos()
    assert "Esp" in _obj("corpo_B_espelho").transformacao.tipos()
    assert "Esp" not in _obj("corpo_A").transformacao.tipos()


def teste_espelho_em_plano_arbitrario():
    p0, n = PLANO_ESPELHO
    assert np.count_nonzero(np.abs(n) > 1e-6) >= 2                       # normal fora dos eixos
    H = reflexao_plano(mundo(*p0), n)
    for peca in ("base", "cabeca", "orelha_dir", "cauda_3"):
        A = _obj(f"{peca}_A").transformacao.M
        B = _obj(f"{peca}_B_espelho").transformacao.M
        assert close(H @ A, B, 1e-9)                                     # B = H · A
        assert _obj(f"{peca}_B_espelho").transformacao.inverte_orientacao


def teste_pokebola_no_pedestal_e_no_spot():
    spot = CENA.luz("spot")
    centro = np.array(mundo(5.0, Y_POKEBOLA, 5.0))
    _, fator, _ = spot.amostra(centro[None])
    assert fator[0] > 0                                                  # iluminada pelo spot
    topo = _obj("pedestal_topo").bbox_mundo()[1][1]
    fundo_bola = min(o.bbox_mundo()[0][1] for o in CENA.objetos if o.nome.startswith("pokebola_"))
    assert topo < fundo_bola + 0.35                                      # apoiada sobre o pedestal


# ----------------------------------------------------------------------------- texturas
def teste_textura_modo_borda_sem_vazamento():
    img = np.zeros((2, 2, 3))
    img[0, 0] = 1                                                        # só o canto superior esquerdo branco
    canto = np.array([[0.999, 0.999]])                                   # canto superior DIREITO
    assert Textura(img, modo="repetir").amostrar(canto)[0, 0] > 0.2      # wrap: vaza a borda oposta
    assert Textura(img, modo="borda").amostrar(canto)[0, 0] < 1e-9       # clamp: não vaza


def teste_mapa_especular_do_piso():
    piso = gerar_texturas()["xadrez_marmore"]
    k_rejunte = piso.amostrar_especular(np.array([[0.1, 0.5]]))[0]       # linha entre peças (x = 1 m)
    k_peca = piso.amostrar_especular(np.array([[0.15, 0.55]]))[0]        # meio de uma peça
    assert k_rejunte < 0.3 < k_peca


def teste_quadros_sem_distorcao():
    tex = gerar_texturas(proporcoes_quadros())
    for nome, (lm, hm) in proporcoes_quadros().items():
        h, w = tex[nome].img.shape[:2]
        assert abs(w / h - lm / hm) < 2.0 / h                            # mesma proporção da tela
        assert tex[nome].modo == "borda"
    assert gerar_texturas()["pokebola_esfera"].modo == "borda"


# ----------------------------------------------------------------------------- passeio
def _passeio():
    return Passeio(CENA.objetos)


def teste_passeio_nao_atravessa_paredes_piso_teto():
    p = _passeio()
    lo, hi = p.limites()
    for guinada in (0, 90, 180, 270):
        cam = PRESET_PASSEIO()
        cam.girar(guinada)
        for _ in range(300):
            p.mover(cam, frente=1, dt=0.05)
        assert p.dentro_dos_limites(cam.eye) and not p.colide(cam.eye)
        assert X0 < cam.eye[0] < X0 + LARGURA and cam.eye[2] < Z0 + PROFUNDIDADE
    cam = PRESET_PASSEIO()
    for _ in range(200):
        p.mover(cam, vertical=1, dt=0.05)
    assert close(cam.eye[1], hi[1]) and cam.eye[1] < Y0 + ALTURA            # teto
    for _ in range(400):
        p.mover(cam, vertical=-1, dt=0.05)
    assert close(cam.eye[1], lo[1]) and cam.eye[1] > Y0                     # piso


def teste_passeio_colide_com_objetos_e_desliza():
    p = _passeio()
    cam = PRESET_PASSEIO()                                               # de frente para a Pokébola
    for _ in range(200):
        p.mover(cam, frente=1, dt=0.05)
    assert cam.eye[2] < mundo(5, 0, 5)[2] - 0.3                          # parou antes da vitrine
    x0 = cam.eye[0]
    for _ in range(40):                                                  # andar na diagonal: desliza em x
        p.mover(cam, frente=1, lado=1, dt=0.05)
    assert abs(cam.eye[0] - x0) > 0.5


def teste_passeio_movimento_horizontal_e_giro():
    p = _passeio()
    cam = PRESET_PASSEIO()
    cam.girar(0, 30)                                                     # olhando para cima
    y0, at0 = cam.eye[1], cam.at - cam.eye
    p.mover(cam, frente=1, passo=0.5)
    assert close(cam.eye[1], y0) and close(cam.at - cam.eye, at0)        # W anda no plano XZ
    eye, dist = cam.eye.copy(), np.linalg.norm(at0)
    for _ in range(4):
        p.girar(cam, 90)
    assert close(cam.eye, eye) and close(cam.at - cam.eye, at0, 1e-9)    # At gira em torno do Eye
    p.girar(cam, 90)
    assert close(np.linalg.norm(cam.at - cam.eye), dist)
    cam = PRESET_PASSEIO()
    _, direita = cam.direcoes_horizontais()
    assert close(direita, cam.base()[0])                                 # D anda para a direita da imagem


def teste_app_inicia_passeio_a_partir_da_ortografica():
    app = Aplicacao("orto")
    assert app.iniciar_passeio()                                         # reposiciona na entrada
    assert app.camera.modo == "perspectiva" and app.passeio.posicao_valida(app.camera)
    assert app.andar(frente=1, dt=0.1)
    app.aplicar_preset("1pf")
    assert not app.iniciar_passeio()                                     # 1pf já é posição válida


# ----------------------------------------------------------------------------- pick + transformações
def teste_pick_destaca_o_grupo():
    app = Aplicacao("1pf")
    q = app.renderizar_quadro(200, 200)
    col, row = q.camera.projetar(mundo(5.0, Y_POKEBOLA, 5.0), 200, 200)
    r = app.pick(col, row, 200, 200, camera=q.camera)
    assert r["grupo"] == "vitrine_central" and app.selecionado == "vitrine_central"
    assert "transformações" in app.formatar(r) and "RotEixo" in r["historico"]
    im = np.asarray(app.imagem_destacada(q))
    assert (im != np.asarray(q.imagem)).any()
    assert np.all(im == COR_DESTAQUE, axis=2).sum() > 20                 # contorno ciano


def teste_todas_as_transformacoes_da_interface():
    app = Aplicacao("1pf")
    app.selecionado = "estatua_A"
    corpo = next(o for o in app.cena.objetos if o.nome == "corpo_A")
    original = corpo.transformacao.M.copy()
    acoes = [lambda: app.transladar(0.3, 0, 0), lambda: app.escalar(1.1), lambda: app.rotacionar("x", 10),
             lambda: app.rotacionar("y", 20), lambda: app.rotacionar("z", 5),
             lambda: app.rotacionar_eixo((1, 1, 0.5), 15), lambda: app.cisalhar(0.3, "zy"),
             lambda: app.espelhar((1, 0, 0.4))]
    for f in acoes:
        antes = corpo.transformacao.M.copy()
        msg = f()
        assert "estatua_A" in msg and not close(corpo.transformacao.M, antes)
    assert corpo.transformacao.inverte_orientacao                        # depois do espelho
    assert {"T", "S", "Rx", "Ry", "Rz", "Reixo", "Cis", "Esp"} <= corpo.transformacao.tipos()
    app.resetar_cena()
    assert close(corpo.transformacao.M, original)
    for invalido in (lambda: app.escalar(0), lambda: app.cisalhar(0.2, "xx")):
        app.selecionado = "estatua_A"
        try:
            invalido()
            raise AssertionError("deveria recusar")
        except ValueError:
            pass


def teste_configurar_camera_manual():
    app = Aplicacao("1pf")
    app.configurar_camera(eye=(5, 3, -1), at=(5, 2, 6), up=(0.2, 1, 0), d=1.5,
                          janela=(-1.2, 1.2, -0.9, 0.9), up_como_ponto=False)
    c = app.camera
    assert np.allclose(c.eye, [5, 3, -1]) and np.allclose(c.at, [5, 2, 6])
    assert np.allclose(c.up, [0.2, 1, 0]) and abs(c.d - 1.5) < 1e-9
    assert c.janela == (-1.2, 1.2, -0.9, 0.9)

    # Up especificado como ponto no mundo: vetor = Up_ponto - Eye
    app.configurar_camera(eye=(6, 2, 0), at=(6, 2, 6), up=(6, 5, 0), d=1.0,
                          janela=(-1, 1, -1, 1), up_como_ponto=True)
    assert np.allclose(app.camera.up, [0, 1, 0])

    for args in [
        dict(eye=(1, 1, 1), at=(1, 1, 1), up=(0, 1, 0), d=1.0, janela=(-1, 1, -1, 1)),   # Eye == At
        dict(eye=(0, 0, 0), at=(0, 1, 0), up=(0, 1, 0), d=1.0, janela=(-1, 1, -1, 1)),   # Up colinear
        dict(eye=(0, 0, 0), at=(0, 0, 5), up=(0, 1, 0), d=0.0, janela=(-1, 1, -1, 1)),   # d <= 0
        dict(eye=(0, 0, 0), at=(0, 0, 5), up=(0, 1, 0), d=1.0, janela=(1, -1, -1, 1)),   # xmin >= xmax
    ]:
        try:
            app.configurar_camera(**args)
            raise AssertionError("deveria recusar câmera inválida")
        except ValueError:
            pass


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("teste_"):
            f()
            print("ok  ", nome)
    print("\nExtras: todos os testes passaram.")
