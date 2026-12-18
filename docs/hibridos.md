# Placas de vídeo em computadores híbridos

Em **Sistema → Compatibilidade → Placa de vídeo**, mantenha o padrão do sistema se os jogos já usam a placa desejada. A escolha afeta os próximos processos de jogo compatíveis. Ela não troca a GPU da área de trabalho. Para economizar bateria, volte ao padrão depois de jogar.

| Opção | Quando aparece | Como funciona |
| --- | --- | --- |
| Padrão do sistema | Sempre | O driver e o aplicativo decidem qual GPU usar. |
| Outra GPU Mesa | Pelo menos duas placas com drivers Mesa reconhecidos | `DRI_PRIME=1` solicita a primeira GPU diferente da padrão. Ela pode ser a integrada. |
| NVIDIA PRIME | Uma placa com driver `nvidia` e outra com driver Mesa reconhecido | Solicita renderização NVIDIA, seleciona GLX da NVIDIA e pede à camada Optimus que exponha apenas dispositivos NVIDIA ao Vulkan. |

O Robojon identifica as opções pelo driver carregado. AMD com `amdgpu` ou `radeon`, Intel com `i915` ou `xe` e NVIDIA com `nouveau` entram no grupo Mesa. Uma opção disponível não garante que o driver, o servidor gráfico e o jogo aceitem a troca.

Para a Steam nativa, adicione `robojon-run %command%` nas opções de inicialização do título se o campo estiver vazio. Preserve os argumentos que você já usa. Um cliente aberto antes da mudança pode continuar usando o ambiente anterior. Aplicativos Flatpak podem exigir configuração dentro do próprio cliente.

Se o jogo ignorar a preferência, confira se já definiu uma GPU em outra ferramenta ou por variáveis como `DRI_PRIME`, `VK_DRIVER_FILES` ou `__NV_PRIME_RENDER_OFFLOAD`. Essas escolhas têm prioridade. Se a GPU externa estiver desconectada, reabra o menu para atualizar a lista de placas. Para conferir o driver proprietário, veja [NVIDIA](nvidia.md).
