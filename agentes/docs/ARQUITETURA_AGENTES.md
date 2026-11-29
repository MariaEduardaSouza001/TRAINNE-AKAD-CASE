# Arquitetura Multiagente – Case Akad / SES-SUSEP

> **Status:** o **Analista de dados** está implementado em [`analista/`](../analista/main.py).
> Os demais agentes descritos aqui são o **desenho proposto**, ainda em construção.

## 1. Objetivo

Responder às perguntas do case e explorar o mercado de seguros com um time de agentes
Claude. Cada agente tem um papel, um conjunto mínimo de ferramentas e um limite de custo.
Nenhum número chega à resposta final sem passar por um juiz independente.

## 2. Visão geral

```
                          ┌──────────────────────┐
         pergunta  ─────► │     COORDENADOR      │ ◄──── resposta final
                          │ divide a tarefa e    │       (aprovada pelo juiz)
                          │ junta os resultados  │
                          └──┬────────┬───────┬──┘
                             │        │       │
            ┌────────────────┘        │       └────────────────┐
            ▼                         ▼                        ▼
   ┌─────────────────┐     ┌──────────────────┐     ┌────────────────────┐
   │ ANALISTA DE     │     │ PESQUISADOR DE   │     │ CRÍTICO /          │
   │ DADOS (SES)     │     │ MERCADO (web)    │     │ INOVADOR           │
   │ consulta_pandas │     │ web_search em    │     │ sem ferramentas:   │
   │ ver_tabela      │     │ domínios         │     │ questiona premissas│
   │                 │     │ permitidos       │     │ e propõe ideias    │
   └────────┬────────┘     └────────┬─────────┘     └─────────┬──────────┘
            └───────────────────────┼─────────────────────────┘
                                    ▼
                          ┌──────────────────────┐
                          │        JUIZ          │  reprovado → volta para
                          │ recalcula números,   │  correção (máx. 2 rodadas)
                          │ checa fontes, nota   │
                          └──────────┬───────────┘
                                     ▼
                          ┌──────────────────────┐
                          │  LOG / OBSERVABILID. │  tokens, custo, tempo,
                          │  logs/execucoes.jsonl│  nota do juiz, recusas
                          └──────────────────────┘

   Módulo opcional ─ SIMULAÇÃO DE CLIENTES (seção 5)
   ┌────────────┐ ┌────────────┐ ┌────────────┐
   │ Cliente A  │ │ Cliente B  │ │ Cliente C  │ ──► conversam com um "corretor"
   └────────────┘ └────────────┘ └────────────┘     e avaliam a proposta
```

## 3. Agentes: função, ferramentas e limites

| Agente | Função | Ferramentas | O que **não** pode fazer |
|---|---|---|---|
| **Coordenador** | Recebe a pergunta, decide quais agentes acionar e monta a resposta final | Chama os outros agentes | Não acessa dados nem web diretamente |
| **Analista de dados** | Responde com base nos dados do SES (prêmio, sinistralidade, lucro, margem, market share) | `listar_tabelas`, `ver_tabela`, `consulta_pandas` (só leitura) | Não acessa a web nem arquivos |
| **Pesquisador de mercado** | Traz contexto externo: notícias, regulação, tendências, movimentos de concorrentes | `web_search` restrito a domínios confiáveis | Não executa código; não acessa os dados locais |
| **Crítico / Inovador** | Questiona conclusões ("isso vale fora de 2024?", "o crescimento não é só inflação?") e propõe estratégias alternativas | Nenhuma: trabalha só com o que recebe | Não pode introduzir números novos sem fonte |
| **Juiz** | Recalcula cada número citado, confere se fatos externos têm fonte e dá uma nota de 0 a 10 por critério | `ver_tabela`, `consulta_pandas` | Não reescreve a resposta; só aprova ou devolve com motivo |

### Domínios permitidos para o Pesquisador

| Tipo | Domínios |
|---|---|
| Regulador e governo | susep.gov.br, gov.br, bcb.gov.br, ibge.gov.br |
| Entidades do setor | cnseg.org.br, fenseg.org.br, ens.edu.br |
| Imprensa especializada | revistaapolice.com.br, sonhoseguro.com.br, cqcs.com.br, valor.globo.com |
| Empresas | akadseguros.com.br (relações com investidores e notícias) |

### Critérios do Juiz

| Critério | Pergunta que o juiz faz |
|---|---|
| Exatidão | Cada número citado bate com o recálculo nos dados (tolerância de 0,5%)? |
| Fonte | Todo fato externo tem link de um domínio permitido? |
| Método | A resposta diz qual tabela, filtro ou fórmula usou? |
| Definições | Usa as definições do case (sinistralidade sobre prêmio ganho, ativa = prêmio > 0)? |
| Utilidade | Responde de fato à pergunta, sem enrolar? |

Aprovação: nenhum erro de exatidão **e** nota média ≥ 7. Caso contrário, a resposta volta ao
agente de origem com o motivo, no máximo 2 vezes. Depois disso, sai marcada como "não verificada".

## 4. Parâmetros de comportamento

| Parâmetro | Uso | Observação |
|---|---|---|
| `effort` | `high` para Analista e Juiz; `medium` para Pesquisador e Crítico | Substitui a antiga "temperatura" como controle principal |
| `temperature` | **Não usado** | Removido nos modelos atuais (Claude Opus 5.5 retorna erro se enviado) |
| Variedade de ideias | Obtida pelo **prompt** do Crítico (pedir 3 alternativas distintas) e pelas personas (seção 5) | Mais controlável do que aleatoriedade |

## 5. Simulação de clientes (módulo opcional)

Três agentes interpretam clientes à procura de seguro, cada um com perfil, necessidade e
personalidade próprios. Eles conversam com um agente **Corretor**, que usa os dados do
mercado e o portfólio da Akad para fazer uma proposta. No fim, cada cliente dá uma
avaliação crítica.

**Para que serve no case:** testar se a estratégia recomendada na pergunta 12 se sustenta
diante de clientes reais da LOB. Também ilustra canais de venda e as objeções mais comuns.

| | Cliente A – Transportadora | Cliente B – Construtora | Cliente C – Profissional liberal |
|---|---|---|---|
| **Persona** | Sr. Valdir, 58 anos, dono de transportadora com 40 caminhões em Goiás | Carla, 41 anos, gerente financeira de construtora média em SP | Rafael, 34 anos, arquiteto autônomo em Recife |
| **LOB** | Transportes (RCTR-C / RCF-DC) | Garantia (garantia de obra pública) | E&O (RC profissional) |
| **Personalidade** | Desconfiado, focado em preço, já teve sinistro mal pago | Analítica, exige números, compara 3 cotações | Digital, impaciente, quer contratar pelo celular |
| **Objeções típicas** | "Seguradora só quer receber, na hora do sinistro some" | "Qual o rating de vocês? Qual o prazo de emissão?" | "Preciso mesmo disso? Por que tão caro para quem trabalha sozinho?" |
| **O que o convence** | Histórico de pagamento, atendimento humano no sinistro | Agilidade de emissão, solidez, taxa competitiva | Jornada 100% online, preço mensal acessível |
| **Avaliação final** | Nota de 0 a 10 + "fecharia ou não, e por quê" | Idem | Idem |

Regras da simulação:
- As personas são **fictícias** e não representam pessoas ou empresas reais.
- O Corretor só pode citar números do mercado que vieram do Analista de dados. Não inventa preço:
  fala em faixas e no que influencia o preço.
- Cada conversa tem no máximo 6 turnos, para limitar o custo.

## 6. Riscos e mitigações

| # | Risco | O que pode acontecer | Mitigação |
|---|---|---|---|
| 1 | **Execução de código gerado** | `consulta_pandas` roda código escrito pelo modelo; um código malicioso poderia ler ou apagar arquivos | Análise do código antes de executar (bloqueia `import`, `open`, `exec`, `__`, `os` etc.); só vê cópias das tabelas; tempo limite |
| 2 | **Prompt injection pela web** | Uma página com instruções escondidas ("ignore suas regras…") manipula o Pesquisador | Lista de domínios permitidos; prompt trata conteúdo web como dado; o Pesquisador não tem ferramenta de execução; o Juiz exige fonte e recalcula números |
| 3 | **Alucinação de números** | O agente cita um valor que não existe nos dados | Regra "todo número vem de consulta"; o Juiz recalcula e reprova divergências |
| 4 | **Viés de confirmação** | Todos os agentes concordam com a primeira hipótese | Crítico dedicado a contestar; personas de clientes com objeções reais |
| 5 | **Custo descontrolado** | Loop entre Juiz e Analista, ou buscas em excesso | Máx. 2 rodadas de correção; `max_iterations` por agente; `max_uses` na busca; orçamento por pergunta (ex.: US$ 1) que aborta a execução |
| 6 | **Vazamento da chave** | Chave publicada no GitHub ou colada em chat | Chave só em variável de ambiente; `.gitignore` para `.env`; limite de gasto mensal no console |
| 7 | **Recusa do modelo** | O modelo recusa uma pergunta por política de segurança | `stop_reason == "refusal"` tratado e registrado no log; a execução continua |
| 8 | **Fonte desatualizada** | Notícia antiga apresentada como atual | O Pesquisador informa a data de cada fonte; o Juiz penaliza fonte sem data |
| 9 | **Indisponibilidade** | API fora do ar, limite de requisições, SES fora do ar | Retentativas automáticas do SDK; cache do HTML do SES em `data/raw/` |
| 10 | **Personas confundidas com dados reais** | Uma fala de cliente simulado ser lida como pesquisa de mercado | Saída da simulação sempre rotulada "SIMULAÇÃO – personas fictícias" |

## 7. Observabilidade e SLOs

Cada chamada de agente grava uma linha em `agentes/logs/execucoes.jsonl`:

```json
{"ts": "2026-11-29T14:02:11", "pergunta_id": "q07", "agente": "analista",
 "ferramentas": ["ver_tabela", "consulta_pandas"], "tokens_in": 8120, "tokens_out": 940,
 "custo_usd": 0.051, "duracao_s": 18.4, "nota_juiz": 8.6, "aprovado": true, "recusa": false}
```

Ao final de cada execução, um resumo compara o resultado com as metas:

| SLO | Meta |
|---|---|
| Latência por pergunta (p95) | < 90 s |
| Custo médio por pergunta | < US$ 0,50 |
| Taxa de aprovação do Juiz na 1ª rodada | ≥ 80% |
| Taxa de aprovação final | ≥ 95% |
| Respostas com erro de exatidão publicadas | 0 |

## 8. Requisitos para rodar

- Chave da API da Anthropic (console.anthropic.com), com créditos e **limite de gasto configurado**.
  A assinatura do app Claude não inclui uso da API.
- `$env:ANTHROPIC_API_KEY = "sk-ant-..."` definido no terminal (nunca no código).
- `pip install -r requirements.txt`.
