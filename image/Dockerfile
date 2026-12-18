FROM debian:trixie-slim AS system
COPY image/packages /tmp/packages
RUN set -eux; \
    sed -i 's/^Components: main$/Components: main contrib non-free non-free-firmware/' /etc/apt/sources.list.d/debian.sources; \
    rm /etc/dpkg/dpkg.cfg.d/docker; \
    dpkg --add-architecture i386; \
    apt-get -o Acquire::Retries=4 update; \
    DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=4 install -y --no-install-recommends $(cat /tmp/packages); \
    rm -rf /var/lib/apt/lists/* /tmp/packages

FROM debian:trixie-slim AS tools
RUN apt-get update && apt-get install -y --no-install-recommends \
        grub-pc-bin grub-efi-amd64-bin grub-common mtools xorriso squashfs-tools

FROM system AS console
RUN apt-get -o Acquire::Retries=4 update && DEBIAN_FRONTEND=noninteractive \
    apt-get -o Acquire::Retries=4 install -y --no-install-recommends \
        luanti luanti-game-minetest trigger-rally console-setup nano xdg-utils \
        systemd-zram-generator wireplumber bash-completion xinput && \
    rm -rf /var/lib/apt/lists/*

FROM console AS panel
RUN apt-get -o Acquire::Retries=4 update && DEBIAN_FRONTEND=noninteractive \
    apt-get -o Acquire::Retries=4 install -y --no-install-recommends \
        python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0 librsvg2-common \
        mousepad xfce4-taskmanager ristretto && \
    rm -rf /var/lib/apt/lists/* && \
    python3 -I -c 'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Wnck", "3.0")'

FROM panel AS compat
RUN --mount=type=bind,source=image/compat-packages,target=/tmp/compat-packages \
    apt-get -o Acquire::Retries=4 update && DEBIAN_FRONTEND=noninteractive \
    apt-get -o Acquire::Retries=4 install -y --no-install-recommends $(cat /tmp/compat-packages) && \
    rm -rf /var/lib/apt/lists/*

FROM compat AS desktop
RUN --mount=type=bind,target=/src --mount=type=tmpfs,target=/tmp/check \
    PATH="$PATH:/usr/games" && command -v lutris && command -v libreoffice && \
    test -s /usr/share/applications/libreoffice-writer.desktop && \
    test -s /usr/share/applications/libreoffice-calc.desktop && \
    test -s /usr/share/applications/libreoffice-impress.desktop && \
    HOME=/tmp/check sh /src/image/check-office.sh && \
    cp -r /src/image /tmp/image && sh /tmp/image/setup.sh && \
    cp -r /src/robojon /usr/lib/python3/dist-packages/robojon && \
    chmod -R a+rX /usr/lib/python3/dist-packages/robojon && \
    test -s /usr/lib/python3/dist-packages/robojon/assets/robojon.svg && \
    test -s /usr/lib/python3/dist-packages/robojon/assets/horizonte.zip && \
    test -s /usr/share/backgrounds/xfce/xfce-x.svg && \
    python3 -I -c 'from robojon import runtime, orbita, diagnostics, flatpak, wine; games = runtime.games(); assert games[0].available and any(g.id == "lutris" for g in games)'

FROM tools AS mastering
COPY image/grub.cfg /iso/boot/grub/grub.cfg
# O live-config só cria o hostname pedido no GRUB se não herdar o do contêiner.
RUN --mount=type=bind,from=desktop,target=/rootfs \
    set -eu; mkdir /iso/live; \
    cp /rootfs/boot/vmlinuz-* /iso/live/vmlinuz; \
    cp /rootfs/boot/initrd.img-* /iso/live/initrd.img; \
    mksquashfs /rootfs /iso/live/filesystem.squashfs -noappend -comp zstd -Xcompression-level 8 \
        -processors 4 -no-progress -e .dockerenv etc/hostname etc/hosts; \
    grub-script-check /iso/boot/grub/grub.cfg; \
    grub-mkrescue -o /Robojon-Entertainment-System.iso /iso -volid ROBOJON

FROM scratch AS release
COPY --from=mastering /Robojon-Entertainment-System.iso /
