#!/usr/bin/env python3
"""Benchmark de MCQ: roda `tutor.py mcq` em cada '## Questão N' de um .md e compara com o gabarito.

Uso: bench.py bench/avaliacao2-questoes.md ADCEEEEBDB [--think 0|1]
"""
import re, subprocess, sys, os, time

arq, gab = sys.argv[1], sys.argv[2].upper()
think = sys.argv[sys.argv.index("--think") + 1] if "--think" in sys.argv else "1"
qs = re.split(r"^## Questão \d+\s*$", open(arq, encoding="utf-8").read(), flags=re.M)[1:]
tutor = os.path.join(os.path.dirname(__file__), "tutor.py")
ok = 0
for i, (q, g) in enumerate(zip(qs, gab), 1):
    t = time.time()
    r = subprocess.run([sys.executable, tutor, "mcq", "-"], input=q.strip(), text=True,
                       capture_output=True, env={**os.environ, "LFM3_THINK_MCQ": think})
    m = re.search(r"RESPOSTA:\s*(\S)", r.stdout)
    got = m[1] if m else "?"
    ok += got == g
    print(f"Q{i}: modelo={got} gabarito={g} {'OK' if got == g else 'X'} ({time.time()-t:.0f}s)", flush=True)
print(f"PLACAR think={think}: {ok}/{len(gab)}")
