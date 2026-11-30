"""
dados.py – Carrega os dados do SES e monta as tabelas que o agente consulta.

As tabelas são geradas pelas MESMAS funções do pipeline/transform.py,
então o agente usa exatamente as definições do Excel (sinistralidade,
lucro, margem, relevantes, mesmo porte...).
"""

from __future__ import annotations

import sys

import pandas as pd

from config import LIMITE_LINHAS, PIPELINE

# Torna pipeline/ importável e reaproveita os cálculos de lá
sys.path.insert(0, str(PIPELINE))
import transform as tf  # noqa: E402

# Colunas que o case manda usar (as demais são ignoradas)
COLS_CASE = [
    "codigo_seguradora", "empresa", "lob", "ano",
    "premio_ganho", "sinistro_ocorrido", "despesa_resseguro",
    "receita_resseguro", "despesa_comercial",
]


# Colunas que o case manda ignorar. São removidas de todas as tabelas para o
# modelo não confundir (ex.: citar prêmio DIRETO quando a pergunta é prêmio GANHO).
COLS_FORA_DO_CASE = ["premio_direto", "premio_cedido", "premio_aceito",
                     "sinistro_direto", "sinistro_cedido", "sinistro_aceito",
                     "resultado_financeiro"]


def carregar_tabelas() -> dict[str, pd.DataFrame]:
    """Lê data/clean/fato_ses.csv e devolve um dicionário {nome: tabela}.

    Cada tabela corresponde a uma aba do Excel (e a uma ou mais perguntas do case).
    Colunas fora do escopo do case são removidas.
    """
    df = tf.carregar(tf.FATO_PATH)
    seg = tf.metricas_seguradora(df)
    tabelas = {
        "fato": tf._calcular(df[COLS_CASE].copy()),          # base + sinistralidade/lucro/margem
        "resumo_lob_ano": tf.resumo_lob_ano(df),               # KPIs por LOB e ano
        "seguradora_lob_ano": seg,                             # KPIs por seguradora, LOB e ano
        "periodo_lob": tf.tabela_periodo_lob(df),              # Q1, Q3, Q5, Q6, Q7
        "seguradoras_ano": tf.tabela_seguradoras_ano(df),      # Q2 (ativas, prêmio > 0)
        "sinistralidade_seg": tf.tabela_sinistralidade_seg(df),# Q4 ranking
        "q4_destaque": tf.tabela_q4_destaque(df),              # Q4 Power BI (share ≥ 1%)
        "relevantes": tf.tabela_relevantes(df),                # Q8
        "akad_posicao": tf.tabela_akad_posicao(seg),           # Q10
        "akad_comparativo": tf.tabela_akad_comparativo(df),    # Q11
    }
    return {nome: t.drop(columns=COLS_FORA_DO_CASE, errors="ignore")
            for nome, t in tabelas.items()}


# Colunas que são taxas (fração) e devem aparecer como %
COLS_PCT = {"sinistralidade", "margem", "market_share", "crescimento", "premio_yoy"}


def _fmt_reais(x) -> str:
    """Formata valor em R$ de forma curta: 29336175554 → 'R$ 29,34 bi'."""
    if pd.isna(x):
        return "—"
    for div, suf in ((1e9, "bi"), (1e6, "mi"), (1e3, "mil")):
        if abs(x) >= div:
            return f"R$ {x / div:,.2f} {suf}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {x:,.0f}"


def _fmt_pct(x) -> str:
    """Formata fração como porcentagem: 0.5258 → '52,6%'."""
    return "—" if pd.isna(x) else f"{x * 100:.1f}%".replace(".", ",")


def formatar(df: pd.DataFrame) -> pd.DataFrame:
    """Deixa a tabela legível para o modelo: R$ curto e taxas em %.

    Números longos (11 dígitos) fazem modelos pequenos trocarem dígitos ao copiar;
    'R$ 29,34 bi' é muito mais difícil de errar.
    """
    out = df.copy()
    for col in out.columns:
        nome = str(col)
        if not pd.api.types.is_numeric_dtype(out[col]) or nome in ("ano", "codigo_seguradora"):
            continue
        if nome in COLS_PCT:
            out[col] = out[col].map(_fmt_pct)
        elif out[col].abs().max() >= 1e5:      # coluna de valores em R$
            out[col] = out[col].map(_fmt_reais)
    return out


def para_texto(obj) -> str:
    """Converte um resultado (DataFrame, Series ou outro) em texto para o modelo ler.

    Formata R$ e % (ver formatar) e corta em LIMITE_LINHAS para não estourar o contexto.
    """
    if isinstance(obj, pd.Series):
        obj = obj.to_frame()
    if isinstance(obj, pd.DataFrame):
        n = len(obj)
        txt = formatar(obj.head(LIMITE_LINHAS)).to_string()
        if n > LIMITE_LINHAS:
            txt += f"\n... ({n} linhas no total; mostrando {LIMITE_LINHAS}. Filtre ou agregue.)"
        return txt
    return str(obj)


# Carregadas uma única vez, quando o módulo é importado
TABELAS = carregar_tabelas()


def montar_briefing() -> str:
    """Monta um resumo compacto do mercado e da Akad, calculado com pandas (sem gastar tokens).

    Vai no prompt de sistema: o agente já começa sabendo os números principais e
    só usa as ferramentas para detalhes. Isso economiza muitas chamadas ao Groq.
    """
    t = TABELAS
    partes = []

    # 1. Visão do período por LOB
    p = t["periodo_lob"].set_index("lob")[
        ["premio_ganho", "sinistralidade", "margem", "lucro", "crescimento", "crescimento_abs"]]
    partes.append("## Mercado por LOB (2020–2025 somado)\n" + formatar(p).to_string())

    # 2. Tendência da sinistralidade ano a ano
    r = t["resumo_lob_ano"].pivot(index="lob", columns="ano", values="sinistralidade")
    partes.append("## Sinistralidade por ano\n" + r.map(_fmt_pct).to_string())

    # 3. Prêmio ganho por ano (tamanho e ritmo)
    r = t["resumo_lob_ano"].pivot(index="lob", columns="ano", values="premio_ganho")
    partes.append("## Prêmio ganho por ano\n" + r.map(_fmt_reais).to_string())

    # 4. Concentração: top 3 seguradoras por LOB no período
    rel = t["relevantes"]
    linhas = []
    for lob, g in rel[rel["grupo"] == "Relevante"].groupby("lob"):
        top = g.nlargest(3, "premio_ganho")
        nomes = "; ".join(f"{e.split(' S.A')[0].split(' SEG')[0].title()} {s * 100:.1f}%".replace(".", ",")
                          for e, s in zip(top["empresa"], top["market_share"]))
        linhas.append(f"{lob}: {len(g)} relevantes (80% do prêmio). Top 3: {nomes}")
    partes.append("## Concentração\n" + "\n".join(linhas))

    # 5. Akad: posição em 2020 e 2025 por LOB
    a = t["akad_posicao"]
    a = a[a["ano"].isin([2020, 2025])].pivot(index="lob", columns="ano",
                                              values=["market_share", "rank_premio"])
    linhas = []
    for lob, row in a.iterrows():
        linhas.append(f"{lob}: share {_fmt_pct(row[('market_share', 2020)])} → {_fmt_pct(row[('market_share', 2025)])}; "
                      f"ranking {int(row[('rank_premio', 2020)])}º → {int(row[('rank_premio', 2025)])}º")
    partes.append("## Akad – posição 2020 → 2025\n" + "\n".join(linhas))

    # 6. Akad × mercado × relevantes × mesmo porte (período)
    c = t["akad_comparativo"].set_index(["lob", "grupo"])[["sinistralidade", "margem"]]
    partes.append("## Akad × comparáveis (sinistralidade / margem, período)\n" + formatar(c).to_string())

    return "\n\n".join(partes)


BRIEFING = montar_briefing()
