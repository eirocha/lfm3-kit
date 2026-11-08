# lfm3-kit — tutor 2B local com RAG para qualquer projeto

Kit-fonte-única para criar variantes `<projeto>-lfm3`: um tutor do projeto rodando no
modelo local LFM3-VL 2B (llama-server), com omp como interface e RAG determinístico
fora do modelo. Serve para qualquer domínio com base de conhecimento indexada em RAG —
disciplinas, áreas jurídicas, financeiro, técnico, o que for. Este workspace é o ÚNICO
lugar que guarda templates, gerador e guia; as variantes carregam só runtime.

## Pré-requisitos

- `llama-server` (LFM3-VL 2B QAD-Q4_0) em `127.0.0.1:8086`:
  `systemctl --user start lfm3-vl-q4`; teste: `curl -s localhost:8086/v1/models`.
  A unit DEVE ter `--reasoning off` — com `on`, o 2B entra em loop de raciocínio de
  3–4 min e fabrica citações [DIRETO: turnos da pane w8:p8 antes do restart, 2026-11-08].
- Skill RAG com o conteúdo do projeto indexado (padrão: `~/.omp/agent/skills/tutor-ads-rag/rag`;
  troque com `RAG_SKILL=<caminho>` ao chamar o gerador). Descubra os `doc_id` com
  `<rag> docs <termo>`.
- Projeto original em `~/Projects/...` (conteúdo a tutorar + AGENTS.md com seção
  `## Escopo`, se fizer sentido).

## Criar variante

```bash
cd ~/Projects/lfm3-kit
./novo-projeto.sh ~/Projects/<area>/<projeto> <doc_id[,doc_id2]> "<Tema do tutor>" [codigo]
# domínios fora do padrão do kit: RAG_SKILL=~/caminho/rag ./novo-projeto.sh ...
```

O gerador cria `<original>-lfm3/` com: runtime (`scripts/tutor.py`, `bench.py`,
`omp-lfm3.sh` com o tema já injetado), slash commands (`.omp/commands/`), `projeto.env`,
`AGENTS.md` (gerado do template), git init — e bootstrapa o profile omp compartilhado
(`~/.omp/profiles/lfm3/`, idempotente).

Depois, edite no variant: `Escopo` no AGENTS.md (copiado do original quando existe)
e confira os `doc_id` no `projeto.env`.

## O que muda por projeto

| Item | Onde | Observação |
|---|---|---|
| Tema, código, `doc_id` | `projeto.env` | `<rag> docs <termo>` lista os doc_id |
| Escopo do conteúdo | `AGENTS.md` § Escopo | copiar do projeto original |
| Limites/bench | `AGENTS.md` § Limites | refazer após benchmark próprio |

O que NÃO muda: `tutor.py`, `bench.py`, `omp-lfm3.sh`, `.omp/commands/`,
profile omp. Correções de runtime devem ser feitas NO KIT e copiadas para as
variantes existentes (o kit é a fonte única).

## Arquitetura do agente (lições de 2026-11-08 — não reverta sem reler)

Sintoma original: o 2B dava voltas por 3–4 min, não chamava tool e fabricava citação
`(p. N)` [DIRETO: pane w8:p8, turnos das sessões 15:38–16:43 de 2026-11-08]. Quatro causas
raiz, quatro correções — todas gravadas no kit:

1. **Reasoning no servidor** — `llama-server --reasoning on` gerava raciocínio em loop
   mesmo com omp `--thinking off`. Correção: unit `lfm3-vl-q4.service` com `--reasoning off`
   [DIRETO: ps após restart mostra `--reasoning off`; T1 caiu de 3–4 min para ~9 s].
2. **Diluição de contexto** — omp builtin de 18.716 chars de system prompt (medição por
   proxy captor [DIRETO: /tmp/omp_req_capture.json, 2026-11-08]). Correção: launcher com
   `--system-prompt` SUBSTITUTIVO (~1.1k chars com a REGRA do tutor.py) +
   `--no-context-files --no-skills --no-rules`.
3. **Memória como falsa fonte** — blocos de memória (Mnemopi) entravam no contexto mesmo
   substituindo o system prompt [DIRETO: captura com system 4341 chars ainda mostrava
   `# Memory`/`coding-agent-transcript`] e o 2B os tratava como apostila. Correção:
   profile `lfm3` com `memory: backend: off`.
4. **Temperatura = loteria do turno 1** — omp NÃO envia temperature; llama-server usa
   default 0.8. Medido com 5 amostras por temperatura: 0.8 → 3/5 tool calls; 0.1 → 5/5
   [DIRETO: curl na 8086, 2026-11-08]. Correção: `--temp 0.1` na unit (fallback para
   requisições sem sampling — caso do omp).

### Evolução do REGRA (protocolo de tool-call é sensível ao formato — re-teste 3 turnos ao mudar)

| Versão | Resultado |
|---|---|
| Comando heredoc literal no prompt | 3/3 na sessão nova, decai após ~4 turnos; 2B copia o `EOF` como pergunta |
| Comando com aspas duplas | bug de quoting no launcher (`'<pergunta>'` fechava a string PROMPT) + 0/3 tool calls (imprimia comando como texto) |
| **Abstrata (final)**: "chame a tool bash executando o tutor local (script tutor.py, modos duvida/mcq/simulado, passando a pergunta)" + cláusula de relay de recusas | **4/4 turnos via tutor.py com (p. N) real** [DIRETO: sessão 17:5x, 2026-11-08] |

Chave da estabilidade: **não mostrar o comando literal** (2B em temp baixa copia o texto
em vez de emitir toolCall) e **tornar chamadas imperfeitas funcionais** — o gerador cria
symlink `tutor.py` na raiz, `tutor.py` aceita chamada sem subcomando (default `duvida`),
junta args soltos numa pergunta única e resolve `projeto.env` via `realpath`.

### Tutor.py — portões anti-alucinação (determinísticos, sem LLM)

- **Sem trecho (ou sim < `LFM3_MIN_SIM`, default 0.45) → recusa fixa antes de chamar o
  modelo** — fabricação com página falsa exigia geração; sem geração, não existe
  [DIRETO: "ranger verde" → recusa instantânea].
- **2º passe de RAG (título do acervo + pergunta) SOMENTE para perguntas de metadados**
  (autor, editora, ano, expediente — regex no tutor.py). Motivo: "quem é o autor do
  livro?" tem zero hits no 1º passe (chunk de expediente não disputa as 40 vagas contra
  19.710 chunks de 93 docs), mas a query com título recupera chunk 0/1 (sim 0.87). Sem o
  gate, "a qual universidade pertence?" puxava os mesmos trechos de metadados e o modelo
  fabricava `UFRGS (p. 2)` [DIRETO: pane w8:p8, 2026-11-08]. Com o gate: universidade →
  recusa; autor → `Nader Ghoddosi Meyre Barbosa da Silva (p. 3)` [DIRETO: teste pós-fix].
- **`</think>` cru no content** (server com reasoning-format none) é stripado no `chat()`;
  `duvida` roda a `temperature 0.0` (parrot-echo de trechos de AUTOATIVIDADE acontecia a 0.2).

### Resíduos conhecidos (2B — aceitos e documentados)

- Relay pode trazer cosméticos da tool (ex.: `Fonte: [Wall time: 4.7s]`).
- Tópicos que só existem como AUTOATIVIDADE podem responder herdando o formato de exercício.
- Raro: após recusa, o agente pode misturar histórico na síntese (visto 1× em ~20 turnos;
  REGRA com cláusula de relay reduz, não zera).
- Perguntas de metadados dependem da frase: sem a palavra-chave do gate, recusa honesta
  (preferível a fabricação).

Evidência de capacidade: com contexto mínimo (78 tokens), o MESMO modelo emite tool call
correto em ~2 s [DIRETO: curl /v1/chat/completions na 8086 com tool bash, 2026-11-08].

Gotchas de profile (sangram hoje, evite refazer):
- **Profile NÃO herda `models.yml` global** — sem o próprio `models.yml`, omp falha com
  "Model not found" [DIRETO: erro `Model "lfm3-dbg/lfm3-vl-2b-qad" not found`, 2026-11-08].
  O gerador bootstrapa `config.yml` + `models.yml` do profile.
- **`--no-rules` não remove AGENTS.md do contexto** — para isso existe `--no-context-files`.
- **Menu de tools**: `--tools bash` sobrepõe os toggles da tela Tools; captura confirmou
  `tools: ['bash']` exatamente [DIRETO: captura pós-profile, 2026-11-08].
- O AGENTS.md da variante é documentação humana; o contrato de runtime vive no system
  prompt do launcher.

## Benchmark

```bash
cd <variante>
python3 scripts/bench.py bench/<questoes>.md <gabarito ex: ADCEEEEBDB> --think 0   # ou 1
```

Formato: seções `## Questão N` com enunciado e alternativas; texto longo via stdin
(`tutor.py mcq - <<'EOF' ... EOF`). Registre placar e vieses no AGENTS.md § Limites.
Não rode benchmark e agente ao mesmo tempo: o servidor tem 1 slot e a latência explode
[DIRETO: 2,5 min por questão durante disputa, teste de 2026-11-08].

## Checklist de validação (nova variante)

- [ ] `curl localhost:8086/v1/models` responde
- [ ] `tutor.py duvida "..."` devolve PT-BR com `(p. N)` em < 30 s
- [ ] `tutor.py mcq` devolve `RESPOSTA: <letra>` (não `?`)
- [ ] `projeto.env` sem restos de outro projeto
- [ ] Agente: `scripts/omp-lfm3.sh`, 1º turno chama `tutor.py` 1×, responde com
      `(p. N)` real em < 15 s, contexto final < 5% [DIRETO: T1 da variante ameaça,
      2026-11-08: tutor.py 1×, `(p. 3)`, ~9 s, contexto 2%]
- [ ] `~/.omp/profiles/lfm3/agent/{config.yml,models.yml}` existem
