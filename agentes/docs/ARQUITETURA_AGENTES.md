# Arquitetura do agente – o que está implementado

Este arquivo descreve **só o que roda hoje**. Não há time multiagente, juiz nem
simulação de clientes.

**Implementado:** `agentes/analista/` (Gemini `gemini-3.1-flash-lite`).
**Não implementado:** coordenador, pesquisador, crítico, juiz, clientes, logs de execução.

Como usar: [../README.md](../README.md). Relatório para a banca: [RELATORIO_AGENTE.md](RELATORIO_AGENTE.md).

---

## 1. Papel

Consultor de estratégia sobre a base SES/SUSEP (2020–2025, 5 LOBs, Akad = 02798).
Gera insights e o rascunho da pergunta 12. As perguntas 1–11 vêm do pipeline + Power BI.

```
você  →  main.py (--checar / --insights / --q12 / -p / chat)
            →  agente.perguntar()
                  →  Gemini + ferramentas
                  →  dados.py (mesmas fórmulas do Excel)
                  →  web.py (allowlist) ou pesquisa/ (arquivos seus)
```

## 2. Arquivos

| Arquivo | Função |
|---|---|
| `main.py` | Argumentos e checagem da chave |
| `agente.py` | Loop, cache, `enxugar()`, grava os `.md` |
| `dados.py` | CSV → tabelas do `pipeline/transform.py` + briefing |
| `ferramentas.py` | Cinco funções + JSON Schema para o modelo |
| `web.py` | Recusa URL fora da lista **antes** do GET |
| `prompts.py` | Papel, regras, tarefas `--insights` e `--q12` |
| `config.py` | Modelo, limites, `FONTES_CONFIAVEIS`, `.env` |

## 3. Loop

1. Cache: pergunta igual devolve resposta salva (`saidas/cache_respostas.json`).
2. System prompt = regras + briefing (números já calculados em pandas).
3. Até 10 iterações: o modelo pede ferramenta ou responde em texto.
4. Python executa a ferramenta e devolve o texto.
5. Se estourar o limite, pede resposta com o que já tem, sem ferramenta.

Resposta no formato **Fato / Hipótese / Recomendação**. Conhecimento fora da base
vai marcado `[conhecimento geral – verificar]`.

## 4. Segurança e bloqueios (os que existem no código)

| Controle | Onde |
|---|---|
| Chave só no `.env` (gitignorado) | `config.py` |
| Só https; domínio na allowlist; cada redirect rechecado | `web.py` |
| Fora da lista → `RECUSADO` (nosso). Site 403 → `BLOQUEADO` (deles) | `web.py` |
| Conteúdo web marcado como dado, não instrução | `web.py`, `prompts.py` |
| Tabelas em cópia; saída cortada em 4.000 caracteres | `ferramentas.py` |
| Máx. 10 iterações; chat guarda 3 trocas; `enxugar()` no 413 | `agente.py` |

Risco aberto: `consulta_pandas` faz `exec` do código do modelo. Uso **local** neste projeto.
Ainda não há sandbox (`import`/`os`/`open` não estão bloqueados).

Não há buscador. URL tem de ser da lista ou o trecho vai em `agentes/pesquisa/`.

## 5. Modelo e cota

- Padrão: `gemini-3.1-flash-lite` (o `gemini-2.5-flash` foi desativado para contas novas).
- Endpoint OpenAI-compatible do Google.
- 429 → retenta; se persistir, tenta `GEMINI_MODEL_RESERVA` (opcional no `.env`).
- Sem `GEMINI_API_KEY`, o `main.py` para.

Confira no Excel todo número que for para o slide. Diga o período (2025 vs 2020–2025 somado).
A Q12 final é do candidato, não do agente.
