#!/usr/bin/env bash
set -euo pipefail
# Pass a configured SSH alias. Only the console needs the second forward.
forward=(-L 127.0.0.1:17070:127.0.0.1:17070)
if [[ "${CONSOLE:-0}" == 1 ]]; then forward+=(-L 127.0.0.1:17687:127.0.0.1:17687); fi
exec ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o StrictHostKeyChecking=yes "${forward[@]}" "${1:?请提供已验证的 SSH 主机别名}"
