# Controles do sistema

- **Som** usa o PipeWire e o WirePlumber. O ajuste rápido atua na saída padrão e limita os novos valores a 100%. Se o som estiver mudo, aumente um passo para ouvi-lo em volume baixo. Abra as configurações de áudio para trocar a saída ou ajustar aplicativos individualmente.
- **Rede** mostra o nome da primeira conexão ativa do NetworkManager, exceto a interface local de loopback. Esse indicador não confirma acesso à internet. O editor de conexões permite alterar perfis. Para procurar redes Wi-Fi por perto, use o ícone de rede do Xfce.
- **Bluetooth** abre o Blueman. Deixe o controle ou fone em modo de pareamento e procure o dispositivo.
- **Vídeo** abre as configurações de tela do Xfce. Escolha um modo suportado pelo monitor.
- A leitura da bateria usa a primeira bateria interna com carga disponível. O espaço livre corresponde ao sistema de arquivos da pasta pessoal. Em uma sessão live, o espaço para novas gravações pode vir da RAM.

## Atualizar o sistema instalado

Conecte o computador à energia e à rede e salve o progresso dos jogos. A atualização abre um terminal interativo. Digite a senha de administrador no terminal e confira os pacotes antes de aceitar a atualização. O APT atualiza os índices dos repositórios Debian e só prossegue se a consulta for bem-sucedida. Ao terminar, leia o resultado antes de fechar a janela. Reinicie se tiver instalado um kernel novo.

Essa opção fica bloqueada na sessão live. Ela cobre os pacotes gerenciados pelo APT. Os jogos e as versões do Proton recebem atualizações pela Steam. Os arquivos próprios do Robojon incluídos na imagem não recebem atualizações pelo APT.

## Energia

As ações de suspender, reiniciar e desligar usam o systemd e dependem das permissões da sessão e do suporte do equipamento. Salve o progresso antes de sair. Desligar ou reiniciar descarta as alterações de uma sessão live sem persistência.
