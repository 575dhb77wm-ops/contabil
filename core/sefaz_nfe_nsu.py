"""
NFe — Distribuição por NSU (consulta contínua).

Versão otimizada:
  - Retry/backoff automático (sefaz_utils.montar_session)
  - Não encerra em cStat 137 imediato, aguarda próximo ciclo
  - Filtro de modelo durante o parse (não processa XMLs que serão descartados)
  - Log via callback (não print direto)
"""
from __future__ import annotations

import time
from pathlib import Path

from lxml import etree

from .cert import garantir_certificado
from .config import Empresa
from .sefaz_utils import montar_session, parse_resposta, classificar_status

NS = "http://www.portalfiscal.inf.br/nfe"
NS_WSDL = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"


def _montar(nsu: str, emp: Empresa) -> bytes:
    raiz = etree.Element(
        f"{{{NS}}}distDFeInt",
        nsmap={None: NS},
        versao="1.01",
    )
    etree.SubElement(raiz, f"{{{NS}}}tpAmb").text = emp.ambiente
    etree.SubElement(raiz, f"{{{NS}}}cUFAutor").text = emp.uf
    etree.SubElement(raiz, f"{{{NS}}}CNPJ").text = emp.cnpj
    dist = etree.SubElement(raiz, f"{{{NS}}}distNSU")
    etree.SubElement(dist, f"{{{NS}}}ultNSU").text = nsu
    return etree.tostring(raiz, encoding="utf-8")


def _enviar(session, xml: bytes, url: str) -> bytes:
    envelope = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
        f'<soap12:Body><nfeDistDFeInteresse xmlns="{NS_WSDL}">'
        f"<nfeDadosMsg>{xml.decode('utf-8')}</nfeDadosMsg>"
        "</nfeDistDFeInteresse></soap12:Body></soap12:Envelope>"
    )
    r = session.post(
        url,
        data=envelope.encode("utf-8"),
        headers={"Content-Type": "application/soap+xml; charset=utf-8"},
        timeout=session._dfe_timeout,
    )
    r.raise_for_status()
    return r.content


def _extrair_modelo(xml: bytes) -> str | None:
    """Identifica o modelo do documento.

    Retorna "55"/"65"/"57" ou "evento", ou None.
    """
    try:
        root = etree.fromstring(xml)
    except Exception:
        return None
    raiz = etree.QName(root.tag).localname
    if raiz in ("procEventoNFe", "procEventoCte", "evento"):
        return "evento"
    if raiz in ("infCte", "CTe", "cteProc"):
        return "57"
    if raiz in ("NFe", "infNFe", "nfeProc", "resNFe", "resNFCe"):
        mod = root.xpath("//*[local-name()='ide']/*[local-name()='mod']/text()")
        if mod:
            return mod[0].strip()
        tp_imp = root.xpath("//*[local-name()='ide']/*[local-name()='tpImp']/text()")
        if tp_imp and tp_imp[0].strip() == "4":
            return "65"
        return "55"
    return None


def _chave_para_nome(xml: bytes) -> str:
    """Extrai a chave do documento (44 dígitos) para nome do arquivo."""
    try:
        root = etree.fromstring(xml)
        ids = root.xpath("//*[local-name()='infNFe']/@Id | //*[local-name()='infCte']/@Id")
        if ids:
            return ids[0].replace("NFe", "").replace("CTe", "").strip()
        chaves = root.xpath("//*[local-name()='chNFe']/text() | //*[local-name()='chCTe']/text()")
        if chaves:
            return chaves[0].strip()
    except Exception:
        pass
    return str(int(time.time() * 1000))


def _processar(retorno: bytes, pasta_xml: Path, emp: Empresa, log=None) -> dict:
    """Processa o retorno da SEFAZ e salva XMLs no disco."""
    pasta_xml.mkdir(parents=True, exist_ok=True)
    r = parse_resposta(retorno)

    salvos = 0
    filtrados = 0
    ja_existiam = 0

    for xml in r["docs"]:
        if emp.modelos:
            modelo = _extrair_modelo(xml)
            if modelo not in emp.modelos:
                filtrados += 1
                continue
        chave = _chave_para_nome(xml)
        destino = pasta_xml / f"{chave}.xml"
        if destino.exists():
            ja_existiam += 1
            continue
        try:
            destino.write_bytes(xml)
            salvos += 1
        except Exception as e:
            if log:
                log(f"  [aviso] não salvou {chave}: {e}")

    return {
        "cstat":       r["cstat"],
        "motivo":      r["motivo"],
        "salvos":      salvos,
        "filtrados":   filtrados,
        "ja_existiam": ja_existiam,
        "ult_nsu":     r["ult_nsu"],
        "max_nsu":     r["max_nsu"],
    }


def loop_nsu(
    emp: Empresa,
    arquivo_nsu: Path,
    log=print,
    parar=None,
    nsu_inicial: str | None = None,
    salvar_nsu: bool = True,
) -> None:
    """Loop NSU contínuo. Robusto a cStat 137 (aguarda próximo ciclo).

    Parâmetros:
      - arquivo_nsu: arquivo de cursor (lido só se `nsu_inicial` for None)
      - nsu_inicial: força um NSU específico como partida (ignora disco)
      - salvar_nsu:  se False, NÃO grava o cursor no arquivo (use em modo
                     histórico/manual pra não sobrescrever o cursor real)

    Sobre o cStat 656 (consumo indevido):
      A SEFAZ indica que NÃO se deve tentar de novo após o bloqueio.
      Antes o app esperava 1h; agora encerramos o loop com mensagem clara,
      preservando o NSU já salvo. Use a aba 'Busca por Chaves (.txt)' para
      consultar documentos específicos sem afetar o saldo de distribuição.
    """
    cert = garantir_certificado(emp)
    pasta = Path(emp.pasta_xml)
    pasta.mkdir(parents=True, exist_ok=True)

    session = montar_session(cert)

    if nsu_inicial is not None:
        nsu = nsu_inicial
    else:
        nsu = arquivo_nsu.read_text().strip() if arquivo_nsu.exists() else "000000000000000"
    modelos_txt = ",".join(emp.modelos) if emp.modelos else "(todos)"
    url = emp.url_nfe()
    log(f"[NFe-NSU] {emp.nome} — CNPJ {emp.cnpj} — NSU {nsu} — modelos={modelos_txt}")
    log(f"[NFe-NSU] endpoint: {url}")
    if salvar_nsu:
        log("[NFe-NSU] cursor será atualizado em disco a cada ciclo.")
    else:
        log("[NFe-NSU] cursor em disco NÃO será alterado (somente leitura).")

    # Pausa mínima de 2s entre ciclos — SEFAZ recomenda ≥ 2s.
    # O `emp.intervalo` é respeitado quando for maior que isso.
    intervalo = max(int(emp.intervalo or 0), 2)

    while True:
        if parar and parar():
            log("[NFe-NSU] Encerrado pelo usuário.")
            return

        try:
            pedido = _montar(nsu, emp)
            retorno = _enviar(session, pedido, url)
            res = _processar(retorno, pasta, emp, log=log)

            status = classificar_status(res["cstat"])
            log(
                f"[NFe-NSU] cStat={res['cstat']} ({status}) "
                f"salvos={res['salvos']} ja_existiam={res['ja_existiam']} "
                f"filtrados={res['filtrados']}"
            )

            if res["cstat"] in ("138", "137"):
                novo_nsu = res["ult_nsu"]
                # Só avança o NSU se for estritamente maior
                if novo_nsu and novo_nsu.isdigit() and int(novo_nsu) < int(nsu):
                    log(
                        f"[NFe-NSU] NSU retornado ({novo_nsu}) é menor que o "
                        f"local ({nsu}) — cursor local preservado."
                    )
                elif novo_nsu:
                    nsu = novo_nsu
                    if salvar_nsu:
                        arquivo_nsu.write_text(nsu, encoding="utf-8")

                if res["cstat"] == "137":
                    log("[NFe-NSU] Sem documentos novos. Encerrando.")
                    return

                # Se chegamos ao NSU máximo disponível, encerrar (não fica
                # martelando a SEFAZ em loop).
                if res["max_nsu"] and res["max_nsu"].isdigit() and int(nsu) >= int(res["max_nsu"]):
                    log("[NFe-NSU] NSU atual >= maxNSU — todos os documentos disponíveis foram lidos. Encerrando.")
                    return

            elif res["cstat"] == "656":
                # NÃO tenta de novo — a SEFAZ indica que não vale a pena.
                log(
                    "[NFe-NSU] BLOQUEIO: cStat 656 (consumo indevido). "
                    "A SEFAZ não recomenda novas tentativas de distribuição "
                    "neste CNPJ no curto prazo. Encerrando o loop."
                )
                log(
                    "[NFe-NSU] Sugestão: use a aba 'Busca por Chaves (.txt)' "
                    "para baixar documentos específicos — esse modo consulta "
                    "chave a chave e não consome o saldo de distribuição."
                )
                return
            else:
                log(f"[NFe-NSU] Resposta inválida: cStat={res['cstat']} {res['motivo']}")
                return

        except Exception as e:
            log(f"[NFe-NSU] ERRO: {e}")
            return  # encerra para não martelar a SEFAZ em caso de erro persistente

        for _ in range(intervalo):
            if parar and parar():
                return
            time.sleep(1)


# ─────────────────────────────────────────────────────────────
# Busca por PERÍODO com filtro de data de emissão (dhEmi)
# ─────────────────────────────────────────────────────────────

def _extrair_dhEmi(xml: bytes) -> str | None:
    """Extrai dhEmi do XML (NFe, NFCe ou CTe) — formato ISO AAAA-MM-DDTHH:MM:SS.

    Retorna só a parte da data 'YYYY-MM-DD', ou None se não achar.
    """
    try:
        root = etree.fromstring(xml)
    except Exception:
        return None
    # NFe e NFCe têm o mesmo campo dhEmi dentro de ide
    v = root.xpath("//*[local-name()='ide']/*[local-name()='dhEmi']/text()")
    if v:
        return v[0][:10]
    # CTe: dhEmi também está em ide, mesma estrutura
    v = root.xpath("//*[local-name()='ide']/*[local-name()='dhEmi']/text()")
    return v[0][:10] if v else None


def loop_periodo(
    emp: Empresa,
    arquivo_nsu: Path,
    data_inicio: str,   # 'YYYY-MM-DD'
    data_fim: str,      # 'YYYY-MM-DD'
    log=print,
    parar=None,
) -> None:
    """Loop NSU que filtra os XMLs retornados por data de emissão (dhEmi).

    Regras:
      - dhEmi < data_inicio: NÃO salva e segue (é de antes do período).
      - dhEmi > data_fim:    PARA o loop (já passou do período).
      - No intervalo:        salva igual ao loop_nsu tradicional.
      - dhEmi ausente:       não salva (não tem como confirmar que está no período).

    NSU é iniciado a partir de `arquivo_nsu` (cursor salvo) e NÃO é
    sobrescrito em disco — o cursor do modo contínuo fica intacto.
    """
    from datetime import date
    di = date.fromisoformat(data_inicio)
    df = date.fromisoformat(data_fim)

    if di > df:
        log(f"[NFe-NSU] período inválido: {data_inicio} > {data_fim}")
        return

    cert = garantir_certificado(emp)
    pasta = Path(emp.pasta_xml)
    pasta.mkdir(parents=True, exist_ok=True)
    session = montar_session(cert)

    nsu = arquivo_nsu.read_text().strip() if arquivo_nsu.exists() else "000000000000000"
    url = emp.url_nfe()
    modelos_txt = ",".join(emp.modelos) if emp.modelos else "(todos)"
    log(f"[NFe-Período] {emp.nome} — CNPJ {emp.cnpj}")
    log(f"[NFe-Período] endpoint: {url}")
    log(f"[NFe-Período] NSU inicial: {nsu} (cursor em disco NÃO será alterado)")
    log(f"[NFe-Período] filtro: dhEmi entre {data_inicio} e {data_fim} (inclusive)")
    log(f"[NFe-Período] modelos: {modelos_txt}")

    salvos_no_periodo = 0
    pulados_antes = 0
    salvos_total = 0

    while True:
        if parar and parar():
            log("[NFe-Período] Encerrado pelo usuário.")
            return

        try:
            pedido = _montar(nsu, emp)
            retorno = _enviar(session, pedido, url)
            r = parse_resposta(retorno)

            for xml in r["docs"]:
                if emp.modelos:
                    modelo = _extrair_modelo(xml)
                    if modelo not in emp.modelos:
                        continue

                dhemi = _extrair_dhEmi(xml)
                if not dhemi:
                    continue  # sem data — não tem como confirmar que está no período

                try:
                    dhemi_d = date.fromisoformat(dhemi)
                except ValueError:
                    continue

                if dhemi_d < di:
                    pulados_antes += 1
                    continue
                if dhemi_d > df:
                    log(
                        f"[NFe-Período] XML fora do período (dhEmi={dhemi}) — "
                        f"encerrando busca."
                    )
                    log(
                        f"[NFe-Período] RESUMO: salvos_no_periodo={salvos_no_periodo} "
                        f"pulados_anteriores={pulados_antes}"
                    )
                    return

                # Está no intervalo — salva igual ao loop normal
                chave = _chave_para_nome(xml)
                destino = pasta / f"{chave}.xml"
                if destino.exists():
                    continue
                try:
                    destino.write_bytes(xml)
                    salvos_no_periodo += 1
                    log(f"[NFe-Período] SALVO {chave} (dhEmi={dhemi})")
                except Exception as e:
                    log(f"[NFe-Período] [aviso] não salvou {chave}: {e}")

            # Atualiza o NSU em memória (mas NÃO em disco)
            if r["ult_nsu"]:
                nsu = r["ult_nsu"]

            if r["cstat"] not in ("138", "137"):
                log(f"[NFe-Período] cStat inválido: {r['cstat']} {r['motivo']}")
                return

            if r["cstat"] == "137":
                log(
                    f"[NFe-Período] Sem documentos novos neste ciclo. "
                    f"salvos_no_periodo={salvos_no_periodo} pulados_antes={pulados_antes}"
                )
                return  # pra não ficar em loop infinito no modo período

        except Exception as e:
            log(f"[NFe-Período] ERRO: {e}")
            return  # no modo período, parar é mais seguro que tentar de novo

        if parar and parar():
            log("[NFe-Período] Encerrado pelo usuário.")
            return
