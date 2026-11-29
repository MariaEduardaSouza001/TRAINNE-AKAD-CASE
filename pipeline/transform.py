"""
Pipeline de Transformação e Modelagem – AKAD Case
===================================================
Lê  data/clean/fato_ses.csv  (gerado por scraper/ses_scraper.py) e produz:

  data/excel/fato_ses.xlsx  com as seguintes abas:
    Fato, Resumo, uma aba por LOB, Akad, Akad_Mercado, Ranking
    Periodo_LOB        → perguntas 01, 03, 05, 06 e 07
    Seguradoras_Ano    → pergunta 02
    Sinistralidade_Seg → pergunta 04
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
    """Pergunta 02: quantas seguradoras aparecem em cada LOB e ano."""
    return (
        df.groupby(["lob", "ano"], as_index=False)
        .agg(qtd_seguradoras=("codigo_seguradora", "nunique"))
        .sort_values(["ano", "qtd_seguradoras"], ascending=[True, False])
    )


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
COLS_INTEIRO = {"ano", "qtd_seguradoras", "rank_sinistralidade", "rank_premio"}
COLS_TEXTO   = {"codigo_seguradora", "empresa", "lob", "grupo", "relevante"}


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

    # Tabelas derivadas
    resumo   = resumo_lob_ano(df)
    seg      = metricas_seguradora(df)
    akad_mkt = akad_vs_mercado(seg)
    akad_df  = df[df["codigo_seguradora"] == CODIGO_AKAD].copy()

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:

        # ── 1. Fato: tabela flat completa → Power BI ──────────
        df.to_excel(writer, sheet_name="Fato", index=False)

        # ── 2. Resumo por LOB × ano ───────────────────────────
        resumo.to_excel(writer, sheet_name="Resumo", index=False)

        # ── 3. Uma aba por LOB ────────────────────────────────
        for lob in LOB_RAMOS:
            df_lob = df[df["lob"] == lob]
            if not df_lob.empty:
                df_lob.to_excel(writer, sheet_name=lob[:31], index=False)

        # ── 4. Akad ───────────────────────────────────────────
        if not akad_df.empty:
            akad_df.to_excel(writer, sheet_name="Akad", index=False)

        # ── 5. Akad vs. Mercado ───────────────────────────────
        akad_mkt.to_excel(writer, sheet_name="Akad_Mercado", index=False)

        # ── 6. Ranking de seguradoras (por LOB, ano 2024-25) ──
        rank = (
            seg[seg["ano"].isin([2024, 2025])]
            .sort_values(["lob", "ano", "market_share"], ascending=[True, True, False])
        )
        rank.to_excel(writer, sheet_name="Ranking", index=False)

        # ── Abas das perguntas do PDF ─────────────────────────
        tabela_periodo_lob(df).to_excel(writer, sheet_name="Periodo_LOB", index=False)
        tabela_seguradoras_ano(df).to_excel(writer, sheet_name="Seguradoras_Ano", index=False)
        tabela_sinistralidade_seg(df).to_excel(writer, sheet_name="Sinistralidade_Seg", index=False)
        tabela_relevantes(df).to_excel(writer, sheet_name="Relevantes", index=False)
        tabela_serie_anual(resumo).to_excel(writer, sheet_name="Serie_Anual", index=False)
        tabela_akad_posicao(seg).to_excel(writer, sheet_name="Akad_Posicao", index=False)
        tabela_akad_comparativo(df).to_excel(writer, sheet_name="Akad_Comparativo", index=False)

    formatar_excel(xlsx_path)
    print(f"📊 Excel gerado: {xlsx_path}")
    print("   Abas: Fato | Resumo | LOBs | Akad | Akad_Mercado | Ranking")
    print("         Periodo_LOB | Seguradoras_Ano | Sinistralidade_Seg | Relevantes")
    print("         Serie_Anual | Akad_Posicao | Akad_Comparativo")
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
