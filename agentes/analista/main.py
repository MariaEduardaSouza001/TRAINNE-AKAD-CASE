"""
main.py – Ponto de entrada do agente de insights de mercado (Groq, plano gratuito).

Papel do agente: trazer insights do mercado e ajudar a construir e questionar a
estratégia da pergunta 12. (As perguntas 1–11 já estão na automação + Power BI.)

Antes de rodar: coloque sua chave grátis (https://console.groq.com/keys) no
arquivo .env da raiz:   GROQ_API_KEY=gsk_...

Uso (da raiz do projeto):
  python agentes/analista/main.py --checar        # testa chave e modelo
  python agentes/analista/main.py --insights      # relatório → agentes/saidas/insights_mercado.md
  python agentes/analista/main.py --q12           # rascunho da Q12 → agentes/saidas/q12_rascunho.md
  python agentes/analista/main.py                 # chat: explore o mercado e teste ideias
  python agentes/analista/main.py -p "pergunta"   # uma pergunta só
  --sem-cache                                     # gera de novo mesmo se já houver resposta salva

Estrutura do pacote:
  config.py       caminhos e parâmetros (modelo, temperatura, limites)
  dados.py        carrega os dados e monta as tabelas
  ferramentas.py  ferramentas que o agente pode chamar + descrição delas para o modelo
  prompts.py      papel do agente, briefing e as tarefas (insights, Q12)
  agente.py       loop com o modelo, cache e modelo reserva (perguntar, gerar_insights, gerar_q12, chat)
  main.py         este arquivo: lê os argumentos e escolhe o modo
"""

from __future__ import annotations

import argparse
import sys

import openai

from config import GROQ_API_KEY, MODEL, MODEL_RESERVA


def checar_groq() -> bool:
    """Verifica se a chave existe, se é válida e se o modelo configurado está disponível.

    Mostra o que fazer em cada caso de falha. Devolve True se está tudo pronto.
    """
    if not GROQ_API_KEY:
        print("❌ GROQ_API_KEY não definida.")
        print('   Crie em https://console.groq.com/keys e coloque no arquivo .env na raiz do projeto:')
        print('       GROQ_API_KEY=gsk_...')
        print('   (copie o .env.exemplo para .env) – ou, só nesta janela:  $env:GROQ_API_KEY = "gsk_..."')
        return False

    from agente import client   # importa aqui para não carregar dados à toa
    try:
        modelos = [m.id for m in client.models.list().data]
    except openai.AuthenticationError:
        print("❌ Chave do Groq inválida. Gere outra em https://console.groq.com/keys")
        return False
    except openai.APIConnectionError:
        print("❌ Sem conexão com o Groq. Verifique a internet.")
        return False

    if MODEL not in modelos:
        print(f"❌ Modelo '{MODEL}' não disponível no Groq.")
        # Esconde modelos que não são de conversa (áudio, moderação/guard)
        fora = ("whisper", "tts", "guard", "playai", "orpheus", "distil")
        conversa = sorted(m for m in modelos if not any(f in m.lower() for f in fora))
        print("   Modelos de conversa disponíveis:")
        for m in conversa:
            print(f"     - {m}")
        print('   Troque com:  $env:GROQ_MODEL = "<nome>"   (prefira os maiores, ex.: 70b, 27b, 120b)')
        return False

    print(f"✅ Groq ok – modelo '{MODEL}' disponível.")
    if MODEL_RESERVA:
        ok = "disponível" if MODEL_RESERVA in modelos else "NÃO encontrado – confira o nome"
        print(f"   Reserva: '{MODEL_RESERVA}' ({ok}).")
    else:
        print("   Sem modelo reserva (opcional: GROQ_MODEL_RESERVA=<nome> no .env).")
    return True


def main() -> None:
    """Lê os argumentos da linha de comando e executa o modo escolhido."""
    ap = argparse.ArgumentParser(description="Agente de insights de mercado – Case Akad (Groq)")
    ap.add_argument("--checar", action="store_true", help="Só verifica chave e modelo")
    ap.add_argument("--insights", action="store_true",
                    help="Gera o relatório de insights em agentes/saidas/insights_mercado.md")
    ap.add_argument("--q12", action="store_true",
                    help="Gera o rascunho estratégico da Q12 em agentes/saidas/q12_rascunho.md")
    ap.add_argument("-p", "--pergunta", help="Faz uma única pergunta e sai")
    ap.add_argument("--sem-cache", action="store_true",
                    help="Ignora respostas salvas e gera de novo (gasta tokens)")
    args = ap.parse_args()

    # Sempre confere chave e modelo antes; sem isso não há o que rodar
    if not checar_groq():
        sys.exit(1)
    if args.checar:
        return

    from agente import chat, gerar_insights, gerar_q12, perguntar

    cache = not args.sem_cache
    try:
        if args.insights:
            gerar_insights(cache)
        elif args.q12:
            gerar_q12(cache)
        elif args.pergunta:
            print(perguntar([], args.pergunta, usar_cache=cache))
        else:
            chat(cache)
    except openai.RateLimitError:
        sys.exit("Limite do plano grátis do Groq esgotado (e sem modelo reserva disponível).\n"
                 "Espere alguns minutos (ou até amanhã, se for o limite diário), ou defina\n"
                 "GROQ_MODEL_RESERVA=<outro modelo do --checar> no arquivo .env.")
    except openai.APIConnectionError:
        sys.exit("Conexão com o Groq caiu. Verifique a internet.")


if __name__ == "__main__":
    main()
