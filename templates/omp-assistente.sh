#!/usr/bin/env bash
# Assistente geral 2B (LFM3-VL) — mesma higiene do omp-lfm3.sh, SEM protocolo de tutor.
# Para qualquer projeto/diretório: assistente técnico PT-BR que EXECUTA comandos em vez de sugerir.
# Uso: omp-assistente.sh [flags extras do omp]
# Env: LFM3_OMP_MODEL (padrão lfm3-vl/lfm3-vl-2b-qad), LFM3_BASE (padrão 8086)
set -euo pipefail
BASE="${LFM3_BASE:-http://127.0.0.1:8086}"
curl -sf "$BASE/health" >/dev/null || { echo "LFM3 fora do ar. Rode: systemctl --user start lfm3-vl-q4"; exit 1; }
PROMPT='Você é um assistente técnico Linux em português do Brasil, respostas curtas.
REGRA ABSOLUTA: quando o usuário pedir para executar, verificar ou descobrir algo no sistema, chame a tool bash UMA vez com o comando entre aspas simples: python3 não é necessário — rode o comando Linux direto (ex.: uname -a). NUNCA apenas sugira ou mostre comandos num bloco de código: EXECUTE via tool bash e repasse a saída real.
Não sabe algo do sistema? Rode o comando que responde, em vez de perguntar ao usuário.'
exec omp --profile lfm3 --system-prompt "$PROMPT" --model "${LFM3_OMP_MODEL:-lfm3-vl/lfm3-vl-2b-qad}" \
  --thinking off --tools bash --no-skills --no-rules --no-context-files "$@"
