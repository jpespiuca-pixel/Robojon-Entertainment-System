# Controles do sistema

- **Som** usa o PipeWire e o WirePlumber. O ajuste rápido atua na saída padrão e limita os novos valores a 100%. Se o som estiver mudo, aumente um passo para ouvi-lo em volume baixo. Abra as configurações de áudio para trocar a saída ou ajustar aplicativos individualmente.
- **Rede** mostra o nome da primeira conexão ativa do NetworkManager, exceto a interface local de loopback. Esse indicador não confirma acesso à internet. O editor de conexões permite alterar perfis. Em **Sistema → Dispositivos → Conectar ao Wi-Fi** ou pelo botão de rede da barra, escolha uma rede com as setas e pressione Enter. O Robojon usa o `nmtui` para essa etapa.
- **Bluetooth** abre o Blueman. Deixe o controle ou fone em modo de pareamento e procure o dispositivo.
- **Vídeo** abre as configurações de tela do Xfce. Escolha um modo suportado pelo monitor.
- A leitura da bateria usa a primeira bateria interna com carga disponível. O espaço livre corresponde ao sistema de arquivos da pasta pessoal. Em uma sessão live, o espaço para novas gravações pode vir da RAM.

## Barra e janelas

Abra **Apps → Ver janelas** ou pressione Esc em Jogos para ver a área de trabalho. A barra reserva 64 pixels na borda inferior e fica escondida em tela cheia. A cor dos destaques acompanha a opção escolhida em **Sistema → Personalizar**. Os ícones à esquerda abrem o menu, os jogos, o gerenciador de arquivos, o navegador e o terminal. Clique no título de uma janela para alternar ou minimizar. À direita ficam áudio, rede, configurações, hora e data.

Se a barra fechar, abra o terminal com **Ctrl+Alt+T** e execute `robojon-panel`. O menu em tela cheia também pode ser iniciado com **Super+Espaço**. Para testar o painel em uma sessão de desenvolvimento no Debian 13, use Python do sistema com `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`, `gir1.2-wnck-3.0`, `librsvg2-common` e `x11-utils` em uma sessão X11 de teste. Os atalhos do painel esperam o Robojon instalado em `/usr/local/bin`.

## Papel de parede

Escolha **Sistema → Personalizar → Papel de parede**. O painel aplica a escolha em poucos segundos. Para ver a área de trabalho com o controle, vá a **Apps** e aperte **X** no Xbox ou **□** no PlayStation. No teclado use **F** nessa aba. Pressione **Super+Espaço** para voltar a Jogos.

O fundo padrão, **Horizonte**, mostra a luz do disco de gás curvada ao redor de um buraco negro. A animação tem um ciclo de dez segundos com 120 quadros a 1440 × 810. O Robojon lê os quadros do arquivo local `robojon/assets/horizonte.zip` e ajusta a imagem a cada tela com recorte central. O painel pula quadros sob carga. Se o arquivo não estiver disponível, ele exibe Órbita.

Para recriar a animação a partir do gerador em C++17, instale `g++`, `ffmpeg` com libwebp e `python3` e execute `tools/horizonte.sh` na raiz do projeto. O script recria o arquivo de quadros e a prévia `docs/horizonte.webp`. A compilação normal da ISO usa os quadros incluídos no repositório.

## Atualizar o sistema instalado

Conecte o computador à energia e à rede e salve o progresso dos jogos. A atualização abre um terminal interativo. Digite a senha de administrador no terminal e confira os pacotes antes de aceitar a atualização. O APT atualiza os índices dos repositórios Debian e só prossegue se a consulta for bem-sucedida. Ao terminar, leia o resultado antes de fechar a janela. Reinicie se tiver instalado um kernel novo.

Essa opção fica bloqueada na sessão live. Ela cobre os pacotes gerenciados pelo APT. Os jogos e as versões do Proton recebem atualizações pela Steam. Os arquivos próprios do Robojon incluídos na imagem não recebem atualizações pelo APT.

## Energia

As ações de suspender, reiniciar e desligar usam o systemd e dependem das permissões da sessão e do suporte do equipamento. Salve o progresso antes de sair. Desligar ou reiniciar descarta as alterações de uma sessão live sem persistência.
