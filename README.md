# Museu Pokémon - Motor de Ray Casting em Python

Galeria Pokémon numa sala de museu: Pokébola no pedestal central sob um holofote, par de
estátuas do Pikachu (uma é o espelho da outra), cinco quadros temáticos com moldura 3D,
colunas, plinto inclinado com uma "Pedra Água", claraboia e quatro tipos de luz.
Só precisa de **NumPy** e **Pillow**. A interface gráfica usa **Tkinter**, que vem com o Python
(no Linux pode ser preciso instalar `python3-tk`).

## Como usar

```
python main.py --gui            # interface Tkinter (modo passeio, Pick, transformações)
python main.py --checklist      # verifica TODOS os requisitos e renderiza 500x500
python main.py                  # renderiza os 6 presets (500x500) em ./saida + apresentacao.png
python main.py --res 600        # resolução final (>= 500)
python main.py --rapido         # 200x200 para testes
python main.py --preset 2pf --pick 250 300   # Pick no pixel (250, 300)

python testes_fase2.py; python testes_fase3_5.py; python testes_extras.py
```

Um render de 500x500 leva cerca de 2 s (85 objetos, NumPy vetorizado, BVH, com sombras);
o preview de 160x160 leva cerca de 0,2 s.

## Controles da interface (apresentação)

| Ação | Como |
|---|---|
| Presets de projeção | botões ou teclas **1** (1 PF), **2** (2 PF), **3** (3 PF), **4** (ortográfica), **5** (cavaleira), **6** (cabinet) |
| Zoom in / out | botões, **roda do mouse** ou **+ / -** |
| Pick | **clique** na imagem: o objeto fica contornado em ciano e o console mostra nome, primitiva, material, ponto, normal e o histórico de transformações |
| Modo passeio | botão "Entrar no museu" ou simplesmente começar a andar |
| Andar | **W / S** frente e trás, **A / D** de lado, **Q / E** sobe e desce |
| Girar a visão | **← / →** (e **↑ / ↓** para olhar para cima e para baixo) ou **arrastar** o mouse |
| Render final | automático ao parar de se mexer; **F5** ou botão força |
| Luzes | caixas Ambiente / Pontual / Spot / Direcional |
| Transformar o objeto do Pick | translação, escala, rotação X/Y/Z, eixo arbitrário, cisalhamento, espelho em plano de normal livre, "Resetar cena" |

Enquanto a câmera se move, a imagem é refeita em baixa resolução (120/160/200, à escolha);
quando teclado e mouse ficam parados por cerca de 0,35 s ela é refeita automaticamente em
alta resolução (500/600/800). Se o movimento recomeçar, o render em alta é cancelado.

## Arquivos

| Arquivo | Conteúdo | Itens |
|---|---|---|
| `transformacoes.py` | matrizes 4x4, quatérnios/Rodrigues, cisalhamento, espelho (Householder), classe `Transformacao` (M, M⁻¹, normal `(M⁻¹)ᵀN`, histórico das operações) | 1.2, 1.4 |
| `primitivas.py` | esfera, cilindro, cone e malha de triângulos (Möller-Trumbore em lotes), com normal e UV | 1.3.1 |
| `materiais.py` | 10 materiais de Phong + lâmpada; texturas procedurais (mármore, cantaria, 5 quadros, Pokébola); amostragem bilinear com modo *repetir* ou *borda* e mapa especular | 1.3.2, 1.3.3 |
| `luzes.py` | ambiente, pontual (atenuação), spot (θ e cos^e α), direcional | 1.5 |
| `camera.py` | Eye/At/Up, distância focal d, janela, perspectiva, ortográfica, oblíqua (cavaleira/cabinet), zoom, presets de 1/2/3 pontos de fuga, giro em 1ª pessoa | 2, 3 |
| `motor.py` | BVH, interseção com a cena, Phong, shadow rays, Pick, buffer de objetos por pixel, render cancelável | 4, 5.1, 6 |
| `cena_museu.py` | monta a galeria e verifica o 1º octante | 1.1, 1.2 |
| `passeio.py` | modo passeio: andar, girar e colisão com paredes, piso, teto e objetos | extra |
| `app.py` | controlador sem GUI (presets, zoom, passeio, luzes, Pick com destaque, transformações) | 5 |
| `gui_tk.py` | interface Tkinter | 5.2 |
| `checklist.py` | verificação automática de todos os requisitos | - |
| `main.py` | linha de comando: presets, folha de apresentação, Pick, checklist | 6 |

## Convenções

- Sistema destro, Y para cima. A cena é montada em coordenadas locais da sala (chão em y = 0)
  e transladada inteira de **(1, 1, 1)**: no mundo a sala ocupa `x, z ∈ [1, 11]` e `y ∈ [1, 5]`,
  então todo objeto fica com **x > 0, y > 0 e z > 0** (1º octante estrito). O lado `z = 1`
  é aberto e os presets ficam fora dele. `cena_museu.mundo(x, y, z)` converte local → mundo.
- Olhando para `+z`, o eixo `+x` aparece à **esquerda** da imagem (consequência do sistema destro).
- Pontos usam `w = 1` e direções `w = 0`. Ângulos em graus.
- No ray casting o raio é levado ao espaço local com `M⁻¹` (direção **sem normalizar**, para o `t`
  valer nos dois espaços); a normal volta com `(M⁻¹)ᵀ`. Isso trata cisalhamento e espelho sem código extra.
- Teto, piso e paredes são "cascas" de uma face só (visíveis por dentro). Por isso a vista
  ortográfica de cima mostra o interior, e a claraboia deixa a luz do sol entrar.
- Sombras: um shadow ray de `P + εN` até cada luz; se algo bloqueia antes da luz, os termos
  difuso e especular dela são ignorados (a ambiente fica). Lâmpada e holofote não projetam sombra.
- Aceleração: os objetos ficam numa BVH (caixas alinhadas aos eixos, divisão na mediana);
  as cascas da sala são testadas à parte. `Renderer(cena, usar_bvh=False)` faz força bruta
  (os testes comparam os dois).

## Onde está cada requisito

Procure por `[REQUISITO]` no código: as definições estão em `transformacoes.py`, os usos na
cena em `cena_museu.py` e os da interface em `app.py`. `python main.py --checklist` confere tudo.

- **1º octante**: `cena_museu.DESLOCAMENTO = (1, 1, 1)` e `verificar_primeiro_octante()` (estrito,
  cobre também holofote e lâmpada).
- **Primitivas**: esfera (Pokébola, cabeça, corpo e olhos do Pikachu), cilindro (pedestal, faixa e
  botão da Pokébola, colunas, bases), cone (orelhas do Pikachu, Pedra Água, suporte do holofote),
  malha (piso, paredes, teto, molduras 3D, telas, plinto, cauda em raio).
- **Materiais**: mármore, mármore polido (piso), ouro, pedra, vidro, tela, plástico vermelho,
  plástico branco, borracha preta, cerâmica amarela (coeficientes diferentes entre si).
- **Texturas**: piso de mármore com veios por turbulência e mapa especular (rejunte fosco),
  cantaria com blocos de cor e comprimento variados e rejunte nítido, 5 quadros gerados na
  proporção exata da tela (modo *borda*, sem vazamento) e a Pokébola (só depende da latitude).
- **Transformações**:
  - translação, escala e rotações X/Y/Z: em toda a cena e nos botões da interface;
  - **rotação em eixo arbitrário**: Pokébola inclinada (`EIXO_POKEBOLA`, 28°) e corpo do holofote;
  - **cisalhamento**: plinto inclinado e os 3 segmentos da cauda em raio do Pikachu;
  - **espelho em plano arbitrário**: estátua B = estátua A refletida no plano vertical oblíquo
    `PLANO_ESPELHO` (normal girada 10° em relação a X, passando pela Pokébola).
- **Luzes**: ambiente fria, pontual quente sobre a Pokébola, spot dourado na Pokébola, sol pela claraboia.
- **Câmera**: presets `1pf`, `2pf`, `3pf`, `orto`, `cavaleira`, `cabinet`; zoom por `d` (perspectiva)
  ou pela janela (ortográfica/oblíqua).
- **Pick**: clique na imagem (GUI) ou `--pick PX PY` mostram objeto, primitiva, material, ponto 3D,
  normal e as transformações aplicadas, na ordem.
