# Keiko Linux Lab - NixOS i3 desktop.
# Consolidated from the original configuration3.nix (NixOS 25.11).
# Reviewed against NixOS 26.11 documentation. Hardware and identity are local.
{ lib, pkgs, ... }:

{
  imports = [
    ./hardware-configuration.nix
    ./local.nix
  ];

  # Networking, locale and keyboard.
  networking.networkmanager.enable = lib.mkDefault true;
  networking.firewall.enable = lib.mkDefault true;

  time.timeZone = lib.mkDefault "Europe/Budapest";
  i18n.defaultLocale = lib.mkDefault "hu_HU.UTF-8";
  console.keyMap = lib.mkDefault "hu";

  # X11 and i3, retaining LightDM. The user can override these defaults
  # in local.nix if another display manager or keyboard layout is required.
  services.xserver = {
    enable = true;
    xkb.layout = lib.mkDefault "hu";
    displayManager.lightdm = {
      enable = lib.mkDefault true;
      greeters.gtk.enable = lib.mkDefault true;
    };
    windowManager.i3 = {
      enable = true;
      extraPackages = with pkgs; [
        dmenu
        rofi
        i3status
        i3lock
        i3blocks
        xss-lock
      ];
    };
  };
  services.displayManager.defaultSession = lib.mkDefault "none+i3";
  services.displayManager.autoLogin.enable = lib.mkDefault false;
  security.pam.services.i3lock.enable = true;

  # PipeWire with PulseAudio compatibility; do not enable a competing server.
  security.rtkit.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    alsa.support32Bit = lib.mkDefault pkgs.stdenv.hostPlatform.isx86_64;
    pulse.enable = true;
  };
  services.pulseaudio.enable = false;
  services.printing.enable = lib.mkDefault false;

  # Standalone Thunar needs xfconf to persist its settings.
  programs.firefox.enable = true;
  programs.xfconf.enable = true;
  programs.thunar = {
    enable = true;
    plugins = with pkgs; [
      thunar-archive-plugin
      thunar-volman
    ];
  };
  services.gvfs.enable = true;
  services.tumbler.enable = true;

  # Rootless containers. Docker-compatible CLI remains available, but
  # do not add users to a privileged container engine group.
  virtualisation.podman = {
    enable = true;
    dockerCompat = lib.mkDefault true;
    defaultNetwork.settings.dns_enabled = true;
  };

  fonts.packages = with pkgs; [
    noto-fonts
    noto-fonts-cjk-sans
    noto-fonts-color-emoji
    font-awesome
    nerd-fonts.jetbrains-mono
    nerd-fonts.iosevka
  ];

  environment.systemPackages = with pkgs; [
    # System utilities.
    wget
    curl
    git
    fastfetch
    btop
    jq
    python3
    perl
    sysstat
    iproute2
    procps

    # Editors, terminals and the original second browser.
    gedit
    xfce4-terminal
    kitty
    chromium

    # i3 desktop tools. PulseAudio's client utilities (pactl) work with
    # the PipeWire Pulse server when the PulseAudio daemon is disabled.
    dunst
    picom
    flameshot
    feh
    polkit_gnome
    dex
    xrandr
    xset
    pulseaudio
    pavucontrol
    playerctl
    brightnessctl
    libnotify
    scrot
    imagemagick
    yad

    # Productivity and spelling. Use current dictionary attribute names.
    libreoffice-fresh
    hunspell
    hunspellDicts.hu-hu
    hunspellDicts.en-us-large

    # File manager archive integration and common compression tools.
    file-roller
    zip
    unzip
    gzip
    bzip2
    xz
    _7zz
    lz4
    gnutar

    # Podman is installed by its module; VirtualBox has its own optional
    # host module in local.nix rather than a bare package here.
    distrobox
  ];

  # Keep the original Polkit agent, using a Nix store path instead of
  # assuming conventional /usr/lib directories. i3 is not a full DE.
  security.polkit.enable = true;
  systemd.user.services.polkit-agent = {
    description = "Polkit authentication agent";
    wantedBy = [ "graphical-session.target" ];
    partOf = [ "graphical-session.target" ];
    after = [ "graphical-session-pre.target" ];
    serviceConfig = {
      Type = "simple";
      ExecStart = "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1";
      Restart = "on-failure";
      RestartSec = 1;
    };
  };

  # Preserve older generations by default. Local, reviewed GC policy is
  # optional, because it may remove the ability to boot into old generations.
  nix.settings.auto-optimise-store = lib.mkDefault true;
  nix.gc.automatic = lib.mkDefault false;

  # On an existing installation, define the ORIGINAL value in local.nix.
  # This is not a channel selector. For the source machine it was 25.11.
  # local.nix also owns the bootloader, kernel, username, hostname and mounts.
}
