# Respostas do Case – Akad / SES-SUSEP

_Geradas pelo agente `agentes/analista/` com o modelo `qwen/qwen3.8-27b` (Groq). Confira os números contra o Excel antes de usar._


## 01. Qual a LOB com maior prêmio no período inteiro (2020 a 2025)?

**Resposta: Transportes**

**Método:** tabela `periodo_lob` (período 2020–2025, todas as LOBs).

**Fato dos dados:**
- **Transportes: R$ 29,34 bi** de prêmio ganho no período — a maior entre as cinco LOBs.
- Em seguida: Empresarial (R$ 20,90 bi), Garantia (R$ 20,00 bi), RCG (R$ 9,13 bi) e EO (R$ 3,78 bi).

**Interpretação:** Transportes lidera o prêmio acumulado em 2020–2025, com folga sobre a segunda colocada (Empresarial), diferença de ~R$ 8,4 bi. Também é a LOB que mais cresceu em valor absoluto no período (crescimento absoluto de R$ 2,48 bi, de R$ 3,33 bi em 2020 para R$ 5,81 bi em 2025, +74,4%).


## 02. Qual a LOB com mais seguradoras ativas em 2020? E em 2025?

**Método:** contei seguradoras ativas (Prêmio Ganho > 0) por LOB e ano, via `consulta_pandas` sobre a tabela `fato`.

| LOB | 2020 | 2025 |
|---|---|---|
| **Empresarial** | **47** | **51** |
| RCG | 45 | 47 |
| Garantia | 36 | 46 |
| EO | 27 | 31 |
| Transportes | 25 | 25 |

**Resposta:**
- **2020:** a LOB com mais seguradoras ativas foi **Empresarial, com 47** (seguida de RCG, 45).
- **2025:** continua sendo **Empresarial, agora com 51** (seguida de RCG, 47).

**Interpretação:** Empresarial lidera em número de participantes nos dois anos e ainda ampliou a base (47 → 51), enquanto Garantia é a que mais cresceu em participação (36 → 46). Transportes é a LOB mais concentrada, com apenas 25 seguradoras ativas em ambos os anos.


## 03. Qual a LOB com maior sinistralidade no período inteiro?

**Método:** tabela `periodo_lob` (soma 2020–2025 por LOB), sinistralidade = Sinistro Ocorrido ÷ Prêmio Ganho.

**Resposta:** a LOB com maior sinistralidade no período inteiro é a **RCG, com 52,7%** (R$ 4,81 bi de sinistro ocorrido sobre R$ 9,13 bi de prêmio ganho).

Ranking completo:
1. **RCG — 52,7%**
2. Transportes — 52,6%
3. Empresarial — 49,3%
4. EO — 39,5%
5. Garantia — 19,6%

**Nota:** RCG e Transportes estão praticamente empatadas (52,7% vs. 52,6%, diferença de 0,1 p.p.). A RCG fica na frente por uma margem mínima.


## 04. Qual a seguradora com maior sinistralidade no período em cada LOB?

**Método:**
Utilizei a tabela `sinistralidade_seg`, que já contém a sinistralidade calculada sobre somas (Sinistro Ocorrido ÷ Prêmio Ganho) para o período 2020–2025.
Filtrei apenas seguradoras com **market share ≥ 1%** na LOB (corte de materialidade para evitar distorções por prêmios irrisórios).
Identifiquei a seguradora com a maior sinistralidade em cada LOB.

**Resultado (Maior Sinistralidade por LOB, 2020–2025):**

| LOB | Seguradora | Sinistralidade | Prêmio Ganho | Market Share |
| :--- | :--- | :--- | :--- | :--- |
| **RCG** | Generali Brasil Seguros S.A. | **267,3%** | R$ 110,41 mi | 1,2% |
| **Garantia** | BTG Pactual Seguros S.A. | **138,4%** | R$ 387,82 mi | 1,9% |
| **Empresarial** | HDI Seguros S.A. | **74,3%** | R$ 887,69 mi | 4,2% |
| **Transportes** | Starr International Brasil Seguradora S.A. | **72,0%** | R$ 784,75 mi | 2,7% |
| **EO** | Allianz Seguros S.A. | **66,0%** | R$ 90,17 mi | 2,4% |

**Observações:**
*   **RCG:** A Generali apresenta uma sinistralidade extremamente elevada (267,3%), indicando que os sinistros pagos foram mais que o dobro do prêmio ganho no período.
*   **Garantia:** A BTG Pactual também opera com sinistralidade acima de 100% (138,4%), o que é comum em ramos de garantia com eventos de grande magnitude ou portfólios específicos.
*   **Empresarial, Transportes e EO:** As maiores sinistralidades estão na faixa de 66% a 74%, o que é considerado elevado, mas dentro de faixas mais típicas para ramos de responsabilidade civil e transportes, dependendo da composição do portfólio.
*   **Corte aplicado:** Market share ≥ 1%. Sem esse corte, seguradoras com prêmios muito baixos poderiam apresentar sinistralidades extremas (ex.: 1 sinistro grande em um prêmio pequeno), o que não refletiria a realidade do mercado.


## 05. Quanto foi o lucro (receitas – despesas) de cada LOB?

## Q5 — Lucro por LOB (2020–2025)

**Método:** tabela `periodo_lob`, coluna `lucro`. Lucro = Prêmio Ganho + Receita c/ Resseguro − Sinistro Ocorrido − Despesa c/ Resseguro − Despesa Comercial (resultado técnico simplificado).

| LOB | Lucro | Margem |
|---|---|---|
| Garantia | R$ 5,34 bi | 26,7% |
| Transportes | R$ 4,46 bi | 15,2% |
| Empresarial | R$ 4,24 bi | 20,3% |
| RCG | R$ 2,08 bi | 22,8% |
| EO (E&O) | R$ 1,11 bi | 29,4% |

**Total do mercado (soma das 5 LOBs): R$ 17,23 bi.**

### Leitura (interpretação)
- **Garantia** é a LOB mais lucrativa em valor absoluto (R$ 5,34 bi), puxada por uma sinistralidade muito baixa (19,6%) — o prêmio é grande e o custo de sinistro pequeno.
- **EO** tem a **maior margem** (29,4%), mas o menor lucro em valor (R$ 1,11 bi), porque o prêmio é o menor do mercado (R$ 3,78 bi).
- **Transportes** é a LOB de maior prêmio (R$ 29,34 bi), mas a **menor margem** (15,2%) — sinistralidade alta (52,6%) e despesas de resseguro pesadas (R$ 7,03 bi) comprimem o resultado.
- **Empresarial** e **RCG** ficam no meio: margens de 20,3% e 22,8%, respectivamente.

> Nota: os valores são o resultado técnico simplificado (não incluem, por exemplo, resultado financeiro/financeiro de investimentos).


## 06. Quanto foi a margem (lucro/prêmio) de cada LOB?

## Margem por LOB (2020–2025)

**Método:** tabela `periodo_lob` (soma do período 2020–2025). Margem = Lucro ÷ Prêmio Ganho, onde Lucro = Prêmio Ganho + Receita c/ Resseguro − Sinistro Ocorrido − Despesa c/ Resseguro − Despesa Comercial.

| LOB | Prêmio Ganho | Lucro | **Margem** |
|---|---|---|---|
| Garantia | R$ 20,00 bi | R$ 5,34 bi | **26,7%** |
| EO (E&O) | R$ 3,78 bi | R$ 1,11 bi | **29,4%** |
| RCG | R$ 9,13 bi | R$ 2,08 bi | **22,8%** |
| Empresarial | R$ 20,90 bi | R$ 4,24 bi | **20,3%** |
| Transportes | R$ 29,34 bi | R$ 4,46 bi | **15,2%** |

### Leitura (interpretação)
- **EO e Garantia** têm as maiores margens (29,4% e 26,7%), puxadas por sinistralidades baixas (39,5% e 19,6%).
- **RCG e Empresarial** ficam no meio (22,8% e 20,3%), com sinistralidades próximas (~50%).
- **Transportes** tem a menor margem (15,2%) apesar de ser a LOB de maior prêmio (R$ 29,34 bi) — sinistralidade de 52,6% e despesas de resseguro elevadas (R$ 7,03 bi) comprimem o resultado.

Nota: margem aqui é o resultado técnico simplificado (sem impostos, sem resultado financeiro), calculado sobre somas do período, não média anual.


## 07. Qual LOB teve o maior crescimento em prêmio no período, em porcentagem e em valor absoluto?

**Método:** tabela `periodo_lob`, colunas `crescimento` (variação % do prêmio ganho 2020→2025) e `crescimento_abs` (diferença em R$).

## Resposta

**Em porcentagem: EO (E&O)** — crescimento de **108,7%** no prêmio ganho (de R$ 425,87 mi em 2020 para R$ 888,66 mi em 2025).

**Em valor absoluto: Transportes** — crescimento de **R$ 2,48 bi** (de R$ 3,33 bi em 2020 para R$ 5,81 bi em 2025).

### Comparativo completo (2020 → 2025)

| LOB | Prêmio 2020 | Prêmio 2025 | Cresc. abs | Cresc. % |
|---|---|---|---|---|
| **EO** | R$ 425,87 mi | R$ 888,66 mi | R$ 462,79 mi | **108,7%** |
| RCG | R$ 998,95 mi | R$ 1,92 bi | R$ 924,54 mi | 92,5% |
| Empresarial | R$ 2,58 bi | R$ 4,63 bi | R$ 2,05 bi | 79,6% |
| Transportes | R$ 3,33 bi | R$ 5,81 bi | **R$ 2,48 bi** | 74,4% |
| Garantia | R$ 2,56 bi | R$ 4,29 bi | R$ 1,74 bi | 67,9% |

### Interpretação
As duas métricas apontam para LOBs diferentes, o que é esperado:
- **EO** parte de uma base pequena (R$ 425,87 mi), então o dobro do prêmio (108,7%) representa um ganho absoluto modesto (R$ 462,79 mi). É o LOB de maior *velocidade* de crescimento.
- **Transportes** parte de uma base grande (R$ 3,33 bi), então mesmo com crescimento percentual menor (74,4%) entrega o maior ganho em R$ (R$ 2,48 bi). É o LOB de maior *impacto* em valor.

Se o objetivo do case for identificar onde o mercado está se expandindo mais rápido, a resposta é **EO**; se for onde há mais prêmio novo em jogo, a resposta é **Transportes**.


## 08. Quais são as seguradoras realmente relevantes de cada LOB? Como se comportam a margem e a sinistralidade delas em relação ao mercado inteiro?

# Q8 – Seguradoras relevantes por LOB e comparação com o mercado

**Método:** Tabela `relevantes` (grupo "Relevante" = seguradoras que somam ~80% do prêmio ganho da LOB; grupo "Mercado" = total da LOB). Sinistralidade e margem das relevantes foram recalculadas sobre as somas (nunca média de taxas). Período 2020–2025.

## 1. Quem são as relevantes (nº de players e participação)

| LOB | Nº relevantes | Prêmio relevantes | Prêmio mercado | Share relevantes |
|---|---|---|---|---|
| RCG | 14 | R$ 7,44 bi | R$ 9,13 bi | 81,5% |
| EO | 11 | R$ 3,08 bi | R$ 3,78 bi | 81,5% |
| Empresarial | 13 | R$ 16,99 bi | R$ 20,90 bi | 81,3% |
| Transportes | 11 | R$ 23,86 bi | R$ 29,34 bi | 81,3% |
| Garantia | 13 | R$ 16,17 bi | R$ 20,00 bi | 80,9% |

Em todas as LOBs o grupo relevante concentra ~81% do prêmio — mercado concentrado, mas com cauda relevante de players menores.

## 2. Sinistralidade e margem: relevantes vs. mercado

| LOB | Sinistralidade relevantes | Sinistralidade mercado | Margem relevantes | Margem mercado |
|---|---|---|---|---|
| RCG | 52,6% | 52,7% | 22,2% | 22,8% |
| EO | 39,7% | 39,5% | 30,8% | 29,4% |
| Empresarial | 47,5% | 49,3% | 22,4% | 20,3% |
| Transportes | 51,8% | 52,6% | 16,2% | 15,2% |
| Garantia | 13,5% | 19,6% | 28,5% | 26,7% |

**Leitura (fato dos dados):**
- **Empresarial e Transportes:** as relevantes têm sinistralidade *menor* que o mercado (47,5% vs 49,3%; 51,8% vs 52,6%) e margem *maior* (22,4% vs 20,3%; 16,2% vs 15,2%). O "resto" do mercado (players pequenos) puxa a sinistralidade para cima e a margem para baixo.
- **Garantia:** diferença mais forte — relevantes com sinistralidade 13,5% vs 19,6% do mercado e margem 28,5% vs 26,7%. A cauda de players pequenos tem sinistralidade muito alta, diluindo o resultado do mercado.
- **EO e RCG:** praticamente idênticas entre relevantes e mercado (diferenças de 0,2–0,6 p.p.), indicando que a cauda de players pequenos tem perfil técnico similar ao das grandes.

## 3. Destaques por LOB (dados das relevantes)

**EO (11 relevantes):** Akad é a maior (R$ 610,7 mi, share 16,2%), com sinistralidade 40,1% e margem 37,5% — acima da média das relevantes (39,7% / 30,8%). Destaque positivo: Zurich Minas (sinistralidade 16,5%, margem 28,9%) e Porto (23,7% / 35,2%). Destaque negativo: Chubb (62,4% / 17,9%).

**Empresarial (13 relevantes):** Porto domina (R$ 4,80 bi, share 23,0%) com sinistralidade 37,1% e margem 34,0%. Itau (26,3% / 52,0%) e Caixa (39,4% / 40,5%) têm as melhores margens. Piores: HDI (74,3% / 2,5%) e Tokio Marine (63,3% / 5,7%).

**Garantia (13 relevantes):** Potencial (R$ 3,48 bi, share 17,4%) e Junto (R$ 2,66 bi, 13,3%) lideram. TOO tem sinistralidade quase nula (1,1%) mas margem baixa (0,6%); Fator (48,0%) e Berkley (55,2%) têm as piores sinistralidades do grupo.

**RCG e Transportes:** não detalhei empresa a empresa (limite de consultas), mas o agregado mostra que as relevantes performam levemente melhor que o mercado nas duas LOBs.

## 4. Interpretação (não é dado, é leitura)

- A concentração em ~81% do prêmio significa que **a estratégia de pricing e underwriting das grandes define o resultado técnico da LOB**. Em Empresarial, Transportes e Garantia, as relevantes são sistematicamente mais eficientes que a cauda de players pequenos — o que sugere vantagem de escala em resseguro, dados e capacidade de seleção.
- Em **EO e RCG**, a cauda de players pequenos tem perfil técnico parecido com o das grandes, o que indica que nesses ramos a diferenciação não vem tanto de escala, mas de nicho/especialização.
- Para a **Akad**, o dado mais relevante é que em **EO ela já é a maior relevante** e com margem (37,5%) acima da média do grupo (30,8%) — posição de liderança técnica, não só de volume.


## 09. Como é a tendência de sinistros e sinistralidade de cada LOB? Qual você considera mais saudável/atrativa?

_(ainda não respondida)_


## 10. Em quais LOBs a Akad é relevante? Como se comportou a posição dela no período? O que pode explicar as mudanças?

_(ainda não respondida)_


## 11. Considerando margem e sinistralidade, em quais LOBs a Akad é melhor que o mercado? E em relação a outras seguradoras do mesmo porte? E em relação às seguradoras relevantes?

_(ainda não respondida)_


## 12. Na sua opinião, em qual LOB a Akad deveria focar nos próximos anos? Qual deve ser a estratégia (considere aspectos como crescimento, lucratividade, canais de venda, infraestrutura e outros que julgar importantes)?

_(ainda não respondida)_
