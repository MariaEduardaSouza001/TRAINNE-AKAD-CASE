# Case Akad – Mercado de Seguros SES/SUSEP

Automação que extrai do SES/SUSEP os dados de **2020 a 2025** para cinco linhas de negócio
(RCG, E&O, Empresarial, Transportes e Garantia), valida o resultado contra uma exportação
manual e gera um Excel com uma aba por pergunta do case.

## Estrutura do projeto
```
AKAD-CASE/
  scraper/
    ses_scraper.py      ← coleta os dados do SES (POST HTTP com httpx, sem browser)
  pipeline/
    transform.py        ← calcula métricas e gera o Excel final formatado
    validate.py         ← confere os totais contra o gabarito exportado do SES
  data/
    raw/{LOB}/{ano}.html  ← HTML bruto de cada consulta (cache e auditoria)
    clean/fato_ses.csv    ← tabela fato: 1 linha por seguradora × LOB × ano
    excel/fato_ses.xlsx   ← Excel final (abas analíticas, R$ e %)
  agentes/              ← agente de insights (detalhes em agentes/README.md)
    analista/           ← único agente que roda (Gemini)
    saidas/             ← insights_mercado.md, q12_rascunho.md
    pesquisa/           ← trechos que você cola de sites confiáveis
    docs/               ← arquitetura do que está implementado
  Exporta.xls           ← gabarito: exportação manual do SES (14 ramos, 2020–2025)
  scraper.log           ← log de execução da coleta
  requirements.txt
```

## Como funciona

```
SES (formulário ASP.NET) ──► ses_scraper.py ──► data/raw/*.html ──► fato_ses.csv
                                                                      │
                                     validate.py ◄── Exporta.xls      │
                                                                      ▼
                                                   transform.py ──► fato_ses.xlsx
```

1. **Coleta (`ses_scraper.py`)**
   - Para cada LOB e ano: faz um `GET` no formulário para obter `__VIEWSTATE` /
     `__EVENTVALIDATION` e um `POST` simulando o clique em "Processar".
   - Todos os ramos da LOB são enviados de uma vez (multi-select), com empresas = "Todas",
     período `AAAA01`–`AAAA12` e agrupamento por empresa.
   - **30 consultas** (5 LOBs × 6 anos), com pausas aleatórias e até 3 tentativas por consulta.
   - O HTML de cada resposta é salvo em `data/raw/` (pode ser reutilizado com `--skip-cached`).
   - A tabela `gvSaida` é lida com `pandas.read_html`, a linha "Totais" é descartada, o código
     SUSEP é mantido com 5 dígitos (ex.: `02798`) e os valores são convertidos para número.
2. **Validação (`validate.py`)** – soma as 5 colunas usadas no case e compara com a linha
   "Totais" do `Exporta.xls`. Resultado atual: **diferença de 0,0000% em todas as colunas**.
3. **Transformação (`transform.py`)** – agrega, calcula indicadores e gera o Excel final.

## Instalação

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Uso

```powershell
# 1. Coletar (≈ 5–10 min por causa das pausas entre consultas)
python scraper/ses_scraper.py
#    opções: --anos 2024 2025   --lobs RCG Garantia   --skip-cached   --apenas-excel

# 2. Validar contra o gabarito
python pipeline/validate.py --gabarito Exporta.xls --fato data/clean/fato_ses.csv

# 3. Gerar o Excel de 7 abas (se não rodou o scraper agora)
python pipeline/transform.py
```

> O scraper já chama o `transform.py` no final. `--apenas-excel` também gera as 7 abas.

## Agente analista – `agentes/analista/main.py`

Único agente implementado. Consultor de estratégia sobre os dados do SES (Gemini,
`gemini-3.1-flash-lite`). **Não** responde as perguntas 1–11 (já estão no Excel/Power BI).
Gera insights e o rascunho da pergunta 12.

Não há coordenador, pesquisador, crítico, juiz nem simulação de clientes. Esses nomes
aparecem só como pastas vazias; não têm código.

| Ferramenta | O que faz |
|---|---|
| `listar_tabelas` | Mostra as tabelas analíticas (as mesmas do Excel) |
| `ver_tabela` | Lê uma tabela com filtro por LOB/ano |
| `consulta_pandas` | Cálculo pandas para o que as tabelas prontas não cobrem |
| `ler_pesquisas` | Lê trechos que você salvou em `agentes/pesquisa/` |
| `ler_site` | Abre URL **somente** da lista de fontes confiáveis (`web.py`) |

```powershell
# Chave no .env da raiz:  GEMINI_API_KEY=...   (https://aistudio.google.com/apikey)
.\.venv\Scripts\python agentes/analista/main.py --checar
.\.venv\Scripts\python agentes/analista/main.py --insights   # → agentes/saidas/insights_mercado.md
.\.venv\Scripts\python agentes/analista/main.py --q12        # → agentes/saidas/q12_rascunho.md
.\.venv\Scripts\python agentes/analista/main.py -p "Qual a sinistralidade da Transportes em 2025?"
.\.venv\Scripts\python agentes/analista/main.py              # chat
```

Como usar, fontes e limites: [agentes/README.md](agentes/README.md).
O que o código faz (loop, segurança, bloqueios): [agentes/docs/ARQUITETURA_AGENTES.md](agentes/docs/ARQUITETURA_AGENTES.md).

> `consulta_pandas` executa código gerado pelo modelo na sua máquina. Uso local apenas.

As respostas escritas das perguntas 01–11 ficam em `data/excel/respostas_case.xlsx` (aba `Respostas`).

## Excel do Power BI – `data/excel/fato_ses.xlsx`

Valores monetários em **R$** e taxas em **%**, com cabeçalho fixo e filtro em todas as abas.

| Aba | Conteúdo | Pergunta |
|---|---|---|
| `Ramos` | LOB × códigos SUSEP (RCG 0351, E&O 0378, Empresarial 0118, Transportes 9 ramos, Garantia 0775/0776) | base |
| `Respostas` | Resposta escrita das perguntas 01–11 | 1–11 |
| `Fato` | Tabela completa coletada do SES | base |
| `Resumo` | KPIs por LOB × ano | base |
| `RCG`, `EO`, `Empresarial`, `Transportes`, `Garantia` | Fato filtrado por LOB | base |
| `Akad` | Linhas da Akad (código 02798) | base |
| `Akad_Mercado` | Akad × Mercado × Relevantes por LOB × ano | 10, 11 |
| `Ranking` | Seguradoras por market share em 2024 e 2025 | 8, 10 |
| `Periodo_LOB` | Prêmio, sinistralidade, lucro, margem e crescimento 2020→2025 por LOB | 1, 3, 5, 6, 7 |
| `Seguradoras_Ano` | Seguradoras ativas (prêmio ganho > 0) por LOB × ano | 2 |
| `Sinistralidade_Seg` | Ranking completo de sinistralidade por seguradora | 4 |
| `Q4_Destaque` | Pior sinistralidade de cada LOB, só share ≥ 1% | 4 |
| `Relevantes` | Seguradoras que somam 80% do prêmio de cada LOB × Mercado | 8 |
| `Serie_Anual` | Série anual de sinistro, sinistralidade, lucro e margem | 9 |
| `Akad_Posicao` | Market share, ranking e se a Akad está no top 80%, por LOB × ano | 10 |
| `Akad_Comparativo` | Akad × Mercado × Relevantes × Mesmo porte (período) | 11 |

## Definições e critérios

Apenas as colunas pedidas no case são usadas nos indicadores:
Prêmio Ganho, Sinistro Ocorrido, Despesa com Resseguro, Receita com Resseguro e Despesa Comercial.

| Indicador | Fórmula |
|---|---|
| Sinistralidade | Sinistro Ocorrido ÷ Prêmio Ganho (recalculada; a coluna do SES é ignorada) |
| Lucro | Prêmio Ganho + Receita c/ Resseguro − Sinistro Ocorrido − Despesa c/ Resseguro − Despesa Comercial |
| Margem | Lucro ÷ Prêmio Ganho |
| Market share | Prêmio Ganho da seguradora ÷ Prêmio Ganho da LOB |
| Crescimento | Prêmio Ganho 2025 ÷ Prêmio Ganho 2020 − 1 (e diferença absoluta em R$) |
| Relevantes | Maiores seguradoras que, somadas, atingem 80% do prêmio ganho da LOB |
| Mesmo porte (Akad) | Seguradoras com prêmio entre 0,5× e 2× o prêmio da Akad na LOB |

Observações:
- O lucro é um **resultado técnico simplificado** (definição do case): não inclui despesas
  administrativas, tributos nem resultado financeiro.
- Indicadores de grupos (LOB, Mercado, Relevantes) são calculados sobre as **somas**,
  não como média das taxas individuais.

## LOBs e ramos

| LOB | Ramos |
|---|---|
| RCG | 0351 |
| E&O | 0378 |
| Empresarial | 0118 |
| Transportes | 0654, 0655, 0644, 0621, 0632, 0622, 0652, 0656, 0645 |
| Garantia | 0775, 0776 |

## Campos mapeados no formulário SES

Página: `premiosesinistros.aspx?id=54` (Seguros: Prêmios e Sinistros → Operações).

| Campo | Nome no POST |
|---|---|
| Empresas | `ctl00$ContentPlaceHolder1$edEmpresas` (= `Todas`) |
| Ramos (multi-select) | `ctl00$ContentPlaceHolder1$edRamos` (código com 10 caracteres) |
| Período início / fim | `ctl00$ContentPlaceHolder1$edInicioPer` / `edFimPer` (`AAAAMM`) |
| Agrupamento | `ctl00$ContentPlaceHolder1$optAgrupamento` (= `EMP`) |
| Botão | `ctl00$ContentPlaceHolder1$btnProcessao` |
| Tabela de resultado | `gvSaida` |

## Pontos de atenção conhecidos
- **Q2 (seguradoras ativas):** a aba `Seguradoras_Ano` conta só quem tem Prêmio Ganho > 0.
- **Q4 (maior sinistralidade):** a aba `Q4_Destaque` usa market share ≥ 1%, senão
  o ranking é puxado por prêmio irrisório.
- O certificado do site da SUSEP não é validado (`verify=False`).
