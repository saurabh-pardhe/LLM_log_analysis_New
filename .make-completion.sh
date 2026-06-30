#!/bin/bash
# Bash completion for Makefile targets
# Add to your ~/.bashrc or ~/.zshrc:
#   source /path/to/.make-completion.sh

_make_completion() {
    local cur prev targets
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    
    # Get targets from Makefile
    targets=$(make -qp 2>/dev/null | awk -F':' '/^[a-zA-Z0-9][^$#\/\t=]*:([^=]|$)/ {split($1,A,/ /);for(i in A)print A[i]}' | sort -u)
    
    COMPREPLY=($(compgen -W "${targets}" -- ${cur}))
    return 0
}

complete -F _make_completion make

