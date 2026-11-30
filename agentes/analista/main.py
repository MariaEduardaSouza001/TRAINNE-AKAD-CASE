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

from config import GEMINI_API_KEY, MODEL, MODEL_RESERVA


def _modelo_disponivel(nome: str, modelos: list[str]) -> bool:
    return nome in modelos or f"models/{nome}" in modelos


def checar_gemini() -> bool:
    """Verifica se a chave existe, se é válida e se o modelo configurado está disponível.

    Mostra o que fazer em cada caso de falha. Devolve True se está tudo pronto.
    """
    if not GEMINI_API_KEY:
        print("❌ GEMINI_API_KEY não definida.")
        print('   Crie em https://aistudio.google.com/apikey e coloque no arquivo .env na raiz do projeto:')
        print('       GEMINI_API_KEY=AIza...')
        print('   ou, só nesta janela:  $env:GEMINI_API_KEY = "AIza..."')
        return False

    from agente import client   # importa aqui para não carregar dados à toa
    try:
        modelos = [m.id for m in client.models.list().data]
    except openai.AuthenticationError:
        print("❌ Chave do Gemini inválida. Gere outra em https://aistudio.google.com/apikey")
        return False
    except openai.APIConnectionError:
        print("❌ Sem conexão com o Gemini. Verifique a internet.")
        return False

    if not _modelo_disponivel(MODEL, modelos):
        print(f"❌ Modelo '{MODEL}' não disponível no Gemini.")
        conversa = sorted(m.removeprefix("models/") for m in modelos if "gemini" in m.lower())
        print("   Modelos Gemini disponíveis:")
        for m in conversa[:25]:
            print(f"     - {m}")
        print('   Troque com:  $env:GEMINI_MODEL = "<nome>"   (ou GEMINI_MODEL=<nome> no .env)')
        return False

    print(f"✅ Gemini ok – modelo '{MODEL}' disponível.")
    if MODEL_RESERVA:
        ok = "disponível" if _modelo_disponivel(MODEL_RESERVA, modelos) else "NÃO encontrado – confira o nome"
        print(f"   Reserva: '{MODEL_RESERVA}' ({ok}).")
    else:
        print("   Sem modelo reserva (opcional: GEMINI_MODEL_RESERVA=<nome> no .env).")
    return True


def main() -> None:
    """Lê os argumentos da linha de comando e executa o modo escolhido."""
    ap = argparse.ArgumentParser(description="Agente de insights de mercado – Case Akad (Gemini)")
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
    if not checar_gemini():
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
        sys.exit("Limite do plano grátis do Gemini esgotado (e sem modelo reserva disponível).\n"
                 "Espere alguns minutos (ou até amanhã, se for o limite diário), ou defina\n"
                 "GEMINI_MODEL_RESERVA=<outro modelo do --checar> no arquivo .env.")
    except openai.APIConnectionError:
        sys.exit("Conexão com o Gemini caiu. Verifique a internet.")


if __name__ == "__main__":
    main()
