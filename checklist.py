"""
Checklist de requisitos - verificação rápida para a apresentação.

    python checklist.py                 (ou: python main.py --checklist)
    python checklist.py --sem-render    pula o render 500x500 (mais rápido)

Cada item é VERIFICADO na cena/código (não é só uma lista impressa) e mostra onde o
requisito está implementado. Termina com código de saída 1 se algum item falhar.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter

import numpy as np

from app import Aplicacao
from camera import PRESETS, PRESET_PASSEIO
from cena_museu import (verificar_primeiro_octante, PLANO_ESPELHO, EIXO_POKEBOLA, ANGULO_POKEBOLA,
                        Y_POKEBOLA, mundo, ALTURA, Y0)
from transformacoes import NOMES_OPERACOES, reflexao_plano, normalizar


def _resumo(nomes, maximo=4):
    nomes = sorted(nomes)
    return ", ".join(nomes[:maximo]) + (f" (+{len(nomes) - maximo})" if len(nomes) > maximo else "")


def _vec(v):
    return "(" + ", ".join(f"{x:.2f}" for x in v) + ")"


def verificar(renderizar=True, saida="saida"):
    app = Aplicacao("1pf")
    objs = app.cena.objetos
    itens = []

    def item(ok, titulo, detalhe, onde=""):
        itens.append((bool(ok), titulo, detalhe, onde))

    # 1. 1º octante ------------------------------------------------------------
    fora = verificar_primeiro_octante(objs)
    mn = np.min([o.bbox_mundo()[0] for o in objs], axis=0)
    item(not fora, "1º octante (x>0, y>0, z>0)",
         f"{len(objs)} objetos; menor coordenada de todas as caixas = {_vec(mn)}",
         "cena_museu.DESLOCAMENTO e verificar_primeiro_octante()")

    # 2. primitivas ------------------------------------------------------------
    cont = Counter(o.tipo for o in objs)
    item(all(cont[t] for t in ("esfera", "cilindro", "cone", "malha")), "Primitivas",
         ", ".join(f"{t} x{cont[t]}" for t in ("esfera", "cilindro", "cone", "malha")), "primitivas.py")

    # 3. materiais e texturas ---------------------------------------------------
    usados = sorted({o.material for o in objs} - {"lampada"})
    coef = {(m.ka, m.kd, m.ks, m.m) for k, m in app.cena.materiais.items() if k in usados}
    item(len(usados) >= 4 and len(coef) == len(usados), "Materiais (>= 4 distintos)",
         f"{len(usados)} em uso, todos com (ka, kd, ks, m) diferentes: {', '.join(usados)}",
         "materiais.MATERIAIS")
    tex = sorted({o.textura for o in objs if o.textura})
    item(len(tex) >= 2, "Texturas com UV", ", ".join(tex), "materiais.gerar_texturas()")

    # 4. transformações -----------------------------------------------------------
    onde = {"T": "todas as peças", "S": "todas as primitivas", "Rx": "teto, olhos/braço",
            "Ry": "paredes, quadros, estátua A", "Rz": "orelhas/braços do Pikachu",
            "Reixo": "cena_museu.vitrine_pokebola() e holofote_fisico()",
            "Cis": "cena_museu.plinto_inclinado() e cauda em estatua_pikachu()",
            "Esp": "cena_museu.PLANO_ESPELHO (estátua B)"}
    for k in ("T", "S", "Rx", "Ry", "Rz", "Reixo", "Cis", "Esp"):
        grupos = {o.grupo or o.nome for o in objs if k in o.transformacao.tipos()}
        detalhe = f"usada em: {_resumo(grupos)}"
        ok = bool(grupos)
        if k == "Reixo":
            detalhe = (f"Pokébola: k = {_vec(normalizar(EIXO_POKEBOLA))}, {ANGULO_POKEBOLA:g}°; " + detalhe)
        if k == "Esp":
            p0, n = PLANO_ESPELHO
            arbitrario = np.count_nonzero(np.abs(n) > 1e-6) >= 2          # normal fora dos eixos
            base = {o.nome: o for o in objs}
            A = base["base_A"].transformacao.ponto((0, 0, 0))
            B = base["base_B_espelho"].transformacao.ponto((0, 0, 0))
            refl = (reflexao_plano(mundo(*p0), n) @ np.append(A, 1))[:3]
            det = base["corpo_B_espelho"].transformacao.determinante
            ok = ok and arbitrario and np.allclose(refl, B) and det < 0
            detalhe = (f"plano por {_vec(mundo(*p0))} com n = {_vec(n)} (oblíquo); "
                       f"base B = reflexo da base A; det(M) < 0 (orientação invertida)")
        item(ok, NOMES_OPERACOES[k], detalhe, onde[k])

    # 5. luzes e sombras -------------------------------------------------------------
    tipos = {l.tipo for l in app.cena.luzes}
    item(tipos >= {"ambiente", "pontual", "spot", "direcional"}, "Luzes",
         "ambiente (fria), pontual (lâmpada), spot (holofote na Pokébola), direcional (sol)", "luzes.py")
    r = app.renderer
    infos = r._preparar()
    lamp = app.cena.luz("pontual")
    P = np.array([mundo(5.22, 1.06 + 1e-3, 5.0)])                  # topo do pedestal, sob a Pokébola
    v = lamp.pos - P[0]
    d = np.linalg.norm(v)
    sob_bola = r._ocluido(infos, P, (v / d)[None], np.array([d]))[0]
    sol = app.cena.luz("direcional")
    L = (-sol.direcao)[None]
    mancha = r._ocluido(infos, np.array([mundo(7.0, 1e-3, 7.2)]), L, np.array([np.inf]))[0]
    sob_teto = r._ocluido(infos, np.array([mundo(7.0, 1e-3, 9.5)]), L, np.array([np.inf]))[0]
    item(sob_bola and not mancha and sob_teto, "Sombras (shadow rays)",
         "topo do pedestal fica na sombra da Pokébola (lâmpada); piso sob a claraboia recebe sol "
         "e piso sob o teto não", "motor.Renderer._ocluido()")

    # 6. Pick ---------------------------------------------------------------------------
    cam = PRESETS["1pf"]()
    col, row = cam.projetar(mundo(5.0, Y_POKEBOLA, 5.0), 500, 500)
    res = app.pick(col, row, 500, 500, camera=cam)
    item(res is not None and res["grupo"] == "vitrine_central", "Pick (clicar e identificar)",
         f"pixel ({col:.0f}, {row:.0f}) do preset 1pf -> {res['nome'] if res else '-'} "
         f"({res['tipo'] if res else '-'}, {res['material'] if res else '-'})", "motor.Renderer.pick()")

    # 7. Zoom ---------------------------------------------------------------------------
    c = PRESETS["1pf"]()
    d0 = c.d
    c.zoom(1.25)
    d1 = c.d
    c.zoom(0.8)
    o = PRESETS["orto"]()
    j0 = o.janela[1] - o.janela[0]
    o.zoom(2.0)
    j1 = o.janela[1] - o.janela[0]
    item(d1 > d0 and np.isclose(c.d, d0) and j1 < j0, "Zoom in/out",
         f"perspectiva: d {d0:.2f} -> {d1:.2f} -> {c.d:.2f}; ortográfica: janela {j0:.1f} -> {j1:.1f}",
         "camera.Camera.zoom()")

    # 8. Projeções ----------------------------------------------------------------------
    pf = {k: PRESETS[k]().n_pontos_de_fuga() for k in ("1pf", "2pf", "3pf")}
    cav, cab = PRESETS["cavaleira"](), PRESETS["cabinet"]()
    ok = (pf == {"1pf": 1, "2pf": 2, "3pf": 3} and PRESETS["orto"]().modo == "ortografica"
          and (cav.modo, cav.obl_k) == ("obliqua", 1.0) and (cab.modo, cab.obl_k) == ("obliqua", 0.5))
    item(ok, "Projeções (presets)",
         f"1pf={pf['1pf']} PF, 2pf={pf['2pf']} PF, 3pf={pf['3pf']} PF, ortográfica, "
         f"cavaleira (k=1, {cav.obl_alpha:g}°), cabinet (k=0,5, {cab.obl_alpha:g}°)", "camera.PRESETS")

    # 9. Passeio ------------------------------------------------------------------------
    pas = app.passeio
    cam = PRESET_PASSEIO()
    pas.mover(cam, frente=1, passo=30.0)                             # anda 30 m em linha reta
    z_frente = cam.eye[2]
    for _ in range(40):
        pas.mover(cam, vertical=1, passo=0.5)                        # tenta atravessar o teto
    teto = cam.eye[1]
    cam2 = PRESET_PASSEIO()
    cam2.girar(90)
    for _ in range(60):
        pas.mover(cam2, frente=1, passo=0.5)                         # tenta atravessar a parede
    ok = z_frente < mundo(5, 0, 5)[2] and teto <= Y0 + ALTURA - pas.FOLGA_TETO + 1e-9 and pas.dentro_dos_limites(cam2.eye)
    item(ok, "Modo passeio com colisão",
         f"andando 30 m para frente parou em z={z_frente:.2f} (diante da vitrine da Pokébola); subindo parou em y={teto:.2f} "
         f"(teto em {Y0 + ALTURA:.0f}); andando para a direita parou em x={cam2.eye[0]:.2f}",
         "passeio.Passeio, gui_tk.Interface")

    # 10. Resolução ---------------------------------------------------------------------
    if renderizar:
        os.makedirs(saida, exist_ok=True)
        app.aplicar_preset("1pf")
        t0 = time.perf_counter()
        im = app.renderizar(500, 500)
        dt = time.perf_counter() - t0
        caminho = os.path.join(saida, "checklist_1pf.png")
        im.save(caminho)
        item(im.size == (500, 500), "Renderização >= 500x500", f"{im.size[0]}x{im.size[1]} em {dt:.2f} s -> {caminho}",
             "main.py --res (padrão 500)")
    return itens


def imprimir(itens):
    print("CHECKLIST DE REQUISITOS - Museu Pokémon (Ray Casting)\n")
    for ok, titulo, detalhe, onde in itens:
        print(f"[{'OK' if ok else 'FALHOU'}] {titulo}")
        print(f"       {detalhe}")
        if onde:
            print(f"       onde: {onde}")
    falhas = sum(not ok for ok, *_ in itens)
    print(f"\n{len(itens) - falhas}/{len(itens)} itens OK" + ("" if not falhas else f" - {falhas} FALHA(S)"))
    return falhas


def main(argv=None):
    sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-render", action="store_true")
    ap.add_argument("--saida", default="saida")
    a = ap.parse_args(argv)
    return 1 if imprimir(verificar(not a.sem_render, a.saida)) else 0


if __name__ == "__main__":
    sys.exit(main())
