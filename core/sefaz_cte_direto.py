"""
CTe de Entrada — Distribuição por NSU direto na SEFAZ (sem chaves.txt).

Versão sem lista de chaves-alvo. Baixa todos os CTes vinculados ao CNPJ
do certificado (como destinatário/remetente).

Endpoint: http://www1.cte.fazenda.gov.br/CTeDistribuicaoDFe/CTeDistribuicaoDFe.asmx

Reutiliza sefaz_utils.montar_session (retry/backoff) e parse_resposta.
"""
from __future__ import annotations

import time
from pathlib import Path

from lxml import etree

from .cert import garantir_certificado
from .config import Empresa
from .sefaz_utils import montar_session, parse_resposta, classificar_status

NS = "http://www.portalfiscal.inf.br/cte"
NS_WSDL = "http://www.portalfiscal.inf.br/cte/wsdl/CTeDistribuicaoDFe"


def _montar(nsu: str, emp: Empresa) -> bytes:
    raiz = etree.Element(f"{{{NS}}}distDFeInt", nsmap={None: NS}, versao="1.00")
    etree.SubElement(raiz, f"{{{NS}}}tpAmb").text = emp.ambiente
    etree.SubElement(raiz, f"{{{NS}}}cUFAutor").text = emp.uf
    etree.SubElement(raiz, f"{{{NS}}}CNPJ").text = emp.cnpj
    dist = etree.SubElement(raiz, f"{{{NS}}}distNSU")
    etree.SubElement(dist, f"{{{NS}}}ultNSU").text = nsu
    return etree.tostring(raiz, encoding="UTF-8", xml_declaration=False)


def _enviar(session, xml: bytes, url: str, uf: str) -> bytes:
    xml_str = xml.decode("utf-8")
    envelope = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
        '<soap12:Header>'
        f'<cteCabecMsg xmlns="{NS_WSDL}"><cUF>{uf}</cUF><versaoDados>1.00</versaoDados></cteCabecMsg>'
        "</soap12:Header><soap12:Body>"
        f'<cteDistDFeInteresse xmlns="{NS_WSDL}"><cteDadosMsg>{xml_str}</cteDadosMsg>'
        "</cteDistDFeInteresse></soap12:Body></soap12:Envelope>"
    )
    r = session.post(
        url,
        data=envelope.encode("utf-8"),
        headers={"Content-Type": "application/soap+xml; charset=utf-8"},
        timeout=session._dfe_timeout,
    )
    r.raise_for_status()
    return r.content


def _chave_para_nome(xml: bytes) -> str:
    try:
        root = etree.fromstring(xml)
        ids = root.xpath("//*[local-name()='infCte']/@Id")
        if ids:
            return ids[0].replace("CTe", "").strip()
        chaves = root.xpath("//*[local-name()='chCTe']/text()")
        if chaves:
            return chaves[0].strip()
    except Exception:
        pass
    return str(int(time.time() * 1000))


def _processar(retorno: bytes, pasta_xml: Path, log=None) -> dict:
    pasta_xml.mkdir(parents=True, exist_ok=True)
    r = parse_resposta(retorno)

    salvos = 0
    ja_existiam = 0
    for xml in r["docs"]:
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
    """Loop NSU puro, sem chaves-alvo. Baixa todos os CTes novos do CNPJ.

    Robusto a cStat 137 (aguarda próximo ciclo, não encerra).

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
    url = emp.url_cte()
    log(f"[CTe-NSU] {emp.nome} — CNPJ {emp.cnpj} — iniciando em NSU {nsu}")
    log(f"[CTe-NSU] endpoint: {url}")
    if salvar_nsu:
        log("[CTe-NSU] cursor será atualizado em disco a cada ciclo.")
    else:
        log("[CTe-NSU] cursor em disco NÃO será alterado (somente leitura).")

    # Pausa mínima de 2s entre ciclos.
    intervalo = max(int(emp.intervalo or 0), 2)

    while True:
        if parar and parar():
            log("[CTe-NSU] Encerrado pelo usuário.")
            return

        try:
            pedido = _montar(nsu, emp)
            retorno = _enviar(session, pedido, url, emp.uf)
            res = _processar(retorno, pasta, log=log)

            status = classificar_status(res["cstat"])
            log(
                f"[CTe-NSU] cStat={res['cstat']} ({status}) "
                f"salvos={res['salvos']} ja_existiam={res['ja_existiam']}"
            )

            if res["cstat"] in ("138", "137"):
                novo_nsu = res["ult_nsu"]
                if novo_nsu and novo_nsu.isdigit() and int(novo_nsu) < int(nsu):
                    log(
                        f"[CTe-NSU] NSU retornado ({novo_nsu}) é menor que o "
                        f"local ({nsu}) — cursor local preservado."
                    )
                elif novo_nsu:
                    nsu = novo_nsu
                    if salvar_nsu:
                        arquivo_nsu.write_text(nsu, encoding="utf-8")

                if res["cstat"] == "137":
                    log("[CTe-NSU] Sem documentos novos. Encerrando.")
                    return

                if res["max_nsu"] and res["max_nsu"].isdigit() and int(nsu) >= int(res["max_nsu"]):
                    log("[CTe-NSU] NSU atual >= maxNSU — todos os documentos disponíveis foram lidos. Encerrando.")
                    return

            elif res["cstat"] == "656":
                log(
                    "[CTe-NSU] BLOQUEIO: cStat 656 (consumo indevido). "
                    "A SEFAZ não recomenda novas tentativas de distribuição "
                    "neste CNPJ no curto prazo. Encerrando o loop."
                )
                log(
                    "[CTe-NSU] Sugestão: use a aba 'Busca por Chaves (.txt)' "
                    "para baixar documentos específicos — esse modo consulta "
                    "chave a chave e não consome o saldo de distribuição."
                )
                return
            else:
                log(f"[CTe-NSU] Resposta inválida: cStat={res['cstat']} {res['motivo']}")
                return

        except Exception as e:
            log(f"[CTe-NSU] ERRO: {e}")
            return

        for _ in range(intervalo):
            if parar and parar():
                return
            time.sleep(1)


# ─────────────────────────────────────────────────────────────
# CTe — Busca por período (data início × data fim)
# ─────────────────────────────────────────────────────────────

def loop_periodo_cte(
    emp: Empresa,
    arquivo_nsu: Path,
    data_inicio: str,   # 'YYYY-MM-DD'
    data_fim: str,      # 'YYYY-MM-DD'
    log=print,
    parar=None,
) -> None:
    """Loop NSU de CTe que filtra por data de emissão (dhEmi).

    Regras:
      - dhEmi < data_inicio: NÃO salva e segue.
      - dhEmi > data_fim:    PARA o loop.
      - No intervalo:        salva o XML.

    NSU é iniciado a partir de `arquivo_nsu` (cursor salvo) e NÃO é
    sobrescrito em disco.
    """
    from datetime import date
    from lxml import etree as _et
    import base64, gzip as _gzip

    di = date.fromisoformat(data_inicio)
    df = date.fromisoformat(data_fim)
    if di > df:
        log(f"[CTe-Período] período inválido: {data_inicio} > {data_fim}")
        return

    cert = garantir_certificado(emp)
    pasta = Path(emp.pasta_xml)
    pasta.mkdir(parents=True, exist_ok=True)
    session = montar_session(cert)

    nsu = arquivo_nsu.read_text().strip() if arquivo_nsu.exists() else "000000000000000"
    url = emp.url_cte()
    log(f"[CTe-Período] {emp.nome} — CNPJ {emp.cnpj}")
    log(f"[CTe-Período] endpoint: {url}")
    log(f"[CTe-Período] NSU inicial: {nsu} (cursor em disco NÃO será alterado)")
    log(f"[CTe-Período] filtro: dhEmi entre {data_inicio} e {data_fim} (inclusive)")

    salvos_no_periodo = 0
    pulados_antes = 0

    while True:
        if parar and parar():
            log("[CTe-Período] Encerrado pelo usuário.")
            return

        try:
            pedido = _montar(nsu, emp)
            retorno = _enviar(session, pedido, url, emp.uf)
            root = _et.fromstring(retorno)
            cstat = root.xpath("//*[local-name()='cStat']/text()")
            codigo = cstat[0].strip() if cstat else ""
            ult = root.xpath("//*[local-name()='ultNSU']/text()")
            ult_nsu = ult[0].strip() if ult else None

            if codigo == "656":
                log("[CTe-Período] Consumo indevido — encerrando (não tenta 1h no modo período).")
                return

            # Pega docZips decodificados
            for doc in root.xpath("//*[local-name()='docZip']"):
                if not doc.text:
                    continue
                try:
                    xml_bytes = _gzip.decompress(base64.b64decode(doc.text))
                except Exception:
                    continue

                # dhEmi dentro do CTe (mesma estrutura: ide/dhEmi)
                try:
                    xr = _et.fromstring(xml_bytes)
                    v = xr.xpath("//*[local-name()='ide']/*[local-name()='dhEmi']/text()")
                    dhemi = v[0][:10] if v else None
                except Exception:
                    dhemi = None

                if not dhemi:
                    continue
                try:
                    dhemi_d = date.fromisoformat(dhemi)
                except ValueError:
                    continue

                if dhemi_d < di:
                    pulados_antes += 1
                    continue
                if dhemi_d > df:
                    log(
                        f"[CTe-Período] XML fora do período (dhEmi={dhemi}) — "
                        f"encerrando busca."
                    )
                    log(
                        f"[CTe-Período] RESUMO: salvos_no_periodo={salvos_no_periodo} "
                        f"pulados_anteriores={pulados_antes}"
                    )
                    return

                # Pega a chave do CTe
                chaves = xr.xpath("//*[local-name()='infCte']/@Id")
                if not chaves:
                    continue
                chave = chaves[0].replace("CTe", "").strip()
                destino = pasta / f"{chave}.xml"
                if destino.exists():
                    continue
                try:
                    destino.write_bytes(xml_bytes)
                    salvos_no_periodo += 1
                    log(f"[CTe-Período] SALVO {chave} (dhEmi={dhemi})")
                except Exception as e:
                    log(f"[CTe-Período] [aviso] não salvou {chave}: {e}")

            if ult_nsu:
                nsu = ult_nsu

            if codigo not in ("138", "137"):
                log(f"[CTe-Período] cStat inválido: {codigo}")
                return
            if codigo == "137":
                log(
                    f"[CTe-Período] Sem documentos novos neste ciclo. "
                    f"salvos_no_periodo={salvos_no_periodo} pulados_antes={pulados_antes}"
                )
                return

        except Exception as e:
            log(f"[CTe-Período] ERRO: {e}")
            return
