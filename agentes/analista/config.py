"""
config.py – Configurações gerais do agente de insights (Groq, plano gratuito).

Centraliza caminhos e parâmetros para que os outros módulos não
precisem "adivinhar" onde ficam os arquivos.
"""

import os
from pathlib import Path

# ─────────────────────────────────────────────────────────
# Caminhos
# ─────────────────────────────────────────────────────────
AGENTES = Path(__file__).resolve().parents[1]      # pasta agentes/
ROOT = AGENTES.parent                                # raiz do projeto (AKAD-CASE/)
PIPELINE = ROOT / "pipeline"                         # de onde importamos transform.py

# ─────────────────────────────────────────────────────────
# Groq
# ─────────────────────────────────────────────────────────
# Endpoint compatível com o formato OpenAI
GROQ_URL = "https://api.groq.com/openai/v1"

def _carregar_env(caminho: Path) -> None:
    """Lê variáveis de um arquivo .env (linhas CHAVE=valor) sem sobrescrever as do terminal.

    O .env fica na raiz do projeto e está no .gitignore, então não vai para o GitHub.
    """
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))


_carregar_env(ROOT / ".env")

# A chave vem do terminal ($env:GROQ_API_KEY) ou do arquivo .env na raiz.
# NUNCA escreva a chave neste arquivo.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

# Modelo com suporte a ferramentas. Troque sem mexer no código:
#   $env:GROQ_MODEL = "<nome>"   (veja a lista com: main.py --checar)
# qwen/qwen3.8-27b acertou o teste da Q3 (RCG 52,7% × Transportes 52,6%) em 29/11/2026.
MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# Modelo reserva: usado automaticamente quando o principal esgota o limite do plano
# grátis. Defina no .env (GROQ_MODEL_RESERVA=<nome>) com um nome da lista do --checar.
# Vazio = sem reserva.
MODEL_RESERVA = os.getenv("GROQ_MODEL_RESERVA", "")

# Temperatura: 0,3 = um pouco de variação, bom para gerar ideias sem perder o rigor
TEMPERATURA = 0.3

# Máximo de tokens na resposta de cada chamada (relatórios de insight são mais longos)
MAX_TOKENS = 3000

# ─────────────────────────────────────────────────────────
# Limites (evitam loops, respostas gigantes e estouro do plano grátis)
# ─────────────────────────────────────────────────────────
MAX_ITERACOES = 10          # máximo de chamadas de ferramenta por pergunta
MAX_RETENTATIVAS = 6        # retentativas automáticas quando o Groq pede para esperar (erro 429)
LIMITE_LINHAS = 25          # máximo de linhas de tabela devolvidas ao modelo
LIMITE_CARACTERES = 4000    # corte final do texto devolvido por uma ferramenta

# Orçamento de tamanho de cada chamada. O plano grátis do Groq aceita ~7.000 tokens
# de ENTRADA por minuto neste modelo; uma chamada maior que isso falha com erro 413.
# Tabelas com números rendem ~2,5 caracteres por token → 12.000 caracteres ≈ 4.800 tokens,
# + ~700 tokens da descrição das ferramentas: fica abaixo de 7.000 com folga.
ORCAMENTO_CARACTERES = 12000

# ─────────────────────────────────────────────────────────
# Fontes confiáveis para pesquisa de mercado
# ─────────────────────────────────────────────────────────
# O Groq NÃO pesquisa na internet (os modelos "compound", que tinham busca embutida,
# foram descontinuados em 21/09/2026). Por isso:
#   1. o agente usa esta lista para dizer ONDE verificar cada informação externa;
#   2. você salva trechos dessas fontes em agentes/pesquisa/ e o agente lê com a
#      ferramenta ler_pesquisas.
#
# Endereços conferidos em 29/11/2026. Marcação no fim da descrição:
#   (sem marca) = acessado e confirmado como site oficial
#   [bloqueia robôs] = existe, mas recusou acesso automático (abra no navegador)
#   [não conferido] = não foi possível acessar automaticamente; confirme antes de citar
FONTES_CONFIAVEIS = {
    "Poder público (domínios inteiros)": {
        # Domínios reservados a órgãos públicos: só governo consegue registrar.
        # Liberam qualquer site abaixo deles (ex.: antt.gov.br, planalto.gov.br, camara.leg.br).
        "gov.br": "Qualquer órgão de governo federal, estadual ou municipal",
        "leg.br": "Poder Legislativo – Câmara, Senado, assembleias (projetos de lei sobre seguros)",
        "jus.br": "Poder Judiciário – tribunais (decisões que afetam seguradoras)",
    },
    "Governo e regulador": {
        "gov.br/susep": "SUSEP – normas, notícias, consulta de seguradoras autorizadas",
        "susep.gov.br": "SUSEP – SES (estatísticas de prêmios e sinistros, fonte dos dados do case) [não conferido]",
        "gov.br/cvm": "CVM – fatos relevantes e regulação de companhias abertas (seguradoras listadas)",
        "rad.cvm.gov.br": "CVM RAD – demonstrações financeiras e documentos oficiais de companhias abertas",
        "in.gov.br": "Diário Oficial da União – portarias, autorizações e normas publicadas [não conferido]",
        "bcb.gov.br": "Banco Central – Selic, inflação, Relatório de Estabilidade Financeira [não conferido]",
        "ibge.gov.br": "IBGE – PIB, produção industrial, comércio [não conferido]",
        "antt.gov.br": "ANTT – transporte rodoviário de cargas, contexto de Transportes [não conferido]",
    },
    "Entidades do setor": {
        "cnseg.org.br": "CNseg – boletins, conjuntura e projeções do setor segurador",
        "fenseg.org.br": "FenSeg – seguros gerais: patrimonial, transportes, RC, garantia [não conferido]",
        "ens.edu.br": "ENS – estudos e Caderno de Seguros [não conferido]",
        "fenacor.org.br": "Fenacor – corretores de seguros, canais de venda [não conferido]",
    },
    "Resseguradores": {
        "ri.irbre.com": "IRB(Re) – relações com investidores: resultados e mercado de resseguro",
        "swissre.com": "Swiss Re – estudos globais (série sigma) sobre seguros e resseguro",
    },
    "Akad": {
        "akadseguros.com.br": "Akad Seguros – produtos, notícias e posicionamento (SUSEP 02798)",
    },
    "Concorrentes – sites oficiais (LOBs onde são relevantes nos dados)": {
        "chubb.com/br-pt": "Chubb – 2ª em E&O e 2ª em RCG",
        "tokiomarine.com.br": "Tokio Marine – 1ª em RCG, 2ª em Transportes, 2ª em Empresarial [não conferido]",
        "sompo.com.br": "Sompo – 1ª em Transportes",
        "portoseguro.com.br": "Porto – 1ª em Empresarial",
        "ri.portoseguro.com.br": "Porto – relações com investidores: resultados trimestrais por segmento",
        "allianz.com.br": "Allianz – 3ª em Transportes",
        "mapfre.com.br": "Mapfre – 3ª em Empresarial",
        "pottencial.com.br": "Pottencial – 1ª em Garantia [bloqueia robôs]",
        "juntoseguros.com": "Junto – 2ª em Garantia",
        "fairfax.com.br": "Fairfax – 3ª em Garantia e 3ª em RCG [bloqueia robôs]",
        "berkley.com.br": "Berkley – relevante em Garantia e RCG",
        "axa.com.br": "AXA – grandes riscos e RC",
        "hdiseguros.com.br": "HDI – relevante em Empresarial [bloqueia robôs]",
        "zurich.com.br": "Zurich – relevante em E&O e Empresarial [não conferido]",
    },
    "Imprensa especializada": {
        "revistaapolice.com.br": "Revista Apólice – notícias e rankings do mercado [não conferido]",
        "sonhoseguro.com.br": "Sonho Seguro – análises e números do setor [não conferido]",
        "cqcs.com.br": "CQCS – notícias para corretores [não conferido]",
        "valor.globo.com": "Valor Econômico – economia e finanças [não conferido]",
    },
}

# Pasta onde você salva trechos de pesquisa (.md ou .txt) para o agente analisar
PESQUISA = AGENTES / "pesquisa"

# ─────────────────────────────────────────────────────────
# Saídas
# ─────────────────────────────────────────────────────────
SAIDAS = AGENTES / "saidas"
SAIDA_INSIGHTS = SAIDAS / "insights_mercado.md"     # relatório do --insights
SAIDA_Q12 = SAIDAS / "q12_rascunho.md"              # rascunho do --q12
CACHE = SAIDAS / "cache_respostas.json"             # perguntas já feitas (não gastam tokens de novo)
