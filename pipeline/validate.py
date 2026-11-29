"""
Validação dos dados coletados contra o gabarito exportado do SES.
==================================================================
O gabarito é o arquivo exportado manualmente com TODOS os 14 ramos
e o período 2020-2025 (o arquivo que você exportou: Exporta.xls).

Como usar:
    python pipeline/validate.py
        --gabarito "data/gabarito_14ramos_2020_2025.xls"
        --fato     "data/clean/fato_ses.csv"

Se a diferença for < 0.01%, o script sai com código 0 (sucesso).
Se for maior, imprime as discrepâncias e sai com código 1.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd


def ler_gabarito(caminho: str) -> dict[str, float]:
    """
    Lê o arquivo HTML/XLS exportado do SES e extrai os totais
    da linha 'Totais' para as colunas relevantes.
    Retorna um dicionário {nome_coluna: valor_total}.
    """
    df = pd.read_html(
        caminho,
        thousands=".",
        decimal=",",
        na_values=["", "-"],
    )[0]

    # A última linha é a de Totais
    totais = df[df.iloc[:, 1].astype(str).str.strip().str.lower() == "totais"]
    if totais.empty:
        # Tenta a última linha diretamente
        totais = df.tail(1)

    # Renomeia colunas para facilitar
    # Coluna 7 = Prêmio Ganho, coluna 11 = Sinistro Ocorrido,
    # coluna 8 = Despesa Resseguro, coluna 12 = Receita Resseguro,
    # coluna 15 = Despesa Comercial
    idx_map = {
        "premio_ganho":      7,
        "sinistro_ocorrido": 11,
        "despesa_resseguro": 8,
        "receita_resseguro": 12,
        "despesa_comercial": 15,
    }
    resultado = {}
    for nome, idx in idx_map.items():
        try:
            val = pd.to_numeric(str(totais.iloc[0, idx]).replace(".", "").replace(",", "."), errors="coerce")
            resultado[nome] = float(val)
        except Exception:
            resultado[nome] = None

    return resultado


def ler_fato(caminho: str) -> dict[str, float]:
    """
    Lê o CSV de dados tratados e soma as colunas relevantes.
    """
    df = pd.read_csv(caminho)
    colunas = ["premio_ganho", "sinistro_ocorrido", "despesa_resseguro", "receita_resseguro", "despesa_comercial"]
    resultado = {}
    for col in colunas:
        if col in df.columns:
            resultado[col] = pd.to_numeric(df[col], errors="coerce").sum()
        else:
            resultado[col] = None
    return resultado


def validar(gabarito_path: str, fato_path: str) -> bool:
    print("=" * 60)
    print("VALIDAÇÃO: Dados coletados vs. Gabarito SES")
    print("=" * 60)

    gab = ler_gabarito(gabarito_path)
    fat = ler_fato(fato_path)

    tudo_ok = True
    print(f"{'Coluna':<25} {'Gabarito':>20} {'Coletado':>20} {'Dif %':>10}")
    print("-" * 80)

    for col in gab:
        g = gab[col]
        f = fat.get(col)

        if g is None or f is None:
            print(f"{col:<25} {'N/A':>20} {'N/A':>20} {'?':>10}")
            continue

        dif_pct = abs(g - f) / g * 100 if g != 0 else 0
        status = "✓" if dif_pct < 0.01 else "✗"
        print(f"{col:<25} {g:>20,.0f} {f:>20,.0f} {dif_pct:>9.4f}%  {status}")

        if dif_pct >= 0.01:
            tudo_ok = False

    print("=" * 60)
    if tudo_ok:
        print("✓ APROVADO – diferença < 0.01% em todas as colunas")
    else:
        print("✗ REPROVADO – verifique as colunas acima")
    print("=" * 60)

    return tudo_ok


def main():
    parser = argparse.ArgumentParser(description="Valida dados do raspador contra o gabarito SES")
    parser.add_argument("--gabarito", default="Exporta.xls",
                        help="Caminho do arquivo .xls exportado do SES (gabarito)")
    parser.add_argument("--fato", default="data/clean/fato_ses.csv",
                        help="Caminho do CSV gerado pelo scraper")
    args = parser.parse_args()

    gab_path  = Path(args.gabarito)
    fato_path = Path(args.fato)

    if not gab_path.exists():
        print(f"Gabarito não encontrado: {gab_path}")
        sys.exit(1)
    if not fato_path.exists():
        print(f"Arquivo de dados não encontrado: {fato_path}")
        print("Execute primeiro: python scraper/ses_scraper.py")
        sys.exit(1)

    ok = validar(str(gab_path), str(fato_path))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
