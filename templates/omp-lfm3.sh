#!/usr/bin/env bash
# Abre o oh-my-pi neste projeto usando o LFM3-VL 2B local, em modo enxuto para modelos pequenos.
#
# Arquitetura (2026-11-08, pós-diagnóstico de diluição de contexto):
#   --system-prompt   SUBSTITUI o builtin de ~18.7k chars pelo protocolo do tutor (~800 chars)
#   --no-context-files  AGENTS.md do host e do projeto NÃO entram no contexto do modelo
#   --profile lfm3      settings isolados; config.yml do profile tem memory: backend: off
#                       (memória injetada fazia o 2B achar que já tinha a resposta e pular a RAG)
#   --tools bash        única tool; captura confirmou menu com 1 item
# Sem isso o 2B recebe ~5k tokens de instruções concorrentes e responde de memória.
#
# Uso: scripts/omp-lfm3.sh              (interativo)
#      scripts/omp-lfm3.sh -p "pergunta" (não interativo)
# Env: LFM3_OMP_MODEL (padrão lfm3-vl/lfm3-vl-2b-qad)
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="${LFM3_BASE:-http://127.0.0.1:8086}"
curl -sf "$BASE/health" >/dev/null || { echo "LFM3 fora do ar. Rode: systemctl --user start lfm3-vl-q4"; exit 1; }
PROMPT='Você é o tutor de @TEMA@. Responda sempre em português do Brasil, de forma curta.
REGRA ABSOLUTA: para qualquer pergunta de conteúdo, chame a tool bash UMA vez executando o tutor local deste projeto (script tutor.py, modos duvida/mcq/simulado, passando a pergunta do usuário). Depois repasse a saída dele EXATAMENTE como veio — que já traz citação (p. N). Nunca responda de memória nem use o contexto como fonte. Se a saída for recusa (FORA DO ACERVO ou NÃO VERIFICADO), repasse a recusa e NADA mais — não tente responder por conta própria, nem invente autor, página ou conteúdo. Se o tutor falhar, repita a chamada.'
exec omp --profile lfm3 --system-prompt "$PROMPT" --model "${LFM3_OMP_MODEL:-lfm3-vl/lfm3-vl-2b-qad}" \
  --thinking off --tools bash --no-skills --no-rules --no-context-files "$@"
