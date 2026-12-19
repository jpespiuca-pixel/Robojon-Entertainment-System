# Robojon Entertainment System

**Versão experimental 0.4.1** · [Releases do projeto](https://github.com/jpespiuca-pixel/Robojon-Entertainment-System/releases)

Distribuição Linux para jogar no PC com controle, teclado ou mouse. Usa Debian 13 x86-64, kernel Linux da série 6.12, Xfce e uma interface de tela cheia em português. A sessão começa em **Jogos**. Em **Sistema**, confira o perfil de desempenho, o som, a conexão e o armazenamento. Entre em **Apps** para abrir os programas instalados ou ver as janelas.

![Tela inicial com controle PlayStation simulado](docs/menu.png)

<details>
<summary>Ideia original do projeto</summary>

> este "sistema" que estou criando é uma tentativa de descomplicar os jogos no linux. com uma hud simples que lembra os consoles de mesa como playstation e xbox, ele foi criado para rodar a steam nativamente, ser leve, otimizado e rodar jogos com performance e graficos no ultra até em uma batata.
> (o que eu considero uma batata de computador pode não ser a sua batata de computador mas não vamos nos apegar aos detalhes)

</details>

Rodar tudo no ultra é uma ambição do projeto. Resolução, detalhes e FPS possíveis variam de acordo com o hardware e o jogo.

## Comece pelo modo live

1. Obtenha a ISO e seu arquivo de verificação na mesma pasta. Para gerar os dois a partir do código, veja [Compilação](#compilação).
2. Confira a imagem com `sha256sum -c Robojon-Entertainment-System.iso.sha256`. Para experimentar com segurança, conecte a ISO como DVD de uma máquina virtual x86-64 com 2 processadores virtuais e 4 GiB de RAM. O teste de inicialização dispensa disco virtual.
3. Escolha **Jogar ou instalar** no GRUB. A primeira opção abre a sessão live automaticamente. Se o vídeo falhar, experimente a segunda opção, com aceleração limitada. A ISO usa GRUB sem assinatura para Secure Boot.
4. Selecione **Órbita** e pressione Enter, A ou ×. Pressione novamente para começar, depois alterne entre os anéis para evitar os satélites. Esc, B ou ○ volta ao menu. Luanti com Minetest Game, Trigger Rally e Neverball também vêm na imagem.

O modo live grava em memória e perde dados ao reiniciar. Use-o para experimentar o sistema sem configurar contas. Para um PC físico, grave a imagem com um gravador de ISO em um pendrive de pelo menos 4 GB. **O gravador apaga o pendrive selecionado.** Inicialize pelo menu de boot do computador.

### Instalação no disco

Faça backup antes de particionar. Abra **Sistema → Energia e manutenção → Instalar no disco** e confirme para abrir o Calamares. O instalador exibe a marca Debian e copia o sistema Robojon da imagem. Reserve pelo menos 15 GiB para o sistema e espaço adicional para os jogos. Confira o disco e as partições antes de aplicar qualquer mudança. Evite usar esta versão experimental em um disco com dados importantes. A instalação completa e a atualização do bootloader em disco precisam de validação adicional.

## LibreOffice

Pressione **O** para abrir **Documentos** ou clique no ícone do Writer na barra da área de trabalho. Com o controle, entre em **Apps** e pressione o analógico esquerdo. A tela reúne a criação de arquivos e até cinco documentos recentes.

![Documentos na sessão live](docs/documentos.png)

Pressione **D** ou vá a **Apps** para abrir **Writer**, **Calc** ou **Impress**. A suíte em português também inclui Draw, Math, corretor ortográfico e fontes para documentos de outros pacotes de escritório. Funciona sem internet. Na sessão live, salve os arquivos em uma unidade persistente. [Atalhos e formatos de arquivo](docs/libreoffice.md)

## Jogos e compatibilidade

O Robojon reúne a Steam, o Lutris, os jogos Linux com atalhos na categoria Jogos e as bibliotecas locais reconhecidas. Depois de instalar um título ou montar um disco externo, use **Sistema → Atualizar biblioteca**.

![Ajustes de compatibilidade do Robojon](docs/compatibilidade.png)

- Em **Sistema → Compatibilidade**, consulte o [diagnóstico de hardware](docs/hardware.md), selecione a [GPU em computadores híbridos](docs/hibridos.md) e [teste o controle](docs/controles.md).
- A opção **Iniciar sem extras** ajuda a diagnosticar conflitos com ferramentas de desempenho. Para placas antigas, **Proton com OpenGL** permite experimentar WineD3D em jogos Direct3D 9 a 11. Para aplicar os ajustes na Steam nativa, use `robojon-run %command%` nas opções de inicialização do jogo.
- O Lutris vem na imagem. O assistente de [lojas](docs/lojas.md) oferece Heroic e Bottles como opções. Para jogos locais de Windows, use o [assistente do Wine](docs/wine.md). As instalações opcionais pedem confirmação e exigem o sistema em disco.

## Horizonte

![Horizonte, o buraco negro animado do Robojon](docs/horizonte.webp)

Para ver o novo papel de parede, abra **Apps → Ver janelas** ou pressione **Esc** em Jogos. **Super+Espaço** reabre o menu. Em **Sistema → Personalizar → Papel de parede**, alterne entre **Buraco negro animado**, **Buraco negro fixo** e **Órbita** com o direcional ou as setas. Uma prévia mostra o resultado no próprio menu.

O movimento pausa quando a tela fica coberta por uma janela maximizada ou em tela cheia e durante os jogos nativos abertos pela biblioteca. Em um computador com poucos recursos, a opção fixa evita o processamento da animação na área de trabalho. [Detalhes e geração da animação](docs/system.md#papel-de-parede)

## Área de trabalho do Robojon

A aba **Sistema** mostra o que está ativo no PC. Os cartões de rede, volume, controles e armazenamento levam aos respectivos ajustes. A arte de Órbita acompanha o mascote e muda de destaque com o tema escolhido.

![Sistema com a HUD do Robojon](docs/sistema.png)

Em **Apps**, use o direcional para escolher um aplicativo e confirme com A, × ou Enter. A grade lê os atalhos do Linux, com os nomes e ícones disponíveis. Os aplicativos instalados posteriormente aparecem ao reabrir a aba. Em **Ver janelas**, a barra inferior do Robojon reúne atalhos e tarefas abertas. Clique na marca para voltar aos aplicativos ou no controle para voltar aos jogos.

![Grade de aplicativos da imagem Debian](docs/apps.png)

A barra foi criada para o Robojon com GTK e libwnck. A sessão usa os serviços e o gerenciador de janelas do Xfce. A barra substitui os painéis tradicionais e deixa o papel de parede livre de ícones. Na área de trabalho, alguns aplicativos e diálogos ainda precisam de teclado ou mouse.

<details>
<summary>Ver a área de trabalho da ISO em uma máquina virtual com 2 GiB de RAM</summary>

![Barra do Robojon e fundo Horizonte na sessão live](docs/area-de-trabalho.png)

</details>

## Controles

O atalho **Steam** fica no topo da tela em todas as abas. Pressione **Y** no Xbox, **△** no PlayStation ou **S** no teclado para abrir o Big Picture sem procurar a capa. Para abrir uma linha de comando, clique em **Terminal**, pressione **Ctrl+Alt+T** ou escolha **Sistema → Terminal** com o controle. O painel minimiza enquanto o terminal abre. Use Alt+Tab para voltar.

| Ação | Teclado | Xbox | PlayStation |
| --- | --- | --- | --- |
| Escolher jogo ou ajuste | Setas | Direcional ou analógico esquerdo | Direcional ou analógico esquerdo |
| Jogar ou selecionar | Enter | A | × |
| Abrir Steam | S | Y | △ |
| Abrir terminal | Ctrl+Alt+T | Sistema → Terminal | Sistema → Terminal |
| Fixar ou remover favorito | F | X | □ |
| Alternar Jogos, Sistema e Apps | Tab ou Shift+Tab | LB ou RB | L1 ou R1 |
| Ir direto para Apps a partir de Jogos | D | LB | L1 |
| Mostrar janelas a partir de Apps | F | X | □ |
| Voltar ao nível anterior | Esc | B | ○ |
| Alterar volume ou perfil | ← e → | Esquerda e direita | Esquerda e direita |

Conecte o controle por USB ou use **Sistema → Dispositivos → Bluetooth** para abrir o pareamento. O menu usa os mapeamentos do SDL2 e troca as dicas de botões ao reconhecer um controle PlayStation. Controles genéricos podem usar outra numeração. A compatibilidade dentro de cada jogo depende dele ou do Steam Input. Na tela inicial, B ou ○ seleciona o primeiro jogo. Esc no teclado abre o desktop.

Os favoritos aparecem primeiro. Com o mouse, selecione a capa e clique em **Jogar**, ou clique mais uma vez na capa selecionada. Para reabrir o menu a partir da área de trabalho, use **Super+Espaço**, **Alt+F1** ou `robojon`. A tecla Super costuma ter o símbolo do Windows. Use `robojon --desktop` para os aplicativos e `robojon --system` para a tela de ajustes.

### Personalize o Robojon

O robô e seu anel acompanham a arte de **Órbita**, o jogo criado para o Robojon. Em **Sistema → Personalizar**, use ← e → para escolher **Aurora**, **Coral**, **Lunar** ou **Solar**. A cor muda na hora, inclusive nos indicadores de seleção. Também dá para clicar nas amostras.

Os sons do menu vêm desligados. Ligue-os para ouvir sinais diferentes ao navegar, selecionar e voltar. As escolhas e os favoritos ficam salvos por usuário no sistema instalado.

<details>
<summary>Ver tela de personalização</summary>

![Menu de personalização com o robô e as quatro amostras](docs/personalizar.png)

![Prévia animada na tela de personalização](docs/papel-de-parede.png)

</details>

### Biblioteca e desempenho

- **Steam** inicia o cliente em Big Picture. O primeiro acesso baixa o cliente pela internet e requer uma conta. Escolha Proton nas configurações de compatibilidade do jogo quando necessário. Depois de instalar títulos, use **Sistema → Atualizar biblioteca**. O Robojon lê os manifestos e as capas locais. Você também pode [escolher a capa de cada jogo adicionado](docs/runtime.md#escolher-uma-capa).
- **Sistema → Desempenho** permite trocar entre Automático, Leve, Equilibrado e Desempenho. Os perfis usam GameMode e MangoHud. Na Steam nativa, configure `robojon-run %command%` nas opções de inicialização de cada jogo que deve usar o perfil. [Perfis, biblioteca local, Flatpak e diagnóstico](docs/runtime.md)
- **Sistema → Dispositivos** reúne volume, som, tela, rede e Bluetooth. As ferramentas gráficas abrem no Xfce. Use Alt+Tab para voltar ao painel minimizado. **Energia e manutenção** inclui suspensão, reinicialização e desligamento com confirmação. No sistema instalado, essa página permite atualizar os pacotes Debian. [Controles e atualizações](docs/system.md)

### Hardware

A base usa as instruções padrão do Debian amd64. A imagem traz microcódigo para CPUs AMD e Intel, firmware de vídeo, Mesa, OpenGL e Vulkan para 64 e 32 bits. O kernel inclui drivers para AMD Radeon e gráficos integrados Ryzen, Intel (incluindo Arc compatível) e NVIDIA via Nouveau. Para GPUs NVIDIA, consulte o [assistente opcional do driver proprietário](docs/nvidia.md) após instalar no disco.

O sistema configura memória compactada zram sob demanda, até metade da RAM ou 4 GiB, e inicia o Xfce sem composição de janelas por padrão. O painel redesenha a tela quando há mudanças e libera as capas ao abrir jogos nativos. Em PCs antigos, comece com o perfil Leve e reduza a resolução no próprio jogo. A capacidade de rodar um título depende da CPU, GPU, driver, memória e da compatibilidade do jogo com Linux ou Proton. Alguns sistemas antitrapaça bloqueiam o Linux. O suporte de placas recém-lançadas depende das versões do kernel, firmware e Mesa.

## Compilação

No GitHub, depois de enviar o projeto para a branch padrão, abra **Actions → Gerar ISO do Robojon → Run workflow**. Após os testes, baixe e extraia o artefato `Robojon-Entertainment-System`. O artefato de teste expira em sete dias. Para preparar uma versão, crie um rascunho no GitHub e envie a tag correspondente (por exemplo, `v0.4.1`). O fluxo da tag anexa a ISO e o SHA-256 ao rascunho após os testes. A publicação é manual.

Para compilar localmente, use Linux x86-64 com Docker Engine e BuildKit, Make, sha256sum e conexão aos repositórios Debian e Docker Hub. Planeje 20 GiB de espaço livre, ou 45 GiB com o driver de armazenamento VFS. A construção não requer acesso privilegiado a discos nem a dispositivos de loop. Execute na raiz do repositório.

```sh
make iso
cd build
sha256sum -c Robojon-Entertainment-System.iso.sha256
```

A imagem fica em `build/Robojon-Entertainment-System.iso`. O Dockerfile monta a raiz com pacotes dos repositórios Debian, gera o initramfs com live-boot, compacta o sistema em SquashFS e cria mídia BIOS/UEFI com GRUB. Para receber atualizações em uma recompilação, use `make iso BUILD_FLAGS="--pull --no-cache"`. Os pacotes acompanham o Debian 13, por isso builds em datas distintas podem gerar arquivos diferentes.

### Desenvolvimento e testes

No Debian 13, instale `python3-pygame` e `make` para testar somente o menu. Em um ambiente virtual, use Python 3.12 ou 3.13 com pygame 2.6.1. Os controles do sistema agem sobre a sessão de quem executa o menu. O comando de testes usa vídeo e áudio simulados e conecta um gamepad virtual pelo SDL2.

```sh
make test
make run
```

Após compilar a imagem, os testes abaixo iniciam VMs QEMU com CPU emulada, sem rede e sem disco gravável. Conferem o botão de jogar e a aba Jogos na tela. O sinal da porta serial antecipa a verificação. Se ele não chegar, o teste procura esses elementos diretamente na tela. Com `--play`, o QEMU envia Enter e Esc para conferir o jogo e o retorno ao painel. No BIOS, esse modo também captura a abertura do instalador para revisão visual, sem interagir com partições. No UEFI, verifica Sistema, Apps e Documentos, registra a tela após Ctrl+Alt+T e confirma o retorno com Super+Espaço. Consulte `build/qa/` para as telas e logs.

```sh
make smoke EXTRA="--play --timeout 520"
make smoke-uefi EXTRA="--play --timeout 520"
```

O painel usa as capturas e os ícones distribuídos com Luanti, Minetest Game, Trigger Rally, Neverball e Xfce Terminal. A marca Steam vem do [Simple Icons](https://github.com/simple-icons/simple-icons/blob/develop/icons/steam.svg) e pertence à Valve. A capa de Órbita é uma captura de partida e o fundo espacial foi gerado para o projeto. O Robojon é independente da Valve, da Sony e da Microsoft.

Os programas e jogos empacotados têm suas próprias licenças em `/usr/share/doc/*/copyright`. A distribuição inclui firmware e pacotes de repositórios adicionais do Debian. Antes de redistribuir uma imagem, confira as licenças e as obrigações relativas ao código-fonte.
