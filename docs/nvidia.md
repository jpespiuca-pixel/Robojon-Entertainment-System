# Placas NVIDIA no Robojon

A sessão live usa os drivers incluídos no Linux e no Mesa. A aceleração, o suporte a Vulkan e o controle de frequência do Nouveau dependem da geração da GPU. O instalador opcional abaixo trata do driver proprietário padrão do Debian 13 para computadores com uma placa compatível.

## Verificar e instalar

1. No terminal, execute `robojon-nvidia --check`. Esse diagnóstico local lista os IDs PCI de vídeo da NVIDIA e, caso o pacote `nvidia-detect` já esteja instalado, consulta a indicação do Debian para cada placa. O comando sem opções faz a mesma verificação.
2. **Depois de instalar o Robojon no disco e reiniciar fora da sessão live**, conecte-se à internet e execute `robojon-nvidia --install` como usuário comum com acesso a `sudo`.
3. A primeira confirmação autoriza atualizar os índices do APT e instalar ou atualizar `nvidia-detect`. O assistente só oferece o driver quando todas as placas NVIDIA detectadas têm recomendação explícita para `nvidia-driver`.
4. Revise a simulação do APT. A segunda confirmação autoriza a instalação do driver, dos cabeçalhos do kernel em uso, do DKMS, das bibliotecas gráficas e Vulkan de 64 e 32 bits e do `nvidia-smi`. O APT também pode pedir confirmação. Aguarde a compilação. O assistente verifica a presença do módulo no disco.
5. Após o sucesso, reinicie manualmente e confira `nvidia-smi`, `glxinfo -B` e `vulkaninfo --summary`. A GPU e o driver devem aparecer no resultado. Em notebooks híbridos, o desktop pode usar a GPU integrada. Para testar a NVIDIA com PRIME Render Offload, execute `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia glxinfo -B`.

Em notebooks com PRIME Render Offload, esta opção de inicialização de um título no Steam nativo solicita a GPU dedicada.

```text
__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia robojon-run %command%
```

## Quando o assistente interrompe a instalação

- **Secure Boot** — o assistente mantém a configuração do firmware. Com Secure Boot ativo, a chave pública do DKMS em `/var/lib/dkms/mok.pub` precisa estar registrada e ser reconhecida por `mokutil --test-key`. Se a chave não estiver registrada ou o estado for desconhecido, consulte o [guia de Secure Boot do Debian](https://wiki.debian.org/SecureBoot) antes de prosseguir. Um módulo sem assinatura reconhecida pode impedir a inicialização da interface gráfica.
- **Modelo sem indicação para o driver padrão** — placas antigas e modelos lançados depois da versão do pacote podem precisar de outra série do driver. Consulte o [guia NVIDIA do Debian](https://wiki.debian.org/NvidiaGraphicsDrivers). O assistente não adiciona repositórios externos nem troca automaticamente a série do driver.
- **Cabeçalhos indisponíveis** — verifique se os repositórios do Debian 13 incluem `main contrib non-free non-free-firmware` e se `dpkg --print-foreign-architectures` inclui `i386`. Se o kernel em execução saiu do repositório, atualize os pacotes `linux-image-amd64` e `linux-headers-amd64` pelo APT, reinicie no novo kernel e repita o assistente.
- **Falha do DKMS** — verifique `dkms status` e a saída do APT antes de reiniciar. Uma simulação bem-sucedida do APT só confirma que as dependências podem ser resolvidas. A compilação e a inicialização do módulo também precisam funcionar.
