# Keiko Linux Lab - optional Bash settings; merge into ~/.bashrc.
[[ $- != *i* ]] && return
alias ls='ls --color=auto'
alias grep='grep --color=auto'
PS1='[\u@\h \W]\$ '
# System info on demand by default (no launch delay).
if [[ "${KEIKO_SHOW_FASTFETCH:-0}" == 1 ]] && command -v fastfetch >/dev/null 2>&1; then
    fastfetch
fi
