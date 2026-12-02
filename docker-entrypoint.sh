#!/bin/sh
# Sobe a interface web em 0.0.0.0 dentro do container.
# ENEM_DEMO=1 (padrao) usa as questoes de exemplo; ENEM_DEMO=0 usa data/processed.
set -eu

if [ "${ENEM_DEMO:-1}" = "1" ]; then
    exec python main.py web --host 0.0.0.0 --sem-navegador --demo
fi

exec python main.py web --host 0.0.0.0 --sem-navegador
