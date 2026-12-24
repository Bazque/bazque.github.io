#!/usr/bin/env bash
# Защита сервера «Тут твой аромат». Запуск под root, шаги по очереди:
#   harden-server.sh check     только смотрит и показывает, ничего не меняет
#   harden-server.sh update    ставит обновления и включает автоматические обновления безопасности
#   harden-server.sh keyonly   отключает вход по паролю; сработает, только если вход по ключу уже проверен
#   harden-server.sh undo      возвращает вход по паролю
# Значения паролей и токенов скрипт не читает и не печатает.
set -euo pipefail

CONF=/etc/ssh/sshd_config.d/00-tut-tvoy-aromat.conf
say()  { printf '\n\033[1;32m%s\033[0m\n' "$*"; }
stop() { printf '\n\033[1;31mСТОП: %s\033[0m\n' "$*"; exit 1; }
[ "$(id -u)" -eq 0 ] || stop "запусти под root."

reload_ssh() {
  sshd -t || return 1
  systemctl reload ssh 2>/dev/null || systemctl reload sshd
}
setting() { sshd -T -C user=root,host=localhost,addr=127.0.0.1 | awk -v k="$1" '$1==k{print $2; exit}'; }

check() {
  say "Вход на сервер"
  echo "по паролю: $(setting passwordauthentication)   root: $(setting permitrootlogin)"
  echo "ключей для root: $(grep -cE '^[^#]*(ssh-|ecdsa-|sk-)' /root/.ssh/authorized_keys 2>/dev/null || true)"
  say "Обновления"
  if [ -f /var/run/reboot-required ]; then echo "нужна перезагрузка: да"; else echo "нужна перезагрузка: нет"; fi
  uptime -p
  say "Программы, которые слушают сеть"
  ss -ltnpH | awk '{print $4, $6}'
  say "Сервисы, добавленные вручную (среди них должен быть бот)"
  find /etc/systemd/system -maxdepth 1 -type f -name '*.service' -printf '%f\n' | while read -r u; do
    echo "$u: автозапуск $(systemctl is-enabled "$u" 2>/dev/null || true), пользователь $(systemctl show -p User --value "$u" | sed 's/^$/root/')"
  done
  if command -v docker >/dev/null; then
    docker ps -q 2>/dev/null | while read -r c; do docker inspect -f '{{.Name}}: docker, перезапуск {{.HostConfig.RestartPolicy.Name}}' "$c"; done || true
  fi
  if command -v pm2 >/dev/null; then echo "pm2 установлен"; fi
  say "Файлы с токенами: кто может их читать"
  find /root /home /opt /srv /var/www -xdev -name '.env*' -type f -not -path '*/node_modules/*' -printf '%m %u %p\n' 2>/dev/null || true
}

update() {
  say "Ставлю обновления…"
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a apt-get -y -q \
    -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold upgrade
  DEBIAN_FRONTEND=noninteractive apt-get install -y -q unattended-upgrades
  printf 'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n' > /etc/apt/apt.conf.d/20auto-upgrades
  say "ГОТОВО. Обновления стоят, исправления безопасности дальше ставятся сами."
  if [ -f /var/run/reboot-required ]; then echo "Нужна перезагрузка, но сначала проверь по check, что у бота включён автозапуск."; fi
}

keyonly() {
  local keys logged="" fp
  [ -s /root/.ssh/authorized_keys ] || stop "у root ещё нет ключа. Ничего не менял."
  keys="$(ssh-keygen -lf /root/.ssh/authorized_keys | awk '{print $2}')"
  # пускаем дальше, только если одним из этих ключей уже заходили за последний час
  logged="$(journalctl --since '-1 hour' -o cat _COMM=sshd + _COMM=sshd-session 2>/dev/null | grep 'Accepted publickey for root' || true)"
  for fp in $keys; do
    case "$logged" in *"$fp"*) fp=ok; break ;; esac
  done
  [ "${fp:-}" = ok ] || stop "за последний час никто не входил по ключу. Сначала зайди по ключу, потом повтори. Ничего не менял."
  printf '# Создан deploy/harden-server.sh. Вернуть пароль: harden-server.sh undo\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' > "$CONF"
  if ! sshd -t || [ "$(setting passwordauthentication)" != no ]; then
    rm -f "$CONF"; stop "настройка не применилась, я её убрал. Вход работает как раньше."
  fi
  reload_ssh
  say "ГОТОВО. Вход только по ключу. Не закрывай это окно, пока не проверишь вход в новом."
}

undo() {
  rm -f "$CONF"; reload_ssh
  say "Моя настройка убрана. Вход по паролю: $(setting passwordauthentication)"
}

case "${1:-}" in
  check|update|keyonly|undo) "$1" ;;
  *) stop "укажи шаг: check, update, keyonly или undo." ;;
esac
