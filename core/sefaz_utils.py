"""
Utilitários compartilhados pelos módulos SEFAZ.

- `validar_chave()`: dígito verificador (DV) módulo 11 de uma chave de 44 dígitos.
- `montar_session()`: cria uma requests.Session com Retry adapter (backoff inteligente).
- `parse_resposta()`: extrai cStat/xMotivo/ultNSU/maxNSU/docZip de um retorno SOAP.
"""
from __future__ import annotations

import gzip
import base64
import time
from typing import Any

import requests
from lxml import etree
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


# ────────────────────────────────────────────────────────────────────────
# Validação de chave de acesso (módulo 11)
# ────────────────────────────────────────────────────────────────────────

def validar_chave(chave: str) -> tuple[bool, str]:
    """Valida o dígito verificador (DV) de uma chave de acesso de 44 dígitos.

    Retorna (True, chave_limpa) se válida, (False, motivo) caso contrário.
    """
    chave = "".join(filter(str.isdigit, chave or ""))
    if len(chave) != 44:
        return False, f"tamanho inválido ({len(chave)} dígitos)"

    # Pesos: 4 3 2 9 8 7 6 5 4 3 2 9 8 7 6 5 4 3 2 9 8 7 6 5 4 3 2 9 8 7 6 5 4 3 2 9 8 7 6 5 4 3 2
    pesos = [4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2,
             9, 8, 7, 6, 5, 4, 3, 2, 9, 8, 7,
             6, 5, 4, 3, 2, 9, 8, 7, 6, 5,
             4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    soma = sum(int(d) * p for d, p in zip(chave[:43], pesos))
    resto = soma % 11
    dv_esperado = 0 if resto in (0, 1) else 11 - resto
    dv_informado = int(chave[43])

    if dv_esperado != dv_informado:
        return False, f"DV inválido (esperado {dv_esperado}, veio {dv_informado})"
    return True, chave


# ────────────────────────────────────────────────────────────────────────
# Session com retry automático
# ────────────────────────────────────────────────────────────────────────

def montar_session(cert: tuple[str, str], timeout: tuple[int, int] = (30, 90)) -> requests.Session:
    """Cria requests.Session com Retry adapter (3 tentativas, backoff exponencial).

    Retry em: 500, 502, 503, 504, ConnectionError, Timeout.

    Inclui o header SOAPAction exigido pela SEFAZ — sem ele, algumas
    requisições são rejeitadas silenciosamente, o que pode acelerar o
    bloqueio por consumo indevido (cStat 656).
    """
    s = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1.5,  # 0s, 1.5s, 3.4s, ...
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["POST"],
        raise_on_status=False,
    )
    s.mount("https://", HTTPAdapter(max_retries=retries))
    s.mount("http://",  HTTPAdapter(max_retries=retries))
    s.cert = cert
    s._dfe_timeout = timeout
    # SOAPAction padrão para NFeDistribuicaoDFe. Endpoints CTe ignoram este
    # header — sem efeito colateral.
    s.headers.update({
        "Content-Type": 'application/soap+xml; charset=utf-8; '
                        'action="http://www.portalfiscal.inf.br/nfe/wsdl/'
                        'NFeDistribuicaoDFe/nfeDistDFeInteresse"',
        "Accept": "application/soap+xml, text/xml",
        "User-Agent": "FaciliteContabil/1.0",
    })
    return s


# ────────────────────────────────────────────────────────────────────────
# Parser de retorno SOAP
# ────────────────────────────────────────────────────────────────────────

def parse_resposta(retorno: bytes) -> dict[str, Any]:
    """Extrai cStat/xMotivo/ultNSU/maxNSU + lista de docZips (decodificados).

    Retorna dict com chaves:
      - cstat:   str
      - motivo:  str
      - ult_nsu: str (vazio se ausente)
      - max_nsu: str
      - docs:    list[bytes]  (já descomprimidos)
    """
    try:
        root = etree.fromstring(retorno)
    except Exception as e:
        return {"cstat": "", "motivo": f"XML inválido: {e}", "ult_nsu": "", "max_nsu": "", "docs": []}

    def _text(xpath: str) -> str:
        v = root.xpath(xpath)
        return v[0].strip() if v else ""

    cstat   = _text("//*[local-name()='cStat']/text()")
    motivo  = _text("//*[local-name()='xMotivo']/text()")
    ult_nsu = _text("//*[local-name()='ultNSU']/text()")
    max_nsu = _text("//*[local-name()='maxNSU']/text()")

    docs: list[bytes] = []
    for doc in root.xpath("//*[local-name()='docZip']"):
        if not doc.text:
            continue
        try:
            xml_bytes = gzip.decompress(base64.b64decode(doc.text))
            docs.append(xml_bytes)
        except Exception:
            continue

    return {
        "cstat":   cstat,
        "motivo":  motivo,
        "ult_nsu": ult_nsu,
        "max_nsu": max_nsu,
        "docs":    docs,
    }


# ────────────────────────────────────────────────────────────────────────
# Utilitários de logging thread-safe (callback opcional)
# ────────────────────────────────────────────────────────────────────────

def classificar_status(cstat: str) -> str:
    """Mapeia cStat em texto curto para logs mais legíveis."""
    return {
        "100": "OK (autorizado)",
        "101": "Cancelado",
        "102": "Inutilizado",
        "110": "Uso denegado",
        "137": "Sem documentos novos",
        "138": "Documentos localizados",
        "215": "Rejeição — chave inválida",
        "217": "Rejeição — NF-e não consta na base",
        "226": "Rejeição — já existe",
        "404": "Rejeição — não encontrado",
        "562": "Rejeição — CNPJ/CPF inválido",
        "632": "Rejeição — duplicidade",
        "656": "Consumo indevido (aguardar 1h)",
    }.get(cstat, cstat)
