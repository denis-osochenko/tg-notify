# Source from ~/.zshrc: Telegram alert when a long command ends while you are away.
[[ -o interactive ]] || return 0
zmodload zsh/datetime
autoload -Uz add-zsh-hook

: ${TG_NOTIFY_MIN_SECONDS:=120}
: ${TG_NOTIFY_BIN:=${${(%):-%x}:A:h:h}/bin/tg-notify}
(( ${+TG_NOTIFY_SKIP} )) || typeset -ga TG_NOTIFY_SKIP=(
  claude pi codex opencode vim nvim vi nano emacs less more man top htop btop watch
  ssh mosh tmux screen zsh bash sh python python3 node irb psql mysql redis-cli lazygit k9s fg tail
)

# Program name only: full command lines can contain secrets.
_tg_notify_name() {
  local word in_cd=0
  for word in ${(z)1}; do
    if (( in_cd )); then
      [[ $word == ('&&'|'||'|';') ]] && in_cd=0
      continue
    fi
    case $word in
      cd) in_cd=1 ;;
      *=*|-*|'('|'{'|'&&'|'||'|';'|sudo|time|env|command|nohup|caffeinate|rtk) ;;
      *) REPLY=${word:t}; return ;;
    esac
  done
  REPLY=command
}

_tg_notify_duration() {
  local s=$1
  if (( s >= 3600 )); then REPLY="$(( s / 3600 ))h $(( s % 3600 / 60 ))m"
  elif (( s >= 60 )); then REPLY="$(( s / 60 ))m $(( s % 60 ))s"
  else REPLY="${s}s"; fi
}

_tg_notify_preexec() {
  _tg_notify_start=$EPOCHSECONDS
  _tg_notify_cmd=$3
}

_tg_notify_precmd() {
  local code=$? REPLY name text
  [[ -n $_tg_notify_start ]] || return 0
  local secs=$(( EPOCHSECONDS - _tg_notify_start )) cmd=$_tg_notify_cmd
  unset _tg_notify_start _tg_notify_cmd
  (( secs >= TG_NOTIFY_MIN_SECONDS )) || return 0
  (( code == 130 || code == 146 || code == 148 )) && return 0   # Ctrl-C, Ctrl-Z: you were there
  _tg_notify_name "$cmd"; name=$REPLY
  (( ${TG_NOTIFY_SKIP[(Ie)$name]} )) && return 0
  _tg_notify_duration $secs
  if (( code )); then text="❌ $name failed ($code) after $REPLY (${PWD:t})"
  else text="✅ $name finished in $REPLY (${PWD:t})"; fi
  "$TG_NOTIFY_BIN" wait "$TTY" "$text" </dev/null >/dev/null 2>&1 &!
}

add-zsh-hook preexec _tg_notify_preexec
add-zsh-hook precmd _tg_notify_precmd
