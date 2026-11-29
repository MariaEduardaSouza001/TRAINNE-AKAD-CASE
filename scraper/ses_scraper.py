"""
SES/SUSEP – Raspador via POST HTTP (httpx, sem browser)
========================================================
Arquitetura:
  • 30 consultas: 5 LOBs × 6 anos (2020–2025)
  • Cada LOB seleciona TODOS os seus ramos de uma vez (multi-select)
  • HTML bruto salvo em  data/raw/{lob}/{ano}.html
  • Dados parseados salvos em  data/clean/fato_ses.csv
  • Excel final salvo em  data/excel/fato_ses.xlsx  (1 aba por LOB + aba Fato)

Uso:
  cd c:\\Users\\hpmns\\OneDrive\\Desktop\\AKAD-CASE
  .venv\\Scripts\\python  scraper/ses_scraper.py

Flags opcionais:
  --anos  2020 2021 2022    # anos específicos
  --lobs  RCG Garantia      # LOBs específicos
  --skip-cached             # pula anos/LOBs já salvos em data/raw
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
import random
from io import StringIO
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pandas as pd

# ─────────────────────────────────────────────────────────
# Configuração de pastas
# ─────────────────────────────────────────────────────────
ROOT   = Path(__file__).resolve().parent.parent
RAW    = ROOT / "data" / "raw"
CLEAN  = ROOT / "data" / "clean"
EXCEL  = ROOT / "data" / "excel"

for d in (RAW, CLEAN, EXCEL):
    d.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────────────────
# URLs
# ─────────────────────────────────────────────────────────
BASE_URL = "https://www2.susep.gov.br/menuestatistica/ses/"
FORM_URL = BASE_URL + "premiosesinistros.aspx?id=54"
# O POST vai para a mesma página (action="./premiosesinistros.aspx?id=54")
# O servidor redireciona automaticamente para resp_premiosesinistros.aspx
POST_URL = FORM_URL

# ─────────────────────────────────────────────────────────
# Mapeamento LOB → ramos  (valor real do <select>: 10 chars)
# ─────────────────────────────────────────────────────────
LOBS: dict[str, list[str]] = {
    "RCG":        ["0351"],
    "EO":         ["0378"],
    "Empresarial":["0118"],
    "Transportes":["0654", "0655", "0644", "0621", "0632", "0622", "0652", "0656", "0645"],
    "Garantia":   ["0775", "0776"],
}

ANOS = list(range(2020, 2026))   # 2020 a 2025 inclusive

# ─────────────────────────────────────────────────────────
# Cabeçalhos HTTP  (simula Firefox no Windows)
# ─────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) "
        "Gecko/20100101 Firefox/124.0"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Cache-Control": "no-cache",
}

# ─────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(ROOT / "scraper.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════
# Helpers ASP.NET
# ═══════════════════════════════════════════════════════════

def _extract_hidden(html: str, name: str) -> str:
    """Extrai o value de um <input type='hidden' name='{name}' ...>"""
    pat = rf'id="{re.escape(name)}"[^>]+value="([^"]*)"'
    m = re.search(pat, html, re.IGNORECASE)
    if not m:
        # tenta name= em vez de id=
        pat2 = rf'name="{re.escape(name)}"[^>]+value="([^"]*)"'
        m = re.search(pat2, html, re.IGNORECASE)
    if not m:
        raise ValueError(f"Campo oculto não encontrado: {name}")
    return m.group(1)


def _get_viewstate(html: str) -> tuple[str, str, str]:
    vs   = _extract_hidden(html, "__VIEWSTATE")
    evt  = _extract_hidden(html, "__EVENTVALIDATION")
    # __VIEWSTATEGENERATOR é estático ('A3DA257E') mas extraímos para segurança
    try:
        vsg = _extract_hidden(html, "__VIEWSTATEGENERATOR")
    except ValueError:
        vsg = "A3DA257E"
    return vs, evt, vsg


def _pad_ramo(codigo: str) -> str:
    """Ramos no select têm 10 chars com espaços à direita: '0351      '"""
    return codigo.ljust(10)


# ═══════════════════════════════════════════════════════════
# Scraping principal
# ═══════════════════════════════════════════════════════════

def consultar_lob(
    client: httpx.Client,
    lob: str,
    ramos: list[str],
    ano: int,
    tentativas: int = 3,
) -> str | None:
    """
    Faz GET + POST no formulário SES para o LOB/ano.
    Retorna o HTML da página de resultado (ou None em falha).
    """
    for tentativa in range(1, tentativas + 1):
        try:
            # 1. GET – obtém VIEWSTATE fresco
            log.info(f"  GET  formulário  (tentativa {tentativa})")
            resp_get = client.get(FORM_URL, timeout=30)
            resp_get.raise_for_status()
            html_form = resp_get.text

            viewstate, eventval, vsg = _get_viewstate(html_form)

            # 2. Monta payload (multi-select: repete o campo para cada ramo)
            payload: list[tuple[str, str]] = [
                ("__EVENTTARGET",        ""),
                ("__EVENTARGUMENT",      ""),
                ("__VIEWSTATE",          viewstate),
                ("__VIEWSTATEGENERATOR", vsg),
                ("__EVENTVALIDATION",    eventval),
                # Empresas = "Todas"
                ("ctl00$ContentPlaceHolder1$edEmpresas", "Todas"),
                # Período: 202001 a 202012 (mês completo do ano)
                ("ctl00$ContentPlaceHolder1$edInicioPer", f"{ano}01"),
                ("ctl00$ContentPlaceHolder1$edFimPer",   f"{ano}12"),
                # Agrupamento: por Empresa
                ("ctl00$ContentPlaceHolder1$optAgrupamento", "EMP"),
                # Botão
                ("ctl00$ContentPlaceHolder1$btnProcessao", "Processar"),
            ]

            # Ramos selecionados (multi-select = um par por código)
            for ramo in ramos:
                payload.append((
                    "ctl00$ContentPlaceHolder1$edRamos",
                    _pad_ramo(ramo),
                ))

            # 3. POST
            # POST para a mesma URL do form (site redireciona para resp_...)
            # httpx 0.28 quebrou data=list_of_tuples; usa urlencode + content=
            log.info(f"  POST {lob} {ano}  ({len(ramos)} ramos)")
            body = urlencode(payload).encode("utf-8")
            resp_post = client.post(
                FORM_URL,          # action="./premiosesinistros.aspx?id=54"
                content=body,
                headers={"Content-Type": "application/x-www-form-urlencoded",
                         "Referer":      FORM_URL},
                timeout=60,
            )
            resp_post.raise_for_status()

            html_result = resp_post.text

            # 4. Verifica se a tabela de resultados existe
            if "gvSaida" not in html_result and "GridView" not in html_result:
                log.warning(f"  ⚠  Tabela não encontrada em {lob}/{ano} – site pode ter bloqueado.")
                if tentativa < tentativas:
                    esperar = random.uniform(20, 40)
                    log.info(f"  Aguardando {esperar:.0f}s antes de tentar novamente...")
                    time.sleep(esperar)
                continue

            return html_result

        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            log.error(f"  ✗ Erro HTTP: {exc}")
            if tentativa < tentativas:
                time.sleep(random.uniform(10, 20))

    log.error(f"  ✗ Falhou todas as tentativas: {lob}/{ano}")
    return None


# ═══════════════════════════════════════════════════════════
# Parse do HTML → DataFrame
# ═══════════════════════════════════════════════════════════

COLUNAS_ESPERADAS = [
    "CÓDIGO",
    "EMPRESA",
    "PRÊMIO DIRETO",
    "PRÊMIO CEDIDO",
    "PRÊMIO ACEITO",
    "PRÊMIO GANHO",
    "SINISTRO DIRETO",
    "SINISTRO CEDIDO",
    "SINISTRO ACEITO",
    "SINISTRO OCORRIDO",
    "DESPESA COMERCIAL",
    "RESULTADO FINANCEIRO",
]

COLUNAS_RENAME = {
    "CÓDIGO":               "codigo_seguradora",
    "EMPRESA":              "empresa",
    "PRÊMIO DIRETO":        "premio_direto",
    "PRÊMIO CEDIDO":        "premio_cedido",
    "PRÊMIO ACEITO":        "premio_aceito",
    "PRÊMIO GANHO":         "premio_ganho",
    "SINISTRO DIRETO":      "sinistro_direto",
    "SINISTRO CEDIDO":      "sinistro_cedido",
    "SINISTRO ACEITO":      "sinistro_aceito",
    "SINISTRO OCORRIDO":       "sinistro_ocorrido",
    "DESPESA COM RESSEGURO":   "despesa_resseguro",
    "RECEITA COM RESSEGURO":   "receita_resseguro",
    "DESPESA COMERCIAL":       "despesa_comercial",
    "RESULTADO FINANCEIRO":    "resultado_financeiro",
}


def _limpar_numero(serie: pd.Series) -> pd.Series:
    """'1.234.567,89' → 1234567.89"""
    return (
        serie.astype(str)
        .str.replace(r"\.", "", regex=True)
        .str.replace(",", ".", regex=False)
        .str.replace(r"[^\d\.\-]", "", regex=True)
        .pipe(pd.to_numeric, errors="coerce")
        .fillna(0.0)
    )


def parse_html(html: str, lob: str, ano: int) -> pd.DataFrame | None:
    """Lê a tabela gvSaida do HTML e retorna DataFrame limpo."""
    try:
        # pd.read_html extrai todas as tabelas; pega a maior
        tables = pd.read_html(StringIO(html), thousands=".", decimal=",")
        if not tables:
            log.warning(f"  ⚠  Nenhuma tabela em {lob}/{ano}")
            return None

        # Escolhe a tabela que parece ser o GridView (mais colunas)
        df = max(tables, key=lambda t: t.shape[1])

        # Normaliza nomes das colunas
        df.columns = [str(c).strip().upper() for c in df.columns]

        # Remove cabeçalho repetido e a linha "Totais".
        # "TOTAIS" não começa com "TOTAL" (a 5ª letra é I, não L).
        rotulo = df.iloc[:, 1].astype(str).str.strip().str.upper()
        df = df[~rotulo.isin(["", "NAN", "EMPRESA", "TOTAL", "TOTAIS"])]

        # Renomeia usando mapeamento parcial (colunas podem variar)
        rename_map = {}
        for col_orig, col_dest in COLUNAS_RENAME.items():
            for c in df.columns:
                if col_orig in c:
                    rename_map[c] = col_dest
                    break
        df = df.rename(columns=rename_map)

        # Garante colunas essenciais
        for col in ["codigo_seguradora", "empresa"]:
            if col not in df.columns:
                log.warning(f"  Coluna '{col}' ausente em {lob}/{ano}")

        # Código SUSEP com 5 dígitos (02798 não pode virar 2798)
        if "codigo_seguradora" in df.columns:
            num = pd.to_numeric(df["codigo_seguradora"], errors="coerce")
            df["codigo_seguradora"] = num.map(
                lambda x: "" if pd.isna(x) else f"{int(x):05d}"
            )

        # Converte valores numéricos
        numericas = [c for c in df.columns if c not in ("codigo_seguradora", "empresa")]
        for col in numericas:
            if col in df.columns:
                df[col] = _limpar_numero(df[col])

        # Adiciona metadados
        df["lob"] = lob
        df["ano"] = ano

        # Limpeza final
        df = df.dropna(subset=["empresa"])
        df = df[df["empresa"].astype(str).str.strip() != ""]
        df = df.reset_index(drop=True)

        log.info(f"  ✓ {len(df):>4} linhas parseadas  ({lob}/{ano})")
        return df

    except Exception as exc:
        log.error(f"  ✗ Erro ao parsear {lob}/{ano}: {exc}")
        return None


# ═══════════════════════════════════════════════════════════
# Orquestração principal
# ═══════════════════════════════════════════════════════════

def rodar(
    anos: list[int] | None = None,
    lobs_filtro: list[str] | None = None,
    skip_cached: bool = False,
) -> pd.DataFrame:

    anos = anos or ANOS
    lobs_map = {k: v for k, v in LOBS.items()
                if lobs_filtro is None or k in lobs_filtro}

    total_queries = len(lobs_map) * len(anos)
    log.info(f"🚀 Iniciando: {len(lobs_map)} LOBs × {len(anos)} anos = {total_queries} consultas")

    all_frames: list[pd.DataFrame] = []
    n = 0

    with httpx.Client(
        headers=HEADERS,
        follow_redirects=True,
        verify=False,          # SUSEP usa cert auto-assinado
    ) as client:

        for lob, ramos in lobs_map.items():
            lob_dir = RAW / lob
            lob_dir.mkdir(parents=True, exist_ok=True)

            for ano in anos:
                n += 1
                html_path = lob_dir / f"{ano}.html"
                log.info(f"[{n:02d}/{total_queries}]  {lob} / {ano}")

                # ── Cache ──────────────────────────────────────────
                if skip_cached and html_path.exists():
                    log.info(f"  ► Cache encontrado: {html_path.name}")
                    html = html_path.read_text(encoding="utf-8", errors="ignore")
                else:
                    html = consultar_lob(client, lob, ramos, ano)
                    if html:
                        html_path.write_text(html, encoding="utf-8")
                        log.info(f"  💾 HTML salvo: {html_path}")
                    else:
                        log.error(f"  ✗ Pulando {lob}/{ano}")
                        # Pausa longa após falha
                        time.sleep(random.uniform(15, 30))
                        continue

                # ── Parse ──────────────────────────────────────────
                df = parse_html(html, lob, ano)
                if df is not None and not df.empty:
                    all_frames.append(df)

                # ── Delay humano entre requests ────────────────────
                delay = random.uniform(4, 12)
                # Pausa longa a cada 10 consultas
                if n % 10 == 0:
                    delay = random.uniform(25, 45)
                    log.info(f"  ⏸  Pausa longa: {delay:.0f}s")
                log.info(f"  ⌛ Aguardando {delay:.1f}s...")
                time.sleep(delay)

    if not all_frames:
        log.error("❌ Nenhum dado coletado!")
        return pd.DataFrame()

    fato = pd.concat(all_frames, ignore_index=True)
    log.info(f"\n✅ Total coletado: {len(fato):,} linhas")

    # Salva CSV intermediário
    CLEAN.mkdir(parents=True, exist_ok=True)
    csv_path = CLEAN / "fato_ses.csv"
    fato.to_csv(csv_path, index=False, encoding="utf-8-sig")
    log.info(f"💾 CSV salvo: {csv_path}")

    return fato


# ═══════════════════════════════════════════════════════════
# Geração do Excel para Power BI
# ═══════════════════════════════════════════════════════════

def gerar_excel(fato: pd.DataFrame) -> Path:
    """
    Gera data/excel/fato_ses.xlsx com as abas:
      Fato          → tabela flat completa (para Power BI)
      Resumo        → prêmio ganho e sinistralidade por LOB × ano
      RCG / EO / Empresarial / Transportes / Garantia  → dados por LOB
      Akad          → só a Akad (02798) em todos os LOBs
    """
    EXCEL.mkdir(parents=True, exist_ok=True)
    xlsx_path = EXCEL / "fato_ses.xlsx"

    # Colunas de valor para formatação
    COLS_VALOR = [c for c in fato.columns if c not in
                  ("codigo_seguradora", "empresa", "lob", "ano")]

    # ── Resumo ──────────────────────────────────────────────
    if "premio_ganho" in fato.columns and "sinistro_ocorrido" in fato.columns:
        resumo = (
            fato.groupby(["lob", "ano"])
            .agg(
                premio_ganho    =("premio_ganho",    "sum"),
                sinistro_ocorrido=("sinistro_ocorrido","sum"),
            )
            .assign(sinistralidade=lambda d: (
                d["sinistro_ocorrido"] / d["premio_ganho"].replace(0, float("nan"))
            ))
            .reset_index()
        )
    else:
        resumo = pd.DataFrame()

    # ── Akad ────────────────────────────────────────────────
    akad = fato[fato["codigo_seguradora"].astype(str).str.strip() == "02798"].copy()

    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        # Aba Fato (tabela flat → Power BI)
        fato.to_excel(writer, sheet_name="Fato", index=False)

        # Aba Resumo
        if not resumo.empty:
            resumo.to_excel(writer, sheet_name="Resumo", index=False)

        # Uma aba por LOB
        for lob in LOBS:
            df_lob = fato[fato["lob"] == lob]
            if not df_lob.empty:
                # Nome de aba sem caracteres especiais
                sheet_name = lob[:31]
                df_lob.to_excel(writer, sheet_name=sheet_name, index=False)

        # Aba Akad
        if not akad.empty:
            akad.to_excel(writer, sheet_name="Akad", index=False)

    log.info(f"📊 Excel salvo: {xlsx_path}")
    return xlsx_path


# ═══════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Raspador SES/SUSEP via POST HTTP")
    parser.add_argument(
        "--anos", nargs="+", type=int,
        help="Anos a coletar (padrão: 2020 a 2025)",
    )
    parser.add_argument(
        "--lobs", nargs="+", choices=list(LOBS.keys()),
        help="LOBs a coletar (padrão: todos)",
    )
    parser.add_argument(
        "--skip-cached", action="store_true",
        help="Pula anos/LOBs cujo HTML já existe em data/raw/",
    )
    parser.add_argument(
        "--apenas-excel", action="store_true",
        help="Não scrapa; apenas gera Excel a partir do CSV existente",
    )
    args = parser.parse_args()

    if args.apenas_excel:
        csv_path = CLEAN / "fato_ses.csv"
        if not csv_path.exists():
            log.error(f"CSV não encontrado: {csv_path}")
            sys.exit(1)
        fato = pd.read_csv(csv_path, dtype={"codigo_seguradora": str})
        log.info(f"CSV carregado: {len(fato):,} linhas")
    else:
        fato = rodar(
            anos=args.anos,
            lobs_filtro=args.lobs,
            skip_cached=args.skip_cached,
        )

    if not fato.empty:
        gerar_excel(fato)
        log.info("🏁 Concluído!")
    else:
        log.error("Nenhum dado disponível para gerar Excel.")
        sys.exit(1)


if __name__ == "__main__":
    main()
