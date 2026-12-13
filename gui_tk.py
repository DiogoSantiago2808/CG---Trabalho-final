"""
Fase 5 (item 5.2) - Interface gráfica em Tkinter.

    python gui_tk.py          (ou: python main.py --gui)

Painel lateral : presets de câmera (1/2/3 pontos de fuga, ortográfica, oblíquas), zoom,
                 órbita, modo passeio, luzes, resolução e transformações (translação,
                 escala, rotação X/Y/Z, eixo arbitrário, cisalhamento, espelho em plano
                 arbitrário) no objeto selecionado com o Pick.
Imagem         : clique = Pick (o objeto fica contornado em ciano); arrastar = girar a
                 visão; roda do mouse = zoom.
Teclado        : W/S andar, A/D de lado, Q/E subir/descer, ←/→ girar, ↑/↓ olhar para
                 cima/baixo, +/- zoom, 1..6 presets, F5 render final.

O render roda em outra thread. Qualquer mudança gera um PREVIEW rápido (160x160 por
padrão); quando teclado e mouse ficam parados por um instante, a imagem é refeita
AUTOMATICAMENTE em alta resolução (>= 500x500). Se o usuário voltar a se mexer, o render
em alta é cancelado no meio.
"""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from app import Aplicacao, LUZES, TIPOS_CISALHAMENTO
from motor import RenderCancelado
from passeio import Passeio

ATRASO_ALTA = 0.35            # s sem interação antes do render em alta resolução
BLOCO_ALTA = 50_000           # pixels por lote no render em alta (permite cancelar no meio)
SENS_MOUSE = 0.25             # graus de giro por pixel arrastado
TECLAS_MOV = {"w", "a", "s", "d", "q", "e", "left", "right", "up", "down"}
TECLAS_PRESET = {"1": "1pf", "2": "2pf", "3": "3pf", "4": "orto", "5": "cavaleira", "6": "cabinet"}
CLASSES_TEXTO = {"TEntry", "Entry", "TCombobox", "Text", "TSpinbox", "Spinbox"}

AJUDA = """\
Controles
  Clique na imagem ...... Pick (objeto contornado em ciano; o grupo fica selecionado)
  Arrastar na imagem .... girar a visão        Roda do mouse ou +/- .... zoom
  W/S andar  A/D de lado  Q/E sobe/desce  <-/-> girar  setas cima/baixo olhar
  1..6 presets de projeção     F5 render final
  Em movimento: preview rápido; ao parar: alta resolução automática."""


class Interface:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Museu Pokémon - Ray Casting")
        self.tam = max(420, min(600, root.winfo_screenheight() - 250))
        self.app = Aplicacao("1pf")
        self.fila = queue.Queue()
        self.trabalho = None              # render em andamento: {tipo, res, cancelar}
        self.quadro = None                # último quadro exibido (imagem, ids, câmera)
        self.foto = None
        self.teclas = set()
        self._soltura = {}
        self.arrasto = None
        self.pede_preview = True
        self.pede_alta = True
        self.forcar_alta = False
        self.t_mudanca = time.perf_counter()
        self.t_tick = time.perf_counter()

        self.res_final = tk.IntVar(value=500)
        self.res_preview = tk.IntVar(value=160)
        self.auto_alta = tk.BooleanVar(value=True)
        self.sombra_preview = tk.BooleanVar(value=True)
        self.up_como_ponto = tk.BooleanVar(value=False)
        self.luzes = {t: tk.BooleanVar(value=True) for t in LUZES}
        self._widgets_cam = set()
        self._montar()
        self._ligar_eventos()
        self._log(AJUDA)
        self._sincronizar_camera(forcar=True)
        self._atualizar_info()
        self.root.after(15, self._tick)

    # =====================================================================
    # Layout
    # =====================================================================
    def _secao(self, pai, titulo):
        f = ttk.LabelFrame(pai, text=titulo, padding=(4, 2, 4, 4))
        f.pack(fill="x", pady=1)
        return f

    def _entrada(self, pai, valor, largura=5, ao_enter=None, registrar=None):
        v = tk.StringVar(value=str(valor))
        e = ttk.Entry(pai, textvariable=v, width=largura)
        e.pack(side="left", padx=1)
        if ao_enter is not None:
            e.bind("<Return>", lambda _ev: ao_enter())
        if registrar is not None:
            registrar.add(e)
        return v

    def _montar(self):
        self.root.rowconfigure(0, weight=1)
        painel_ext = ttk.Frame(self.root)
        painel_ext.grid(row=0, column=0, sticky="ns")
        painel_ext.rowconfigure(0, weight=1)
        self._canvas_painel = tk.Canvas(painel_ext, highlightthickness=0, width=320)
        sb = ttk.Scrollbar(painel_ext, orient="vertical", command=self._canvas_painel.yview)
        self._canvas_painel.configure(yscrollcommand=sb.set)
        self._canvas_painel.grid(row=0, column=0, sticky="ns")
        sb.grid(row=0, column=1, sticky="ns")
        painel = ttk.Frame(self._canvas_painel, padding=6)
        win_id = self._canvas_painel.create_window((0, 0), window=painel, anchor="nw")

        def _ajustar_painel(_ev=None):
            self._canvas_painel.configure(scrollregion=self._canvas_painel.bbox("all"))
            larg = max(painel.winfo_reqwidth(), 300)
            self._canvas_painel.configure(width=larg)
            self._canvas_painel.itemconfigure(win_id, width=larg)

        painel.bind("<Configure>", _ajustar_painel)
        self._canvas_painel.bind(
            "<Enter>", lambda _e: self._canvas_painel.bind_all("<MouseWheel>", self._rolar_painel))
        self._canvas_painel.bind(
            "<Leave>", lambda _e: self._canvas_painel.unbind_all("<MouseWheel>"))

        direita = ttk.Frame(self.root, padding=(0, 6, 6, 6))
        direita.grid(row=0, column=1, sticky="n")

        # -- câmera ----------------------------------------------------------
        cam = self._secao(painel, "Câmera / projeção  (teclas 1-6)")
        botoes = [("1 ponto de fuga", "1pf"), ("2 pontos de fuga", "2pf"), ("3 pontos de fuga", "3pf"),
                  ("Ortográfica", "orto"), ("Oblíqua cavaleira", "cavaleira"), ("Oblíqua cabinet", "cabinet")]
        for i, (rot, chave) in enumerate(botoes):
            ttk.Button(cam, text=rot, command=lambda c=chave: self._preset(c)).grid(
                row=i // 2, column=i % 2, sticky="ew")
        cam.columnconfigure(0, weight=1)
        cam.columnconfigure(1, weight=1)
        linha = ttk.Frame(cam)
        linha.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(linha, text="Zoom +", width=7, command=lambda: self._zoom(1.25)).pack(side="left", expand=True, fill="x")
        ttk.Button(linha, text="Zoom −", width=7, command=lambda: self._zoom(0.8)).pack(side="left", expand=True, fill="x")
        for txt, az, el in [("◀", -10, 0), ("▶", 10, 0), ("▲", 0, 6), ("▼", 0, -6)]:
            ttk.Button(linha, text=txt, width=3,
                       command=lambda a=az, e=el: self._acao(lambda: self.app.orbitar(a, e))).pack(side="left")

        # -- parâmetros manuais da câmera (itens 2.1 e 2.2) ------------------
        pc = self._secao(painel, "Parâmetros da câmera (Eye, At, Up, d, janela)")

        def linha_c(rotulo):
            f = ttk.Frame(pc)
            f.pack(fill="x", pady=1)
            ttk.Label(f, text=rotulo, width=9).pack(side="left")
            return f

        f = linha_c("Eye (x,y,z)")
        self.cam_eye = tuple(self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam) for _ in range(3))
        f = linha_c("At  (x,y,z)")
        self.cam_at = tuple(self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam) for _ in range(3))
        f = linha_c("Up  (x,y,z)")
        self.cam_up = tuple(self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam) for _ in range(3))
        ttk.Checkbutton(f, text="Ponto", variable=self.up_como_ponto,
                        command=lambda: self._sincronizar_camera(forcar=True)).pack(side="left", padx=(3, 0))
        f = linha_c("Janela X")
        ttk.Label(f, text="min", foreground="#555").pack(side="left")
        xmin_v = self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam)
        ttk.Label(f, text="max", foreground="#555").pack(side="left", padx=(4, 0))
        xmax_v = self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam)
        f = linha_c("Janela Y")
        ttk.Label(f, text="min", foreground="#555").pack(side="left")
        ymin_v = self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam)
        ttk.Label(f, text="max", foreground="#555").pack(side="left", padx=(4, 0))
        ymax_v = self._entrada(f, 0, 6, self._aplicar_camera, self._widgets_cam)
        self.cam_jan = (xmin_v, xmax_v, ymin_v, ymax_v)
        f = linha_c("Dist. d")
        self.cam_d = self._entrada(f, 1.0, 6, self._aplicar_camera, self._widgets_cam)
        ttk.Button(f, text="Aplicar câmera", command=self._aplicar_camera).pack(side="right")

        # -- passeio ---------------------------------------------------------
        pa = self._secao(painel, "Modo passeio (1ª pessoa)")
        ttk.Button(pa, text="Entrar no museu (passeio)", command=self._entrar_passeio).pack(fill="x")
        ttk.Label(pa, foreground="#444", justify="left",
                  text="W/S andar · A/D de lado · Q/E sobe/desce\n←/→ girar · ↑/↓ olhar · arrastar = olhar"
                  ).pack(anchor="w")

        # -- luzes -----------------------------------------------------------
        luz = self._secao(painel, "Luzes")
        for i, (tipo, rot) in enumerate([("ambiente", "Ambiente"), ("pontual", "Pontual (lâmpada)"),
                                         ("spot", "Spot (holofote)"), ("direcional", "Direcional (sol)")]):
            ttk.Checkbutton(luz, text=rot, variable=self.luzes[tipo],
                            command=lambda t=tipo: self._acao(lambda: self.app.alternar_luz(t, self.luzes[t].get()))
                            ).grid(row=i // 2, column=i % 2, sticky="w")

        # -- renderização ----------------------------------------------------
        re = self._secao(painel, "Renderização")
        linha = ttk.Frame(re)
        linha.pack(fill="x")
        ttk.Label(linha, text="Final:", width=8).pack(side="left")
        for r in (500, 600, 800):
            ttk.Radiobutton(linha, text=f"{r}²", value=r, variable=self.res_final,
                            command=self._mudou).pack(side="left")
        linha = ttk.Frame(re)
        linha.pack(fill="x")
        ttk.Label(linha, text="Preview:", width=8).pack(side="left")
        for r in (120, 160, 200):
            ttk.Radiobutton(linha, text=f"{r}²", value=r, variable=self.res_preview).pack(side="left")
        linha = ttk.Frame(re)
        linha.pack(fill="x")
        ttk.Checkbutton(linha, text="Alta resolução ao parar", variable=self.auto_alta).pack(side="left")
        ttk.Checkbutton(linha, text="Sombras no preview", variable=self.sombra_preview).pack(side="left", padx=(8, 0))
        ttk.Button(re, text="Render final agora (F5)", command=self._render_final).pack(fill="x")

        # -- transformações --------------------------------------------------
        tr = self._secao(painel, "Transformar o objeto do Pick")
        self.lbl_sel = ttk.Label(tr, text="Selecionado: nenhum (clique na imagem)", foreground="#05628a")
        self.lbl_sel.pack(anchor="w")

        def linha_t(rotulo):
            f = ttk.Frame(tr)
            f.pack(fill="x", pady=1)
            ttk.Label(f, text=rotulo, width=11).pack(side="left")
            return f

        f = linha_t("Translação")
        self.tx, self.ty, self.tz = (self._entrada(f, v, 4) for v in (0.5, 0, 0))
        ttk.Button(f, text="Aplicar", width=8, command=lambda: self._transf(
            lambda: self.app.transladar(self._num(self.tx), self._num(self.ty), self._num(self.tz)))).pack(side="right")
        f = linha_t("Escala")
        self.sc = self._entrada(f, 1.2, 4)
        ttk.Button(f, text="Aplicar", width=8, command=lambda: self._transf(
            lambda: self.app.escalar(self._num(self.sc)))).pack(side="right")
        f = linha_t("Rotação (°)")
        self.ang = self._entrada(f, 30, 4)
        for eixo in ("z", "y", "x"):
            ttk.Button(f, text=eixo.upper(), width=3, command=lambda e=eixo: self._transf(
                lambda: self.app.rotacionar(e, self._num(self.ang)))).pack(side="right")
        f = linha_t("Eixo arbitr.")
        self.ex, self.ey, self.ez = (self._entrada(f, v, 4) for v in (1, 1, 0))
        ttk.Button(f, text="Girar", width=8, command=lambda: self._transf(
            lambda: self.app.rotacionar_eixo((self._num(self.ex), self._num(self.ey), self._num(self.ez)),
                                             self._num(self.ang)))).pack(side="right")
        f = linha_t("Cisalham.")
        self.k_cis = self._entrada(f, 0.4, 4)
        self.tipo_cis = tk.StringVar(value="xy")
        ttk.Combobox(f, textvariable=self.tipo_cis, values=TIPOS_CISALHAMENTO, width=4,
                     state="readonly").pack(side="left", padx=1)
        ttk.Button(f, text="Aplicar", width=8, command=lambda: self._transf(
            lambda: self.app.cisalhar(self._num(self.k_cis), self.tipo_cis.get()))).pack(side="right")
        f = linha_t("Espelho (n)")
        self.nx, self.ny, self.nz = (self._entrada(f, v, 4) for v in (1, 0, 0.3))
        ttk.Button(f, text="Espelhar", width=8, command=lambda: self._transf(
            lambda: self.app.espelhar((self._num(self.nx), self._num(self.ny), self._num(self.nz))))).pack(side="right")
        ttk.Label(tr, foreground="#444", text="Pivô = centro da base · o ângulo vale p/ X, Y, Z e eixo").pack(anchor="w")
        ttk.Button(tr, text="Resetar cena", command=self._resetar).pack(fill="x", pady=(3, 0))

        # -- imagem + console --------------------------------------------------
        self.canvas = tk.Canvas(direita, width=self.tam, height=self.tam, bg="black",
                                cursor="crosshair", highlightthickness=0, takefocus=1)
        self.canvas.pack()
        self.img_canvas = self.canvas.create_image(0, 0, anchor="nw")
        self.status = ttk.Label(direita, text="Iniciando…", anchor="w")
        self.status.pack(fill="x")
        self.info = ttk.Label(direita, text="", anchor="w", foreground="#555")
        self.info.pack(fill="x")
        self.console = tk.Text(direita, height=8, width=84, state="disabled", font="TkFixedFont")
        self.console.pack(fill="x")

    def _ligar_eventos(self):
        self.root.bind("<KeyPress>", self._tecla_baixo)
        self.root.bind("<KeyRelease>", self._tecla_cima)
        self.root.bind("<FocusOut>", lambda e: self.teclas.clear())
        self.canvas.bind("<ButtonPress-1>", self._mouse_baixo)
        self.canvas.bind("<B1-Motion>", self._mouse_arrasta)
        self.canvas.bind("<ButtonRelease-1>", self._mouse_solta)
        self.canvas.bind("<MouseWheel>", lambda e: self._zoom(1.1 if e.delta > 0 else 1 / 1.1))
        self.canvas.bind("<Button-4>", lambda e: self._zoom(1.1))          # Linux
        self.canvas.bind("<Button-5>", lambda e: self._zoom(1 / 1.1))
        self.root.protocol("WM_DELETE_WINDOW", self._fechar)
        self.canvas.focus_set()

    # =====================================================================
    # Ações
    # =====================================================================
    def _log(self, texto):
        self.console.configure(state="normal")
        self.console.insert("end", texto + "\n")
        self.console.see("end")
        self.console.configure(state="disabled")

    def _rolar_painel(self, ev):
        if self.root.winfo_containing(ev.x_root, ev.y_root) is self.canvas:
            return
        self._canvas_painel.yview_scroll(int(-1 * (ev.delta / 120)), "units")

    def _sincronizar_camera(self, forcar=False):
        """Atualiza os campos Eye/At/Up/d/janela com o estado atual da câmera."""
        if not forcar and self.root.focus_get() in self._widgets_cam:
            return
        c = self.app.camera
        fmt = lambda x: f"{x:.3f}".rstrip("0").rstrip(".") if abs(x) >= 1e-6 else "0"
        for var, val in zip(self.cam_eye, c.eye):
            var.set(fmt(val))
        for var, val in zip(self.cam_at, c.at):
            var.set(fmt(val))
        up_vals = (c.eye + c.up) if self.up_como_ponto.get() else c.up
        for var, val in zip(self.cam_up, up_vals):
            var.set(fmt(val))
        self.cam_d.set(fmt(c.d))
        for var, val in zip(self.cam_jan, c.janela):
            var.set(fmt(val))

    def _aplicar_camera(self):
        try:
            eye = [self._num(v) for v in self.cam_eye]
            at = [self._num(v) for v in self.cam_at]
            up = [self._num(v) for v in self.cam_up]
            d = self._num(self.cam_d)
            jan = [self._num(v) for v in self.cam_jan]
            msg = self.app.configurar_camera(eye, at, up, d, jan,
                                             up_como_ponto=self.up_como_ponto.get())
        except ValueError as e:
            self._log(f"Câmera: {e}")
            return
        modo_up = "Up ponto" if self.up_como_ponto.get() else "Up vetor"
        self._log(f"Câmera ({modo_up}): {msg}")
        self._sincronizar_camera(forcar=True)
        self._mudou()
        self.canvas.focus_set()

    def _atualizar_info(self):
        self.info.configure(text=self.app.descricao_camera())
        self._sincronizar_camera()

    def _mudou(self):
        """Algo mudou na cena/câmera: pede preview e, depois de parado, alta resolução."""
        self.pede_preview = True
        self.pede_alta = True
        self.t_mudanca = time.perf_counter()
        self.canvas.delete("marca")
        if self.trabalho and self.trabalho["tipo"] == "alta":
            self.trabalho["cancelar"].set()
        self._atualizar_info()

    def _acao(self, f):
        f()
        self._mudou()
        self.canvas.focus_set()

    def _preset(self, chave):
        self.app.aplicar_preset(chave)
        c = self.app.camera
        if c.modo == "perspectiva":
            extra = f"perspectiva, {c.n_pontos_de_fuga()} ponto(s) de fuga"
        elif c.modo == "obliqua":
            extra = f"oblíqua, k={c.obl_k}, α={c.obl_alpha}°"
        else:
            extra = "ortográfica (raios paralelos, perpendiculares ao plano)"
        self._log(f"Preset: {c.nome} ({extra})")
        self._acao(lambda: None)

    def _zoom(self, fator):
        self.app.zoom(fator)
        c = self.app.camera
        self._log(f"Zoom {'in' if fator > 1 else 'out'}: " +
                  (f"d = {c.d:.2f}" if c.modo == "perspectiva" else f"janela = {c.janela[1] - c.janela[0]:.2f}"))
        self._mudou()

    def _entrar_passeio(self):
        self.app.iniciar_passeio(forcar=True)
        self._log("Modo passeio: câmera na entrada da sala. Clique na imagem e use W/A/S/D, Q/E e as setas.")
        self._acao(lambda: None)

    def _render_final(self):
        self.pede_alta = True
        self.forcar_alta = True
        self.t_mudanca = 0.0

    def _num(self, var):
        try:
            return float(var.get().replace(",", "."))
        except ValueError:
            raise ValueError(f"valor inválido: {var.get()!r}")

    def _transf(self, f):
        try:
            msg = f()
        except (ValueError, KeyError) as e:
            self._log(f"Transformação: {e}")
            return
        if msg:
            self._log("Transformação: " + msg)
        self._mudou()
        self.canvas.focus_set()

    def _resetar(self):
        self.app.resetar_cena()
        self.lbl_sel.configure(text="Selecionado: nenhum (clique na imagem)")
        self._log("Cena restaurada (transformações desfeitas).")
        self._mudou()

    # =====================================================================
    # Teclado e mouse
    # =====================================================================
    def _tecla_baixo(self, ev):
        if isinstance(ev.widget, tk.Misc) and ev.widget.winfo_class() in CLASSES_TEXTO:
            return
        k = ev.keysym.lower()
        if k in TECLAS_MOV:
            if k in self._soltura:
                self.root.after_cancel(self._soltura.pop(k))
            self.teclas.add(k)
        elif k in TECLAS_PRESET:
            self._preset(TECLAS_PRESET[k])
        elif k in ("plus", "equal", "kp_add"):
            self._zoom(1.25)
        elif k in ("minus", "underscore", "kp_subtract"):
            self._zoom(0.8)
        elif k == "f5":
            self._render_final()

    def _tecla_cima(self, ev):
        k = ev.keysym.lower()
        if k in self.teclas:
            # pequeno atraso: no Linux a repetição automática gera Release+Press seguidos
            def soltar(k=k):
                self.teclas.discard(k)
                self._soltura.pop(k, None)
            self._soltura[k] = self.root.after(35, soltar)

    def _mouse_baixo(self, ev):
        self.canvas.focus_set()
        self.arrasto = {"x0": ev.x, "y0": ev.y, "x": ev.x, "y": ev.y, "moveu": False}

    def _mouse_arrasta(self, ev):
        a = self.arrasto
        if a is None:
            return
        if not a["moveu"]:
            if abs(ev.x - a["x0"]) + abs(ev.y - a["y0"]) < 5:
                return
            a["moveu"] = True
            if self.app.iniciar_passeio():
                self._log("Modo passeio: câmera na entrada da sala.")
        dx, dy = ev.x - a["x"], ev.y - a["y"]
        a["x"], a["y"] = ev.x, ev.y
        if self.app.girar_visao(dx * SENS_MOUSE, -dy * SENS_MOUSE):
            self._mudou()

    def _mouse_solta(self, ev):
        a, self.arrasto = self.arrasto, None
        if a is not None and not a["moveu"]:
            self._pick(ev.x, ev.y)
        else:
            self.t_mudanca = time.perf_counter()           # conta o tempo parado a partir daqui

    def _pick(self, x, y):
        q = self.quadro
        if q is None:
            return
        px = (x + 0.5) * q.W / self.tam - 0.5              # pixel (fracionário) na imagem renderizada
        py = (y + 0.5) * q.H / self.tam - 0.5
        r = self.app.pick(px, py, q.W, q.H, camera=q.camera)
        self._log(self.app.formatar(r))
        sel = self.app.selecionado
        if r is None:
            texto = "Selecionado: nenhum (fundo)"
        elif sel:
            texto = f"Selecionado: {sel}  ({r['nome']})"
        else:
            texto = f"{r['nome']} (fixo: não pode ser transformado)"
        self.lbl_sel.configure(text=texto)
        self._mostrar(q)
        self.canvas.delete("marca")
        if r is not None:
            self.canvas.create_oval(x - 6, y - 6, x + 6, y + 6, outline="#28e6ff", width=2, tags="marca")
            direita = x > self.tam * 0.6                       # perto da borda: texto à esquerda
            self.canvas.create_text(x - 10 if direita else x + 10, y - 10, text=r["nome"],
                                    anchor="se" if direita else "sw", fill="#28e6ff",
                                    font=("TkDefaultFont", 10, "bold"), tags="marca")

    # =====================================================================
    # Laço: movimento + agendamento dos renders
    # =====================================================================
    def _tick(self):
        agora = time.perf_counter()
        dt = min(agora - self.t_tick, 0.1)
        self.t_tick = agora
        self._receber()
        self._mover(dt)
        self._agendar(agora)
        self.root.after(15, self._tick)

    def _mover(self, dt):
        t = self.teclas
        if not t:
            return
        if self.app.iniciar_passeio():
            self._log("Modo passeio: câmera na entrada da sala.")
        frente = ("w" in t) - ("s" in t)
        lado = ("d" in t) - ("a" in t)
        vertical = ("q" in t) - ("e" in t)
        giro = Passeio.VEL_GIRO * dt
        mudou = self.app.andar(frente, lado, vertical, dt)
        mudou |= self.app.girar_visao((("right" in t) - ("left" in t)) * giro,
                                      (("up" in t) - ("down" in t)) * giro)
        if mudou:
            self._mudou()

    def _agendar(self, agora):
        if self.trabalho is not None:
            return
        interagindo = bool(self.teclas) or (self.arrasto is not None and self.arrasto["moveu"])
        if self.pede_preview:
            self.pede_preview = False
            self._iniciar("preview", self.res_preview.get(), self.sombra_preview.get())
        elif (self.pede_alta and (self.auto_alta.get() or self.forcar_alta) and not interagindo
              and agora - self.t_mudanca >= ATRASO_ALTA):
            self.pede_alta = False
            self.forcar_alta = False
            self._iniciar("alta", self.res_final.get(), True)

    def _iniciar(self, tipo, res, sombras):
        cancelar = threading.Event()
        cam = self.app.camera.copia()
        self.trabalho = {"tipo": tipo, "res": res, "cancelar": cancelar}
        if tipo == "alta":
            self.status.configure(text=f"Renderizando {res}×{res}…")

        def progresso(f):
            if tipo == "alta":
                self.fila.put(("progresso", res, f))
            return not cancelar.is_set()

        def trabalho():
            try:
                q = self.app.renderizar_quadro(res, res, camera=cam, progresso=progresso,
                                               bloco=BLOCO_ALTA if tipo == "alta" else None, sombras=sombras)
                self.fila.put(("ok", tipo, q))
            except RenderCancelado:
                self.fila.put(("cancelado", tipo, None))
            except Exception as e:                           # mostra o erro na interface
                self.fila.put(("erro", tipo, e))
        threading.Thread(target=trabalho, daemon=True).start()

    def _receber(self):
        try:
            while True:
                msg = self.fila.get_nowait()
                if msg[0] == "progresso":
                    self.status.configure(text=f"Renderizando {msg[1]}×{msg[1]}… {msg[2] * 100:.0f}%")
                    continue
                tipo_msg, tipo, dado = msg
                self.trabalho = None
                if tipo_msg == "ok":
                    self.quadro = dado
                    self.app.ultimo_W, self.app.ultimo_H, self.app.ultima_camera = dado.W, dado.H, dado.camera
                    self._mostrar(dado)
                    rot = "Preview" if tipo == "preview" else "Render final"
                    obs = "" if dado.sombras else " (sem sombras)"
                    self.status.configure(text=f"{rot} {dado.W}×{dado.H} em {dado.tempo:.2f} s{obs}"
                                               " · clique = Pick · arraste = girar")
                elif tipo_msg == "erro":
                    self.status.configure(text=f"Erro: {dado}")
                    self._log(f"Erro no render: {dado!r}")
        except queue.Empty:
            pass

    def _mostrar(self, q):
        im = self.app.imagem_destacada(q)
        filtro = Image.BILINEAR if q.W < self.tam // 2 else Image.LANCZOS
        self.foto = ImageTk.PhotoImage(im.resize((self.tam, self.tam), filtro))
        self.canvas.itemconfigure(self.img_canvas, image=self.foto)

    def _fechar(self):
        if self.trabalho:
            self.trabalho["cancelar"].set()
        self.root.destroy()


def main():
    root = tk.Tk()
    Interface(root)
    root.mainloop()


if __name__ == "__main__":
    main()
