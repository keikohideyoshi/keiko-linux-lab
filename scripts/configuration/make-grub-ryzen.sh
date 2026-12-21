#!/usr/bin/env bash
# Replaces the old whole-file Ryzen tuning script with a read-only review.
# No universal CPU-specific set of kernel arguments is safe for every host.
set -euo pipefail
if (($#>0)); then
    if [[ "$1" == -h || "$1" == --help ]]; then
        echo 'Usage: make-grub-ryzen.sh (read-only GRUB and running kernel review)'
        exit 0
    fi
    echo 'Automatic GRUB overwrite is no longer supported.' >&2
    exit 1
fi
echo 'Keiko Linux Lab - GRUB review (no changes)'
if [[ -r /proc/cmdline ]]; then
    printf '\n%s\n' 'Running kernel command line:'
    cat /proc/cmdline
fi
if [[ -r /etc/default/grub ]]; then
    printf '\n%s\n' 'Relevant existing GRUB settings (not executed):'
    grep -E '^[[:space:]]*(GRUB_TIMEOUT|GRUB_TIMEOUT_STYLE|GRUB_CMDLINE_LINUX|GRUB_CMDLINE_LINUX_DEFAULT|GRUB_DISABLE_OS_PROBER|GRUB_THEME)=' /etc/default/grub || true
else
    echo 'No readable /etc/default/grub. Verify that GRUB is the actual bootloader.'
fi
cat <<'EOF'

Review before changing anything:
  - Keep a visible boot menu and an existing recovery path.
  - Do not automatically rename network devices, force CPU idle/power
    parameters, IOMMU options, IRQ/RCU CPU lists or an unrelated GRUB theme.
  - If a specific kernel parameter is necessary, verify it for the running
    kernel and the actual hardware; change only that setting.
  - Back up /etc/default/grub and edit it manually.
  - Use maintenance/regenerate-grub.sh to preview generation of grub.cfg.
No bootloader installation, configuration write, or reboot was performed.
EOF
