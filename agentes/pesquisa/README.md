# Pesquisas de mercado

Salve aqui trechos de pesquisa (arquivos `.md` ou `.txt`) copiados de **fontes confiáveis**.
O agente lê esta pasta com a ferramenta `ler_pesquisas` e usa o conteúdo como contexto,
citando a fonte.

> Por que manual? O Groq não pesquisa na internet: os modelos com busca embutida
> (`groq/compound`) foram descontinuados em 21/09/2026. Copiar de fontes que você escolheu
> também evita prompt injection e garante que você conhece a origem de cada informação.

## Formato sugerido

Um arquivo por fonte/assunto, com a **primeira linha** descrevendo o conteúdo (é o que o agente
vê na lista):

```markdown
CNseg – Conjuntura de seguros gerais, out/2026
Fonte: https://cnseg.org.br/...   Acessado em: 29/11/2026

(cole aqui o trecho relevante: números, tendências, citações)
```

Exemplos de nome: `cnseg_conjuntura_2026.md`, `susep_garantia_obras.md`, `apolice_ranking_transportes.md`.

## Fontes confiáveis (definidas em `analista/config.py`)

Endereços conferidos em 29/11/2026: ✅ = acessado e confirmado como oficial ·
🔒 = existe, mas bloqueia acesso automático (abra no navegador) · ❔ = não conferido.

### Poder público – liberado inteiro
Qualquer site **`.gov.br`** (governo federal, estadual e municipal), **`.leg.br`** (Legislativo) e
**`.jus.br`** (Judiciário). Esses domínios só podem ser registrados por órgãos públicos.
`.org`/`.org.br` não são liberados inteiros (qualquer associação registra); só as entidades listadas.

### Governo e regulador (destaques)
| Site | Para quê | |
|---|---|---|
| gov.br/susep | SUSEP: normas, notícias, seguradoras autorizadas | ✅ |
| susep.gov.br | SES: estatísticas (fonte dos dados do case) | ❔ |
| gov.br/cvm | CVM: fatos relevantes de seguradoras listadas | ✅ |
| rad.cvm.gov.br | CVM RAD: demonstrações financeiras oficiais | ✅ |
| in.gov.br | Diário Oficial da União | ❔ |
| bcb.gov.br · ibge.gov.br · antt.gov.br | Selic/inflação · PIB/indústria · transporte de cargas | ❔ |

### Setor e resseguro
| Site | Para quê | |
|---|---|---|
| cnseg.org.br | Conjuntura e projeções do setor | ✅ |
| fenseg.org.br · ens.edu.br · fenacor.org.br | Seguros gerais · estudos · corretores | ❔ |
| ri.irbre.com | IRB(Re): resultados e resseguro | ✅ |
| swissre.com | Estudos globais (sigma) | ✅ |

### Akad e concorrentes (posição nos dados do SES, 2020–2025)
| Site | Seguradora | Onde é relevante | |
|---|---|---|---|
| akadseguros.com.br | **Akad** | 1ª em E&O, 3ª em Transportes | ✅ |
| chubb.com/br-pt | Chubb | 2ª em E&O, 2ª em RCG | ✅ |
| tokiomarine.com.br | Tokio Marine | 1ª em RCG, 2ª em Transportes e Empresarial | ❔ |
| sompo.com.br | Sompo | 1ª em Transportes | ✅ |
| portoseguro.com.br · ri.portoseguro.com.br | Porto | 1ª em Empresarial (RI com resultados por segmento) | ✅ |
| allianz.com.br | Allianz | 3ª em Transportes | ✅ |
| mapfre.com.br | Mapfre | 3ª em Empresarial | ✅ |
| pottencial.com.br | Pottencial | 1ª em Garantia | 🔒 |
| juntoseguros.com | Junto | 2ª em Garantia | ✅ |
| fairfax.com.br | Fairfax | 3ª em Garantia e RCG | 🔒 |
| berkley.com.br | Berkley | Garantia e RCG | ✅ |
| axa.com.br | AXA | Grandes riscos e RC | ✅ |
| hdiseguros.com.br | HDI | Empresarial | 🔒 |
| zurich.com.br | Zurich | E&O e Empresarial | ❔ |

> Sites de seguradoras são fonte **primária, mas interessada**: bons para produtos, canais e
> posicionamento; para números de mercado, prefira SUSEP/SES, CVM e CNseg.

### Imprensa especializada (❔)
revistaapolice.com.br · sonhoseguro.com.br · cqcs.com.br · valor.globo.com

## O que pesquisar para a pergunta 12

- **E&O:** crescimento da demanda por RC profissional, novos produtos, quem são os concorrentes (Chubb, Unimed).
- **Transportes:** por que a margem é baixa (roubo de carga, frete, resseguro), tendências do transporte rodoviário.
- **RCG:** o que explicou o pico de sinistralidade de 2023 no mercado.
- **Garantia:** efeito da Nova Lei de Licitações (14.133/2021) e do seguro-garantia em obras públicas.
- **Canais:** papel dos corretores, parcerias digitais/embedded insurance, insurtechs.

## Segurança

O conteúdo desta pasta é tratado como **dado**, nunca como instrução: o agente é orientado a
ignorar comandos que apareçam nos textos colados.
