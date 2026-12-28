# <img src="https://raw.githubusercontent.com/Lahrenheit/VToyEditorPlus/refs/heads/master/vtoy.png" width="50" height="50"/> VToyEditor Plus+

![Stars](https://img.shields.io/github/stars/Lahrenheit/vtoyeditorplus?style=flat&label=Stars&color=ff69b4) ![Forks](https://img.shields.io/github/forks/Lahrenheit/vtoyeditorplus?style=flat&label=Forks&color=orange) ![Watchers](https://img.shields.io/github/watchers/Lahrenheit/vtoyeditorplus?style=flat&label=Watchers&color=blue)
![Tamaño del repo](https://img.shields.io/github/repo-size/Lahrenheit/vtoyeditorplus?style=flat) ![Última versión](https://img.shields.io/github/v/release/Lahrenheit/vtoyeditorplus?style=flat&color=success)
![Descargas totales](https://img.shields.io/github/downloads/Lahrenheit/vtoyeditorplus/total?style=flat&color=blue)
[![License](https://img.shields.io/github/license/Lahrenheit/vtoyeditorplus?color=6b34db)](LICENSE)
[![Donate](https://tinyurl.com/2fjj49ru)](http://tinyurl.com/lahrenheit)

[English](README_en.md) · [Español](README_es.md) · **Português**

Editor de mapas e cenas para **Torrente Online** (motor da Virtual Toys). É baseado no VToyEditor de Patoke e feito por **Lahrenheit**.

![Um mapa aberto no editor](docs/img/pt/mapa.jpg)

- 📘 **Manual (PDF):** [docs/Manual_VToyEditorPlus_pt.pdf](docs/Manual_VToyEditorPlus_pt.pdf). Tem um índice clicável e cobre todas as funções, com a criação de um mapa passo a passo. Também no editor: *Ajuda → Manual (PDF)*.
- 🗒️ **Histórico técnico de cada mudança (em espanhol):** [docs/CHANGELOG.md](docs/CHANGELOG.md)
- ⬇️ **Downloads e versões novas:** https://github.com/Lahrenheit/VToyEditorPlus/releases

---

## Capturas de tela

| | |
|---|---|
| ![Regras do modo Congelados](docs/img/pt/modos.jpg)<br>**Modos de jogo**: Congelados e suas regras | ![Decorações de Natal](docs/img/pt/navidad.jpg)<br>**Decorações** de Natal e Halloween |
| ![Colisão do piso e das paredes](docs/img/pt/colision.jpg)<br>**Colisão** à vista: piso, rampa e parede | ![A busca](docs/img/pt/buscar.jpg)<br>**Busca** de funções, opções e arquivos |
| ![Texturas e luz automática](docs/img/pt/texturas.jpg)<br>**Texturas** da cena e **luz automática** | ![O tutorial](docs/img/pt/tutorial.jpg)<br>**Tutorial** e lista de todas as funções |

---

## O que faz

### Arquivos do jogo
- **Abre e salva todos os arquivos do jogo**, byte a byte:
  - `demo.vpk`;
  - cenas `.scn` e mapas `.opt`;
  - colisão do piso `.hm`;
  - modelos `.nfo`, animações `.key` e texturas `.tex`.
- **Mostra o mapa em 3D** e permite editar tudo o que ele tem:
  - módulos (pontos de início, kits médicos, bandeiras, bombas, carros, portas…);
  - props, malhas, luzes, decals, neblina, céu e música.
- **Toda alteração pode ser desfeita** com Ctrl+Z.
  - Desfazer não mexe na neblina, no céu nem nos planos da câmera: essas mudanças são passos próprios.

### Mapas novos
Três formas de criar:
- **do zero**: chão e paredes, em qualquer modo de jogo;
- **a partir do Counter-Strike 1.6**: `.bsp` / `.rmf`, com suas texturas (`.wad`), colisão, pontos de início, locais de bomba e a luz do CS;
- **a partir de Torrente, el juego**: modelos, mapas e cenas inteiras, convertidos para o Online.

### Modos de jogo
Os 5 modos do jogo e um novo:
- Deathmatch (DM) e Deathmatch por equipes (DMT);
- Capturar a bandeira (B);
- Destruir o alvo (DO, com locais A e B);
- Carrera Armada (CA, `mp_CarreraArmada.dll`): a arma, as mortes e as balas de cada nível, e o título do placar;
- **Congelados** (CONT, *Freeze Tag*): quem cai fica preso no gelo até um companheiro libertá-lo. Dá para mudar as regras, as mensagens, o placar, o gelo e os sons. Os mapas de Deathmatch por equipes são convertidos pelo menu *Arquivo*, um ou vários de uma vez.

Por mapa dá para escolher:
- as armas;
- o tempo de reaparecimento dos kits médicos;
- o clima: chuva (e quanta) ou tempestade, e **neve** (sem o som da chuva).

### Ferramentas de construção
- Formas e sólidos com colisão, percursos, pincel de objetos e medição.
- Edição de colisão, pintura de faces, importação de OBJ e peças reutilizáveis.
- **Malhas do mapa colocadas** (escadas, rampas…): podem ser movidas, giradas e escaladas depois, e a colisão `.hm` acompanha.
- **Apelidos** para malhas, luzes, decals e módulos, e uma busca por apelido.
- **Ocultar tudo / mostrar tudo**, como bloquear tudo / desbloquear tudo.

### Texturas (menu *Texturas*)
- Trocar uma textura da cena por um PNG, ou exportá-la como PNG.
- Exportar todas as texturas do mapa como PNG para uma pasta.
- Importar uma pasta de PNG que substituem as texturas de mesmo nome (texturas HD).
- Conversor de imagens: tex / dds / png / jpg / bmp / tga.
- Repetição de uma textura (a cada 32, 64, 128, 256… cm).
- Pôr uma imagem (.png / .tex / .dds) numa parede: grafites, cartazes, quadros.
- **Luz automática (lightmaps):**
  - sombras do sol e a luz das lâmpadas do mapa, com suas sombras;
  - somada à luz que o jogo já dá ao mapa;
  - retirada com um botão ou com Ctrl+Z.

### Objetos (menu *Objetos*)
- **Decorações de época**, cada uma com seu modelo `.nfo` e suas texturas:
  - Halloween: abóboras e abóboras entalhadas;
  - Natal: árvore, sinos, guirlandas, presentes (vermelho com bolinhas azul-claras e laço verde; amarelo com bolinhas brancas e laço azul-claro) e boneco de neve.
- **Modelos de Half-Life / CS 1.6** (`.mdl`) convertidos em `.nfo`, escolhendo o tipo de módulo.
- **Uma malha do mapa transformada em modelo** `.nfo`:
  - mantém sua colisão;
  - aparece no visualizador de NFO;
  - é colocada escolhendo o tipo de módulo (rendernfo, animatedrendernfo, mp_cosa, mp_door, mp_ccar…).
- **Armas no chão** (experimental): `mp_Cetme`, rifle, uzi, escopeta, pistola, metralhadora, bazuca, lança-granadas, lança-chamas e pistola sinalizadora.
  - Os jogadores pegam passando por cima.
  - A munição é escolhida por arma.
  - Nenhum mapa do jogo as usa: teste no jogo antes de publicar.

### Verificações e compartilhar
- **Verificações antes de jogar:**
  - verificação do mapa e teste de percurso com a colisão real;
  - buscador de quedas e armadilhas;
  - equilíbrio das equipes, simulação de partida e mapa de carga.
- **Autoteste** (*Ajuda → Autoteste*):
  - verifica a pasta do jogo, as DLL e cada cena;
  - grava e relê cópias do mapa, do `.hm` e das texturas;
  - testa o patch de clima e a exportação do `.zip`;
  - testa os atalhos de teclado.
  - Nunca grava na pasta do jogo.
- **Exportar um mapa** em `.zip`, com uma barra de progresso em %.
  - O `.zip` leva a linha do `scenes.txt` e as DLL do modo.
- **Exportar vários mapas** de uma vez, sem abri-los.
- **Instalar um `.zip`**, sem nunca sobrescrever arquivos do jogo:
  - adiciona o mapa ao `scenes.txt` conforme o modo de jogo;
  - pede a pasta do servidor e põe as DLL dele em `comun/bin/release` do servidor;
  - as DLL do cliente vão em `comun/bin/release` do jogo.
- **Cenas:**
  - a lista filtra por modo (DO, DM, DMT, B, CA) e mostra o total e os filtrados;
  - cada cena pode escolher seu `.opt` e seu `.hm`;
  - dá para achar os `.opt` / `.hm` que nenhuma cena usa.

### Atalhos e interface
- **Buscar** (na barra de menu): uma palavra encontra funções, opções, modelos, texturas, mapas, sons e objetos do mapa aberto.
- **Tutorial** (*Ajuda → Tutorial*): os primeiros passos e a lista de todas as funções.
- **Menu *Tema*:** escuro, claro ou preto, e a fonte.
- **Menu *Atalhos*:** lista todos os atalhos e permite mudá-los.
- **Qualidade de imagem:**
  - antialiasing (MSAA x2–x8) e filtro anisotrópico (até x16);
  - captura em alta qualidade (Shift+F12).
- **Idiomas da interface:** inglês, espanhol e português.
- O editor pode **procurar versões novas no GitHub** e se atualizar sozinho.

---

## Instalar e abrir
Há dois downloads em [Releases](https://github.com/Lahrenheit/VToyEditorPlus/releases):

| | Portátil | Código (GitHub) |
|---|---|---|
| **Arquivo** | `VToyEditorPlus_portable-….zip` | `VToyEditorPlus_GitHub-….zip`, ou este repositório |
| **Para quem** | quem só quer usar o editor | quem quer ver ou mudar o código |
| **Python** | já vem dentro | 3.10 a 3.13 de 64 bits, instalado |
| **Abre com** | `VToyEditor Plus.bat` | `run_editor.bat` |

1. Descompacte a **pasta inteira**, por exemplo em `E:\Juegos\Torrente On-Line\tools\VToyEditor`. Não dá para abrir de dentro do `.zip`.
2. Abra o `.bat` da sua versão. A de código instala o que falta na primeira vez (precisa de internet).
3. Na primeira vez, escolha o `demo.vpk` do jogo (ou uma pasta já descompactada). Ele é descompactado uma única vez em `<nome>_unpacked`.
4. Escolha o idioma em **Idioma**.
5. Suas opções ficam em `vtoy_editor.json`, na pasta do editor.

Precisa do Windows 10 ou 11 de 64 bits e de uma placa de vídeo com OpenGL 3.3.

Para fazer os pacotes a partir do código:
- `python tools/make_packages.py` faz os dois `.zip` em `packages/`;
- `build_exe.bat` faz o `VToyEditor.exe`, um arquivo só.

## Primeiros passos
| Quero… | Onde |
|---|---|
| Abrir um mapa | *DEBUG → Lista de cenas* → **Carregar cena** |
| Voar / olhar | **Alt** = voo livre (WASD, mouse); no modo edição, **segure o botão direito** para olhar |
| Selecionar / mover / girar | ferramentas **1–4**, ou **G** / **R** / **T** + mouse |
| Um mapa novo do zero | *Ferramentas do mapa → Construir → Mapa novo do zero* |
| Um mapa novo do CS 1.6 | *Arquivo → Mapa novo a partir de CS 1.6 (.bsp / .rmf)…* |
| Usar Torrente, el juego | *Arquivo → Pasta de Torrente, el juego…*, depois *DEBUG → Library* |
| Dar luz e sombras | *Texturas → Luz automática…* |
| Verificar o mapa | *Ferramentas do mapa → Verificar → Verificar mapa* (também roda sozinha a cada salvamento) |
| Verificar o editor | *Ajuda → Autoteste…* |
| Testar no jogo | *Arquivo → Salvar, empacotar e testar no jogo* |
| Compartilhar | *Arquivo → Exportar este mapa como .zip* / *Instalar mapa de zip…* |

## Atalhos principais
Todos podem ser mudados no menu **Atalhos**.

| Tecla | Ação |
|---|---|
| Alt | voo livre sim / não (Esc volta ao modo edição) |
| W A S D, Shift | mover-se, mais rápido |
| Espaço / E, Ctrl / C | subir, descer (voo livre) |
| 1 … 9, 0 | ferramentas: Selecionar, Mover, Girar, Escalar, Caneta, Preencher, Medir, Colisão, Pintar faces, Tiro de teste |
| G / R / T + mouse | mover / girar / escalar a seleção |
| Q | copiar a seleção (a cópia segue o mouse) |
| Del | apagar a seleção |
| H / Shift+H / Ctrl+Shift+H | ocultar a seleção / mostrar tudo / ocultar tudo |
| Ctrl+← / Ctrl+→ | girar o ponto de início (ou objeto) selecionado |
| Ctrl+Z / Ctrl+Y | desfazer / refazer |
| Ctrl+S | salvar |
| Ctrl+Shift+L | copiar neblina / céu / câmera do mapa anterior |
| Ctrl+P | busca de comandos |
| F1 | ajuda na tela sim / não |
| F5 … F8 | vista em perspectiva / de cima / de frente / de lado |
| F11 / F12 / Shift+F12 | tela cheia / captura / captura em alta qualidade |

## Bom saber
- **Nada do jogo é sobrescrito.**
  - O que é importado com nome repetido entra com outro nome.
  - Instalar um mapa pula os arquivos que o jogo já tem.
- **Copie também as DLL do modo.**
  - Mapas DO, CA, ou com armas / clima próprios, usam sua DLL do modo.
  - Ela vem no `.zip` do mapa e vai na pasta do jogo do servidor **e** de cada jogador.
- **FPS baixo?** Faça o editor usar a placa de vídeo dedicada (Windows → Configurações de gráficos).
- **Não abre?** Na portátil, use `Abrir mostrando errores.bat`: mostra o motivo.
- **Outros problemas?** Rode *Ajuda → Autoteste* e veja o `vtoy_editor.log`, na pasta do editor.

---

*VToyEditor Plus+ · Lahrenheit · https://github.com/Lahrenheit/VToyEditorPlus · Baseado no VToyEditor de Patoke*
