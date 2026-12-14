# Case Trainee Akad Seguros 2027 — Mercado de Seguros no SES/SUSEP

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![LLM](https://img.shields.io/badge/LLM-Gemini-4285F4?style=flat-square&logo=google&logoColor=white)
![Fonte](https://img.shields.io/badge/dados-SES%2FSUSEP-orange?style=flat-square)
![LOBs](https://img.shields.io/badge/LOBs%20analisadas-5-blueviolet?style=flat-square)
![Período](https://img.shields.io/badge/período-2020--2025-blue?style=flat-square)
![Prazo](https://img.shields.io/badge/prazo-7%20dias%20corridos-red?style=flat-square)

**Programa de Trainee Akad Seguros 2027** — Análise de mercado de seguros com automação de coleta e agente LLM de apoio à decisão.

---

## Sobre o Projeto

Este repositório contém a solução desenvolvida para o case do Programa de Trainee da Akad Seguros 2027, que consistia em:

1. **Automatizar** a coleta de dados públicos do SES (Sistema de Estatísticas da SUSEP)
2. **Analisar** cinco linhas de negócio (LOBs) de 2020 a 2025
3. **Responder** 12 perguntas estratégicas sobre o mercado de seguros
4. **Construir** um agente de IA para apoio à análise

O desafio foi desenvolvido em **7 dias corridos**.

---

## Linhas de Negócio (LOBs) Analisadas

| LOB | Ramos |
|-----|-------|
| RCG (Responsabilidade Civil Geral) | 0351 |
| E&O (Errors & Omissions) | 0378 |
| Empresarial | 0118 |
| Transportes | 0621, 0622, 0632, 0644, 0645, 0652, 0654, 0655, 0656 |
| Garantia | 0775, 0776 |

---

## Estrutura do Repositório

```
├── scraper/
│   └── ses_scraper.py          # Automacao de coleta no portal SES/SUSEP
├── pipeline/
│   ├── transform.py            # Limpeza e transformacao dos dados brutos
│   └── validate.py             # Validacao da integridade dos dados
├── data/
│   ├── raw/                    # HTMLs brutos coletados por LOB e ano
│   ├── clean/fato_ses.csv      # Base limpa consolidada (2020-2025)
│   └── excel/                  # Planilhas com analises e respostas
├── agentes/
│   ├── analista/               # Agente LLM implementado (Gemini)
│   │   ├── agente.py           # Loop principal do agente
│   │   ├── ferramentas.py      # Ferramentas disponiveis ao modelo
│   │   ├── dados.py            # Calculo das metricas via pandas
│   │   ├── web.py              # Acesso web com allowlist de seguranca
│   │   ├── prompts.py          # System prompt e tarefas
│   │   └── main.py             # Entrada CLI
│   ├── docs/
│   │   ├── ARQUITETURA_AGENTES.md
│   │   └── RELATORIO_AGENTE.md
│   └── saidas/
│       ├── respostas_case.md   # Respostas das 12 perguntas
│       └── insights_mercado.md # Insights gerados pelo agente
└── requirements.txt
```

---

## Como Rodar

### 1. Instalar dependências

```bash
pip install -r requirements.txt
```

### 2. Configurar variáveis de ambiente

Copie `.env.exemplo` para `.env` e preencha:

```
GEMINI_API_KEY=sua_chave_aqui
```

### 3. Coletar os dados (scraper)

```bash
python scraper/ses_scraper.py
```

Os HTMLs serão salvos em `data/raw/<LOB>/<ano>.html`.

### 4. Processar os dados (pipeline)

```bash
python pipeline/transform.py
python pipeline/validate.py
```

Gera `data/clean/fato_ses.csv` e os arquivos Excel em `data/excel/`.

### 5. Usar o agente

```bash
# Checar conexao e dados
python agentes/analista/main.py --checar

# Gerar insights sobre o mercado
python agentes/analista/main.py --insights

# Gerar rascunho da recomendacao estrategica (Q12)
python agentes/analista/main.py --q12

# Chat interativo
python agentes/analista/main.py
```

---

## Arquitetura do Agente

O agente implementado (`agentes/analista/`) utiliza o modelo **Gemini** via endpoint compatível com OpenAI.

```
usuario  →  main.py
              →  agente.perguntar()
                    →  Gemini + ferramentas
                    →  dados.py  (metricas calculadas em pandas)
                    →  web.py    (acesso web com allowlist)
```

Formato de resposta: **Fato / Hipótese / Recomendação**

### Ferramentas disponíveis

| Ferramenta | Funcao |
|------------|--------|
| `consulta_pandas` | Executa calculos sobre a base SES |
| `buscar_web` | Acessa URLs da allowlist de fontes confiaveis |
| `resumir_lob` | Resume metricas de uma LOB especifica |
| `comparar_seguradoras` | Compara desempenho entre seguradoras |
| `gerar_briefing` | Gera resumo executivo da base |

### Controles de segurança

- Chave de API somente via `.env` (nunca no código)
- Acesso web restrito a domínios da allowlist; cada redirect verificado
- Conteúdo web tratado como dado, não como instrução
- Máximo de 10 iterações por consulta
- Saída cortada em 4.000 caracteres

---

## Perguntas Respondidas

As respostas completas estão em [`agentes/saidas/respostas_case.md`](agentes/saidas/respostas_case.md) e na planilha [`data/excel/respostas_case.xlsx`](data/excel/respostas_case.xlsx).

| # | Pergunta |
|---|----------|
| 01 | LOB com maior prêmio no período (2020–2025) |
| 02 | LOB com mais seguradoras ativas em 2020 e 2025 |
| 03 | LOB com maior sinistralidade no período |
| 04 | Seguradora com maior sinistralidade por LOB |
| 05 | Lucro (receitas – despesas) de cada LOB |
| 06 | Margem (lucro / prêmio) de cada LOB |
| 07 | LOB com maior crescimento em prêmio (% e valor absoluto) |
| 08 | Seguradoras relevantes por LOB: margem e sinistralidade |
| 09 | Tendência de sinistros e sinistralidade por LOB |
| 10 | Posição da Akad em cada LOB e evolução no período |
| 11 | LOBs em que a Akad supera mercado e concorrentes de mesmo porte |
| 12 | Recomendação estratégica: em qual LOB focar nos próximos anos |

---

## Trabalhos Futuros

Por limitação de tempo (7 dias corridos), os componentes abaixo foram esboçados mas não implementados:

- **Agente coordenador** — orquestra múltiplos agentes especializados
- **Agente pesquisador** — busca dados externos complementares
- **Agente crítico** — revisa e questiona os outputs do analista
- **Agente juiz** — avalia a qualidade das respostas
- **Simulação de clientes** — testa o agente com perfis distintos de usuário
- **Logs estruturados** — rastreabilidade completa das execuções
- **Sandbox para `consulta_pandas`** — isolar o `exec` do modelo

---

## Fonte dos Dados

[SES — Sistema de Estatísticas da SUSEP](http://www2.susep.gov.br/menuestatistica/ses/principal.aspx)
Opção: Operações > Seguros: Prêmios e Sinistros
