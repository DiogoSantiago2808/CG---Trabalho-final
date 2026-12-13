# Roteiro da Apresentação — por bloco do barema

**Formato:** para cada item, **mostrar funcionando**, **alterar os dados ao vivo** e, quando a
implementação tinha mais de uma opção, **justificar a escolha**. Não é preciso explicar a matemática.

Ordem idêntica à tabela do professor. Anunciar sempre o número do item ("1.4.4, cisalhamento").
Deixar o **terminal visível**: o Pick imprime nele objeto, primitiva, material, ponto de impacto, normal e
transformações.

| Quem | Blocos | Pontos | Tempo |
|---|---|---|---|
| **Pessoa A** | 1.1 → 1.5 (cenário, objetos, transformações, luzes) | 5,73 | ~30 min |
| **Pessoa B** | 4, 2, 3, 5, 6, 7 (sombra, câmera, projeções, interatividade) | 5,74 | ~30 min |

## Preparação

```powershell
cd C:\Users\Tereza\Desktop\CG2
python main.py --checklist      # 19/19 itens OK
python main.py --gui
```

- [ ] Disco C: com espaço livre.
- [ ] **Renderização:** Final 500² e "Alta resolução ao parar" marcado. Todas as luzes ligadas. Tecla **2**.
- [ ] Abertos no editor: `cena_museu.py` e `materiais.py`. Algumas alterações são feitas **no código**
      porque a interface não edita aquele dado. Para desfazer no final: `git checkout cena_museu.py materiais.py`.

---

# PESSOA A

## 1.1 Coerência temática — 0,29
- **Mostrar:** tecla **2** e apresentar o museu (Pokébola no pedestal sob o holofote, estátuas do Pikachu,
  quadros, colunas, Pedra Água, claraboia).

## 1.2 1º octante — 0,29
- **Mostrar:** clicar em objetos e ler a linha `impacto` no terminal: x, y e z sempre positivos.
  O `--checklist` também confere isso.
- **Decisão:** *montar a sala em coordenadas locais (chão em y = 0) e transladar a cena inteira de
  `(1, 1, 1)`, em vez de posicionar cada objeto já no 1º octante.*
  **Por quê:** as medidas da sala ficam legíveis (cantos em 0 e 10), e uma única constante
  (`DESLOCAMENTO`) garante o octante para tudo, inclusive para objetos adicionados depois.

## 1.3 Objetos — 0,88
- **Mostrar (Pick):** Pokébola → esfera · pedestal → cilindro · orelha do Pikachu ou Pedra Água → cone ·
  piso ou moldura → malha. A linha `material` mostra 10 materiais diferentes: mármore, mármore polido,
  ouro, pedra, vidro, tela, plástico vermelho, plástico branco, borracha preta e cerâmica amarela.
- **Mostrar textura:** Zoom + no piso (veios e rejunte) e num quadro.
- **Alterar (no código):** em `materiais.py`, na linha do `"ouro"`, trocar `ks=0.95` por `ks=0.1` e reabrir a
  interface: as molduras e o friso perdem o brilho. Desfazer depois.
- **Decisões:**
  - *Texturas procedurais (geradas por código) em vez de arquivos de imagem.* O projeto não depende de
    arquivos externos, e cada quadro é gerado **na proporção exata da tela**, sem distorção.
  - *Dois modos de amostragem: "repetir" e "borda".* Piso e parede usam "repetir", porque o padrão se
    repete. Quadros e Pokébola usam "borda", porque são imagens únicas e repetir faria a borda de um lado
    vazar para o outro.
  - *Mapa especular no piso:* o rejunte fica fosco e a pedra brilha, o que dá mais realismo com pouco custo.

## 1.4 Transformações — 2,18 ⭐
**Mostrar o que já está na cena** (Pick, linha `transformações`):

| Item | Clicar em | Aparece |
|---|---|---|
| 1.4.1 Translação e 1.4.3 Escala | pedestal | `S(0.52,0.86,0.52) → T(6,1.12,6)` |
| 1.4.2 Rotação em eixo arbitrário | Pokébola | rotação de 28° em torno de `(0.35, 0.25, -1)` |
| 1.4.4 Cisalhamento (+0,5) | plinto inclinado ou cauda do Pikachu | cisalhamento `xy = 0.5` |
| 1.4.5 Espelho (+0,5) | estátua B (`..._B_espelho`) | espelho no plano oblíquo (girado 10° em relação a X) |

**Alterar ao vivo** (seção "Transformar o objeto do Pick", com um objeto selecionado). Trocar os valores
padrão antes de aplicar, para mostrar que são dados de entrada:
1. Translação `0 0.3 0` → **Aplicar** (o objeto sobe).
2. Escala `0.7` → **Aplicar**.
3. Ângulo `45` → **X**, depois **Y**, depois **Z**.
4. Eixo arbitrário `0 0 1` → **Girar** (o resultado é igual ao botão Z, o que prova que está correto);
   depois `1 1 1` → **Girar**.
5. Cisalhamento `0.6`, escolher outro tipo na lista → **Aplicar**.
6. Espelho com normal `1 0 0`, depois `1 0 1` → **Espelhar**.
7. **Resetar cena**.
- **Alterar (no código, opcional):** em `cena_museu.py`, `ANGULO_POKEBOLA = 28.0` → `60.0`.
- **Decisões:**
  - *Rotação em eixo arbitrário por **quatérnios**, e não por mudança de sistema de coordenadas.* Não é
    preciso montar uma base auxiliar, não há caso especial quando o eixo coincide com X, Y ou Z, e
    compor rotações é só multiplicar. O enunciado aceita qualquer um dos dois métodos.
  - *Pivô no centro da base do objeto selecionado:* girar ou escalar não "arremessa" o objeto para longe
    da origem do mundo, e ele continua apoiado no chão.
  - *O Pick seleciona o **grupo** (a estátua inteira, a vitrine inteira), não a peça:* transformar só a
    orelha desmontaria o Pikachu. Piso e paredes são fixos.
  - *Cada objeto guarda o histórico das operações:* é isso que permite mostrar no terminal o que foi
    aplicado e em que ordem.

## 1.5 Fontes luminosas — 2,09 ⭐
- **Mostrar:** na seção **Luzes**, desligar e ligar uma por vez: **Ambiente**, **Pontual (lâmpada)**,
  **Spot (holofote)** (+1,0) e **Direcional (sol)** (+0,5). Apontar o que some em cada caso: o azulado
  geral, o brilho quente sobre a Pokébola, o círculo do holofote e a mancha de sol no piso.
- **Alterar (no código, `cena_museu.py`):**
  - `POS_LAMPADA = mundo(5.0, 3.6, 5.0)` → `mundo(8.0, 3.6, 3.0)`: o brilho muda de lado.
  - `SOL_DIRECAO = np.array([0.35, -1.0, 0.25])` → `[-0.35, -1.0, 0.25]`: a mancha de sol muda de lugar.
  - Na linha do `Spot(...)`, `abertura_graus=15` → `30`: o círculo do holofote fica maior.
- **Decisões:**
  - *Luz ambiente fria (azulada) e as demais quentes:* o contraste separa o que é luz direta do que é
    só ambiente e deixa a cena com cara de museu.
  - *Sol entrando por uma claraboia:* a luz direcional fica visível como uma mancha no piso, em vez de
    iluminar a sala inteira de forma uniforme.

---

# PESSOA B

## 4 Sombra — 0,29 (transição logo depois das luzes)
- **Mostrar:** a sombra do pedestal e das estátuas; desligar o **Spot** e o **Sol** e ver as sombras
  correspondentes sumirem.
- **Alterar:** marcar e desmarcar **"Sombras no preview"** e andar com a câmera.
- **Decisões:**
  - *A lâmpada e o holofote não projetam sombra:* eles ficam entre a luz e a cena, e escureceriam
    tudo o que iluminam.
  - *Sombra desligável no preview:* deixa a navegação rápida, e o render final sempre tem sombra.

## 2 Câmera — 0,58
Seção **"Parâmetros da câmera"**. Os campos já mostram a câmera atual.
- **Alterar ao vivo** (digitar e apertar Enter):
  1. **Eye** `6 2.9 -2` → `6 6 -2` (câmera mais alta).
  2. **At** → `3 2 7` (passa a olhar para a estátua A).
  3. **Up** `0 1 0` → `0.5 1 0` (a imagem gira em torno da visada).
  4. Marcar **"Ponto"** e informar o Up como **ponto** (por exemplo, `6 10 -2`).
  5. **d** `1` → `2`.
  6. **Janela**: dividir xmin, xmax, ymin e ymax por 2 (campo de visão menor) e depois deixar assimétrica
     (por exemplo, aumentar só o xmax), para mostrar que os quatro valores são independentes.
- **Mostrar validação:** Eye igual ao At, ou Up na mesma direção da visada, gera uma mensagem de erro, e a
  câmera não quebra.
- **Decisão:** *aceitar o Up como vetor **ou** como ponto.* O enunciado fala em "Up point", mas o vetor é a
  forma mais comum; a caixa "Ponto" cobre os dois.

## 3.1 Perspectiva — 1,79 ⭐
- **Zoom:** **Zoom +** e **Zoom −**, ou a roda do mouse. O campo **d** muda junto no painel.
  - **Decisão:** *na perspectiva o zoom muda **d**; na ortográfica e na oblíqua muda **a janela**.* Nas
    projeções paralelas, alterar d não muda nada na imagem.
- **Pontos de fuga:** teclas **1**, **2**, **3**, mostrando os valores de Eye e At que aparecem no painel:

| Tecla | Como a câmera foi posicionada |
|---|---|
| **1** (+0,5) | Olhando reto para o fundo, alinhada com as paredes |
| **2** (+0,5) | Girada na horizontal, olhando para um canto, sem inclinar para cima ou para baixo |
| **3** (+0,5) | Baixa e inclinada para cima, olhando a Pokébola e a estátua |

- **Alterar:** a partir do preset **1**, girar com **◀ ▶**: aparece o 2º ponto de fuga. Depois **▲ ▼**: aparece o 3º.

## 3.2 Ortográfica — 0,50 · 3.3 Oblíqua — 0,50
- **Mostrar:** teclas **4**, **5** (cavaleira) e **6** (cabinet). Usar o Zoom: aqui ele muda a janela.
- **Decisões:**
  - *Ortográfica vista de cima, "casa de bonecas":* mostra a planta inteira do museu. O teto só é visível
    pelo lado de dentro, então não bloqueia essa vista.
  - *Dois presets oblíquos* (cavaleira 45°/k = 1 e cabinet 30°/k = ½) para comparar: a cabinet deixa a
    profundidade com aspecto mais natural.

## 5.1 Pick — 0,29 · 5.2 Interface — 0,50
- **Mostrar:** clicar em vários objetos: contorno **ciano** e dados no terminal.
- **Decisões:**
  - *O Pick dispara um raio pelo pixel clicado, usando a mesma câmera do último render:* o resultado
    corresponde exatamente ao que está na tela, em qualquer projeção.
  - *Interface em **Tkinter**:* já vem com o Python, sem dependências extras.
  - *Preview em baixa resolução enquanto a câmera se move e render em alta quando ela para:* a interface
    não trava, mesmo com ray casting em Python.

## 6 Imagem ≥ 500×500 — 0,29
- **Mostrar:** **Final: 800²** → **F5**. A barra de status mostra a resolução e o tempo.
- **Decisão:** *NumPy vetorizado com BVH (hierarquia de caixas)*, em vez de testar cada raio contra cada
  objeto: com 85 objetos, o 500×500 sai em cerca de 2 a 3 s, o que permite usar a cena ao vivo. Os testes
  comparam o resultado com e sem BVH: a imagem é a mesma.

## 7 Criatividade — 1,00 (fechamento)
- **Mostrar:** **"Entrar no museu (passeio)"** → clicar na imagem → **W/A/S/D**, **Q/E**, setas, arrastar.
  Andar até a vitrine (a câmera para antes) e encostar na parede (desliza, não atravessa).
- **Fechar:** `python main.py --checklist` → 19/19.

---

## Se faltar tempo
Não cortar **1.4**, **1.5** e **3.1** (cerca de 6 pontos). 1.1, 1.2, 4, 5.1 e 6 cabem em uma frase cada.

## Se algo der errado
- Render travado → **F5**.
- Cena bagunçada → **Resetar cena**.
- Teclas sem efeito → clicar na imagem.
- Alterações no código → `git checkout cena_museu.py materiais.py`.
