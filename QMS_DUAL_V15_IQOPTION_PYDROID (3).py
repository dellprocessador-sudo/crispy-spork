# -*- coding: utf-8 -*-
"""
QMS DUAL TREND COUNTERTREND V15 - IQ OPTION / PYDROID 3
Somente leitura: coleta candles e exibe analises/sinais.
NAO envia ordens.
"""

import time
import getpass

try:
    from iqoptionapi.stable_api import IQ_Option
except ImportError:
    print("Biblioteca iqoptionapi nao encontrada.")
    print("No terminal do Pydroid, tente:")
    print("pip install git+https://github.com/iqoptionapi/iqoptionapi.git")
    raise SystemExit


# ============================================================
# CONFIGURACAO
# ============================================================

ATIVO = "EURUSD"       # Ex.: EURUSD, GBPUSD, USDJPY (confirme se esta aberto)
TIMEFRAME = 60         # 60 = M1; 300 = M5; 600 = M10
CONTA = "PRACTICE"     # PRACTICE ou REAL (somente leitura)
QUANTIDADE_CANDLES = 250
INTERVALO_ATUALIZACAO = 3

# Parametros originais do QMS V15
PERIODO_CURTO = 8
PERIODO_MEDIO = 30
PERIODO_MICRO = 3
PERIODO_ESTRUTURA = 30
SENSIBILIDADE = 3
REJEICAO_MINIMA = 0.15
PROXIMIDADE = 0.25
PERIODO_CANAL = 8
PERIODO_NIVEIS = 20
PERIODO_LATERAL = 5
LIMITE_LATERAL = 65
DIVISAO_VERTICAL = 4

# Exibicao
MOSTRAR_HISTORICO_INICIAL = True
LIMITE_HISTORICO = 15


def media_max(lista):
    return max(lista) if lista else None


def media_min(lista):
    return min(lista) if lista else None


def analisar(candles):
    """
    Replica as condicoes do QMS V15 em candles fechados.
    O sinal de reversao usa a rejeicao/pivo do candle anterior,
    confirmados no candle atual, como no codigo Lua original.
    """
    c = sorted(candles, key=lambda x: x["from"])
    n = len(c)

    minimo_dados = max(
        PERIODO_MEDIO, PERIODO_ESTRUTURA + 1, PERIODO_NIVEIS + 1,
        PERIODO_CANAL, PERIODO_LATERAL + 1, SENSIBILIDADE + 2
    ) + 2

    if n < minimo_dados:
        return [], None

    sinais = []
    ultimo = None

    for i in range(minimo_dados, n):
        o = [float(x["open"]) for x in c]
        h = [float(x["max"]) for x in c]
        l = [float(x["min"]) for x in c]
        cl = [float(x["close"]) for x in c]

        # 1. Gradiente linear e microtendencia
        grad_curto = (cl[i] - cl[i - PERIODO_CURTO]) / PERIODO_CURTO
        grad_medio = (cl[i] - cl[i - PERIODO_MEDIO]) / PERIODO_MEDIO
        grad_anterior = (cl[i - 1] - cl[i - 1 - PERIODO_CURTO]) / PERIODO_CURTO

        micro_alta = cl[i] > cl[i - PERIODO_MICRO]
        micro_baixa = cl[i] < cl[i - PERIODO_MICRO]
        grad_subindo = grad_curto > grad_anterior
        grad_caindo = grad_curto < grad_anterior

        tendencia_alta = grad_curto > 0 and grad_medio > 0
        tendencia_baixa = grad_curto < 0 and grad_medio < 0
        alta_confirmada = tendencia_alta and micro_alta
        baixa_confirmada = tendencia_baixa and micro_baixa

        # 2. Canal principal
        canal_topo = max(h[i - PERIODO_CANAL + 1:i + 1])
        canal_fundo = min(l[i - PERIODO_CANAL + 1:i + 1])
        amplitude_canal = canal_topo - canal_fundo
        canal_centro = (canal_topo + canal_fundo) / 2.0

        # 3. Estrutura (exclui candle atual)
        topo_estrutura = max(h[i - PERIODO_ESTRUTURA:i])
        fundo_estrutura = min(l[i - PERIODO_ESTRUTURA:i])
        amplitude_estrutura = topo_estrutura - fundo_estrutura

        if amplitude_estrutura > 0:
            posicao_preco = (cl[i] - fundo_estrutura) / amplitude_estrutura
        else:
            posicao_preco = 0.5

        regiao_superior = posicao_preco >= 1.0 - PROXIMIDADE
        regiao_inferior = posicao_preco <= PROXIMIDADE

        # 4. Lateralizacao
        amplitude_anterior = (
            max(h[i - PERIODO_LATERAL:i]) -
            min(l[i - PERIODO_LATERAL:i])
        )
        movimento = abs(cl[i] - cl[i - PERIODO_LATERAL])
        mercado_lateral = (
            amplitude_anterior > 0 and
            movimento < amplitude_anterior * (LIMITE_LATERAL / 100.0)
        )

        # 5. Suporte e resistencia (exclui candle atual)
        resistencia = max(h[i - PERIODO_NIVEIS:i])
        suporte = min(l[i - PERIODO_NIVEIS:i])

        # 6. Pivo/rejeicao do candle anterior
        topo_local = (
            h[i - 1] >= max(h[i - 1 - SENSIBILIDADE:i - 1]) and
            h[i - 1] > h[i]
        )
        fundo_local = (
            l[i - 1] <= min(l[i - 1 - SENSIBILIDADE:i - 1]) and
            l[i - 1] < l[i]
        )

        amp_candle = h[i - 1] - l[i - 1]
        pavio_sup = h[i - 1] - max(o[i - 1], cl[i - 1])
        pavio_inf = min(o[i - 1], cl[i - 1]) - l[i - 1]

        rejeicao_topo = (
            amp_candle > 0 and pavio_sup / amp_candle >= REJEICAO_MINIMA
        )
        rejeicao_fundo = (
            amp_candle > 0 and pavio_inf / amp_candle >= REJEICAO_MINIMA
        )

        estrutura_topo = topo_local and (rejeicao_topo or regiao_superior)
        estrutura_fundo = fundo_local and (rejeicao_fundo or regiao_inferior)

        # 7. Zonas
        zona_compra_tendencia = canal_fundo + amplitude_canal * 0.35
        zona_venda_tendencia = canal_fundo + amplitude_canal * 0.65

        # 8. Condicoes operacionais originais
        compra_favor = alta_confirmada and not mercado_lateral and grad_subindo
        venda_favor = baixa_confirmada and not mercado_lateral and grad_caindo

        compra_contra = (
            tendencia_baixa and estrutura_fundo and
            rejeicao_fundo and regiao_inferior
        )
        venda_contra = (
            tendencia_alta and estrutura_topo and
            rejeicao_topo and regiao_superior
        )

        encontrados = []
        if compra_favor:
            encontrados.append("COMPRA A FAVOR")
        if venda_favor:
            encontrados.append("VENDA A FAVOR")
        if compra_contra:
            encontrados.append("COMPRA CONTRA")
        if venda_contra:
            encontrados.append("VENDA CONTRA")

        resultado = {
            "timestamp": int(c[i]["from"]),
            "close": cl[i],
            "grad_curto": grad_curto,
            "grad_medio": grad_medio,
            "tendencia": (
                "ALTA" if tendencia_alta else
                "BAIXA" if tendencia_baixa else "MISTA"
            ),
            "micro": "ALTA" if micro_alta else "BAIXA" if micro_baixa else "NEUTRA",
            "lateral": mercado_lateral,
            "canal_topo": canal_topo,
            "canal_fundo": canal_fundo,
            "canal_centro": canal_centro,
            "suporte": suporte,
            "resistencia": resistencia,
            "zona_compra_tendencia": zona_compra_tendencia,
            "zona_venda_tendencia": zona_venda_tendencia,
            "grade": (
                [canal_fundo + amplitude_canal * k / DIVISAO_VERTICAL
                 for k in range(1, DIVISAO_VERTICAL)]
                if mercado_lateral and amplitude_canal > 0 else []
            ),
            "sinais": encontrados
        }

        if encontrados:
            sinais.append(resultado)
        ultimo = resultado

    return sinais, ultimo


def formatar_hora(timestamp):
    return time.strftime("%d/%m %H:%M:%S", time.localtime(timestamp))


def imprimir_painel(resultado, sinais):
    print("\n" + "=" * 58)
    print(" QMS DUAL TREND COUNTERTREND V15 | IQ OPTION")
    print("=" * 58)
    print("Horario candle: {}".format(formatar_hora(resultado["timestamp"])))
    print("Ativo: {} | Periodo: {}".format(ATIVO, TIMEFRAME))
    print("Preco fechamento: {:.6f}".format(resultado["close"]))
    print("Tendencia: {} | Micro: {}".format(
        resultado["tendencia"], resultado["micro"]))
    print("Mercado: {}".format(
        "LATERAL" if resultado["lateral"] else "EM MOVIMENTO"))
    print("-" * 58)
    print("CANAL")
    print("Superior: {:.6f}".format(resultado["canal_topo"]))
    print("Centro:   {:.6f}".format(resultado["canal_centro"]))
    print("Inferior: {:.6f}".format(resultado["canal_fundo"]))
    print("SUPORTE:  {:.6f}".format(resultado["suporte"]))
    print("RESIST.:  {:.6f}".format(resultado["resistencia"]))
    print("-" * 58)

    if resultado["sinais"]:
        print("SINAL(IA) NO CANDLE FECHADO:")
        for s in resultado["sinais"]:
            print(">>> " + s)
    else:
        print("Nenhum sinal operacional neste candle.")

    if resultado["grade"]:
        print("Grade lateral: " + " | ".join(
            "{:.6f}".format(x) for x in resultado["grade"]))

    if sinais:
        print("\nULTIMOS SINAIS HISTORICOS:")
        for item in sinais[-LIMITE_HISTORICO:]:
            print("{} | {} | fechamento {:.6f}".format(
                formatar_hora(item["timestamp"]),
                ", ".join(item["sinais"]),
                item["close"]
            ))

    print("=" * 58)
    print("Somente leitura: nenhuma ordem sera enviada.")


def conectar():
    print("=== CONEXAO IQ OPTION ===")
    email = input("Email da IQ Option: ").strip()
    senha = getpass.getpass("Senha da IQ Option: ")

    api = IQ_Option(email, senha)
    conectado, motivo = api.connect()

    if not conectado:
        print("Falha na conexao: {}".format(motivo))
        return None

    try:
        api.change_balance(CONTA)
    except Exception:
        pass

    print("Conectado. Conta selecionada: {}".format(CONTA))
    return api


def obter_candles_fechados(api):
    agora = time.time()
    dados = api.get_candles(ATIVO, TIMEFRAME, QUANTIDADE_CANDLES, agora)

    if not dados:
        return []

    # Mantem apenas candles cujo horario final ja passou.
    fechados = []
    for candle in dados:
        if "to" in candle and float(candle["to"]) < agora:
            fechados.append(candle)

    # Remove duplicados pelo horario de abertura.
    unicos = {}
    for candle in fechados:
        unicos[int(candle["from"])] = candle

    return sorted(unicos.values(), key=lambda x: x["from"])


def main():
    print("\nQMS V15 - ANALISADOR IQ OPTION / PYDROID")
    print("Este programa NAO executa operacoes.")
    print("Ativo atual: {} | timeframe: {} segundos".format(ATIVO, TIMEFRAME))

    api = conectar()
    if api is None:
        return

    ultimo_timestamp = None
    historico_exibido = False

    while True:
        try:
            if not api.check_connect():
                print("Conexao perdida. Tentando reconectar...")
                api.connect()
                time.sleep(2)
                continue

            candles = obter_candles_fechados(api)
            sinais, ultimo = analisar(candles)

            if ultimo is None:
                print("Aguardando historico suficiente de candles...")
                time.sleep(INTERVALO_ATUALIZACAO)
                continue

            if MOSTRAR_HISTORICO_INICIAL and not historico_exibido:
                imprimir_painel(ultimo, sinais)
                historico_exibido = True
                ultimo_timestamp = ultimo["timestamp"]

            elif ultimo["timestamp"] != ultimo_timestamp:
                imprimir_painel(ultimo, sinais)
                ultimo_timestamp = ultimo["timestamp"]

            time.sleep(INTERVALO_ATUALIZACAO)

        except KeyboardInterrupt:
            print("\nAnalise encerrada pelo usuario.")
            break
        except Exception as erro:
            print("Erro na leitura/analyse: {}".format(erro))
            time.sleep(5)


if __name__ == "__main__":
    main()
