"""
Ponto de entrada do projeto.

    python main.py                      renderiza todos os presets (500x500) em ./saida e
                                        monta saida/apresentacao.png
    python main.py --res 600            resolução do render final (>= 500)
    python main.py --rapido             200x200 (teste)
    python main.py --preset 2pf         só um preset
    python main.py --pick 250 250       Pick no pixel (px, py) do preset escolhido
    python main.py --gui                abre a interface Tkinter (com modo passeio)
    python main.py --checklist          verifica todos os requisitos e renderiza 500x500
"""
import argparse
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont

from app import Aplicacao
from camera import PRESETS


def _fonte(tam):
    # no Windows o Pillow diferencia maiúsculas no nome do arquivo: "arial.ttf", não "Arial.ttf"
    for nome in ("DejaVuSans.ttf", "arial.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(nome, tam)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=tam)
    except TypeError:
        return ImageFont.load_default()


def folha_apresentacao(imagens, titulos, colunas=3):
    w, h = imagens[0].size
    linhas = (len(imagens) + colunas - 1) // colunas
    barra = 34
    folha = Image.new("RGB", (colunas * w, linhas * (h + barra)), (18, 20, 30))
    d = ImageDraw.Draw(folha)
    for i, (im, t) in enumerate(zip(imagens, titulos)):
        x, y = (i % colunas) * w, (i // colunas) * (h + barra)
        folha.paste(im, (x, y + barra))
        d.text((x + 10, y + 7), t, fill=(240, 220, 160), font=_fonte(20))
    return folha


def main():
    sys.stdout.reconfigure(errors="replace")          # console Windows: não quebra com acentos/símbolos
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", type=int, default=500)
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--preset", choices=list(PRESETS))
    ap.add_argument("--pick", nargs=2, type=int, metavar=("PX", "PY"))
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--gui", action="store_true")
    ap.add_argument("--checklist", action="store_true")
    a = ap.parse_args()

    if a.gui:
        from gui_tk import main as gui
        return gui()
    if a.checklist:
        from checklist import main as checklist
        return checklist(["--saida", a.saida])

    res = 200 if a.rapido else a.res
    if not a.rapido and res < 500:
        ap.error("o render final deve ter pelo menos 500x500 (use --rapido para testes)")
    os.makedirs(a.saida, exist_ok=True)
    app = Aplicacao()
    nomes = [a.preset] if a.preset else list(PRESETS)
    imagens, titulos = [], []
    for nome in nomes:
        app.aplicar_preset(nome)
        t0 = time.time()
        im = app.renderizar(res, res)
        dt = time.time() - t0
        im.save(os.path.join(a.saida, f"{nome}.png"))
        cam = app.camera
        pf = cam.n_pontos_de_fuga()
        extra = f", {pf} ponto(s) de fuga" if cam.modo == "perspectiva" else ""
        print(f"{cam.nome:22s} {res}x{res}  {dt:5.2f}s{extra}")
        imagens.append(im)
        titulos.append(cam.nome)
        if a.pick:
            print(app.formatar(app.pick(a.pick[0], a.pick[1], res, res)))
    if len(imagens) > 1:
        folha_apresentacao(imagens, titulos).save(os.path.join(a.saida, "apresentacao.png"))
        print(f"salvo em {a.saida}/ (apresentacao.png = todos os presets)")


if __name__ == "__main__":
    sys.exit(main())
