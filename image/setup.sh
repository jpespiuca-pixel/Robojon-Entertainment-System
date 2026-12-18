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

# Manter os identificadores do Debian usados pelo APT e pelos drivers.
# /etc/os-release é originalmente um link para o arquivo do pacote base-files.
sed '/^PRETTY_NAME=/d; /^VARIANT=/d; /^VARIANT_ID=/d' /usr/lib/os-release > /etc/os-release.robojon
cat >> /etc/os-release.robojon <<'RELEASE'
PRETTY_NAME="Robojon Entertainment System"
VARIANT="Robojon Entertainment System"
VARIANT_ID=robojon
RELEASE
mv -f /etc/os-release.robojon /etc/os-release
printf '%s\n\n' 'Robojon Entertainment System   /   Debian GNU/Linux 13   /   \l' > /etc/issue

assets=/usr/lib/python3/dist-packages/robojon/assets
cat >> /etc/lightdm/lightdm-gtk-greeter.conf <<GREETER
background=$assets/orbita.png
user-background=false
default-user-image=$assets/robojon.svg
round-user-image=false
theme-name=Adwaita-dark
clock-format=%H:%M
GREETER

# O xfdesktop do Debian usa xfce-x.svg quando o monitor ainda não tem
# uma preferência. Preservar a arte original e a escolha posterior do usuário.
wallpapers=/usr/share/backgrounds/xfce
dpkg-divert --local --rename --divert "$wallpapers/xfce-x-original.svg" --add "$wallpapers/xfce-x.svg"
ln -s "$assets/orbita.png" "$wallpapers/xfce-x.svg"

# Os binários GRUB para os dois firmwares e o suporte a LUKS já estão na
# raiz. Não usar o repositório APT do DVD oficial nem substituir debian.sources.
sed -i -e '/^  - sources-/d' -e '/^  - bootloader-config$/d' \
       -e 's/^prompt-install: false/prompt-install: true/' /etc/calamares/settings.conf
sed -i '/live-task-/d; /live-.*-doc/d' /etc/calamares/modules/packages.conf
mkdir -p /etc/default/grub.d
echo 'GRUB_DISTRIBUTOR="Robojon Entertainment System"' > /etc/default/grub.d/robojon.cfg

# Cópia normalizada para que os arquivos de origem possam ter umask 077.
install -m 755 /tmp/image/robojon-nvidia /tmp/image/robojon-wine /usr/local/bin/
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon.diagnostics "$@"' > /usr/local/bin/robojon-check
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon.flatpak "$@"' > /usr/local/bin/robojon-lojas
chmod 755 /usr/local/bin/robojon-check /usr/local/bin/robojon-lojas
install -m 644 /tmp/image/robojon.desktop /tmp/image/robojon-panel.desktop /usr/share/applications/
install -m 644 /tmp/image/robojon.desktop /tmp/image/robojon-panel.desktop /etc/xdg/autostart/
install -m 644 /tmp/image/robojon-ready.* /etc/systemd/system/
systemctl enable robojon-ready.path lightdm NetworkManager
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon "$@"' > /usr/local/bin/robojon
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon.runtime run "$@"' > /usr/local/bin/robojon-run
printf '%s\n' '#!/bin/sh' 'exec /usr/bin/python3 -I -m robojon.panel "$@"' > /usr/local/bin/robojon-panel
chmod 755 /usr/local/bin/robojon /usr/local/bin/robojon-run /usr/local/bin/robojon-panel

# Assegurar os módulos live mesmo se o kernel tiver sido configurado primeiro.
update-initramfs -u -k all
lsinitramfs /boot/initrd.img-* | grep '^scripts/live$'

# A memória da zram é alocada sob demanda. Não reservar metade da RAM física.
cat >/etc/systemd/zram-generator.conf <<'ZRAM'
[zram0]
zram-size = min(ram / 2, 4096)
compression-algorithm = zstd
swap-priority = 100
ZRAM

# O Xfwm gerencia as janelas. O painel e o fundo iniciam juntos pelo XDG.
config=/etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml
mkdir -p "$config"
install -m 644 /tmp/image/xfce/*.xml "$config/"
sed -i '/^\[Desktop Entry\]/a Hidden=true' /etc/xdg/autostart/calamares-desktop-icon.desktop

# Conservar os atalhos de janela e terminal. Alt+F1 e Super+Espaço não
# dependem mais do menu de aplicativos do xfce4-panel.
shortcuts=/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml
sed -i '/value="xfce4-popup-applicationsmenu"/a\
      <property name="&lt;Super&gt;space" type="string" value="/usr/local/bin/robojon"/>
s#value="xfce4-popup-applicationsmenu"#value="/usr/local/bin/robojon"#' "$shortcuts"
grep -q 'name="&lt;Super&gt;space"' "$shortcuts"
rm -rf /tmp/image
