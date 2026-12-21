#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source ./runtime.sh
normal_user
case ${1:-} in
    --help|-h) echo "Használat: $0 [--check|--setup]"; exit;;
    --setup)
        [[ $# == 1 ]] || die 'A --setup külön kapcsoló.'
        bash ./install.sh --apply
        ;;
    --check|'') [[ $# -le 1 ]] || die 'Túl sok argumentum.';;
    *) die "Ismeretlen kapcsoló: $1";;
esac
native_check || die "A rendszerfüggőségek hiányoznak. Indítsd: bash install.sh --dry-run"
python_check || die "A Python-környezet vagy libVLC hiányos. Indítsd: bash install.sh --apply"
[[ ${1:-} == --check ]] && exit 0
export LC_NUMERIC=C
exec .venv/bin/python -B main.py
