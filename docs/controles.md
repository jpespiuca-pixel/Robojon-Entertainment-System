# Controles no Robojon

Conecte o controle por USB ou use **Sistema → Dispositivos → Bluetooth** para parear. A tela de Sistema indica quantos controles o menu reconheceu. Você pode conectar e desconectar durante a navegação.

O Robojon usa os mapeamentos do SDL2 para controles como Xbox, DualShock, DualSense, Switch Pro e Joy-Con. Nos modelos PlayStation reconhecidos, a interface exibe símbolos. Nos demais, mostra letras e as siglas LB/RB. A posição física das letras pode variar conforme o modelo e o mapeamento.

| Ação | Xbox | PlayStation | Switch Pro com letras correspondentes |
| --- | --- | --- | --- |
| Navegar | Direcional ou analógico esquerdo | Direcional ou analógico esquerdo | Direcional ou analógico esquerdo |
| Jogar ou selecionar | A | × | A |
| Voltar | B | ○ | B |
| Alternar abas | LB / RB | L1 / R1 | L / R |
| Abrir a Steam | Y | △ | Y |
| Favoritar ou mostrar janelas em Apps | X | □ | X |

Ao mover o analógico, solte-o para dar outro passo na mesma direção. Mudar para a direção oposta também dá um passo. Em um controle genérico sem mapeamento, o menu tenta o primeiro par de eixos, o direcional e os botões numerados a partir de zero.

## Corrigir um controle sem mapeamento

1. Conecte o controle e pressione **Ctrl+Alt+T**. O comando abaixo lista os nomes e identificadores SDL2 dos dispositivos conectados.

   ```sh
   python3 -I -c 'import pygame as p
   p.joystick.init()
   for index in range(p.joystick.get_count()):
       pad = p.joystick.Joystick(index)
       print(pad.get_name(), pad.get_guid())'
   ```

2. Crie a pasta `~/.config/robojon` se necessário. Salve um arquivo de texto regular chamado `gamecontrollerdb.txt` nela. Quando `XDG_CONFIG_HOME` estiver definido, use a pasta `robojon` dentro desse diretório. O menu ignora arquivos vazios, links simbólicos e arquivos maiores que 4 MiB.
3. Copie uma linha do [banco de controles SDL2](https://github.com/mdqinc/SDL_GameControllerDB) com o mesmo identificador e `platform:Linux`. Uma conexão Bluetooth pode apresentar outro identificador em relação ao USB. Use uma linha por mapeamento.
4. Saia do menu com **Esc** em Jogos e reabra com **Super+Espaço**. Para desfazer a configuração, renomeie o arquivo e reabra o menu.

Se você já configurou `SDL_GAMECONTROLLERCONFIG_FILE` no ambiente, o Robojon preserva esse caminho. Aplicativos abertos pelo menu podem herdar a variável. Jogos que usam outra biblioteca, o Steam Input ou seu próprio mapeamento podem exigir ajustes separados.
