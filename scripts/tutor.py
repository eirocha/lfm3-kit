#!/usr/bin/env python3
"""Tutor RAG para LFM3-VL 2B QAD-Q4_0 (llama-server local).

Pipeline otimizado para modelo pequeno: o RAG é consultado FORA do modelo
(`rag ground`), o contexto é truncado a um orçamento e o modelo recebe um
prompt curto, em português, com UMA tarefa. Lida com `reasoning_content`
(server com --reasoning on) e valida a saída de MCQ por regex.

Uso:
  tutor.py duvida "O que é threat intelligence?"
  tutor.py mcq   "<enunciado + alternativas>"   # responde só a letra
  tutor.py simulado "U2" -n 3
Texto longo/com aspas: passe "-" (ou omita) e envie por stdin:
  tutor.py mcq - <<'EOF'
  ...enunciado...
  EOF
Env: LFM3_URL, LFM3_MODEL, LFM3_CTX_CHARS, LFM3_THINK_MCQ (1=raciocínio ligado no mcq).
"""
import argparse, json, os, re, subprocess, sys, urllib.error, urllib.request

BASE = os.environ.get("LFM3_BASE", "http://127.0.0.1:8086")
URL = os.environ.get("LFM3_URL", BASE + "/v1/chat/completions")
MODEL = os.environ.get("LFM3_MODEL", "lfm3-vl-2b-qad")
RAG = os.path.expanduser("~/.omp/agent/skills/tutor-ads-rag/rag")

def _cfg():
    """Lê projeto.env (raiz do projeto): CHAVE="valor". Resolve symlink p/ chamar na raiz."""
    d, f = {}, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "projeto.env")
    for l in open(f, encoding="utf-8"):
        m = re.match(r'\s*(\w+)="?(.*?)"?\s*$', l)
        if m and not l.lstrip().startswith("#"):
            d[m[1]] = m[2]
    return d

CFG = _cfg()
DOCS = [d.strip() for d in CFG["DOC_ID"].split(",") if d.strip()]
THINK_MCQ = os.environ.get("LFM3_THINK_MCQ", "1") == "1"
CTX_CHARS = int(os.environ.get("LFM3_CTX_CHARS", "6000"))  # ~1.5k tokens de RAG
MIN_SIM = float(os.environ.get("LFM3_MIN_SIM", "0.45"))  # piso p/ trecho sustentar resposta

RECUSA = ("FORA DO ACERVO: não há trechos sobre esse tema na apostila indexada. "
          "Informe ao usuário que você não pode responder sobre isso e NÃO invente resposta, "
          "nem cite página. [NÃO VERIFICADO]")

SYSTEM = (
    f"Você é um tutor de {CFG['DISCIPLINA']}. "
    "Responda SEMPRE em português do Brasil, usando SOMENTE os TRECHOS fornecidos. "
    "Se os trechos não bastarem, diga: [NÃO VERIFICADO]. Cite a página como (p. N)."
)


def rag_ground(query: str) -> str:
    """Busca na RAG e devolve só trechos dos docs de DOC_ID (hit + vizinhos), dentro do orçamento."""
    q = re.sub(r"\s+", " ", query)[:1200]
    r = subprocess.run([RAG, "ground", q, "-n", "40", "-k", "2", "--json"],
                       capture_output=True, text=True, timeout=180)
    try:
        hits = json.loads(r.stdout[r.stdout.index("{"):])["hits"]
    except (ValueError, KeyError):
        sys.exit(f"Erro na RAG ({RAG}): {(r.stderr or r.stdout)[-300:]}")
    hits = [h for h in hits if h["doc_id"] in DOCS and float(h.get("sim") or 0) >= MIN_SIM]
    if not hits:
        # 2º passe SOMENTE para perguntas de metadados do livro (autor, editora, ano...):
        # o título força ranking dos chunks de expediente; para o resto, recusa honesta.
        if re.search(r"autor|autora|escreveu|escrito|editora|expediente|crédito|publicad|quem (escreveu|publicou)|que ano|de que ano|quando foi (publicado|lançado)", query, re.I):
            q2 = f"{CFG['DISCIPLINA']} — {query}"
            r = subprocess.run([RAG, "ground", q2, "-n", "40", "-k", "2", "--json"],
                               capture_output=True, text=True, timeout=180)
            try:
                hits = json.loads(r.stdout[r.stdout.index("{"):]).get("hits", [])
            except (ValueError, KeyError):
                hits = []
            hits = [h for h in hits if h["doc_id"] in DOCS and float(h.get("sim") or 0) >= MIN_SIM]
    if not hits:
        return ""
    out = []
    for h in hits[:3]:
        chunks = sorted([(v["chunk"], v["texto"]) for v in h.get("vizinhos", [])] + [(h["chunk"], h["texto"])])
        out.append("\n".join(t.replace("\n", " ") for _, t in chunks))
    return "\n\n".join(out)[:CTX_CHARS]


def check_server():
    try:
        urllib.request.urlopen(BASE + "/health", timeout=5)
    except (urllib.error.URLError, OSError):
        sys.exit(f"Servidor LFM3 fora do ar em {BASE}.\nSuba com: systemctl --user start lfm3-vl-q4")


def chat(user: str, max_tokens=1200, temperature=0.2, system=None, think=False) -> str:
    check_server()
    body = {"model": MODEL, "temperature": temperature, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": think},
            "messages": [{"role": "system", "content": system or SYSTEM},
                         {"role": "user", "content": user}]}
    req = urllib.request.Request(URL, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    msg = json.load(urllib.request.urlopen(req, timeout=600))["choices"][0]["message"]
    # server com --reasoning-format none: bloco <think> vem cru dentro de content
    txt = (msg.get("content") or "").strip() or (msg.get("reasoning_content") or "").strip()
    if "</think>" in txt:
        txt = txt.rsplit("</think>", 1)[-1].strip()
    return txt


def cmd_duvida(a):
    ctx = rag_ground(a.texto)
    if not ctx:
        print(RECUSA)
        return
    print(chat(f"TRECHOS:\n{ctx}\n\nPERGUNTA: {a.texto}\n\n"
               "Responda em até 5 linhas, com suas próprias palavras (NÃO copie os trechos), "
               "citando (p. N). Se os trechos forem exercícios, use apenas a teoria explicada neles.",
               temperature=0.0))


SYSTEM_MCQ = (
    "Você resolve questões de múltipla escolha de {d}. Use os TRECHOS como base. "
    "Seja BREVE: no máximo 8 linhas de raciocínio, sem citar páginas, "
    "e termine com 'RESPOSTA: <letra>'."
)


def _letra(txt):
    m = re.findall(r"RESPOSTA:\s*\**\(?([A-E])\b", txt, re.I)
    return m[-1].upper() if m else None


def cmd_mcq(a):
    ctx = rag_ground(a.texto)
    if not ctx:
        print("[NÃO VERIFICADO] Sem trechos no acervo para essa questão. RESPOSTA: ?")
        return
    sysm = SYSTEM_MCQ.format(d=CFG["DISCIPLINA"])
    prompt = (f"TRECHOS:\n{ctx}\n\nQUESTÃO:\n{a.texto}\n\n"
              "Descarte alternativas absolutistas ('sempre', 'nunca', 'apenas') não sustentadas pelos trechos.")
    out = chat(prompt, max_tokens=3000 if THINK_MCQ else 600, temperature=0.0, system=sysm, think=THINK_MCQ)
    letra = _letra(out)
    if not letra:  # raciocínio estourou o limite: força a letra com o rascunho como contexto
        out2 = chat(f"{prompt}\n\nRASCUNHO (incompleto):\n{out[-1500:]}\n\n"
                    "Responda APENAS: RESPOSTA: <letra>", max_tokens=1500, temperature=0.0, system=sysm, think=THINK_MCQ)
        letra = _letra(out2)
    if a.verbose:
        print(out)
    print(f"RESPOSTA: {letra or '?'}")


def cmd_simulado(a):
    ctx = rag_ground(a.texto)
    if not ctx:
        print(RECUSA)
        return
    print(chat(f"TRECHOS:\n{ctx}\n\nCrie {a.n} questões de múltipla escolha (A-D, 1 correta) "
               f"sobre '{a.texto}' baseadas SOMENTE nos trechos. Alterne a posição da correta. "
               "No fim, GABARITO com justificativa e (p. N).", max_tokens=2000, temperature=0.5))


p = argparse.ArgumentParser()
s = p.add_subparsers(dest="c")
for n, f in (("duvida", cmd_duvida), ("mcq", cmd_mcq), ("simulado", cmd_simulado)):
    sp = s.add_parser(n); sp.add_argument("texto", nargs="?", default="-"); sp.set_defaults(f=f)
    if n == "mcq": sp.add_argument("-v", "--verbose", action="store_true")
    if n == "simulado": sp.add_argument("-n", type=int, default=3)
# sem subcomando (ou primeiro arg não é modo): junta tudo como pergunta de duvida —
# tolera chamadas imperfeitas sem aspas (ex.: `python tutor.py quem é o autor do livro?`)
if len(sys.argv) < 2 or sys.argv[1] not in ("duvida", "mcq", "simulado"):
    sys.argv = ["tutor.py", "duvida", " ".join(sys.argv[1:])]
a = p.parse_args()
if a.texto == "-":
    a.texto = sys.stdin.read().strip()
if not a.texto:
    sys.exit("texto vazio")
a.f(a)
