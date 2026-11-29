"""
benchmark.py – Teste simples comparando modelos de IA GRATUITOS no case.

Ideia: todos os modelos recebem os MESMOS dados resumidos e as MESMAS 6 perguntas
objetivas. As respostas certas (gabarito) são calculadas com pandas a partir dos
dados reais, então a correção é automática e imparcial.

Provedores (todos com opção gratuita). Os que não estiverem configurados são pulados:
  Ollama      – roda local no seu PC, sem conta e sem chave   (ollama.com)
  Groq        – nuvem, plano grátis, precisa de GROQ_API_KEY    (console.groq.com)
  Gemini      – Google, plano grátis, precisa de GEMINI_API_KEY (aistudio.google.com)
  OpenRouter  – modelos ":free", precisa de OPENROUTER_API_KEY  (openrouter.ai)

Uso (da raiz do projeto):
  python agentes/benchmark/benchmark.py              # roda os provedores configurados
  python agentes/benchmark/benchmark.py --gabarito   # só mostra as respostas certas
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
from openai import OpenAI  # cliente padrão "compatível com OpenAI", aceito pelos 4 provedores

AGENTES = Path(__file__).resolve().parents[1]
ROOT = AGENTES.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import transform as tf  # noqa: E402

SAIDA = AGENTES / "saidas" / "benchmark.md"

# ─────────────────────────────────────────────────────────
# Provedores gratuitos. Os nomes de modelo mudam com o tempo:
# se algum der "model not found", troque aqui ou pela variável *_MODEL.
#
# limite_gratis: requisições permitidas no plano grátis (aproximado, referência 2025).
# Os provedores mudam esses limites com frequência – confira na página de cada um.
# Ranking de volume: Ollama (ilimitado) > Groq > Gemini > OpenRouter.
# ─────────────────────────────────────────────────────────
PROVEDORES = [
    {
        "marca": "Ollama (local)",
        "base_url": "http://localhost:11434/v1",
        "chave_env": None,                       # não precisa de chave
        "modelo": os.getenv("OLLAMA_MODEL", "llama3.2"),
        "limite_gratis": "Ilimitado (roda no seu PC; limite = seu hardware)",
    },
    {
        "marca": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "chave_env": "GROQ_API_KEY",
        "modelo": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        "limite_gratis": "~30/min, ~1.000/dia",
    },
    {
        "marca": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "chave_env": "GEMINI_API_KEY",
        "modelo": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        "limite_gratis": "~10/min, ~250/dia",
    },
    {
        "marca": "OpenRouter (free)",
        "base_url": "https://openrouter.ai/api/v1",
        "chave_env": "OPENROUTER_API_KEY",
        "modelo": os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
        "limite_gratis": "~20/min, 50/dia (~1.000/dia com US$ 10 de crédito)",
    },
]

LOBS = ["RCG", "EO", "Empresarial", "Transportes", "Garantia"]


# ─────────────────────────────────────────────────────────
# Dados e gabarito
# ─────────────────────────────────────────────────────────

def montar_contexto() -> tuple[str, dict[str, str]]:
    """Calcula a tabela-resumo que vai no prompt e o gabarito das 6 perguntas.

    Devolve (contexto_em_texto, gabarito {q1: LOB, ...}).
    """
    df = tf.carregar(tf.FATO_PATH)
    p = tf.tabela_periodo_lob(df).set_index("lob")

    # Seguradoras ativas = prêmio ganho > 0 (regra do case que muda a resposta da Q2)
    ativas = (df[df["premio_ganho"] > 0]
              .groupby(["lob", "ano"])["codigo_seguradora"].nunique().unstack())

    resumo = pd.DataFrame({
        "premio_ganho_2020_2025_R$": p["premio_ganho"].round(0),
        "sinistro_ocorrido_R$": p["sinistro_ocorrido"].round(0),
        "lucro_R$": p["lucro"].round(0),
        "premio_2020_R$": p["premio_2020"].round(0),
        "premio_2025_R$": p["premio_2025"].round(0),
        "seguradoras_ativas_2020": ativas[2020],
        "seguradoras_ativas_2025": ativas[2025],
    }).astype("int64")

    contexto = resumo.to_csv(sep=";")

    # Gabarito calculado direto dos números (sem opinião envolvida)
    sinistralidade = p["sinistro_ocorrido"] / p["premio_ganho"]
    margem = p["lucro"] / p["premio_ganho"]
    gabarito = {
        "q1": p["premio_ganho"].idxmax(),
        "q2": ativas[2020].idxmax(),
        "q3": sinistralidade.idxmax(),
        "q4": margem.idxmax(),
        "q5": (p["premio_2025"] / p["premio_2020"] - 1).idxmax(),
        "q6": (p["premio_2025"] - p["premio_2020"]).idxmax(),
    }
    return contexto, gabarito


PERGUNTAS = {
    "q1": "Qual LOB teve o maior prêmio ganho no período 2020-2025?",
    "q2": "Qual LOB tinha mais seguradoras ativas em 2020?",
    "q3": "Qual LOB tem a maior sinistralidade no período (sinistro ocorrido ÷ prêmio ganho)?",
    "q4": "Qual LOB tem a maior margem no período (lucro ÷ prêmio ganho)?",
    "q5": "Qual LOB teve o maior crescimento PERCENTUAL de prêmio de 2020 para 2025?",
    "q6": "Qual LOB teve o maior crescimento ABSOLUTO (em R$) de prêmio de 2020 para 2025?",
}


def montar_prompt(contexto: str) -> str:
    """Monta o prompt único enviado a todos os modelos (mesmas condições para todos)."""
    perguntas = "\n".join(f"{k}: {v}" for k, v in PERGUNTAS.items())
    return f"""Você é analista de seguros. Abaixo, dados do SES/SUSEP por LOB (CSV com ';', valores em R$).

{contexto}
Responda às perguntas usando SOMENTE esses dados. Faça as contas com cuidado.

{perguntas}

Responda APENAS com um JSON no formato {{"q1": "<LOB>", ..., "q6": "<LOB>"}},
usando exatamente um destes nomes: {", ".join(LOBS)}."""


# ─────────────────────────────────────────────────────────
# Execução
# ─────────────────────────────────────────────────────────

def extrair_json(texto: str) -> dict:
    """Pega o primeiro objeto JSON da resposta (modelos às vezes escrevem texto em volta)."""
    m = re.search(r"\{.*\}", texto, re.DOTALL)
    if not m:
        return {}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}


def testar(prov: dict, prompt: str, gabarito: dict) -> dict:
    """Envia o prompt a um provedor, mede o tempo e corrige as respostas.

    Devolve um dicionário com status, acertos, tempo e detalhes por pergunta.
    """
    chave = os.getenv(prov["chave_env"]) if prov["chave_env"] else "ollama"
    if not chave:
        return {"marca": prov["marca"], "status": f"pulado (defina {prov['chave_env']})"}

    cliente = OpenAI(base_url=prov["base_url"], api_key=chave, timeout=120, max_retries=1)
    inicio = time.perf_counter()
    try:
        r = cliente.chat.completions.create(
            model=prov["modelo"],
            messages=[{"role": "user", "content": prompt}],
            temperature=0,   # aqui pode: estes modelos aceitam temperatura (0 = mais determinístico)
        )
        texto = r.choices[0].message.content or ""
    except Exception as exc:
        if prov["chave_env"] is None and "Connection" in type(exc).__name__:
            return {"marca": prov["marca"], "status": "pulado (Ollama não está rodando – instale em ollama.com)"}
        return {"marca": prov["marca"], "status": f"erro: {type(exc).__name__}: {str(exc)[:120]}"}
    tempo = time.perf_counter() - inicio

    respostas = extrair_json(texto)
    detalhe = {q: (str(respostas.get(q, "—")).strip(), respostas.get(q) == certo)
               for q, certo in gabarito.items()}
    acertos = sum(ok for _, ok in detalhe.values())
    return {"marca": prov["marca"], "modelo": prov["modelo"], "status": "ok",
            "acertos": acertos, "tempo_s": round(tempo, 1), "detalhe": detalhe}


def relatorio(resultados: list[dict], gabarito: dict) -> str:
    """Gera o relatório em Markdown: ranking e respostas pergunta a pergunta."""
    linhas = ["# Benchmark – modelos gratuitos no Case Akad\n",
              f"Mesmo prompt e mesmos dados para todos. {len(gabarito)} perguntas objetivas, "
              "corrigidas automaticamente contra o gabarito calculado com pandas.\n",
              "| Marca | Modelo | Acertos | Tempo | Limite grátis | Status |", "|---|---|---|---|---|---|"]
    for r in sorted(resultados, key=lambda r: -r.get("acertos", -1)):
        ac = f"{r['acertos']}/{len(gabarito)}" if "acertos" in r else "—"
        tp = f"{r['tempo_s']} s" if "tempo_s" in r else "—"
        linhas.append(f"| {r['marca']} | {r.get('modelo', '—')} | {ac} | {tp} | {r['limite_gratis']} | {r['status']} |")

    rodados = [r for r in resultados if r["status"] == "ok"]
    if rodados:
        linhas += ["\n## Respostas por pergunta\n",
                   "| Pergunta | Gabarito | " + " | ".join(r["marca"] for r in rodados) + " |",
                   "|---|---|" + "---|" * len(rodados)]
        for q, certo in gabarito.items():
            cel = [("✅ " if r["detalhe"][q][1] else "❌ ") + r["detalhe"][q][0] for r in rodados]
            linhas.append(f"| {q}: {PERGUNTAS[q]} | **{certo}** | " + " | ".join(cel) + " |")
    # Nota sobre os limites do plano grátis
    linhas += ["\n> **Limites grátis** são aproximados (referência 2025) e mudam com frequência. "
               "Para uso como agente (muitas chamadas), Ollama e Groq são os mais folgados; "
               "o OpenRouter grátis (50/dia) se esgota rápido."]
    return "\n".join(linhas) + "\n"


def main() -> None:
    """Roda o benchmark em todos os provedores configurados e salva o relatório."""
    ap = argparse.ArgumentParser(description="Benchmark de modelos gratuitos no case")
    ap.add_argument("--gabarito", action="store_true", help="Só mostra o gabarito e o prompt")
    args = ap.parse_args()

    contexto, gabarito = montar_contexto()
    prompt = montar_prompt(contexto)

    if args.gabarito:
        print(prompt, "\n\nGABARITO:")
        for q, certo in gabarito.items():
            print(f"  {q}: {certo}  – {PERGUNTAS[q]}")
        return

    resultados = []
    for prov in PROVEDORES:
        print(f"→ {prov['marca']} ...", flush=True)
        r = testar(prov, prompt, gabarito)
        r["limite_gratis"] = prov["limite_gratis"]
        print(f"   {r['status']}" + (f" – {r['acertos']}/{len(gabarito)} em {r['tempo_s']} s" if "acertos" in r else ""))
        resultados.append(r)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(relatorio(resultados, gabarito), encoding="utf-8")
    print(f"\n📄 Relatório: {SAIDA}")


if __name__ == "__main__":
    main()
