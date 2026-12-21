#!/usr/bin/env bash
# Lance l'agent documentaliste. Les arguments reçus sont transmis à Copilot CLI.
set -euo pipefail
exec copilot --agent documentaliste --allow-tool='write(docs/**)' "$@"
