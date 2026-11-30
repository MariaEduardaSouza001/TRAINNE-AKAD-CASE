# Agente de insights – o que já roda

Um consultor de estratégia com IA sobre os dados do SES/SUSEP (2020–2025, 5 LOBs).
Ajuda na **pergunta 12**: em qual LOB a Akad deve focar e com qual estratégia.

As perguntas 1–11 **não** passam pelo agente: estão no scraper, no Excel e no Power BI.

**O que roda:** só `analista/main.py` (Gemini). Coordenador, pesquisador, crítico, juiz e
simulação de clientes **não existem** — pastas vazias, sem comando.

---

## Comandos

Chave no `.env` da raiz: `GEMINI_API_KEY=...` (https://aistudio.google.com/apikey).
O `.env` não vai para o Git. Nunca cole a chave em código ou chat.

```powershell
cd "c:\Users\hpmns\OneDrive\Desktop\AKAD-CASE"

.\.venv\Scripts\python agentes/analista/main.py --checar
.\.venv\Scripts\python agentes/analista/main.py --insights --sem-cache
.\.venv\Scripts\python agentes/analista/main.py --q12 --sem-cache
.\.venv\Scripts\python agentes/analista/main.py -p "Qual a sinistralidade da Transportes em 2025?"
.\.venv\Scripts\python agentes/analista/main.py
```

| Comando | Entrega |
|---|---|
| `--checar` | Confere chave e modelo |
| `--insights` | Relatório → `saidas/insights_mercado.md` |
| `--q12` | Rascunho da Q12 → `saidas/q12_rascunho.md` |
| `-p "..."` | Uma pergunta no terminal |
| (sem argumento) | Chat. Digite `sair` para encerrar |
| `--sem-cache` | Gera de novo (sem isso, pergunta repetida volta do arquivo) |

Feche `insights_mercado.md` no Word/Cursor antes de `--insights`, senão dá erro de permissão.

---

## Como funciona

```
pergunta → briefing dos números (pandas, 0 tokens)
         → Gemini (gemini-3.1-flash-lite)
         → se precisar, chama ferramenta → Python executa → modelo lê o resultado
         → resposta: Fato / Hipótese / Recomendação
```

| Ferramenta | O que faz |
|---|---|
| `listar_tabelas` | Tabelas disponíveis (as mesmas abas do Excel) |
| `ver_tabela` | Filtro por LOB/ano |
| `consulta_pandas` | Cálculo extra (roda na sua máquina; uso local) |
| `ler_pesquisas` | Arquivos que você salvou em `pesquisa/` |
| `ler_site` | GET https só da lista em `analista/config.py` |

Internet: allowlist no **código** (`web.py`). Google, G1, Wikipedia e HTTP são recusados.
Não há buscador. Número da apresentação: conferir no Excel (dizer se é 2025 ou 2020–2025 somado).

---

## Pasta (só o que tem código)

```
agentes/
├── analista/          ← o agente
│   ├── main.py
│   ├── agente.py
│   ├── prompts.py
│   ├── dados.py
│   ├── ferramentas.py
│   ├── web.py
│   └── config.py
├── pesquisa/          ← cole aqui trechos de sites confiáveis
├── saidas/            ← relatórios gerados
├── benchmark/         ← comparação de modelos (script à parte)
└── docs/              ← arquitetura do que está implementado
```

Detalhe do loop, segurança e bloqueios: [docs/ARQUITETURA_AGENTES.md](docs/ARQUITETURA_AGENTES.md).
Relatório longo para a banca: [docs/RELATORIO_AGENTE.md](docs/RELATORIO_AGENTE.md).
