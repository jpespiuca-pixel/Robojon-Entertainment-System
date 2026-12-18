# Biblioteca e perfis de jogo

## Abrir um jogo

- **Steam** abre o cliente no modo Big Picture. No primeiro uso, conclua o download e faça login. Para jogos de Windows, use a opção de compatibilidade do título para selecionar uma versão do Proton quando necessário.
- **Jogos instalados do Steam** aparecem a partir dos manifestos de instalações locais e das pastas indicadas em `steamapps/libraryfolders.vdf`. Após uma instalação, use **Sistema → Atualizar biblioteca**. O leitor reconhece as pastas padrão do Steam nativo e do Flatpak. Quando ambos estão presentes, o Robojon consulta os dois e prefere o cliente nativo em caso de AppID repetido. Ele reconhece as pastas externas listadas pela Steam quando estão montadas. As capas vêm do cache local do Steam, sem downloads pelo painel.

A disponibilidade de um atalho indica a presença do programa de abertura. Jogos, contas e licenças comerciais são responsabilidade do usuário. As exigências de GPU, as proteções contra trapaça e a compatibilidade com o Proton variam por jogo.

### Aplicar um perfil na Steam nativa

Em **Biblioteca → clique direito no jogo → Propriedades → Geral → Opções de inicialização**, use esta opção se o campo estiver vazio.

```text
robojon-run %command%
```

Se já usa parâmetros personalizados, preserve-os. O comando precisa envolver o processo do jogo porque o Steam pode estar em execução antes de o painel enviar o pedido. Para desativar o perfil nesse título, retire apenas `robojon-run` da opção.

No **Steam em Flatpak**, o isolamento impede o uso direto dos executáveis do sistema pelo aplicativo. Configure os recursos do próprio aplicativo e as extensões correspondentes ao seu runtime. O painel abre esses aplicativos sem injetar bibliotecas do host.

### Adicionar um executável

Crie `~/.config/robojon/games.json` e selecione **Sistema → Atualizar biblioteca**. Se `XDG_CONFIG_HOME` estiver definido, use o subdiretório `robojon` dessa pasta. Substitua os exemplos pelos executáveis locais.

```json
[
  {
    "id": "corrida",
    "name": "Corrida",
    "cwd": "~/Jogos/Corrida",
    "command": ["./corrida", "--fullscreen"]
  },
  {
    "id": "puzzle",
    "name": "Meu puzzle",
    "command": ["/opt/jogos/meu puzzle"]
  }
]
```

Use um identificador único com letras minúsculas sem acentos, dígitos, `_` ou `-`. Cada argumento tem uma posição própria na lista. O primeiro item pode ser um caminho absoluto ou um programa no `PATH`. Caminhos relativos como `./corrida` exigem `cwd`. O atalho `~` funciona no executável e na pasta de trabalho. O painel inicia programas com as permissões do seu usuário, sem interpretar comandos de shell. Só adicione programas confiáveis.

### Escolher uma capa

Guarde uma imagem horizontal PNG ou JPEG em `~/.config/robojon/covers/`. Use a pasta `robojon/covers` dentro de `XDG_CONFIG_HOME` se você tiver escolhido outra pasta de configuração. O nome da imagem deve corresponder ao identificador exibido por `python3 -m robojon.runtime`.

- Para o jogo local `corrida` do exemplo, salve `local-corrida.jpg`.
- Para um jogo Steam de AppID `321`, use `steam-321.png`.

Selecione **Sistema → Atualizar biblioteca** para ver a imagem no cartão e no fundo. Se a imagem estiver ausente ou ilegível, o painel volta a procurar a arte da Steam ou usa um cartão com o nome. Prefira imagens com a parte mais importante no centro, pois o painel recorta as bordas para preencher a tela.

## Como funcionam os perfis

O modo automático usa o número de processadores lógicos disponíveis, a RAM visível ao Linux, o driver de vídeo carregado e a memória de vídeo informada pelo kernel. Ele escolhe primeiro `low` se alguma condição dessa linha for verdadeira. Caso contrário, tenta `performance` e usa `balanced` nos demais casos.

| Perfil | Critério automático | Meta de FPS | Resolução interna com Gamescope |
| --- | --- | --- | --- |
| `low` | Menos de 4 processadores lógicos, menos de 6 GiB de RAM ou sem driver reconhecido | 30 | 1280 × 720 |
| `balanced` | Demais máquinas | 60 | 1600 × 900 |
| `performance` | Pelo menos 8 processadores lógicos, 14 GiB de RAM e pelo menos uma GPU com driver reconhecido. Cada GPU reconhecida deve informar ao menos 6 GiB de VRAM | Sem limite adicional | 1920 × 1080 |

O painel reconhece os drivers `amdgpu`, `radeon`, `i915`, `xe`, `nvidia` e `nouveau`. Alguns não informam a VRAM pelo sysfs. Nesses casos, selecione o perfil manualmente se necessário. Detectar o driver é apenas um indício de aceleração. Em computadores com mais de uma GPU, o driver e o próprio aplicativo determinam qual delas será usada.

A estimativa de RAM considera limites do cgroup v2. Se a NVIDIA não informar VRAM pelo sysfs, o Robojon tenta uma consulta local ao `nvidia-smi` com limite de um segundo quando o driver proprietário estiver ativo.

Use **Sistema → Compatibilidade** para definir a GPU em [PCs híbridos](hibridos.md), iniciar sem ferramentas extras ou ativar WineD3D no Proton via `robojon-run`. Esta opção afeta todos os jogos envolvidos pelo comando. Desligue-a depois do teste. A configuração de GPU também se aplica a executáveis locais. Clientes de lojas e atalhos de aplicativos são abertos diretamente.

A configuração fica em `~/.config/robojon/settings.json`. As mudanças valem para as próximas execuções. No modo live sem persistência, a configuração se perde ao reiniciar a máquina.

- **GameMode** solicita otimizações temporárias ao serviço durante a execução de jogos nativos, incluindo os iniciados com `robojon-run`. A resposta do sistema depende do processador, do gerenciamento de energia e das permissões.
- **MangoHud** oferece métricas e controle de FPS em aplicações OpenGL e Vulkan compatíveis. Com as métricas ocultas, ele ainda pode limitar a taxa de quadros. Aplicações com renderização por software podem ignorar esses recursos.
- **Gamescope** é opcional e fica desligado por padrão. Com a opção ativa e o executável disponível, jogos nativos abrem em tela cheia com a resolução interna da tabela e filtro FSR para ampliação. O Gamescope assume o controle do limite de FPS. É necessário suporte Vulkan adequado. Desative essa opção se o jogo não abrir.

Sem uma ferramenta, o painel omite a etapa correspondente. As metas são limites de quadros, sem garantia de FPS mínimo. Perfis não alteram o firmware nem fazem overclock. Em PCs modestos, reduza também a resolução, o alcance de visão, sombras e texturas nas opções do próprio jogo.

## Diagnóstico

No sistema instalado ou na raiz do repositório, execute os comandos abaixo. O primeiro imprime o perfil efetivo, as ferramentas localizadas e a biblioteca. O segundo testa a execução de um programa por meio do mesmo perfil.

```sh
python3 -m robojon.runtime
python3 -m robojon.runtime run /usr/bin/true
```

Em uma sessão gráfica com as ferramentas de diagnóstico instaladas, confira o renderizador com `glxinfo -B` e o suporte Vulkan com `vulkaninfo --summary`. Se aparecer apenas `llvmpipe` ou `lavapipe`, o processamento gráfico está em software. Verifique o driver da GPU antes de testar títulos exigentes.
