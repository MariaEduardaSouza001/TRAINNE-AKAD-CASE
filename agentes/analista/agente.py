"""
agente.py – O "motor" do agente de insights: conversa com o modelo no Groq.

Ciclo de cada pergunta (loop de ferramentas):
  1. envia a conversa (com o briefing do mercado no prompt) ao modelo
  2. se o modelo pedir ferramentas → executamos e devolvemos os resultados
  3. repete até o modelo responder em texto (ou atingir MAX_ITERACOES)

Economia de tokens (plano grátis):
  - briefing pronto no prompt → menos consultas
  - cache: pergunta repetida volta do arquivo, sem chamar o Groq
  - enxugar(): resume resultados antigos quando a conversa cresce
  - modelo reserva: assume quando o principal esgota o limite
"""

from __future__ import annotations

import hashlib
import json
import time

import openai
from openai import OpenAI

from config import (CACHE, GROQ_API_KEY, GROQ_URL, MAX_ITERACOES, MAX_RETENTATIVAS, MAX_TOKENS,
                    MODEL, MODEL_RESERVA, ORCAMENTO_CARACTERES, SAIDA_INSIGHTS, SAIDA_Q12,
                    TEMPERATURA)
from ferramentas import ESQUEMAS, FERRAMENTAS
from prompts import SISTEMA, TAREFA_INSIGHTS, TAREFA_Q12

# Cliente no formato OpenAI apontando para o Groq.
# max_retries: em erro 429 por minuto, o cliente espera e tenta de novo sozinho.
client = OpenAI(base_url=GROQ_URL, api_key=GROQ_API_KEY or "sem-chave",
                max_retries=MAX_RETENTATIVAS, timeout=120)

# Modelo em uso agora (muda para o reserva se o principal esgotar)
modelo_atual = MODEL


# ═══════════════════════════════════════════════════════════
# Cache de respostas
# ═══════════════════════════════════════════════════════════

def _chave_cache(pergunta: str) -> str:
    """Identificador da pergunta no cache (ignora maiúsculas e espaços extras)."""
    normal = " ".join(pergunta.lower().split())
    return hashlib.sha1(normal.encode("utf-8")).hexdigest()[:16]


def ler_cache(pergunta: str) -> str | None:
    """Devolve a resposta salva para esta pergunta, se existir."""
    if not CACHE.exists():
        return None
    return json.loads(CACHE.read_text(encoding="utf-8")).get(_chave_cache(pergunta), {}).get("resposta")


def gravar_cache(pergunta: str, resposta: str) -> None:
    """Salva a resposta no cache (com a pergunta original, para consulta humana)."""
    dados = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    dados[_chave_cache(pergunta)] = {"pergunta": pergunta, "resposta": resposta, "modelo": modelo_atual}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


# ═══════════════════════════════════════════════════════════
# Ferramentas e controle de tamanho
# ═══════════════════════════════════════════════════════════

def executar_ferramenta(nome: str, argumentos_json: str) -> str:
    """Executa a ferramenta pedida pelo modelo e devolve o resultado em texto.

    Nunca deixa uma exceção derrubar o agente: erros viram texto para o
    modelo ler e tentar de novo.
    """
    func = FERRAMENTAS.get(nome)
    if func is None:
        return f"Ferramenta '{nome}' não existe. Opções: {', '.join(FERRAMENTAS)}"
    try:
        argumentos = json.loads(argumentos_json or "{}")
    except json.JSONDecodeError:
        return "ERRO: argumentos não são um JSON válido."
    try:
        return func(**argumentos)
    except TypeError as exc:   # argumento com nome errado
        return f"ERRO nos argumentos de {nome}: {exc}"


def _tamanho(mensagens: list) -> int:
    """Tamanho aproximado da conversa em caracteres (conteúdo + argumentos de ferramentas)."""
    total = 0
    for m in mensagens:
        total += len(str(m.get("content") or ""))
        for c in m.get("tool_calls") or []:
            total += len(c["function"]["arguments"] or "")
    return total


def enxugar(mensagens: list, orcamento: int = ORCAMENTO_CARACTERES, manter: int = 2) -> None:
    """Reduz a conversa para caber no limite de tokens do plano grátis.

    Troca o conteúdo dos resultados de ferramenta mais ANTIGOS por um aviso curto,
    mantendo inteiros os `manter` mais recentes. Altera a lista no lugar.
    """
    resultados = [m for m in mensagens if m.get("role") == "tool"]
    for m in resultados[:-manter] if manter else resultados:
        if _tamanho(mensagens) <= orcamento:
            return
        if not m["content"].startswith("(resultado omitido"):
            m["content"] = "(resultado omitido para economizar tokens – consulte de novo se precisar)"


# ═══════════════════════════════════════════════════════════
# Chamada ao modelo
# ═══════════════════════════════════════════════════════════

def _trocar_para_reserva(verbose: bool) -> bool:
    """Passa a usar o modelo reserva. Devolve False se não houver reserva disponível."""
    global modelo_atual
    if not MODEL_RESERVA or modelo_atual == MODEL_RESERVA:
        return False
    if verbose:
        print(f"   🔁 limite de '{modelo_atual}' esgotado – trocando para o reserva '{MODEL_RESERVA}'")
    modelo_atual = MODEL_RESERVA
    return True


def _chamar_modelo(mensagens: list, com_ferramentas: bool = True):
    """Faz uma chamada ao Groq e devolve a mensagem do modelo."""
    extra = {"tools": ESQUEMAS, "tool_choice": "auto"} if com_ferramentas else {}
    resp = client.chat.completions.create(
        model=modelo_atual,
        messages=mensagens,
        temperature=TEMPERATURA,
        max_tokens=MAX_TOKENS,
        **extra,
    )
    return resp.choices[0].message


def perguntar(historico: list, pergunta: str, verbose: bool = True, usar_cache: bool = True) -> str:
    """Faz uma pergunta ao agente e devolve o texto da resposta final.

    historico:  mensagens anteriores (perguntas de acompanhamento). É atualizado.
    verbose:    mostra no terminal as ferramentas chamadas.
    usar_cache: se a mesma pergunta já foi feita, devolve a resposta salva (0 tokens).
    """
    # Cache só vale para perguntas "soltas" (sem conversa anterior que mude o contexto)
    if usar_cache and not historico:
        salvo = ler_cache(pergunta)
        if salvo:
            if verbose:
                print("   💾 resposta do cache (0 tokens). Use --sem-cache para gerar de novo.")
            historico += [{"role": "user", "content": pergunta}, {"role": "assistant", "content": salvo}]
            return salvo

    sem_contexto = not historico
    historico.append({"role": "user", "content": pergunta})
    mensagens = [{"role": "system", "content": SISTEMA}, *historico]

    texto = None
    for _ in range(MAX_ITERACOES):
        enxugar(mensagens)
        try:
            msg = _chamar_modelo(mensagens)
        except openai.RateLimitError:
            # 429 que persistiu após as retentativas = limite diário. Tenta o reserva.
            if _trocar_para_reserva(verbose):
                continue
            raise
        except openai.APIStatusError as exc:
            if exc.status_code == 413:   # chamada maior que o limite de tokens/minuto
                if verbose:
                    print("   ⚠ conversa grande demais para o plano grátis – enxugando e tentando de novo")
                enxugar(mensagens, orcamento=ORCAMENTO_CARACTERES // 2, manter=0)
                time.sleep(15)
                continue
            # 400 "tool_use_failed" = chamada de ferramenta malformada
            if exc.status_code != 400 or "tool_use_failed" not in str(exc):
                raise
            if verbose:
                print("   ⚠ chamada de ferramenta malformada – pedindo para refazer")
            mensagens.append({"role": "user", "content":
                              "Sua última chamada de ferramenta veio malformada. "
                              "Chame de novo com argumentos JSON válidos."})
            continue

        # Sem pedido de ferramenta → é a resposta final
        if not msg.tool_calls:
            texto = (msg.content or "").strip()
            break

        # Registra o pedido do modelo e executa cada ferramenta
        mensagens.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [{"id": c.id, "type": "function",
                            "function": {"name": c.function.name, "arguments": c.function.arguments}}
                           for c in msg.tool_calls],
        })
        for chamada in msg.tool_calls:
            nome, args = chamada.function.name, chamada.function.arguments
            if verbose:
                try:
                    a = json.loads(args or "{}")
                    resumo = a.get("codigo") or a.get("nome") or ""
                except json.JSONDecodeError:
                    resumo = args
                print(f"   🔧 {nome} {str(resumo)[:90]}")
            mensagens.append({"role": "tool", "tool_call_id": chamada.id,
                              "content": executar_ferramenta(nome, args)})

    # Estourou o limite de iterações: pede uma resposta com o que já tem (sem ferramentas)
    if texto is None:
        mensagens.append({"role": "user",
                          "content": "Limite de consultas atingido. Responda agora com o que já levantou."})
        enxugar(mensagens)
        texto = (_chamar_modelo(mensagens, com_ferramentas=False).content or "").strip()

    historico.append({"role": "assistant", "content": texto or "(sem resposta)"})
    if sem_contexto and texto:
        gravar_cache(pergunta, texto)
    return texto


# ═══════════════════════════════════════════════════════════
# Modos de uso
# ═══════════════════════════════════════════════════════════

def _salvar(caminho, titulo: str, texto: str) -> None:
    """Salva um relatório em Markdown com cabeçalho de origem."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(
        f"# {titulo}\n\n_Gerado pelo agente `agentes/analista/` com `{modelo_atual}` (Groq), "
        f"a partir dos dados do SES/SUSEP. Confira números e itens marcados "
        f"\"[conhecimento geral – verificar]\" antes de usar._\n\n{texto}\n",
        encoding="utf-8")
    print(f"\n✅ Salvo em {caminho}")


def gerar_insights(usar_cache: bool = True) -> None:
    """Gera o relatório de insights de mercado (agentes/saidas/insights_mercado.md)."""
    print("Gerando insights de mercado...")
    texto = perguntar([], TAREFA_INSIGHTS, usar_cache=usar_cache)
    _salvar(SAIDA_INSIGHTS, "Insights de Mercado – Case Akad", texto)


def gerar_q12(usar_cache: bool = True) -> None:
    """Gera o rascunho estratégico da pergunta 12 (agentes/saidas/q12_rascunho.md)."""
    print("Montando o rascunho da pergunta 12...")
    texto = perguntar([], TAREFA_Q12, usar_cache=usar_cache)
    _salvar(SAIDA_Q12, "Pergunta 12 – Rascunho Estratégico", texto)


def chat(usar_cache: bool = True) -> None:
    """Conversa no terminal para explorar o mercado e testar ideias. 'sair' encerra."""
    historico: list = []
    print(f"Consultor de mercado ({modelo_atual} via Groq) – pergunte ou teste uma ideia (ou 'sair').")
    print("Ex.: 'Por que a sinistralidade de RCG explodiu em 2023?' | "
          "'Faz sentido a Akad focar em Transportes?' | 'Critique minha ideia: ...'")
    while True:
        try:
            q = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in {"sair", "exit", "quit", ""}:
            break
        print("\nConsultor:\n" + perguntar(historico, q, usar_cache=usar_cache))
        # Guarda só as 3 últimas trocas (pergunta + resposta) para não estourar o limite
        del historico[:-6]
