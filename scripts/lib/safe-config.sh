#!/usr/bin/env bash
# Helpers for small managed configuration files. Callers enforce root on
# apply. Never edit unrelated files or follow symlinks.
keiko_fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
keiko_check_target() {
    local target=$1 marker=$2 dir
    dir=${target%/*}
    [[ -d "$dir" && "$(realpath -e -- "$dir")" == "$dir" ]] || keiko_fail "Unsafe or missing settings directory: $dir"
    [[ ! -L "$target" ]] || keiko_fail "Refusing symbolic link: $target"
    if [[ -e "$target" ]]; then
        [[ -f "$target" && "$(head -n 1 -- "$target")" == "$marker" ]] || keiko_fail "Existing file is not managed by this script: $target"
    fi
}
keiko_backup() {
    local target=$1 backup
    backup=$(mktemp "$target.backup.XXXXXXXX")
    cp --preserve=timestamps -- "$target" "$backup"
    chmod 600 "$backup"
    printf 'Backup: %s\n' "$backup"
}
keiko_write() {
    local target=$1 marker=$2 content=$3 tmp
    keiko_check_target "$target" "$marker"
    if [[ -f "$target" ]] && cmp -s "$target" <(printf '%s\n' "$content"); then
        printf 'Already configured: %s\n' "$target"
        return
    fi
    if [[ -e "$target" ]]; then keiko_backup "$target"; fi
    tmp=$(mktemp "$target.tmp.XXXXXXXX")
    if ! { printf '%s\n' "$content" > "$tmp" && chmod 644 "$tmp" && mv -T -- "$tmp" "$target"; }; then
        rm -f -- "$tmp"
        keiko_fail "Could not write: $target"
    fi
    printf 'Configured: %s\n' "$target"
}
keiko_remove() {
    local target=$1 marker=$2
    keiko_check_target "$target" "$marker"
    if [[ ! -e "$target" ]]; then printf 'No managed file to remove: %s\n' "$target"; return; fi
    keiko_backup "$target"
    rm -- "$target"
    printf 'Removed managed file: %s\n' "$target"
}
