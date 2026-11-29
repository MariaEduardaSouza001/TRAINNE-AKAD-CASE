# Pesquisador de mercado  _(incorporado ao analista)_

Para manter o código simples, a pesquisa de mercado **não virou um agente separado**: ela está
dentro do agente de insights em [`../analista/`](../analista/README.md).

| Plano original | Como ficou |
|---|---|
| `web_search` restrito a domínios confiáveis | O Groq não tem busca na web (os modelos `groq/compound` foram descontinuados em 21/09/2026). No lugar: ferramenta `ler_site` em [`../analista/web.py`](../analista/web.py), que só abre páginas da lista de fontes confiáveis (trava no código) |
| Lista de domínios confiáveis | `FONTES_CONFIAVEIS` em [`../analista/config.py`](../analista/config.py): governo, setor, resseguradores, Akad e concorrentes, com endereços conferidos em 29/11/2026 |
| Citar fonte e data | O agente cita a URL ou o arquivo de cada informação externa |
| Conteúdo externo como dado, não instrução | Texto das páginas vem marcado como "conteúdo externo"; o prompt proíbe seguir instruções vindas dele |
| Sites que bloqueiam robôs / PDFs | Você salva o trecho em [`../pesquisa/`](../pesquisa/README.md) e o agente lê com `ler_pesquisas` |
