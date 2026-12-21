# Keiko Linux Lab - optional EndeavourOS Bash customization; merge into ~/.bashrc.
[[ $- != *i* ]] && return
alias ls='ls --color=auto'
alias grep='grep --color=auto'
if ! shopt -oq posix && ! declare -F _init_completion >/dev/null; then
    if [[ -r /usr/share/bash-completion/bash_completion ]]; then
        . /usr/share/bash-completion/bash_completion
    elif [[ -r /etc/bash_completion ]]; then
        . /etc/bash_completion
    fi
fi

# Retain the previous command's status and branch information.
keiko_prompt() {
    local status=$?
    KEIKO_GIT_BRANCH=""
    if command -v git >/dev/null 2>&1; then
        KEIKO_GIT_BRANCH=$(git branch --show-current 2>/dev/null) || KEIKO_GIT_BRANCH=""
        if [[ -z "$KEIKO_GIT_BRANCH" ]]; then
            local detached
            detached=$(git rev-parse --short HEAD 2>/dev/null) && KEIKO_GIT_BRANCH="detached:$detached"
        fi
    fi
    PS1='\[\e[38;5;81m\]╭─󰣇 \u@\h \[\e[38;5;39m\]󰉋 \w'
    if [[ -n "$KEIKO_GIT_BRANCH" ]]; then
        PS1+='\n\[\e[38;5;214m\]├─ ${KEIKO_GIT_BRANCH}'
    fi
    if ((status==0)); then PS1+='\n\[\e[1;32m\]❯'
    else PS1+='\n\[\e[1;31m\]❯'; fi
    PS1+='\[\e[0m\] '
    return "$status"
}
# If other prompt hooks are configured, merge this manually instead.
if [[ -z "${PROMPT_COMMAND:-}" || "${PROMPT_COMMAND:-}" == keiko_prompt ]]; then
    PROMPT_COMMAND=keiko_prompt
fi
