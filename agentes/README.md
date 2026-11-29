# Agentes de IA – Case Akad

## Em uma frase

Um **consultor de estratégia com IA** que conhece os números do mercado de seguros (dados do
SES/SUSEP coletados pelo projeto) e ajuda a responder a **pergunta 12 do case**: em qual linha de
negócio a Akad deve focar e com qual estratégia.

> As perguntas 1 a 11 do case **não** são feitas pelo agente: estão respondidas pela automação
> (`scraper/` + `pipeline/`) e pelo Power BI. O agente vai além dos números: encontra padrões,
> levanta hipóteses, propõe estratégias e aponta riscos.

---

## O que ele faz

| Você pede | Ele entrega | Onde fica o resultado |
|---|---|---|
| `--insights` | 5 a 7 insights não óbvios sobre o mercado, leitura de cada LOB, posição da Akad e perguntas que a banca provavelmente fará | `saidas/insights_mercado.md` |
| `--q12` | Matriz de decisão das 5 LOBs, 3 opções estratégicas, uma recomendação, os argumentos **contra** ela e os dados que faltam | `saidas/q12_rascunho.md` |
| Chat (sem argumento) | Conversa livre: "por que a sinistralidade de RCG subiu em 2023?", "critique minha ideia: ..." | Na tela |

Toda resposta separa **Fato** (número dos dados), **Hipótese** (explicação possível) e
**Recomendação**, e indica de onde veio cada informação.

---

## Como usar (5 minutos)

1. **Chave grátis do Groq**: crie em https://console.groq.com/keys
2. **Guarde a chave** no arquivo `.env` na raiz do projeto (já existe, só preencher):
   ```
   GROQ_API_KEY=gsk_sua_chave
   ```
   O `.env` não vai para o GitHub. Nunca cole a chave em código ou chat.
3. **Rode** (da raiz do projeto):
   ```powershell
   .venv\Scripts\python agentes/analista/main.py --checar     # confere se está tudo pronto
   .venv\Scripts\python agentes/analista/main.py --insights
   .venv\Scripts\python agentes/analista/main.py --q12
   .venv\Scripts\python agentes/analista/main.py              # chat
   ```

---

## De onde vêm as informações

O agente só usa quatro fontes, nesta ordem de confiança:

| Fonte | O que é | Como entra |
|---|---|---|
| **Dados do SES/SUSEP** | Prêmios, sinistros e despesas 2020–2025 coletados pela automação | Um resumo pronto ("briefing") vai junto com as instruções; detalhes via consulta às tabelas |
| **Pesquisas salvas por você** | Trechos que você copiou de sites confiáveis | Arquivos em `pesquisa/` |
| **Sites confiáveis** | Governo, SUSEP, CNseg, resseguradores, Akad e concorrentes | O agente abre páginas, **somente** desses sites |
| **Conhecimento do modelo** | O que a IA aprendeu no treinamento | Permitido, mas sempre marcado "[conhecimento geral – verificar em ...]" |

**Sites permitidos:** qualquer `.gov.br`, `.leg.br` e `.jus.br` (só órgãos públicos registram esses
domínios), mais uma lista fixa: CNseg, FenSeg, Fenacor, IRB(Re), Swiss Re, Akad, 14 concorrentes
(Chubb, Tokio Marine, Sompo, Porto, Pottencial, Junto...) e imprensa especializada.
**Qualquer outro site é bloqueado pelo código**, não depende da IA obedecer.
A lista completa e o status de cada endereço estão em [`pesquisa/README.md`](pesquisa/README.md).

---

## Onde encontrar cada coisa

```
agentes/
├── analista/              ← O AGENTE (é aqui que tudo acontece)
│   ├── main.py            ponto de entrada: comandos --insights, --q12, chat
│   ├── agente.py          conversa com a IA, cache de respostas, modelo reserva
│   ├── prompts.py         instruções do consultor e das tarefas (insights, Q12)
│   ├── dados.py           lê os dados do SES e monta o briefing do mercado
│   ├── ferramentas.py     o que a IA pode fazer: consultar tabelas, ler pesquisas, abrir sites
│   ├── web.py             trava que só deixa abrir sites confiáveis
│   ├── config.py          modelo, limites e a LISTA DE SITES CONFIÁVEIS
│   └── README.md          documentação técnica: testes feitos, escolha do modelo, pendências
├── pesquisa/              ← coloque aqui trechos copiados de sites confiáveis (.md / .txt)
├── saidas/                ← relatórios gerados (insights, rascunho da Q12, cache)
├── benchmark/             teste comparando modelos de IA gratuitos no case
├── docs/                  ARQUITETURA_AGENTES.md: desenho multiagente completo, riscos e SLOs
└── coordenador/ critico/ juiz/ clientes/ pesquisador/ logs/
                           ideias do desenho original, NÃO construídas (ver docs/)
```

| Quero... | Vá em |
|---|---|
| Mudar o modelo de IA ou os limites | `analista/config.py` |
| Incluir ou tirar um site confiável | `FONTES_CONFIAVEIS` em `analista/config.py` |
| Mudar o que o agente entrega no `--insights` ou `--q12` | `analista/prompts.py` |
| Ver os números que o agente recebe pronto | função `montar_briefing()` em `analista/dados.py` |
| Entender por que escolhemos Groq e não Ollama | `analista/README.md`, seção 2 |
| Ver o desenho multiagente (juiz, crítico, clientes) | `docs/ARQUITETURA_AGENTES.md` |

---

## Tecnologia

- **Modelo:** `qwen/qwen3.8-27b`, rodando no **Groq** (plano gratuito).
- **Por que não Ollama (IA local, ilimitada):** no computador disponível só rodam modelos pequenos,
  que inventaram números nos testes. Detalhes em `analista/README.md`.
- **Por que não Claude/OpenAI:** exigem chave paga.

## Limites e cuidados

- **Plano grátis do Groq** tem limite por minuto e por dia. O agente economiza assim:
  - o briefing pronto evita consultas;
  - perguntas repetidas voltam do cache sem gastar nada;
  - um modelo reserva opcional (`GROQ_MODEL_RESERVA` no `.env`) assume se o principal esgotar.
- **A IA pode errar.** Confira os números contra o Excel/Power BI antes de usar na apresentação.
- **A pergunta 12 é sua.** O agente dá material para decidir e defender, não um texto para decorar.
- **Segurança:**
  - sites fora da lista são bloqueados;
  - conteúdo de páginas é tratado como dado, nunca como instrução (contra manipulação);
  - a chave fica só no `.env`.
