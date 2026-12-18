# Jogos de Windows fora da Steam

No sistema instalado, abra **Sistema → Compatibilidade → Instalar Wine**. Depois da instalação, selecione **Adicionar jogo do Wine** nessa mesma tela. Escolha um executável confiável e use **Sistema → Atualizar biblioteca**. Para escolher um nome personalizado, use a opção de terminal abaixo.

O Robojon oferece o Wine como opção para executáveis locais de Windows. Para jogos da Steam, prefira o [Proton no próprio cliente](runtime.md). O assistente usa o Wine dos repositórios Debian e não instala DXVK, jogos nem componentes proprietários. A compatibilidade varia conforme o título, o driver de vídeo, as dependências e os sistemas antitrapaça.

## Preparar o Wine

1. Instale o Robojon no disco, reinicie pelo sistema instalado e conecte-se à internet.
2. Abra **Terminal** com **Ctrl+Alt+T**. Execute `robojon-wine` para conferir a disponibilidade do Wine.
3. Para instalar, execute `robojon-wine --install` como usuário comum. O assistente verifica o Debian 13 amd64 e a arquitetura i386. Na sessão live, a instalação fica bloqueada.
4. Digite `SIM` para permitir a atualização dos índices APT. Confira a simulação, inclusive o espaço necessário. Digite `SIM` novamente se quiser instalar os pacotes de 32 e 64 bits. O APT pode pedir confirmação adicional. Somente a atualização dos índices e a instalação usam `sudo`.

## Adicionar à biblioteca

Escolha o executável principal de um jogo já descompactado ou instalado. Mantenha os arquivos auxiliares na estrutura original. Substitua o caminho e o nome no exemplo. As aspas permitem usar pastas com espaços.

```sh
robojon-wine --add "$HOME/Jogos/Meu Jogo/Jogo.exe" --name "Meu Jogo"
```

Se omitir `--name`, o Robojon usará o nome do arquivo sem a extensão. O cadastro apenas acrescenta uma entrada a `~/.config/robojon/games.json`. Uma biblioteca inválida, um link simbólico ou um identificador já cadastrado interrompem a operação. Se você configurou `XDG_CONFIG_HOME`, a biblioteca fica sob essa pasta.

Abra **Sistema → Atualizar biblioteca** e selecione o título em **Jogos**. O primeiro início pode demorar enquanto o Wine cria a pasta do jogo em `~/.local/share/robojon/wine/` ou em `$XDG_DATA_HOME/robojon/wine/`. Essa pasta, chamada prefixo, armazena o ambiente Windows do executável, inclusive o registro e possíveis partidas salvas. O prefixo depende do caminho completo do executável. Outro arquivo, mesmo com o mesmo nome em uma pasta diferente, recebe seu próprio prefixo. Faça backup antes de mover o jogo ou apagar um prefixo.

**Execute apenas programas confiáveis.** Cada programa aberto pelo Wine tem acesso aos arquivos da sua conta. Os prefixos separam as configurações dos jogos, mas não oferecem isolamento de segurança. Nunca execute o jogo com `sudo`.
