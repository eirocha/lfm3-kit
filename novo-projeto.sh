#!/usr/bin/env bash
# Gera a variante LFM3 de um projeto a partir DESTE kit (fonte única).
# Uso: novo-projeto.sh <dir-projeto-original> <doc_id[,doc_id2]> "<Tema/Nome>" [codigo]
# Cria <original>-lfm3/ ao lado do original, com runtime + guia + profile omp pronto.
# Env: RAG_SKILL (padrão ~/.omp/agent/skills/tutor-ads-rag/rag)
set -euo pipefail
[ $# -ge 3 ] || { sed -n '2,3p' "$0"; exit 1; }
KIT="$(cd "$(dirname "$0")" && pwd)"
ORIG="$(cd "$1" && pwd)"; DOC="$2"; DISC="$3"; COD="${4:-}"
NOME="$(basename "$ORIG")"; NEW="${ORIG}-lfm3"
[ -e "$NEW" ] && { echo "já existe: $NEW"; exit 1; }
RAG="${RAG_SKILL:-$HOME/.omp/agent/skills/tutor-ads-rag/rag}"
for d in ${DOC//,/ }; do "$RAG" docs "$d" 2>/dev/null | grep -q "$d" || echo "AVISO: doc_id '$d' não aparece em '$RAG docs'"; done

mkdir -p "$NEW"
cp -r "$KIT/scripts" "$KIT/.omp" "$NEW/"
mkdir -p "$NEW/templates"
cp "$KIT/templates/AGENTS.md.template" "$NEW/templates/"
sed "s/@TEMA@/$DISC/g" "$KIT/templates/omp-lfm3.sh" > "$NEW/scripts/omp-lfm3.sh" && chmod +x "$NEW/scripts/omp-lfm3.sh"
ln -sf scripts/tutor.py "$NEW/tutor.py"   # chamadas imperfeitas na raiz também funcionam
rm -rf "$NEW/scripts/__pycache__"
for d in aulas desafio estudos; do [ -e "$ORIG/$d" ] && ln -s "../$NOME/$d" "$NEW/$d"; done

printf '# Configuração por projeto (ver README.md do lfm3-kit)\nDISCIPLINA="%s"\nCODIGO="%s"\nDOC_ID="%s"\n' "$DISC" "$COD" "$DOC" > "$NEW/projeto.env"

# escopo: copia a seção "## Escopo do material" do AGENTS.md original, se existir
ESC="$(awk '/^## Escopo/{f=1;next} /^## /{f=0} f' "$ORIG/AGENTS.md" "$ORIG/.omp/AGENTS.md" 2>/dev/null | sed '/^$/d' || true)"
[ -n "$ESC" ] || ESC="(preencher: unidades e páginas — copiar do AGENTS.md original)"
NOME="$NOME" DISC="$DISC" COD="$COD" ESC="$ESC" python3 - "$NEW" <<'PY'
import os, sys
new = sys.argv[1]
s = open(new + "/templates/AGENTS.md.template", encoding="utf-8").read()
for k, v in (("NOME", os.environ["NOME"]), ("DISCIPLINA", os.environ["DISC"]),
             ("CODIGO", os.environ["COD"]), ("ESCOPO", os.environ["ESC"])):
    s = s.replace("{{%s}}" % k, v)
open(new + "/AGENTS.md", "w", encoding="utf-8").write(s)
open(new + "/README.md", "w", encoding="utf-8").write(
    f"# {os.environ['NOME']}-lfm3\nVariante LFM3-VL 2B de {os.environ['DISC']}. Guia e replicação: ~/Projects/lfm3-kit\n")
PY

# bootstrap idempotente do profile omp compartilhado por TODAS as variantes 2B
PDIR=~/.omp/profiles/lfm3/agent
mkdir -p "$PDIR"
[ -e "$PDIR/config.yml" ] || cp "$KIT/templates/profile-config.yml" "$PDIR/config.yml"
[ -e "$PDIR/models.yml" ] || cp "$KIT/templates/profile-models.yml" "$PDIR/models.yml"

cd "$NEW" && git init -q && git add -A && git -c user.name="${GIT_AUTHOR_NAME:-dupin}" -c user.email="${GIT_AUTHOR_EMAIL:-dupin@localhost}" commit -qm "variante LFM3-VL 2B"
echo "Criado: $NEW"
echo "Teste de fumaça: cd $NEW && python3 scripts/tutor.py duvida 'pergunta da disciplina'"
echo "Teste do agente: cd $NEW && scripts/omp-lfm3.sh  (1º turno deve citar (p. N) em <15s)"
