"""
Teste de conectividade REAL — chega ao servidor, não só ao TLS handshake.

Sem certificado digital válido (.pfx), os endpoints SOAP da SEFAZ exigem mTLS
e retornam HTTP 200 com cStat 280 ou HTTP 403 quando falta o client cert.
AMBOS PROVAM que o servidor foi alcançado — não há problema de rede.

Este script verifica, para cada endpoint:
  1. DNS resolve
  2. TCP conecta
  3. TLS handshake completa (HTTPS)
  4. POST é recebido pelo servidor (200 ou 403)
"""
from __future__ import annotations

import socket
import sys
import time
from urllib.parse import urlparse

import requests


ENDPOINTS = [
    ("NFe — SEFAZ",   "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx", "nfe"),
    ("CTe — SEFAZ",   "https://www1.cte.fazenda.gov.br/CTeDistribuicaoDFe/CTeDistribuicaoDFe.asmx", "cte"),
    ("Portal SVRS",   "https://dfe-portal.svrs.rs.gov.br/NfceSSL/DownloadXmlDfe",                  "svrs"),
]

SOAP_NFE = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
    '<soap12:Body><nfeDistDFeInteresse xmlns="http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe">'
    '<nfeDadosMsg>'
    '<distDFeInt xmlns="http://www.portalfiscal.inf.br/nfe" versao="1.01">'
    '<tpAmb>1</tpAmb><cUFAutor>32</cUFAutor><CNPJ>00000000000000</CNPJ>'
    '<distNSU><ultNSU>000000000000000</ultNSU></distNSU>'
    '</distDFeInt>'
    '</nfeDadosMsg></nfeDistDFeInteresse></soap12:Body></soap12:Envelope>'
)
SOAP_CTE = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
    '<soap12:Body><cteDistDFeInteresse xmlns="http://www.portalfiscal.inf.br/cte/wsdl/CTeDistribuicaoDFe">'
    '<cteDadosMsg>'
    '<distDFeInt xmlns="http://www.portalfiscal.inf.br/cte" versao="1.00">'
    '<tpAmb>1</tpAmb><cUFAutor>32</cUFAutor><CNPJ>00000000000000</CNPJ>'
    '<distNSU><ultNSU>000000000000000</ultNSU></distNSU>'
    '</distDFeInt>'
    '</cteDadosMsg></cteDistDFeInteresse></soap12:Body></soap12:Envelope>'
)


def check_dns(host):
    try:
        ip = socket.gethostbyname(host)
        return True, f"  ✓ DNS {host} → {ip}"
    except Exception as e:
        return False, f"  ✗ DNS falhou: {type(e).__name__}: {e}"


def check_tcp(host, port):
    try:
        with socket.create_connection((host, port), timeout=10) as s:
            return True, f"  ✓ TCP {host}:{port} conectou"
    except Exception as e:
        return False, f"  ✗ TCP {host}:{port}: {type(e).__name__}: {e}"


def check_soap(url, soap_body):
    t0 = time.time()
    try:
        r = requests.post(
            url, data=soap_body,
            headers={"Content-Type": "application/soap+xml; charset=utf-8"},
            timeout=30,
        )
        dt = (time.time() - t0) * 1000
        # 200 = SEFAZ respondeu com cStat (provavelmente 280 = sem cert)
        # 403 = SEFAZ recebeu mas rejeitou por falta de mTLS
        # qualquer um dos dois = servidor alcançado
        if r.status_code in (200, 403):
            return True, (
                f"  ✓ POST → HTTP {r.status_code} em {dt:.0f}ms · {len(r.content)} bytes\n"
                f"    (sem cert digital — esperado: 200 com cStat 280 ou 403)"
            )
        return False, f"  ! HTTP {r.status_code} em {dt:.0f}ms"
    except requests.exceptions.Timeout:
        return False, f"  ✗ timeout após {time.time()-t0:.1f}s"
    except Exception as e:
        return False, f"  ✗ {type(e).__name__}: {e}"


def check_portal(url):
    t0 = time.time()
    try:
        r = requests.post(
            url,
            data={"sistema": "Nfce", "OrigemSite": "0", "Ambiente": "1",
                  "ChaveAcessoDfe": "35200100000000000000651010000000010000000120"},
            headers={"User-Agent": "Mozilla/5.0", "Referer": url},
            timeout=30,
        )
        dt = (time.time() - t0) * 1000
        if r.status_code == 200:
            text = r.text.lower()
            tem_xml = "stringjson" in text or "chave" in text or "xml" in text
            return True, (
                f"  ✓ POST → HTTP {r.status_code} em {dt:.0f}ms · {len(r.content)} bytes · "
                f"página de download {'OK' if tem_xml else 'recebida'}"
            )
        return False, f"  ! HTTP {r.status_code}"
    except Exception as e:
        return False, f"  ✗ {type(e).__name__}: {e}"


def main():
    print("=" * 64)
    print(" TESTE DE CONECTIVIDADE — DF-e Toolkit")
    print("=" * 64)
    print()
    print("Sem certificado digital válido, os endpoints SOAP exigem mTLS e")
    print("retornam HTTP 200 com cStat 280 ou HTTP 403. AMBOS provam que o")
    print("servidor foi alcançado — não há problema de rede/firewall/DNS.")
    print()

    resultados = []
    for nome, url, tipo in ENDPOINTS:
        print(f"\n=== {nome} ===")
        print(f"endpoint: {url}")

        u = urlparse(url)
        host = u.hostname
        port = u.port or 443

        dns_ok, dns_msg = check_dns(host)
        print(dns_msg)
        if not dns_ok:
            resultados.append((nome, False))
            continue

        tcp_ok, tcp_msg = check_tcp(host, port)
        print(tcp_msg)
        if not tcp_ok:
            resultados.append((nome, False))
            continue

        if tipo == "svrs":
            ok, msg = check_portal(url)
        elif tipo == "nfe":
            ok, msg = check_soap(url, SOAP_NFE.encode("utf-8"))
        else:
            ok, msg = check_soap(url, SOAP_CTE.encode("utf-8"))
        print(msg)
        resultados.append((nome, ok))

    print()
    print("=" * 64)
    print(" RESUMO")
    print("=" * 64)
    for nome, ok in resultados:
        print(f"  {'✓' if ok else '✗'} {nome}")
    todos = all(r[1] for r in resultados)
    print()
    print("RESULTADO:", "✓ TODOS OS CONTATOS OK" if todos else "✗ FALHA EM ALGUM CONTATO")
    print()
    print("Próximo passo: configurar uma empresa com certificado digital")
    print(".pfx válido (A1 ou A3) e rodar uma consulta real.")
    return 0 if todos else 1


if __name__ == "__main__":
    sys.exit(main())