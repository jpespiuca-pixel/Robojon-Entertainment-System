#!/bin/sh
# Executado exclusivamente na raiz descartável da imagem.
set -eu
rm -f /usr/sbin/policy-rc.d /etc/apt/apt.conf.d/docker-* /etc/dpkg/dpkg.cfg.d/docker-*
rm -f /var/lib/dbus/machine-id /var/lib/systemd/random-seed
: > /etc/machine-id
ln -s /etc/machine-id /var/lib/dbus/machine-id

sed -i 's/^# pt_BR.UTF-8 UTF-8/pt_BR.UTF-8 UTF-8/;s/^# en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
locale-gen
update-locale LANG=pt_BR.UTF-8

# Os binários GRUB para os dois firmwares e o suporte a LUKS já estão na
# raiz. Não usar o repositório APT do DVD oficial nem substituir debian.sources.
sed -i -e '/^  - sources-/d' -e '/^  - bootloader-config$/d' \
       -e 's/^prompt-install: false/prompt-install: true/' /etc/calamares/settings.conf
sed -i '/live-task-/d; /live-.*-doc/d' /etc/calamares/modules/packages.conf
mkdir -p /etc/default/grub.d
echo 'GRUB_DISTRIBUTOR="Robojon Entertainment System"' > /etc/default/grub.d/robojon.cfg

# Cópia normalizada para que os arquivos de origem possam ter umask 077.
install -m 755 /tmp/image/robojon-nvidia /usr/local/bin/
install -m 644 /tmp/image/robojon.desktop /usr/share/applications/
install -m 644 /tmp/image/robojon.desktop /etc/xdg/autostart/
install -m 644 /tmp/image/robojon-ready.* /etc/systemd/system/
systemctl enable robojon-ready.path lightdm NetworkManager
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon "$@"' > /usr/local/bin/robojon
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon.runtime run "$@"' > /usr/local/bin/robojon-run
chmod 755 /usr/local/bin/robojon /usr/local/bin/robojon-run

# Assegurar os módulos live mesmo se o kernel tiver sido configurado primeiro.
update-initramfs -u -k all
lsinitramfs /boot/initrd.img-* | grep '^scripts/live$'
rm -rf /tmp/image

# A memória da zram é alocada sob demanda. Não reservar metade da RAM física.
cat >/etc/systemd/zram-generator.conf <<'ZRAM'
[zram0]
zram-size = min(ram / 2, 4096)
compression-algorithm = zstd
swap-priority = 100
ZRAM

# A sessão de jogos não precisa de um compositor X11 adicional.
config=/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml
mkdir -p "$config"
cat >"$config/xfwm4.xml" <<'XML'
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfwm4" version="1.0">
  <property name="general" type="empty">
    <property name="use_compositing" type="bool" value="false"/>
  </property>
</channel>
XML
