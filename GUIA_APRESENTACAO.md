# Guia de Apresentação (1 hora) — Museu Pokémon (Ray Casting)

Este guia foi feito para ficar aberto ao lado do código durante a apresentação de **60 minutos**. Para qualquer pergunta do tipo *"onde você codou X e como implementou?"*, use o **Índice de Busca Rápida** abaixo para ir direto ao arquivo, linha, fórmula e demonstração ao vivo.

---

## 1. Índice de Busca Rápida ("Onde está cada coisa?")

| Tema / Requisito | Arquivo e linhas | Função / Classe principal | Seção |
|---|---|---|---|
| **Coerência temática (Museu Pokémon)** | `cena_museu.py:174-413` | `construir_cena()`, `estatua_pikachu()`, `pokebola()` | [§4.1](#41-cenário-temático-e-1º-octante) |
| **1º Octante estrito ($x,y,z > 0$)** | `cena_museu.py:24-31, 412-428` | `DESLOCAMENTO`, `mundo()`, `verificar_primeiro_octante()` | [§4.1](#41-cenário-temático-e-1º-octante) |
| **Primitiva: Esfera** | `primitivas.py:63-74` | `Esfera.intersecta()`, `normal_uv()` | [§4.2](#42-primitivas-geométricas) |
| **Primitiva: Cilindro (com tampas)** | `primitivas.py:77-102` | `Cilindro.intersecta()`, `normal_uv()` | [§4.2](#42-primitivas-geométricas) |
| **Primitiva: Cone (com tampa base)** | `primitivas.py:106-132` | `Cone.intersecta()`, `normal_uv()` | [§4.2](#42-primitivas-geométricas) |
| **Primitiva: Malha (Möller-Trumbore)** | `primitivas.py:136-191` | `MalhaTriangulos._intersecta()`, `normal_uv()` | [§4.2](#42-primitivas-geométricas) |
| **Materiais (10 materiais Phong)** | `materiais.py:27-62` | `Material`, `MATERIAIS` | [§4.3](#43-materiais-phong-e-texturas-uv) |
| **Texturas UV + bilinear + mapa especular** | `materiais.py:68-126, 625-649` | `Textura._bilinear()`, `gerar_texturas()` | [§4.3](#43-materiais-phong-e-texturas-uv) |
| **Translação e Escala** | `transformacoes.py:49-56` | `translacao()`, `escala()` | [§4.4](#44-transformações-geométricas-3d) |
| **Rotações X, Y, Z** | `transformacoes.py:62-83` | `rotacao_x()`, `rotacao_y()`, `rotacao_z()` | [§4.4](#44-transformações-geométricas-3d) |
| **Rotação em eixo arbitrário (Quatérnios / Rodrigues)** | `transformacoes.py:93-140` / `cena_museu.py:318-357, 439-451` | `rotacao_quaternion()`, `rotacao_rodrigues()` | [§4.4](#44-transformações-geométricas-3d) |
| **Cisalhamento (+0.5)** | `transformacoes.py:150-155` / `cena_museu.py:292-300, 363-376` | `cisalhamento()`, cauda do Pikachu e plinto | [§4.4](#44-transformações-geométricas-3d) |
| **Espelho em plano arbitrário (+0.5)** | `transformacoes.py:165-170` / `cena_museu.py:309, 401-406` | `reflexao_plano()` (Householder), `PLANO_ESPELHO` | [§4.4](#44-transformações-geométricas-3d) |
| **Raio no espaço local e normal $(M^{-1})^T$** | `transformacoes.py:290-302` / `motor.py:174-175, 250-254` | `Transformacao.raio_para_local()`, `normal()` | [§4.4](#44-transformações-geométricas-3d) |
| **Luz Ambiente** | `luzes.py:16-22` / `motor.py:277-279` | `Ambiente` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Luz Pontual (com atenuação)** | `luzes.py:25-43` | `Pontual.amostra()` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Luz Spot (+1.0)** | `luzes.py:46-61` | `Spot.amostra()` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Luz Direcional (+0.5)** | `luzes.py:64-76` | `Direcional.amostra()` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Sombras (Shadow Rays)** | `motor.py:213-237, 286-289` | `Renderer._ocluido()` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Modelo de Phong (equação final)** | `motor.py:266-297` | `Renderer._sombrear()` | [§4.5](#45-iluminação-phong-4-luzes-e-sombras) |
| **Câmera (Eye, At, Up, d, janela)** | `camera.py:34-91` / `gui_tk.py:148-176, 294-327` | `Camera`, `base()`, `configurar()` | [§4.6](#46-câmera-eye-at-up-d-e-janela) |
| **Zoom in / Zoom out** | `camera.py:95-105` | `Camera.zoom()`, `zoom_janela()` | [§4.7](#47-projeções-zoom-pontos-de-fuga-ortográfica-e-oblíqua) |
| **Perspectiva 1, 2 e 3 Pontos de Fuga (+1.5)** | `camera.py:165-169, 198-237` | `_raios_de()`, `n_pontos_de_fuga()`, `preset_*` | [§4.7](#47-projeções-zoom-pontos-de-fuga-ortográfica-e-oblíqua) |
| **Projeção Ortográfica (+0.5)** | `camera.py:170-173, 239-243` | `preset_ortografica()` | [§4.7](#47-projeções-zoom-pontos-de-fuga-ortográfica-e-oblíqua) |
| **Projeção Oblíqua — Cavaleira e Cabinet (+0.5)** | `camera.py:174-182, 245-253` | `preset_obliqua_cavaleira()`, `preset_obliqua_cabinet()` | [§4.7](#47-projeções-zoom-pontos-de-fuga-ortográfica-e-oblíqua) |
| **Motor de Ray Casting + BVH** | `motor.py:71-122, 192-211, 310-335` | `Renderer.renderizar()`, `_construir_bvh()`, `_percorrer()` | [§4.8](#48-motor-de-ray-casting-e-aceleração-bvh) |
| **Pick (clique + contorno ciano + histórico)** | `motor.py:338-380` / `app.py:125-161` / `gui_tk.py:455-481` | `Renderer.pick()`, `imagem_destacada()`, `_pick()` | [§4.9](#49-interatividade-pick-transformações-passeio-e-gui) |
| **Transformações interativas (com pivô)** | `app.py:167-235` / `gui_tk.py:213-253, 383-399` | `Aplicacao._aplicar()`, `_pivo()` | [§4.9](#49-interatividade-pick-transformações-passeio-e-gui) |
| **Modo Passeio (1ª pessoa + colisão)** | `passeio.py:29-113` / `app.py:81-99` | `Passeio.mover()`, `colide()`, `girar()` | [§4.9](#49-interatividade-pick-transformações-passeio-e-gui) |
| **Interface Gráfica Tkinter + render cancelável** | `gui_tk.py:50-583` | `Interface`, `_tick()`, `_iniciar()`, `_receber()` | [§4.9](#49-interatividade-pick-transformações-passeio-e-gui) |
| **CLI, ≥ 500×500, folha `apresentacao.png`** | `main.py:37-96` | `folha_apresentacao()`, `main()` | [§4.10](#410-render-500500-checklist-e-testes) |
| **Checklist e Testes Automatizados** | `checklist.py`, `testes_fase2.py`, `testes_fase3_5.py`, `testes_extras.py` | `verificar()`, 41 testes unitários/regressão | [§4.10](#410-render-500500-checklist-e-testes) |

---

## 2. Cronograma Sugerido (60 minutos)

| Tempo | Duração | Bloco | O que mostrar |
|---|---:|---|---|
| **00–05 min** | 5 min | **Abertura & Visão Geral** | Mostrar `apresentacao.png` (os 6 presets 500×500) e abrir a GUI (`python main.py --gui`). Explicar a arquitetura modular (pipeline do Ray Casting). |
| **05–14 min** | 9 min | **Cenário, 1º Octante, Primitivas e Materiais** | Mostrar `cena_museu.py` (`DESLOCAMENTO`), `primitivas.py` (4 primitivas canônicas + Möller-Trumbore) e `materiais.py` (10 materiais Phong, 8 texturas UV + mapa especular no piso). |
| **14–24 min** | 10 min | **Transformações 3D + Bônus** | Explicar `Transformacao` (`M`, `M⁻¹`, normal `(M⁻¹)ᵀ`), quatérnios na Pokébola, cisalhamento no plinto e na cauda do Pikachu, espelho de Householder (`det < 0`) na Estátua B. Demonstrar ao vivo na GUI após Pick. |
| **24–33 min** | 9 min | **Iluminação e Sombras** | Mostrar `luzes.py` (Ambiente, Pontual, Spot, Direcional) e `motor.py` (`_sombrear` + `_ocluido`). Ligar e desligar cada luz ao vivo na GUI para evidenciar o efeito e a sombra de cada uma. |
| **33–44 min** | 11 min | **Câmera e Projeções** | Mostrar `camera.py`: base `(u, v, w)`, `Eye/At/Up/d/janela`. Demonstrar na GUI: presets `1`–`6` (1/2/3 PF, Ortográfica, Cavaleira, Cabinet), Zoom in/out e edição manual de `Eye/At/Up (vetor e ponto)/d/janela`. |
| **44–53 min** | 9 min | **Motor, BVH, Pick e Modo Passeio** | Explicar vetorização em NumPy + BVH em `motor.py`. Demonstrar Pick (clique em vários objetos e leitura do histórico no console), Modo Passeio (`W/A/S/D`, `Q/E`, arrastar mouse, colisão) e render progressivo cancelável. |
| **53–60 min** | 7 min | **Validação & Perguntas da Banca** | Rodar `python main.py --checklist` (18/18 OK) e as suítes de testes (`41` testes passando). Responder perguntas pontuais usando o Índice Rápido. |

---

## 3. Arquitetura Geral do Projeto

```mermaid
flowchart LR
    GUI["gui_tk.py (Tkinter)"] --> APP["app.py (Aplicacao)"]
    CLI["main.py (CLI)"] --> APP
    APP --> CAM["camera.py (Raios O, D)"]
    APP --> PAS["passeio.py (1a pessoa + colisao)"]
    APP --> MOT["motor.py (Renderer + BVH + Phong + Sombras + Pick)"]
    CENA["cena_museu.py (85 objetos, 1o octante)"] --> MOT
    MOT --> TR["transformacoes.py (M, M^-1, Quaternios, Householder)"]
    MOT --> PR["primitivas.py (Esfera, Cilindro, Cone, Malha)"]
    MOT --> MAT["materiais.py (10 materiais + 8 texturas UV)"]
    MOT --> LUZ["luzes.py (Ambiente, Pontual, Spot, Direcional)"]
```

**Ideia central da arquitetura:**
- **Zero dependências pesadas**: só **NumPy** (álgebra linear vetorizada), **Pillow** (texturas/PNG) e **Tkinter** (GUI).
- **Separação limpa**: `app.py` concentra toda a lógica de controle sem depender de Tkinter, permitindo testar tudo automaticamente (`testes_*.py`, `checklist.py`) e rodar tanto por CLI quanto por GUI.
- **Desempenho**: um render `500×500` completo (85 objetos + 4 luzes + sombras) leva ~2 s graças à vetorização em lotes no NumPy e à aceleração por **BVH**.

---

## 4. Guia Detalhado Elemento por Elemento

### 4.1 Cenário Temático e 1º Octante

- **Onde foi codado:**
  - Tema e montagem completa: `cena_museu.py:174-413` (`construir_sala`, `pintura`, `estatua_pikachu`, `pokebola`, `vitrine_pokebola`, `plinto_inclinado`, `colunas`, `construir_cena`, `holofote_fisico`, `montar_cena`).
  - 1º Octante estrito: `cena_museu.py:24-31` (`DESLOCAMENTO = (1.0, 1.0, 1.0)`, `mundo()`) e `cena_museu.py:419-428` (`verificar_primeiro_octante()`).
- **Como foi implementado:**
  - A sala tem dimensões $10 \times 4 \times 10$ m em coordenadas locais ($x, z \in [0, 10]$, $y \in [0, 4]$). No final de `construir_cena()` (`cena_museu.py:413`), **todos os 85 objetos** são transladados por `(1, 1, 1)`, ocupando $x, z \in [1, 11]$ e $y \in [1, 5]$.
  - `verificar_primeiro_octante()` transforma os **8 cantos da AABB local** de cada objeto pela matriz $M$ (`ObjetoCena.bbox_mundo()`, linhas 134–141) e verifica se o canto mínimo satisfaz $x, y, z > 0$ estritamente (menor coordenada da cena inteira = `(1.00, 1.00, 1.00)`).
  - Piso, paredes e teto são cascas de **uma face** (`dupla_face=False`, `cena_museu.py:177`): visíveis só por dentro, o que permite que a projeção ortográfica de cima mostre o interior da galeria sem o teto tampar a visão.
  - A claraboia no teto (`_claraboia()`, linhas 160–166) é um recorte feito por 4 faixas de teto posicionado matematicamente para que a luz solar direcional caia exatamente em `SOL_ALVO_PISO`.
- **Como demonstrar ao vivo:**
  - Rodar `python cena_museu.py` (imprime todos os 85 objetos com `bbox_mundo` e confirma `1º octante: OK`) ou mostrar no `--checklist`.
  - Na GUI, mover um objeto além de $x \le 0$ para mostrar que `app.py:178-179` até emite um **AVISO** no console se alguma peça sair do 1º octante!

---

### 4.2 Primitivas Geométricas

- **Onde foi codado:** `primitivas.py:1-203`
  - **Esfera** (`Esfera`, linhas 63–74) — 29 objetos na cena (metades da Pokébola, cabeça/corpo/olhos/bochechas/patas/braços dos Pikachus, lâmpada).
  - **Cilindro** (`Cilindro`, linhas 77–102) — 20 objetos (pedestal, faixa e botão da Pokébola, colunas, bases das estátuas, corpo do holofote).
  - **Cone** (`Cone`, linhas 106–132) — 11 objetos (orelhas e pontas pretas dos Pikachus, Pedra Água formada por 2 cones base-a-base, suporte do holofote).
  - **Malha de Triângulos** (`MalhaTriangulos`, linhas 136–191) — 25 objetos (piso, paredes, 4 faixas de teto, 5 molduras 3D com 48 triângulos cada em `malha_moldura()`, 5 telas, plinto inclinado, 6 segmentos da cauda em raio).
- **Como foi implementado:**
  - Todas vivem no **espaço canônico** (unitário) e recebem lotes vetorizados de $N$ raios `(O, D)` com $P(t) = O + tD$, aceitando apenas $t > T_{\min} = 10^{-6}$ (`_melhor()`, linhas 48–55).
  - **Esfera** (centro origem, raio 1): resolve $\|O + tD\|^2 = 1 \Rightarrow (D\cdot D)t^2 + 2(O\cdot D)t + (O\cdot O - 1) = 0$. Normal local $= P$; UV esférico $(u, v)$ via `arctan2` e `arcsin`.
  - **Cilindro** (eixo $Y$, raio 1, $y \in [0, 1]$): quadrática em $X, Z$ ($D_x^2 + D_z^2$) filtrada por $0 \le y \le 1$, mais interseção com os planos das tampas $y=0$ (parte 1, $N=(0,-1,0)$) e $y=1$ (parte 2, $N=(0,1,0)$) dentro do disco $x^2+z^2 \le 1$.
  - **Cone** (eixo $Y$, base raio 1 em $y=0$, ápice em $y=1$): equação $x^2 + z^2 = (1-y)^2$ resolvida como quadrática, filtrada em $0 \le y \le 1$, mais tampa inferior em $y=0$. Normal lateral pelo gradiente: $(x, 1-y, z)$.
  - **Malha** (`_intersecta`, linhas 161–177): algoritmo de **Möller-Trumbore** totalmente vetorizado (calcula coordenadas baricêntricas $u, v$ e $t$ por produto vetorial/escalar; aceita se $|\det| > 10^{-12}, u \ge 0, v \ge 0, u+v \le 1, t > T_{\min}$), dividido em lotes de até `LIMITE_PARES = 300_000` pares `(raio, triângulo)` para limitar uso de RAM. Em `normal_uv()` (linhas 179–191), interpola UV pelas coordenadas baricêntricas.
- **Como demonstrar ao vivo:**
  - Dar **Pick** em 4 peças diferentes na GUI e mostrar no console a linha `primitiva :`:
    1. Pokébola vermelha → `esfera`
    2. Pedestal ou botão → `cilindro`
    3. Orelha do Pikachu ou Pedra Água → `cone`
    4. Piso, moldura ou cauda do Pikachu → `malha`

---

### 4.3 Materiais (Phong) e Texturas UV

- **Onde foi codado:** `materiais.py:27-649`
  - **10 materiais distintos** + lâmpada emissiva: `materiais.py:27-62` (`Material`, `MATERIAIS`).
  - **Amostragem bilinear e modos `repetir` / `borda`**: `materiais.py:68-126` (`Textura._bilinear`, `amostrar`, `amostrar_especular`).
  - **Texturas procedurais**:
    - Piso xadrez de mármore com turbulência fractal + **mapa especular** (rejunte fosco vs. mármore polido): `materiais.py:162-215` (`tex_piso_marmore`).
    - Parede de cantaria sem emenda (periódica): `tex_parede_pedra()`.
    - 5 quadros temáticos (`mapa_kanto`, `pikachu`, `pokebolas`, `quem_e`, `torre`) gerados na **proporção exata em metros** da tela (`proporcoes_quadros()` em `cena_museu.py:211-215`, `gerar_texturas()` em `materiais.py:643-649`) para zero distorção.
    - Pokébola (`tex_pokebola_esfera`, `materiais.py:601-609`): depende apenas da latitude $v$ (oclusão suave perto da faixa preta), evitando emenda em $u$ e distorção nos polos.
- **Como foi implementado:**
  - Cada material tem $(k_a, k_d, k_s, m)$ únicos — ex.: `pedra` fosca ($k_s=0.03, m=4$), `vidro` concentrado ($k_s=1.0, m=220$), `ouro` com brilho especular tingido `cor_espec=(1.0, 0.86, 0.55)`.
  - Em `_bilinear()` (`materiais.py:95-116`), interpola os 4 texels vizinhos $(c_{00}, c_{10}, c_{01}, c_{11})$ com pesos $(f_x, f_y)$. O modo `"borda"` (clamp-to-edge) nos quadros impede que a interpolação vaze a borda oposta da imagem para dentro da moldura.
  - Em `motor.py:256-259, 272`, o albedo é `cor_material * textura(uv)` e o brilho especular é modulado por `ks * k_esp(uv)`.
- **Como demonstrar ao vivo:**
  - Aproximar com Zoom ou Modo Passeio do piso de mármore (mostrar veios e reflexo interrompido no rejunte), da Pokébola brilhante (`plastico_vermelho`, $m=160$), do pedestal (`marmore`), da moldura (`ouro`) e da Pedra Água (`vidro`, $m=220$).

---

### 4.4 Transformações Geométricas 3D

- **Onde foi codado:**
  - Núcleo matemático e matrizes $4 \times 4$: `transformacoes.py:49-316`.
  - Uso na cena: `cena_museu.py` (procure por `[REQUISITO]`).
  - Uso interativo na GUI (em torno do pivô da base do grupo): `app.py:167-229`.
- **Como foi implementado:**
  - **Convenção**: coordenadas homogêneas (pontos $w=1$, vetores $w=0$), vetores-coluna $p' = M p$, sistema destro ($Y$ para cima).
  - **Composição imutável (`Transformacao`, `transformacoes.py:218-314`)**: cada operação pré-multiplica `N @ self.M` (aplicada na ordem escrita: `S → R → T` vira $M = T \cdot R \cdot S$), já pré-computa `self.Minv = inv(M)` e registra `ops` para o histórico exibido no Pick.
  - **Translação / Escala / Rotações X, Y, Z**: matrizes clássicas $4 \times 4$ em `transformacoes.py:49-83`.
  - **Rotação em eixo arbitrário (Obrigatório — Quatérnios + Rodrigues)**:
    - `quat_eixo_angulo()` (`transformacoes.py:112-116`): $q = (\cos\frac{\theta}{2},\, \hat{k}\sin\frac{\theta}{2})$.
    - `quat_para_matriz3()` (`transformacoes.py:130-136`): converte $q = (w, x, y, z)$ na matriz de rotação $3\times 3$.
    - `rotacao_quaternion()` (`transformacoes.py:139-140`): aplica em torno de um pivô via $T(p)\cdot R \cdot T(-p)$.
    - Também existe `rotacao_rodrigues()` (`transformacoes.py:101-109`), usada inclusive para validar equivalência.
    - **Onde aparece na cena**: Pokébola inclinada $28^\circ$ no eixo oblíquo `EIXO_POKEBOLA = (0.35, 0.25, -1.0)` (`cena_museu.py:318-319, 356`) e corpo/suporte do holofote alinhado ao vetor do spot (`cena_museu.py:439-451`).
  - **Cisalhamento (Bônus +0.5)**:
    - `cisalhamento(xy, xz, yx, yz, zx, zy)` (`transformacoes.py:150-155`): preenche os 6 termos fora da diagonal da matriz $3\times 3$ (ex.: $x' = x + k_{xy}\cdot y$).
    - **Onde aparece na cena**: `plinto_inclinado` (`xy=0.5`, `cena_museu.py:368`) e os **3 segmentos da cauda em raio** do Pikachu (`xy=-1.3, +1.2, -0.95`, `cena_museu.py:294-299`).
  - **Espelho em plano arbitrário (Bônus +0.5)**:
    - `reflexao_plano(p0, normal)` (`transformacoes.py:165-170`): reflexão de **Householder** $H = I - 2\hat{n}\hat{n}^T$, deslocada para passar por $p_0$: $M = T(p_0)\cdot H \cdot T(-p_0)$, com $\det(M) = -1$ (inverte orientação).
    - **Onde aparece na cena**: `PLANO_ESPELHO` (`cena_museu.py:309`) é um plano vertical **oblíquo** (normal girada $10^\circ$ em relação a $X$, passando pelo centro da Pokébola). `TB = TA.espelhar(*PLANO_ESPELHO)` (`cena_museu.py:404`) gera toda a `estatua_B_espelho` como reflexo da `estatua_A` (note o braço acenando e a cauda invertidos!).
  - **Integração elegante no Ray Casting**:
    - Em vez de deformar primitivas, o raio vai ao espaço local da primitiva canônica via $O_l = M^{-1} O$ e $D_l = M^{-1} D$ (**sem normalizar $D_l$**, para o parâmetro $t$ ser idêntico no espaço local e no mundo! — `transformacoes.py:294-302`, `motor.py:174-175`).
    - A normal volta para o mundo multiplicada pela **transposta da inversa**: $N_w = \text{normalizar}((M^{-1})^T N_l)$ (`transformacoes.py:290-292`, `motor.py:252-254`). Isso trata escala não uniforme, cisalhamento e espelho automaticamente sem código especial.
- **Como demonstrar ao vivo:**
  - Dar Pick na `estatua_B_espelho` (console mostra `[det(M) < 0: espelhado]` e o histórico completo com `Espelho(...)`), na Pokébola (`RotEixo(...)`) e no `plinto_inclinado` (`Cis(xy=0.5)`).
  - Dar Pick na `estatua_A` e aplicar ao vivo na GUI: Translação, Escala, Rotação X/Y/Z, Eixo arbitrário, Cisalhamento, Espelho e depois **"Resetar cena"**.

---

### 4.5 Iluminação (Phong), 4 Luzes e Sombras

- **Onde foi codado:**
  - Definição das 4 luzes: `luzes.py:16-76` (`Ambiente`, `Pontual`, `Spot`, `Direcional`).
  - Instanciação na cena: `cena_museu.py:461-477` (`montar_cena`).
  - Sombreamento de Phong e Shadow Rays: `motor.py:213-237` (`_ocluido`) e `motor.py:266-297` (`_sombrear`).
- **Como foi implementado:**
  - **Equação de Phong (`motor.py:266-297`)**:
    $$I = k_a I_a c_{\text{albedo}} + \sum_{\text{luzes visíveis}} I_{\text{luz}} \cdot f_{\text{aten}} \Big( k_d (N\cdot L)\, c_{\text{albedo}} + k_s\, k_{\text{esp}}(u,v)\, \max(R\cdot V, 0)^m\, c_{\text{espec}} \Big) + e\cdot c_{\text{albedo}}$$
    com $R = 2(N\cdot L)N - L$ e $V = -D$, seguido de **correção gama** ($\gamma = 2.2$) em `motor.py:334`.
  - **4 fontes luminosas**:
    1. **Ambiente** (`luzes.py:16-22`): luz fria azulada, termo $k_a I_a$, sem direção nem sombra.
    2. **Pontual** (`luzes.py:25-43`): lâmpada quente sobre a Pokébola, direção $L = \widehat{P_{\text{luz}} - P}$ e atenuação quadrática $\frac{1}{c_0 + c_1 d + c_2 d^2}$.
    3. **Spot** (`luzes.py:46-61`, **+1.0**): herda de `Pontual`, testa ângulo $\alpha$ entre $-L$ e o eixo do holofote; se $\cos\alpha \ge \cos\theta_{\text{abertura}}$, multiplica a atenuação por $\cos^e(\alpha)$, senão $0$.
    4. **Direcional** (`luzes.py:64-76`, **+0.5**): sol entrando pela claraboia; direção $L = -\hat{d}_{\text{sol}}$ constante, fator $= 1$, distância $= \infty$.
  - **Sombras (`_ocluido`, `motor.py:213-237, 286-289`)**:
    - Lança um **shadow ray** de $P + \varepsilon N$ ($\varepsilon = 10^{-3}$ evita *shadow acne*) na direção $L$ até $t_{\max} = d_{\text{luz}} - 10^{-4}$ ($\infty$ para a direcional), acelerado por uma BVH exclusiva dos objetos com `projeta_sombra=True` (`bvh_sombra`; lâmpada e holofote têm `projeta_sombra=False` para não bloquearem a própria luz).
    - Se algum objeto bloqueia antes da luz, os termos difuso e especular daquela luz são descartados (mantendo apenas a luz ambiente e as demais luzes visíveis).
- **Como demonstrar ao vivo:**
  - Na GUI, desmarcar todas as caixas de luz e ligar **uma por vez**:
    1. Só **Ambiente**: cena plana sem sombras.
    2. Só **Pontual**: sombra circular da Pokébola no pedestal e das estátuas.
    3. Só **Spot**: cone dourado focado exatamente na Pokébola.
    4. Só **Direcional**: mancha de luz solar quadrada entrando pela claraboia no piso.

---

### 4.6 Câmera (Eye, At, Up, d e janela)

- **Onde foi codado:**
  - Classe `Camera`: `camera.py:34-91` (`__init__`, `base`, `configurar`).
  - Controlador: `app.py:57-78` (`aplicar_preset`, `zoom`, `orbitar`, `configurar_camera`, `descricao_camera`).
  - Interface editável ao vivo: `gui_tk.py:148-176` (seção *"Parâmetros da câmera"*), `gui_tk.py:294-327` (`_sincronizar_camera`, `_aplicar_camera`).
- **Como foi implementado:**
  - **Sistema ortonormal destro da câmera** (`Camera.base()`, `camera.py:51-55`):
    $$w = \frac{\text{Eye} - \text{At}}{\|\text{Eye} - \text{At}\|}, \qquad u = \frac{\text{Up} \times w}{\|\text{Up} \times w\|}, \qquad v = w \times u$$
    A câmera olha na direção $-w$, com $u$ apontando para a direita da imagem e $v$ para cima.
  - **Parâmetros adicionais**:
    - `d`: distância focal do plano de projeção ($z_{\text{cam}} = -d$).
    - `janela = (xmin, xmax, ymin, ymax)`: limites do campo de visão no plano da câmera. Se omitida no construtor, é derivada de `d` e `fov` por $\text{meia} = d\tan(\text{fov}/2)$.
  - **Suporte a `Up` vetor E `Up` ponto**:
    - Em `Camera.configurar(..., up_como_ponto=False)` (`camera.py:60-91`), se `up_como_ponto=True`, converte $\vec{v}_{up} = \text{Up}_{\text{ponto}} - \text{Eye}$ antes de validar e construir a base.
    - Validações atômicas antes de aplicar: recusa `Eye == At`, `Up` nulo ou colinear a `Eye - At`, `d <= 0` e `xmin >= xmax` ou `ymin >= ymax`.
- **Como demonstrar ao vivo:**
  - Na seção **"Parâmetros da câmera"** da GUI:
    - Mudar `Up` para `(0.3, 1, 0)` e clicar **"Aplicar câmera"** → a câmera gira em torno do eixo de visada (efeito *roll* / horizonte inclinado).
    - Marcar a caixinha **"Ponto"** ao lado de `Up` → mostrar que o valor converte automaticamente para `Eye + Up` (ponto no mundo) e aplicar um ponto alterado.
    - Alterar `Dist. d` (ex.: `1.0` → `1.8`) ou `Janela X/Y` (ex.: `-1.5` a `1.5`) e clicar **"Aplicar câmera"** para provar o controle direto sobre ambos os parâmetros do item 2.2.

---

### 4.7 Projeções, Zoom, Pontos de Fuga, Ortográfica e Oblíqua

- **Onde foi codado:** `camera.py:95-105` (zoom), `camera.py:144-184` (geração de raios), `camera.py:198-253` (pontos de fuga e presets).
- **Como foi implementado:**
  - Para cada pixel $(p_x, p_y)$ da imagem $W \times H$, mapeia o centro do pixel para $(x, y)$ na janela `[xmin, xmax] × [ymin, ymax]` (`camera.py:144-158`):
    $$x = x_{\min} + \frac{p_x + 0.5}{W}(x_{\max} - x_{\min}), \qquad y = y_{\max} - \frac{p_y + 0.5}{H}(y_{\max} - y_{\min})$$
  - **Perspectiva** (`camera.py:165-169`): todos os raios saem do mesmo ponto $O = \text{Eye}$ com direção normalizada $D = \widehat{-d\,w + x\,u + y\,v}$.
  - **Zoom in / out** (`camera.py:95-105`):
    - Perspectiva: multiplica `d` por `fator` mantendo a janela fixa (aumentar `d` fecha o cone de visão → **zoom in**; diminuir `d` abre → **zoom out**). Também há `zoom_janela()`, que divide `(xmin..ymax)` por `fator`.
    - Ortográfica/oblíqua: divide `(xmin..ymax)` por `fator`.
  - **1, 2 e 3 Pontos de Fuga (+1.5)** (`camera.py:198-237`):
    - Um eixo do mundo $e \in \{e_x, e_y, e_z\}$ tem ponto de fuga finito quando **não** é paralelo ao plano da imagem, isto é, $|e \cdot w| > 0$. `n_pontos_de_fuga()` conta exatamente isso!
    - **1 PF** (`preset_1_ponto_fuga`, tecla `1`): `Eye=(6, 2.9, -2)`, `At=(6, 2.9, 6)` → visada paralela a $Z$, só linhas em $Z$ convergem.
    - **2 PF** (`preset_2_pontos_fuga`, tecla `2`): `Eye=(9, 2.9, -0.3)`, `At=(4.6, 2.9, 8)` → câmera girada na horizontal na mesma altura ($y = 2.9$), linhas em $X$ e $Z$ convergem; verticais ($Y$) continuam paralelas.
    - **3 PF** (`preset_3_pontos_fuga`, tecla `3`): `Eye=(8.6, 1.35, 1.5)`, `At=(5.4, 3.5, 6.3)` → câmera inclinada para cima, todos os 3 eixos ($X, Y, Z$) convergem!
  - **Ortográfica (+0.5)** (`camera.py:170-173, 239-243`, tecla `4`):
    - Raios paralelos e perpendiculares ao plano de projeção: $O = \text{Eye} + x\,u + y\,v$, $D = -w$. Sem convergência nem redução por distância (vista isométrica de "casa de bonecas").
  - **Oblíqua — Cavaleira e Cabinet (+0.5)** (`camera.py:174-182, 245-253`, teclas `5` e `6`):
    - Raios paralelos, mas **inclinados** em relação ao plano de projeção: $D = \widehat{-w - k(\cos\alpha\,u + \sin\alpha\,v)}$. A origem é compensada por $s_0\,k(\cos\alpha\,u + \sin\alpha\,v)$ para que o plano de projeção passe por `At`.
    - **Cavaleira**: $k = 1.0, \alpha = 45^\circ$ (profundidade em escala 1:1).
    - **Cabinet**: $k = 0.5, \alpha = 30^\circ$ (profundidade reduzida à metade, visualmente mais natural).
- **Como demonstrar ao vivo:**
  - Pressionar teclas `1`, `2`, `3`, `4`, `5`, `6` em sequência, apontando no console a confirmação automática do número de pontos de fuga / parâmetros $(k, \alpha)$ e mostrando a diferença visual entre Cavaleira e Cabinet.
  - Usar `Zoom +` / `Zoom −` (ou roda do mouse) tanto na perspectiva (observar `d` mudar) quanto na ortográfica (observar `Janela X/Y` mudar).

---

### 4.8 Motor de Ray Casting e Aceleração (BVH)

- **Onde foi codado:** `motor.py:49-237, 310-335`.
- **Como foi implementado:**
  - **Pré-preparo (`_preparar`, linhas 132–158)**: pré-calcula $A = M^{-1}_{3\times 3}$, $b = M^{-1}_{0:3,3}$, $A^T$, AABB no mundo e constrói duas **BVHs** (árvores binárias de caixas envolventes): `bvh` (todos os objetos móveis/sólidos) e `bvh_sombra` (apenas os que projetam sombra). As cascas da sala (`dupla_face=False`) ficam em `planos`, pois suas caixas englobam a sala toda.
  - **Construção da BVH (`_construir_bvh`, linhas 85–101)**: divide objetos pela mediana dos centros ao longo do eixo mais longo até folhas com no máximo 2 objetos.
  - **Travessia vetorizada (`_percorrer`, linhas 104–121 + `_caixa_raios`, linhas 71–82)**: teste *slab* vetorizado em NumPy filtra o lote de raios em cada nó; só os raios que atingem a caixa descem aos filhos.
  - **Loop em blocos cancelável (`renderizar`, linhas 310–335)**: processa a imagem em blocos (`BLOCO_PIXELS` ou `BLOCO_ALTA = 50_000`), atualiza `ids_buffer` (usado pelo destaque do Pick) e checa `progresso(fração)`. Se a GUI sinalizar cancelamento, lança `RenderCancelado` imediatamente.
- **Como demonstrar ao vivo:**
  - Mostrar `testes_extras.py` (`teste_bvh_igual_forca_bruta`), que comprova pixel a pixel que `Renderer(cena, usar_bvh=True)` produz resultado idêntico a `usar_bvh=False`.

---

### 4.9 Interatividade: Pick, Transformações, Passeio e GUI

- **Pick (Item 5.1 — Obrigatório):**
  - **Onde:** `motor.py:338-380` (`Renderer.pick`, `formatar_pick`), `app.py:125-161` (`Aplicacao.pick`, `imagem_destacada`), `gui_tk.py:455-481` (`_pick`).
  - **Como:** ao clicar no canvas em `(x, y)`, converte para o pixel `(px, py)` na resolução do último quadro renderizado (`q.W, q.H`), lança **um único raio** via `camera.raio_pixel()` e acha o impacto mais próximo.
  - Identifica objeto, grupo, primitiva, material, textura, ponto 3D, normal, distância, UV e **histórico ordenado de transformações**.
  - Destaca o grupo selecionado em ciano (`imagem_destacada`) em 2D usando `q.ids` (dilatação − erosão da máscara binária = contorno de 1 px), **sem precisar re-renderizar a cena**!
- **Transformações em grupo com pivô:**
  - **Onde:** `app.py:167-235` (`_pivo`, `_aplicar`, `transladar`, `escalar`, `rotacionar`, `rotacionar_eixo`, `cisalhar`, `espelhar`, `resetar_cena`).
  - **Como:** calcula o pivô no centro da base da AABB do grupo e aplica $M' = T(p)\cdot N\cdot T(-p)\cdot M$ em todas as peças do grupo (assim girar/escalar mantém a estátua apoiada no chão) e atualiza os obstáculos de colisão do modo passeio.
- **Modo Passeio (Extra):**
  - **Onde:** `passeio.py:29-113` (`Passeio`).
  - **Como:** trata a câmera como esfera de raio $0.30$ m, subdivide movimentos maiores que `SUBPASSO = 0.10` m e resolve colisão **eixo a eixo** (`X`, `Z`, `Y`), fazendo a câmera deslizar suavemente ao longo de paredes e obstáculos sem atravessar nada.
- **GUI Tkinter (Item 5.2 — Bônus +0.5 a +1.0):**
  - **Onde:** `gui_tk.py:50-583`.
  - **Como:** o render roda em **thread separada** comunicando-se por `queue.Queue` + laço `_tick()` a cada 15 ms (a janela nunca trava). Em movimento gera preview rápido (`160×160`); ao parar por `0.35 s`, dispara automaticamente o render em alta (`500×500`, `600×600` ou `800×800`), cancelando-o no meio se o usuário voltar a interagir.

---

### 4.10 Render ≥ 500×500, Checklist e Testes

- **Onde foi codado:**
  - `main.py:50-96`: exige `res >= 500` para render final (linha 70), salva cada preset PNG e monta `apresentacao.png`.
  - `checklist.py`: verifica programaticamente todos os 18 requisitos reais na cena/código (não é texto fixo — testa sombra, octante, Pick, zoom, colisão, `det(M)<0`, projeções).
  - `testes_fase2.py` (7 testes), `testes_fase3_5.py` (17 testes), `testes_extras.py` (17 testes) = **41 testes automatizados**.

---

## 5. Perguntas Difíceis da Banca (e Respostas Prontas)

1. **"Por que você NÃO normaliza a direção $D_l = M^{-1} D$ do raio no espaço local?"**  
   Porque $P_{\text{mundo}}(t) = O + tD \iff M^{-1}P_{\text{mundo}}(t) = M^{-1}O + t(M^{-1}D) = O_l + tD_l$. Mantendo $D_l$ sem normalizar, o parâmetro $t$ encontrado na primitiva canônica já é o mesmo $t$ do mundo — facilita comparar profundidades entre objetos com escalas diferentes (`transformacoes.py:294-302`).

2. **"Por que a normal usa $(M^{-1})^T$ e não $M$?"**  
   Uma normal $N$ satisfaz $N^T v = 0$ para qualquer tangente $v$. Se $v' = M v$, então $(N')^T (Mv) = 0 \implies N' = (M^{-1})^T N$. Para rotações puras $(M^{-1})^T = M$, mas em **escala não uniforme** (elipsoides do Pikachu) ou **cisalhamento** (plinto/cauda), usar $M$ deixaria a normal inclinada e quebraria a iluminação (`transformacoes.py:290-292`, `motor.py:252`).

3. **"O que acontece com as normais quando você aplica o espelho ($\det(M) < 0$)?"**  
   Como $H = I - 2nn^T$ é ortogonal simétrica, $(H^{-1})^T = H$, então $(M^{-1})^T$ reflete a normal corretamente; além disso, em `motor.py:262-263`, garantimos que a normal aponte sempre para o lado do observador (`N · D < 0`) para objetos dupla-face, evitando faces escurecidas pela inversão de orientação das malhas refletidas.

4. **"Como você evitou *shadow acne* (auto-sombra serrilhada)?"**  
   Deslocando a origem do shadow ray em `P + EPS_SOMBRA * N` com `EPS_SOMBRA = 1e-3` (`motor.py:27, 287`), além de exigir `t > T_MIN = 1e-6` nas interseções (`primitivas.py:25`).

5. **"Como funciona o 'Up point' vs. 'Up vector' na sua câmera?"**  
   O padrão do `Camera` usa `up` como vetor de direção `(0, 1, 0)` na base $u = \widehat{\text{up}\times w}$. Na GUI e em `Camera.configurar(..., up_como_ponto=True)` (`camera.py:66-67`), marcando **"Ponto"**, o sistema calcula $\vec{v}_{up} = \text{Up}_{\text{ponto}} - \text{Eye}$ — atendendo literalmente às duas convenções.

6. **"Por que na vista ortográfica de cima o teto não cobre a sala?"**  
   As paredes, piso e teto têm `dupla_face=False` (`cena_museu.py:177`): em `motor.py:177-185`, o motor faz *back-face culling* ($N_l \cdot D_l < 0$), descartando faces vistas por fora. Como a normal do teto aponta para baixo, raios vindos de cima atravessam o teto e mostram a galeria por dentro.

7. **"Como você garante que a iluminação funciona corretamente com texturas?"**  
   A textura fornece o albedo $c_{\text{tex}}(u,v)$ via amostragem bilinear, multiplicado pela cor base do material (`motor.py:257`), entrando nos termos ambiente e difuso de Phong; o piso ainda usa um **mapa especular** $k_{\text{esp}}(u,v)$ (`motor.py:258-259, 272`) para deixar o rejunte fosco e o mármore polido.

---

## 6. Cola Rápida de Comandos e Atalhos

```powershell
# Interface gráfica (principal para a apresentação)
python main.py --gui

# Checklist completo (verifica 18/18 itens e renderiza 500x500)
python main.py --checklist

# Todos os 6 presets em 500x500 + folha apresentacao.png
python main.py

# Pick direto pela linha de comando
python main.py --preset 1pf --pick 250 273

# Suítes de testes automatizados (41 testes)
python testes_fase2.py; python testes_fase3_5.py; python testes_extras.py
```

**Atalhos na GUI:** `1`–`6` presets · `+`/`-` ou roda do mouse = zoom · **Clique** = Pick · **Arrastar** = girar visão · `W/A/S/D` andar · `Q/E` subir/descer · Setas = girar/olhar · `F5` = forçar render final.
