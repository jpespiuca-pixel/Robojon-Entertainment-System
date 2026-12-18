# Heroic, Lutris e Bottles

O Lutris já vem instalado pelo Debian. Para conferir os clientes disponíveis em sua conta, abra **Sistema → Compatibilidade** e escolha o assistente de lojas. O comando `robojon-lojas --check` no terminal também mostra o estado local. Essa consulta funciona sem internet.

| Cliente | Uso | Identificador no Flathub |
| --- | --- | --- |
| [Heroic Games Launcher](https://flathub.org/apps/com.heroicgameslauncher.hgl) | Instalar e gerenciar jogos da Epic Games e do GOG | `com.heroicgameslauncher.hgl` |
| [Lutris](https://flathub.org/apps/net.lutris.Lutris) | Organizar jogos, instaladores e ambientes de execução | `net.lutris.Lutris` |
| [Bottles](https://flathub.org/apps/com.usebottles.bottles) | Configurar ambientes Wine para programas de Windows | `com.usebottles.bottles` |

## Instalar um cliente pelo Flathub

1. Inicie o sistema instalado em disco e conecte-o à internet. A sessão live permite consultar os clientes. Para instalar, use a sua conta comum.
2. No assistente, digite o número do cliente. Para sair, pressione Enter sem digitar um número. Também dá para abrir **Ctrl+Alt+T** e executar `robojon-lojas --install heroic`, `robojon-lojas --install bottles` ou `robojon-lojas --install lutris`.
3. Confira o identificador e digite `SIM` para autorizar o download. Se a sua conta ainda não tiver o repositório `flathub`, o assistente irá adicioná-lo usando [a configuração do Flathub](https://flathub.org/repo/flathub.flatpakrepo). Revise o tamanho dos downloads e as permissões antes de confirmar no Flatpak. O repositório pode permanecer cadastrado se você cancelar essa segunda etapa.
4. Escolha **Sistema → Atualizar biblioteca**. Em **Jogos**, abra o cliente e siga as instruções dele para instalar seus jogos. Volte ao menu com **Super+Espaço** e atualize a biblioteca novamente.

O Robojon consulta no computador as listas de jogos instalados da Epic Games e do GOG no Heroic e os itens instalados e visíveis do Lutris. Os jogos do Bottles ficam dentro do aplicativo. Se algum jogo ficar de fora, abra-o pelo cliente. A execução depende do jogo, do driver e do ambiente escolhido.

## Duas instalações do mesmo cliente

A biblioteca mostra um atalho por cliente, com preferência pela versão nativa, e procura jogos nos dois perfis. Para abrir explicitamente o Lutris da sua conta Flatpak, execute `flatpak run --user net.lutris.Lutris`. A versão do Debian abre com `lutris`. As duas instalações podem ter configurações e bibliotecas diferentes.

Para atualizar o Heroic da sua conta, use `flatpak update --user com.heroicgameslauncher.hgl`. Para desinstalá-lo, faça backup das partidas primeiro e execute `flatpak uninstall --user com.heroicgameslauncher.hgl`. Para outros clientes, use o identificador da tabela. Os pacotes do Debian recebem atualizações pelo [gerenciador do sistema](system.md).

Se o assistente pedir revisão do repositório, confira `flatpak remotes --user --show-disabled -d`. Ele recusa um remoto pessoal chamado `flathub` com endereço desconhecido, desativado ou sem verificação de assinatura. Verifique a origem antes de mudar a configuração.
