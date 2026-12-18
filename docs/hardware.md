# Hardware e diagnóstico

Abra **Sistema → Compatibilidade → Diagnóstico** ou execute `robojon-check` no Terminal. O relatório local lista processador, memória, GPUs, drivers, Vulkan, OpenGL, bibliotecas gráficas por arquitetura, controles e volume. O painel mostra as versões das APIs detectadas. A presença de um pacote não garante que o jogo use aquela placa.

## Escolha o ajuste pelo sintoma

| Sintoma | O que verificar |
| --- | --- |
| Tela preta no boot | No GRUB, tente **Vídeo de compatibilidade**. Esse modo usa `nomodeset` e pode limitar a aceleração. |
| Poucos FPS em todos os jogos | Confira se o relatório indica renderização por software. Em PCs com duas GPUs, veja [Placa de vídeo](hibridos.md). |
| O jogo fecha ao abrir | Teste **Iniciar sem extras**. Isso pula GameMode, MangoHud e Gamescope nos comandos do Robojon. Experimente um ajuste por vez. |
| Placa antiga sem Vulkan adequado | Na Steam nativa, configure `robojon-run %command%` e experimente **Proton com OpenGL** para Direct3D 9 a 11. Ele ativa WineD3D e pode perder desempenho. Essa opção não resolve Direct3D 12. |
| Jogo antigo de 32 bits sem vídeo | Confira as linhas de 32 bits do driver em uso. Instalações Flatpak têm bibliotecas próprias. |
| Som no dispositivo errado | Use **Dispositivos → Dispositivos de áudio** para escolher o perfil e a saída HDMI, Bluetooth ou analógica. Para fones, faça o pareamento antes. |
| Wi-Fi ausente | Veja `nmcli device status`, `lspci -nnk`, `lsusb` e os avisos de firmware em `journalctl -k -b`. Um mesmo nome de adaptador pode ter vários chips. |
| Controle sem resposta | Use **Compatibilidade → Testar controle**. O jstest-gtk vê as interfaces de joystick do Linux. Confira também o [mapeamento SDL](controles.md) e o Steam Input. |
| Biblioteca em outro disco | Monte a unidade em Arquivos, confira a pasta na Steam e escolha **Sistema → Atualizar biblioteca**. Para prefixos Wine e Proton, prefira um sistema de arquivos Linux com permissões e links simbólicos. |

## Limites da imagem

- A ISO destina-se a PCs x86-64. O kernel e o firmware vêm do Debian 13. As bibliotecas i386 permitem executar programas de 32 bits em CPUs x86-64. Não há imagem para CPUs de 32 bits ou ARM.
- AMD Radeon e gráficos Ryzen usam os drivers do kernel e Mesa, conforme o modelo. Intel usa i915 ou Xe, incluindo modelos Arc suportados. A imagem usa Nouveau para NVIDIA. Verifique o [assistente NVIDIA](nvidia.md) no sistema instalado para o driver proprietário. Placas legadas e recém-lançadas podem exigir versões específicas.
- A imagem inclui firmware para vários chips AMD, Intel, NVIDIA, Broadcom, Qualcomm/Atheros, Realtek e MediaTek, além de perfis de áudio ALSA e firmware SOF e Cirrus. Para checar aceleração de vídeo use `vainfo` ou `vdpauinfo`. O suporte varia com a placa, o codec e o aplicativo.
- Use o perfil Leve em máquinas com poucos recursos. O perfil define limites nas ferramentas disponíveis. Resolução e qualidade devem ser escolhidas dentro de cada jogo. A presença de Proton ou Wine não garante que sistemas antitrapaça ou DRM aceitem Linux.

## Atualizações para hardware novo

Comece por **Sistema → Energia e manutenção → Atualizar pacotes** no sistema instalado. Para hardware que exige um kernel mais novo, consulte as [instruções oficiais de backports](https://backports.debian.org/Instructions/) para `trixie-backports`. Verifique a disponibilidade com `apt-cache policy linux-image-amd64 linux-headers-amd64`. Simule o plano com `apt-get -s --no-remove -t trixie-backports install linux-image-amd64 linux-headers-amd64` depois de configurar o repositório.

Antes de mudar o kernel, confira a compatibilidade dos módulos DKMS, principalmente da NVIDIA. Guarde o kernel anterior para recuperar o boot pelo menu avançado do GRUB. Ao considerar outra versão do Mesa, confira também a disponibilidade das bibliotecas i386 da mesma versão. Faça backup antes de alterar pacotes de vídeo ou de inicialização.
