"""
Pipeline de Transformação e Modelagem – AKAD Case
===================================================
Lê  data/clean/fato_ses.csv  (gerado por scraper/ses_scraper.py) e produz:

  data/excel/fato_ses.xlsx  com as abas:
    Ramos, Respostas, Fato, Resumo, uma aba por LOB, Akad, Akad_Mercado, Ranking
    Periodo_LOB        → perguntas 01, 03, 05, 06 e 07
    Seguradoras_Ano    → pergunta 02 (ativas: prêmio ganho > 0)
    Sinistralidade_Seg → pergunta 04 (ranking completo)
    Q4_Destaque        → pergunta 04 (1 por LOB, share ≥ 1%)
    Relevantes         → pergunta 08
    Serie_Anual        → pergunta 09
    Akad_Posicao       → pergunta 10
    Akad_Comparativo   → pergunta 11

Colunas disponíveis no SES (Prêmios e Sinistros por empresa):
  codigo_seguradora, empresa,
  premio_direto, premio_cedido, premio_aceito, premio_ganho,
  sinistro_direto, sinistro_cedido, sinistro_aceito, sinistro_ocorrido,
  despesa_comercial, resultado_financeiro,
  lob, ano

Uso:
    python pipeline/transform.py
    python pipeline/transform.py --csv caminho/para/fato.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

# ─────────────────────────────────────────────────────────
ROOT      = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "clean"
EXCEL_DIR = ROOT / "data" / "excel"
FATO_PATH = CLEAN_DIR / "fato_ses.csv"

CODIGO_AKAD = "02798"
SHARE_MINIMO_Q4 = 0.01  # corte da pergunta 04 no Power BI (materialidade)

LOB_RAMOS = {
    "RCG":         ["0351"],
    "EO":          ["0378"],
    "Empresarial": ["0118"],
    "Transportes": ["0654", "0655", "0644", "0621", "0632", "0622", "0652", "0656", "0645"],
    "Garantia":    ["0775", "0776"],
}

# Nome amigável por LOB
LOB_DISPLAY = {
    "RCG":         "Responsabilidade Civil Geral",
    "EO":          "Erros e Omissões (E&O)",
    "Empresarial": "Empresarial",
    "Transportes": "Transportes",
    "Garantia":    "Garantia",
}


def tabela_ramos() -> pd.DataFrame:
    """LOB do case × códigos SUSEP dos ramos (PDF)."""
    return pd.DataFrame([
        {
            "lob": lob,
            "nome": LOB_DISPLAY.get(lob, lob),
            "ramos": ", ".join(ramos),
            "qtd_ramos": len(ramos),
        }
        for lob, ramos in LOB_RAMOS.items()
    ])


# ═══════════════════════════════════════════════════════════
# Carga
# ═══════════════════════════════════════════════════════════

def carregar(csv_path: Path = FATO_PATH) -> pd.DataFrame:
    df = pd.read_csv(csv_path, dtype={"codigo_seguradora": str})
    df["codigo_seguradora"] = _normalizar_codigo(df["codigo_seguradora"])
    df["empresa"]           = df["empresa"].astype(str).str.strip()

    # Converte numéricos (por precaução)
    cols_num = [c for c in df.columns
                if c not in ("codigo_seguradora", "empresa", "lob", "ano")]
    for col in cols_num:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    df["ano"] = df["ano"].astype(int)
    return df


# ═══════════════════════════════════════════════════════════
# Cálculos auxiliares
# ═══════════════════════════════════════════════════════════

def _normalizar_codigo(serie: pd.Series) -> pd.Series:
    """02798 estava virando 2798.0. Devolve o código SUSEP com 5 dígitos."""
    s = serie.astype(str).str.strip()
    s = s.str.replace(r"\.0$", "", regex=True)
    s = s.str.replace(r"\D", "", regex=True)
    return s.map(lambda x: x.zfill(5) if x else "")


def _col(df: pd.DataFrame, nome: str) -> pd.Series:
    if nome in df.columns:
        return df[nome]
    return pd.Series(0.0, index=df.index)


def _calcular(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sinistralidade, lucro e margem no critério do PDF.
    Lucro = prêmio ganho + receita com resseguro
            − sinistro ocorrido − despesa com resseguro − despesa comercial
    Taxas ficam em razão (0,25 = 25%), para o Power BI formatar.
    """
    df = df.copy()
    prem = df["premio_ganho"].replace(0, float("nan"))

    df["sinistralidade"] = (df["sinistro_ocorrido"] / prem).round(4)
    df["lucro"] = (
        df["premio_ganho"]
        + _col(df, "receita_resseguro")
        - df["sinistro_ocorrido"]
        - _col(df, "despesa_resseguro")
        - _col(df, "despesa_comercial")
    )
    df["margem"] = (df["lucro"] / prem).round(4)
    return df


def _mascara_top80(df: pd.DataFrame, group_cols: list[str]) -> pd.Series:
    """
    True nas seguradoras que, em cada grupo, somam os primeiros 80% do prêmio.
    O corte é feito dentro do grupo (LOB, ou LOB × ano), não num conjunto único.
    """
    chaves: set[tuple] = set()
    for key, grp in df.groupby(group_cols, sort=False):
        key = key if isinstance(key, tuple) else (key,)
        grp_ord = grp.sort_values("premio_ganho", ascending=False)
        total = grp_ord.loc[grp_ord["premio_ganho"] > 0, "premio_ganho"].sum()
        if total <= 0:
            continue
        acum = 0.0
        for _, row in grp_ord.iterrows():
            if row["premio_ganho"] <= 0:
                continue
            acum += row["premio_ganho"]
            chaves.add((*key, row["codigo_seguradora"]))
            if acum / total >= 0.80:
                break

    def _marca(row: pd.Series) -> bool:
        key = tuple(row[c] for c in group_cols)
        return (*key, row["codigo_seguradora"]) in chaves

    return df.apply(_marca, axis=1)


# ═══════════════════════════════════════════════════════════
# Tabelas analíticas
# ═══════════════════════════════════════════════════════════

def _agg_basico(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Agrega colunas numéricas padrão por group_cols."""
    agg_map: dict[str, tuple] = {}
    for col in ("premio_direto","premio_cedido","premio_aceito","premio_ganho",
                "sinistro_direto","sinistro_cedido","sinistro_aceito","sinistro_ocorrido",
                "despesa_resseguro","receita_resseguro",
                "despesa_comercial","resultado_financeiro"):
        if col in df.columns:
            agg_map[col] = (col, "sum")

    result = df.groupby(group_cols, as_index=False).agg(**agg_map)
    return _calcular(result)


def resumo_lob_ano(df: pd.DataFrame) -> pd.DataFrame:
    r = _agg_basico(df, ["lob", "ano"])
    r = r.sort_values(["lob", "ano"])
    # Crescimento YoY
    r["premio_yoy"] = (
        r.groupby("lob")["premio_ganho"]
        .pct_change()
        .round(4)
    )
    return r


def metricas_seguradora(df: pd.DataFrame) -> pd.DataFrame:
    r = _agg_basico(df, ["codigo_seguradora", "empresa", "lob", "ano"])
    # Market share
    tot = (
        r.groupby(["lob", "ano"])["premio_ganho"]
        .sum()
        .reset_index()
        .rename(columns={"premio_ganho": "premio_mercado"})
    )
    r = r.merge(tot, on=["lob", "ano"])
    r["market_share"] = (r["premio_ganho"] / r["premio_mercado"]).round(4)
    return r


def akad_vs_mercado(seg: pd.DataFrame) -> pd.DataFrame:
    # Mercado total
    mercado = _agg_basico(seg, ["lob", "ano"])
    mercado["grupo"] = "Mercado"

    # Relevantes: top 80% dentro de cada LOB e ano
    rel = _agg_basico(seg[_mascara_top80(seg, ["lob", "ano"])], ["lob", "ano"])
    rel["grupo"] = "Relevantes (Top 80%)"

    # Akad
    akad_df = seg[seg["codigo_seguradora"] == CODIGO_AKAD]
    if akad_df.empty:
        print(f"⚠  Akad (código {CODIGO_AKAD}) não encontrada nos dados.")
        partes = [mercado, rel]
    else:
        akad_agg = _agg_basico(akad_df, ["lob", "ano"])
        akad_agg["grupo"] = "Akad"
        partes = [mercado, rel, akad_agg]

    result = pd.concat(partes, ignore_index=True)
    return result.sort_values(["lob", "ano", "grupo"])


def _periodo_seguradora(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por seguradora e LOB, somando 2020–2025."""
    return _agg_basico(df, ["codigo_seguradora", "empresa", "lob"])


def tabela_periodo_lob(df: pd.DataFrame) -> pd.DataFrame:
    """Perguntas 01, 03, 05, 06 e 07: uma linha por LOB no período inteiro."""
    base = _agg_basico(df, ["lob"])
    anual = _agg_basico(df, ["lob", "ano"])
    for ano, nome in ((2020, "premio_2020"), (2025, "premio_2025")):
        fatia = (
            anual.loc[anual["ano"] == ano, ["lob", "premio_ganho"]]
            .rename(columns={"premio_ganho": nome})
        )
        base = base.merge(fatia, on="lob", how="left")
    base["crescimento_abs"] = base["premio_2025"] - base["premio_2020"]
    den = base["premio_2020"].replace(0, float("nan"))
    base["crescimento"] = (base["premio_2025"] / den - 1).round(4)
    return base.sort_values("premio_ganho", ascending=False)


def tabela_seguradoras_ano(df: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 02: seguradoras ativas (prêmio ganho > 0) por LOB e ano."""
    por_seg = (
        df.groupby(["lob", "ano", "codigo_seguradora"], as_index=False)["premio_ganho"]
        .sum()
    )
    ativas = por_seg[por_seg["premio_ganho"] > 0]
    return (
        ativas.groupby(["lob", "ano"], as_index=False)
        .agg(qtd_seguradoras=("codigo_seguradora", "nunique"))
        .sort_values(["ano", "qtd_seguradoras"], ascending=[True, False])
    )


def tabela_q4_destaque(df: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 04 no Power BI: pior sinistralidade de cada LOB, só share ≥ 1%."""
    p = tabela_sinistralidade_seg(df)
    p = p[p["market_share"] >= SHARE_MINIMO_Q4].copy()
    p["_rank"] = p.groupby("lob")["sinistralidade"].rank(ascending=False, method="min")
    p = p[p["_rank"] == 1].drop(columns="_rank")
    p["criterio"] = "share ≥ 1%"
    return p.sort_values("sinistralidade", ascending=False)[[
        "lob", "empresa", "sinistralidade", "premio_ganho", "market_share", "criterio",
    ]]


def tabela_sinistralidade_seg(df: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 04: seguradoras de cada LOB ordenadas pela sinistralidade do período."""
    p = _periodo_seguradora(df)
    p = p[p["premio_ganho"] > 0].copy()
    tot = p.groupby("lob")["premio_ganho"].sum().rename("premio_mercado")
    p = p.merge(tot, on="lob")
    p["market_share"] = (p["premio_ganho"] / p["premio_mercado"]).round(4)
    p["rank_sinistralidade"] = (
        p.groupby("lob")["sinistralidade"].rank(ascending=False, method="min")
    )
    p = p.sort_values(["lob", "rank_sinistralidade"])
    return p[[
        "lob", "rank_sinistralidade", "codigo_seguradora", "empresa",
        "premio_ganho", "sinistro_ocorrido", "sinistralidade",
        "lucro", "margem", "market_share",
    ]]


def tabela_relevantes(df: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 08: top 80% do prêmio de cada LOB, ao lado do mercado."""
    p = _periodo_seguradora(df)
    rel = p[_mascara_top80(p, ["lob"])].copy()
    rel["grupo"] = "Relevante"
    mercado = _agg_basico(df, ["lob"])
    mercado["grupo"] = "Mercado"
    mercado["codigo_seguradora"] = ""
    mercado["empresa"] = "Mercado"
    tot = p.groupby("lob")["premio_ganho"].sum().rename("premio_mercado").reset_index()
    rel = rel.merge(tot, on="lob")
    rel["market_share"] = (rel["premio_ganho"] / rel["premio_mercado"]).round(4)
    mercado = mercado.merge(tot, on="lob")
    mercado["market_share"] = 1.0
    cols = [
        "lob", "grupo", "codigo_seguradora", "empresa", "premio_ganho",
        "sinistro_ocorrido", "sinistralidade", "lucro", "margem", "market_share",
    ]
    out = pd.concat([mercado[cols], rel[cols]], ignore_index=True)
    return out.sort_values(["lob", "grupo", "premio_ganho"], ascending=[True, True, False])


def tabela_serie_anual(resumo: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 09: sinistro e sinistralidade de cada LOB, ano a ano."""
    cols = [
        "lob", "ano", "premio_ganho", "sinistro_ocorrido",
        "despesa_resseguro", "receita_resseguro", "despesa_comercial",
        "sinistralidade", "lucro", "margem",
    ]
    return resumo[[c for c in cols if c in resumo.columns]].sort_values(["lob", "ano"])


def tabela_akad_posicao(seg: pd.DataFrame) -> pd.DataFrame:
    """Pergunta 10: market share e posição da Akad por LOB e ano."""
    akad = seg[seg["codigo_seguradora"] == CODIGO_AKAD].copy()
    if akad.empty:
        print(f"⚠  Akad (código {CODIGO_AKAD}) não encontrada nos dados.")
        return akad
    rank = seg.copy()
    rank["rank_premio"] = (
        rank.groupby(["lob", "ano"])["premio_ganho"].rank(ascending=False, method="min")
    )
    akad = akad.merge(
        rank.loc[rank["codigo_seguradora"] == CODIGO_AKAD, ["lob", "ano", "rank_premio"]],
        on=["lob", "ano"],
        how="left",
    )
    no_corte = rank[_mascara_top80(rank, ["lob", "ano"])]
    chaves = set(zip(no_corte["lob"], no_corte["ano"], no_corte["codigo_seguradora"]))
    akad["relevante"] = [
        (r.lob, r.ano, CODIGO_AKAD) in chaves for r in akad.itertuples()
    ]
    cols = [
        "lob", "ano", "codigo_seguradora", "empresa", "premio_ganho",
        "premio_mercado", "market_share", "rank_premio", "relevante",
        "sinistralidade", "lucro", "margem",
    ]
    return akad[cols].sort_values(["lob", "ano"])


def tabela_akad_comparativo(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pergunta 11: Akad contra o mercado, contra as relevantes e contra
    seguradoras do mesmo porte (prêmio entre 50% e 200% do prêmio da Akad).
    """
    p = _periodo_seguradora(df)
    partes: list[pd.DataFrame] = []

    def _com_qtd(base: pd.DataFrame, grupo: str, qtd: pd.Series) -> pd.DataFrame:
        out = base.copy()
        out["grupo"] = grupo
        q = qtd.rename("qtd_seguradoras")
        q.index.name = "lob"
        return out.merge(q.reset_index(), on="lob", how="left")

    mercado = _agg_basico(df, ["lob"])
    qtd_mercado = p.groupby("lob")["codigo_seguradora"].nunique()
    partes.append(_com_qtd(mercado, "Mercado", qtd_mercado))

    rel = p[_mascara_top80(p, ["lob"])]
    partes.append(_com_qtd(
        _agg_basico(rel, ["lob"]),
        "Relevantes (Top 80%)",
        rel.groupby("lob")["codigo_seguradora"].nunique(),
    ))

    akad = p[p["codigo_seguradora"] == CODIGO_AKAD]
    if akad.empty:
        print(f"⚠  Akad (código {CODIGO_AKAD}) não encontrada nos dados.")
    else:
        partes.append(_com_qtd(
            _agg_basico(akad, ["lob"]),
            "Akad",
            pd.Series(1, index=akad["lob"].unique()),
        ))
        ref = akad.set_index("lob")["premio_ganho"]
        peers = []
        for lob, grp in p.groupby("lob"):
            premio_akad = ref.get(lob, 0.0)
            if premio_akad <= 0:
                continue
            faixa = grp["premio_ganho"].between(0.5 * premio_akad, 2.0 * premio_akad)
            outros = grp[(grp["codigo_seguradora"] != CODIGO_AKAD) & faixa]
            if not outros.empty:
                peers.append(outros)
        if peers:
            pares = pd.concat(peers, ignore_index=True)
            partes.append(_com_qtd(
                _agg_basico(pares, ["lob"]),
                "Mesmo porte",
                pares.groupby("lob")["codigo_seguradora"].nunique(),
            ))

    cols = [
        "lob", "grupo", "qtd_seguradoras", "premio_ganho", "sinistro_ocorrido",
        "despesa_resseguro", "receita_resseguro", "despesa_comercial",
        "sinistralidade", "lucro", "margem",
    ]
    out = pd.concat(partes, ignore_index=True)
    ordem = {"Mercado": 0, "Relevantes (Top 80%)": 1, "Mesmo porte": 2, "Akad": 3}
    out["_ord"] = out["grupo"].map(ordem)
    out = out.sort_values(["lob", "_ord"]).drop(columns="_ord")
    return out[[c for c in cols if c in out.columns]]


# ═══════════════════════════════════════════════════════════
# Formatação do Excel
# ═══════════════════════════════════════════════════════════

FMT_MOEDA   = '"R$" #,##0;[Red]-"R$" #,##0'
FMT_PCT     = '0.0%;[Red]-0.0%'
FMT_INTEIRO = '0'
FMT_PP      = '0"%"'   # coluna SINISTRALIDADE ¹ do SES já vem em pontos percentuais

COLS_PCT     = {"sinistralidade", "margem", "market_share", "crescimento", "premio_yoy"}
COLS_INTEIRO = {
    "ano", "qtd_seguradoras", "rank_sinistralidade", "rank_premio",
    "ativas_2020", "ativas_2025", "qtd_ramos",
}
COLS_TEXTO   = {
    "codigo_seguradora", "empresa", "lob", "grupo", "relevante",
    "pergunta", "resposta", "criterio", "aba_dados", "ramos", "nome",
}


def _formato_coluna(nome: str) -> str | None:
    if nome in COLS_TEXTO:
        return None
    if nome in COLS_PCT:
        return FMT_PCT
    if nome in COLS_INTEIRO:
        return FMT_INTEIRO
    if nome.upper().startswith("SINISTRALIDADE"):
        return FMT_PP
    return FMT_MOEDA   # demais colunas numéricas são valores em R$


def formatar_excel(xlsx_path: Path) -> None:
    """Aplica R$ / % nas colunas, congela o cabeçalho, liga o filtro e ajusta larguras."""
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = load_workbook(xlsx_path)
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="1F3864")

    for ws in wb.worksheets:
        if ws.max_row < 1:
            continue
        for idx, cell in enumerate(ws[1], start=1):
            nome = str(cell.value or "")
            cell.font = header_font
            cell.fill = header_fill
            fmt = _formato_coluna(nome)
            letra = get_column_letter(idx)
            if fmt:
                for (c,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
                    if isinstance(c.value, (int, float)):
                        c.number_format = fmt
            largura = 34 if nome == "empresa" else max(12, min(len(nome) + 4, 40))
            if fmt == FMT_MOEDA:
                largura = max(largura, 20)
            ws.column_dimensions[letra].width = largura
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    wb.save(xlsx_path)


def _formatar_aba_respostas(xlsx_path: Path) -> None:
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment

    wb = load_workbook(xlsx_path)
    if "Respostas" not in wb.sheetnames:
        return
    ws = wb["Respostas"]
    ws.column_dimensions["A"].width = 6
    ws.column_dimensions["B"].width = 55
    ws.column_dimensions["C"].width = 90
    ws.column_dimensions["D"].width = 55
    ws.column_dimensions["E"].width = 20
    ws.row_dimensions[1].height = 22
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        ws.row_dimensions[row[0].row].height = 70
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(xlsx_path)


def _rs(valor: float) -> str:
    if abs(valor) >= 1e9:
        return f"R$ {valor/1e9:,.2f} bi".replace(",", "X").replace(".", ",").replace("X", ".")
    if abs(valor) >= 1e6:
        return f"R$ {valor/1e6:,.1f} mi".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {valor:,.0f}".replace(",", ".")


def _pct(valor: float) -> str:
    return f"{valor*100:.1f}%".replace(".", ",")


def tabela_respostas(df: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por pergunta (01–11), com a resposta pronta para a banca."""
    periodo = tabela_periodo_lob(df)
    ativas = tabela_seguradoras_ano(df)
    q4 = tabela_q4_destaque(df)
    relevantes = tabela_relevantes(df)
    serie = tabela_serie_anual(resumo_lob_ano(df))
    akad = tabela_akad_posicao(metricas_seguradora(df))
    comp = tabela_akad_comparativo(df)

    p = periodo.set_index("lob")
    maior_premio = p["premio_ganho"].idxmax()
    maior_sin = p["sinistralidade"].idxmax()
    maior_margem = p["margem"].idxmax()
    maior_cresc_pct = p["crescimento"].idxmax()
    maior_cresc_abs = p["crescimento_abs"].idxmax()

    a20 = ativas[ativas["ano"] == 2020].set_index("lob")["qtd_seguradoras"]
    a25 = ativas[ativas["ano"] == 2025].set_index("lob")["qtd_seguradoras"]
    lider_20, lider_25 = a20.idxmax(), a25.idxmax()

    q4_txt = "; ".join(
        f"{r.lob}: {r.empresa} ({_pct(r.sinistralidade)}, share {_pct(r.market_share)})"
        for r in q4.itertuples()
    )

    lucro_txt = "; ".join(
        f"{lob}: {_rs(p.loc[lob, 'lucro'])}" for lob in p.sort_values("lucro", ascending=False).index
    )
    margem_txt = "; ".join(
        f"{lob}: {_pct(p.loc[lob, 'margem'])}" for lob in p.sort_values("margem", ascending=False).index
    )

    rel_linhas = []
    for lob, grp in relevantes.groupby("lob"):
        mkt = grp[grp["grupo"] == "Mercado"].iloc[0]
        rel = grp[grp["grupo"] == "Relevante"]
        rel_linhas.append(
            f"{lob}: {len(rel)} relevantes, sin {_pct(rel['sinistro_ocorrido'].sum() / rel['premio_ganho'].sum())} "
            f"vs mercado {_pct(mkt['sinistralidade'])}, margem "
            f"{_pct(rel['lucro'].sum() / rel['premio_ganho'].sum())} vs mercado {_pct(mkt['margem'])}"
        )

    sin_2020 = serie[serie["ano"] == 2020].set_index("lob")["sinistralidade"]
    sin_2025 = serie[serie["ano"] == 2025].set_index("lob")["sinistralidade"]
    tendencia = "; ".join(
        f"{lob}: {_pct(sin_2020[lob])} → {_pct(sin_2025[lob])}"
        for lob in p.index
    )
    mais_saudavel = p["sinistralidade"].idxmin()

    pos_linhas = []
    for lob, grp in akad.groupby("lob"):
        a0, a1 = grp[grp["ano"] == 2020], grp[grp["ano"] == 2025]
        if a0.empty or a1.empty:
            continue
        r0, r1 = a0.iloc[0], a1.iloc[0]
        anos_rel = ", ".join(str(int(y)) for y in grp.loc[grp["relevante"], "ano"])
        pos_linhas.append(
            f"{lob}: share {_pct(r0.market_share)} ({int(r0.rank_premio)}º) → "
            f"{_pct(r1.market_share)} ({int(r1.rank_premio)}º); "
            f"relevante em: {anos_rel or 'nenhum ano'}"
        )
    lobs_rel_2025 = ", ".join(
        akad[(akad["ano"] == 2025) & (akad["relevante"])]["lob"].tolist()
    ) or "nenhuma"

    def _lado(akad_v, outro_v, menor_melhor: bool) -> str:
        if menor_melhor:
            return "melhor" if akad_v < outro_v else "pior"
        return "melhor" if akad_v > outro_v else "pior"

    q11_linhas = []
    for lob, grp in comp.groupby("lob"):
        g = grp.set_index("grupo")
        if "Akad" not in g.index:
            continue
        ak = g.loc["Akad"]
        partes_g = []
        for nome in ("Mercado", "Relevantes (Top 80%)", "Mesmo porte"):
            if nome not in g.index:
                continue
            o = g.loc[nome]
            partes_g.append(
                f"{nome}: sin {_lado(ak.sinistralidade, o.sinistralidade, True)} "
                f"({_pct(ak.sinistralidade)} vs {_pct(o.sinistralidade)}), "
                f"margem {_lado(ak.margem, o.margem, False)} "
                f"({_pct(ak.margem)} vs {_pct(o.margem)})"
            )
        q11_linhas.append(f"{lob}: " + "; ".join(partes_g))

    linhas = [
        {
            "q": "Q01",
            "pergunta": "Qual a LOB com maior prêmio no período inteiro (2020 a 2025)?",
            "resposta": f"{maior_premio}, {_rs(p.loc[maior_premio, 'premio_ganho'])} de prêmio ganho.",
            "criterio": "Soma do prêmio ganho 2020–2025 por LOB.",
            "aba_dados": "Q01_03_05_06_07",
        },
        {
            "q": "Q02",
            "pergunta": "Qual a LOB com mais seguradoras ativas em 2020? E em 2025?",
            "resposta": (
                f"2020: {lider_20}, {int(a20[lider_20])} ativas. "
                f"2025: {lider_25}, {int(a25[lider_25])} ativas."
            ),
            "criterio": "Ativa = prêmio ganho > 0 na LOB naquele ano. Não conta quem aparece no SES zerado.",
            "aba_dados": "Q02_Ativas",
        },
        {
            "q": "Q03",
            "pergunta": "Qual a LOB com maior sinistralidade no período inteiro?",
            "resposta": (
                f"{maior_sin}, {_pct(p.loc[maior_sin, 'sinistralidade'])} "
                f"(sinistro ocorrido ÷ prêmio ganho)."
            ),
            "criterio": "Sinistralidade recalculada: soma do sinistro ÷ soma do prêmio. Não usa a coluna da SUSEP.",
            "aba_dados": "Q01_03_05_06_07",
        },
        {
            "q": "Q04",
            "pergunta": "Qual a seguradora com maior sinistralidade no período em cada LOB?",
            "resposta": q4_txt,
            "criterio": "Mesma sinistralidade recalculada. Só entra quem tem market share ≥ 1% (senão o pior é prêmio irrisório).",
            "aba_dados": "Q04_Destaque",
        },
        {
            "q": "Q05",
            "pergunta": "Quanto foi o lucro (receitas – despesas) de cada LOB?",
            "resposta": lucro_txt,
            "criterio": "Lucro = prêmio ganho + receita com resseguro − sinistro ocorrido − despesa com resseguro − despesa comercial.",
            "aba_dados": "Q01_03_05_06_07",
        },
        {
            "q": "Q06",
            "pergunta": "Quanto foi a margem (lucro/prêmio) de cada LOB?",
            "resposta": (
                f"Maior margem: {maior_margem}, {_pct(p.loc[maior_margem, 'margem'])}. "
                f"Todas: {margem_txt}."
            ),
            "criterio": "Margem = lucro ÷ prêmio ganho. Resultado técnico simplificado (sem despesa administrativa nem resultado financeiro).",
            "aba_dados": "Q01_03_05_06_07",
        },
        {
            "q": "Q07",
            "pergunta": "Qual LOB teve o maior crescimento em prêmio no período, em porcentagem e em valor absoluto?",
            "resposta": (
                f"Em %: {maior_cresc_pct}, {_pct(p.loc[maior_cresc_pct, 'crescimento'])}. "
                f"Em R$: {maior_cresc_abs}, {_rs(p.loc[maior_cresc_abs, 'crescimento_abs'])}."
            ),
            "criterio": "Crescimento = prêmio 2025 ÷ prêmio 2020 − 1. Absoluto = prêmio 2025 − prêmio 2020.",
            "aba_dados": "Q01_03_05_06_07",
        },
        {
            "q": "Q08",
            "pergunta": "Quais são as seguradoras realmente relevantes de cada LOB? Como se comportam a margem e a sinistralidade delas em relação ao mercado inteiro?",
            "resposta": " | ".join(rel_linhas),
            "criterio": "Relevante = ordena por prêmio e soma até 80% do prêmio da LOB. Sinistralidade e margem do grupo = soma depois divide.",
            "aba_dados": "Q08_Relevantes",
        },
        {
            "q": "Q09",
            "pergunta": "Como é a tendência de sinistros e sinistralidade de cada LOB? Qual você considera mais saudável/atrativa?",
            "resposta": (
                f"Sinistralidade 2020→2025: {tendencia}. "
                f"Leitura dos dados: {mais_saudavel} é a mais saudável no período "
                f"(menor sinistralidade, {_pct(p.loc[mais_saudavel, 'sinistralidade'])}; "
                f"margem {_pct(p.loc[mais_saudavel, 'margem'])}). "
                f"E&O combina maior crescimento ({_pct(p.loc['EO', 'crescimento'])}) e maior margem "
                f"({_pct(p.loc['EO', 'margem'])})."
            ),
            "criterio": "Série anual de sinistro ocorrido e sinistralidade recalculada. A parte 'saudável' é leitura dos dados, não opinião da banca.",
            "aba_dados": "Q09_Tendencia",
        },
        {
            "q": "Q10",
            "pergunta": "Em quais LOBs a Akad é relevante? Como se comportou a posição dela no período? O que pode explicar as mudanças?",
            "resposta": (
                f"Relevante em 2025: {lobs_rel_2025}. "
                + " | ".join(pos_linhas)
                + " Leitura: ganhou escala em E&O (virou 1ª) e Transportes (8ª→3ª); RCG só entra no top 80% em 2025; Empresarial e Garantia seguem pequenos."
            ),
            "criterio": "Relevante = Akad está no grupo que soma 80% do prêmio daquele LOB naquele ano. Share = prêmio Akad ÷ prêmio da LOB no ano.",
            "aba_dados": "Q10_Akad",
        },
        {
            "q": "Q11",
            "pergunta": "Considerando margem e sinistralidade, em quais LOBs a Akad é melhor que o mercado? E em relação a outras seguradoras do mesmo porte? E em relação às seguradoras relevantes?",
            "resposta": " | ".join(q11_linhas),
            "criterio": "Mesmo porte = prêmio entre 0,5× e 2× o da Akad na LOB (Akad fora do grupo). Melhor em sinistro = taxa menor; melhor em margem = taxa maior.",
            "aba_dados": "Q11_Comparativo",
        },
    ]
    return pd.DataFrame(linhas)


def gerar_excel_respostas(df: pd.DataFrame, xlsx_path: Path | None = None) -> Path:
    """Excel das perguntas 01–11: aba Respostas + tabelas de apoio."""
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    if xlsx_path is None:
        xlsx_path = EXCEL_DIR / "respostas_case.xlsx"

    resumo = resumo_lob_ano(df)
    seg = metricas_seguradora(df)
    ativas = tabela_seguradoras_ano(df)
    q2 = (
        ativas[ativas["ano"].isin([2020, 2025])]
        .pivot(index="lob", columns="ano", values="qtd_seguradoras")
        .reset_index()
        .rename(columns={2020: "ativas_2020", 2025: "ativas_2025"})
    )

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        tabela_respostas(df).to_excel(writer, sheet_name="Respostas", index=False)
        tabela_periodo_lob(df).to_excel(writer, sheet_name="Q01_03_05_06_07", index=False)
        q2.to_excel(writer, sheet_name="Q02_Ativas", index=False)
        tabela_q4_destaque(df).to_excel(writer, sheet_name="Q04_Destaque", index=False)
        tabela_relevantes(df).to_excel(writer, sheet_name="Q08_Relevantes", index=False)
        tabela_serie_anual(resumo).to_excel(writer, sheet_name="Q09_Tendencia", index=False)
        tabela_akad_posicao(seg).to_excel(writer, sheet_name="Q10_Akad", index=False)
        tabela_akad_comparativo(df).to_excel(writer, sheet_name="Q11_Comparativo", index=False)

    formatar_excel(xlsx_path)
    _formatar_aba_respostas(xlsx_path)

    print(f"📋 Respostas 01–11: {xlsx_path}")
    return xlsx_path


# ═══════════════════════════════════════════════════════════
# Geração do Excel
# ═══════════════════════════════════════════════════════════

def gerar_excel(df: pd.DataFrame, xlsx_path: Path | None = None) -> Path:
    """
    Gera Excel multi-aba em data/excel/fato_ses.xlsx.
    Retorna o caminho do arquivo gerado.
    """
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    if xlsx_path is None:
        xlsx_path = EXCEL_DIR / "fato_ses.xlsx"

    resumo = resumo_lob_ano(df)
    seg = metricas_seguradora(df)
    akad_mkt = akad_vs_mercado(seg)
    akad_df = df[df["codigo_seguradora"] == CODIGO_AKAD].copy()

    try:
        with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
            tabela_ramos().to_excel(writer, sheet_name="Ramos", index=False)
            tabela_respostas(df).to_excel(writer, sheet_name="Respostas", index=False)
            df.to_excel(writer, sheet_name="Fato", index=False)
            resumo.to_excel(writer, sheet_name="Resumo", index=False)
            for lob in LOB_RAMOS:
                fatia = df[df["lob"] == lob]
                if not fatia.empty:
                    fatia.to_excel(writer, sheet_name=lob[:31], index=False)
            if not akad_df.empty:
                akad_df.to_excel(writer, sheet_name="Akad", index=False)
            akad_mkt.to_excel(writer, sheet_name="Akad_Mercado", index=False)
            rank = (
                seg[seg["ano"].isin([2024, 2025])]
                .sort_values(["lob", "ano", "market_share"], ascending=[True, True, False])
            )
            rank.to_excel(writer, sheet_name="Ranking", index=False)
            tabela_periodo_lob(df).to_excel(writer, sheet_name="Periodo_LOB", index=False)
            tabela_seguradoras_ano(df).to_excel(writer, sheet_name="Seguradoras_Ano", index=False)
            tabela_sinistralidade_seg(df).to_excel(writer, sheet_name="Sinistralidade_Seg", index=False)
            tabela_q4_destaque(df).to_excel(writer, sheet_name="Q4_Destaque", index=False)
            tabela_relevantes(df).to_excel(writer, sheet_name="Relevantes", index=False)
            tabela_serie_anual(resumo).to_excel(writer, sheet_name="Serie_Anual", index=False)
            tabela_akad_posicao(seg).to_excel(writer, sheet_name="Akad_Posicao", index=False)
            tabela_akad_comparativo(df).to_excel(writer, sheet_name="Akad_Comparativo", index=False)
        formatar_excel(xlsx_path)
        _formatar_aba_respostas(xlsx_path)
        print(f"📊 Excel gerado: {xlsx_path}")
        print("   Abas: Ramos | Respostas | Fato | Resumo | LOBs | Akad | Akad_Mercado | Ranking")
        print("         Periodo_LOB | Seguradoras_Ano | Sinistralidade_Seg | Q4_Destaque")
        print("         Relevantes | Serie_Anual | Akad_Posicao | Akad_Comparativo")
    except PermissionError:
        print(f"⚠  {xlsx_path.name} está aberto. Feche o Excel/Power BI e rode: python pipeline/transform.py")
    gerar_excel_respostas(df)
    return xlsx_path


# ═══════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Transforma fato_ses.csv em Excel para Power BI")
    parser.add_argument(
        "--csv", type=Path, default=FATO_PATH,
        help="Caminho para fato_ses.csv (padrão: data/clean/fato_ses.csv)",
    )
    parser.add_argument(
        "--output", type=Path, default=None,
        help="Caminho de saída do Excel (padrão: data/excel/fato_ses.xlsx)",
    )
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"❌ Arquivo não encontrado: {args.csv}")
        print("   Execute primeiro: python scraper/ses_scraper.py")
        sys.exit(1)

    print(f"📂 Carregando: {args.csv}")
    df = carregar(args.csv)
    print(f"   → {len(df):,} linhas | {df['codigo_seguradora'].nunique()} seguradoras | "
          f"{df['lob'].nunique()} LOBs | anos: {sorted(df['ano'].unique())}")

    # Preview
    print("\n── Resumo rápido por LOB ──────────────────────────────────")
    for lob, grp in df.groupby("lob"):
        premio = grp["premio_ganho"].sum()
        sinist = grp["sinistro_ocorrido"].sum()
        sint   = sinist / premio if premio > 0 else 0
        print(f"  {lob:<14}  Prêmio: R${premio/1e9:7.2f} bi  |  Sinistralidade: {sint:.1%}")

    gerar_excel(df, args.output)
    print("\n✅ Concluído!")


if __name__ == "__main__":
    main()
