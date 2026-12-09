"""
Busca de DF-e por chave de acesso (44 dígitos) a partir de um arquivo .txt.

Diferente do modo NSU, esta abordagem NÃO consome o limite de distribuição
(que causa o cStat 656 "Consumo indevido"). Aqui cada chave é consultada
individualmente via consChNFe — método legado, suportado pela SEFAZ.

Funciona para NFe (modelo 55), CTe (modelo 57) e NFCe (modelo 65). O
endpoint é o mesmo da distribuição; só muda o que vai no corpo do SOAP:
em vez de <distNSU><ultNSU>...</ultNSU></distNSU> usa-se
<consChNFe><chNFe>...</chNFe></consChNFe>.

Funcionalidades:
  - Lê um .txt com chaves (uma por linha, qualquer formato).
  - Valida DV módulo 11 antes de cada request (pula inválidas sem gastar 1 round-trip).
  - Roda em paralelo (3 threads simultâneas — limite conservador da SEFAZ).
  - Pula chaves cujo XML já existe na pasta de destino.
  - Grava chaves não-encontradas (cStat != 100/138) em chaves_nao_encontradas.txt.
"""
from __future__ import annotations

import base64
import gzip
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from lxml import etree

from .cert import garantir_certificado
from .config import Empresa
from .sefaz_utils import montar_session, validar_chave, classificar_status

# Endereços dos namespaces (mesmo WSD que a consulta NSU)
NS_NFE = "http://www.portalfiscal.inf.br/nfe"
NS_WSDL_NFE = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"

NS_CTE = "http://www.portalfiscal.inf.br/cte"
NS_WSDL_CTE = "http://www.portalfiscal.inf.br/cte/wsdl/CTeDistribuicaoDFe"

MAX_PARALELO = 3  # limite conservador (SEFAZ recomenda máx 3-4 simultâneas)


# ─────────────────────────────────────────────────────────────────
# SOAP — montagens por tipo
# ─────────────────────────────────────────────────────────────────

def _montar_nfe(chave: str, emp: Empresa) -> bytes:
    raiz = etree.Element(f"{{{NS_NFE}}}distDFeInt", nsmap={None: NS_NFE}, versao="1.01")
    etree.SubElement(raiz, f"{{{NS_NFE}}}tpAmb").text = emp.ambiente
    etree.SubElement(raiz, f"{{{NS_NFE}}}cUFAutor").text = emp.uf
    etree.SubElement(raiz, f"{{{NS_NFE}}}CNPJ").text = emp.cnpj
    cons = etree.SubElement(raiz, f"{{{NS_NFE}}}consChNFe")
    etree.SubElement(cons, f"{{{NS_NFE}}}chNFe").text = chave
    return etree.tostring(raiz, encoding="utf-8")


def _montar_cte(chave: str, emp: Empresa) -> bytes:
    raiz = etree.Element(f"{{{NS_CTE}}}distDFeInt", nsmap={None: NS_CTE}, versao="1.00")
    etree.SubElement(raiz, f"{{{NS_CTE}}}tpAmb").text = emp.ambiente
    etree.SubElement(raiz, f"{{{NS_CTE}}}cUFAutor").text = emp.uf
    etree.SubElement(raiz, f"{{{NS_CTE}}}CNPJ").text = emp.cnpj
    cons = etree.SubElement(raiz, f"{{{NS_CTE}}}consChCTe")
    etree.SubElement(cons, f"{{{NS_CTE}}}chCTe").text = chave
    return etree.tostring(raiz, encoding="utf-8", xml_declaration=False)


def _enviar_nfe(session, xml: bytes, url: str) -> bytes:
    envelope = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
        f'<soap12:Body><nfeDistDFeInteresse xmlns="{NS_WSDL_NFE}">'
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


def _enviar_cte(session, xml: bytes, url: str, uf: str) -> bytes:
    xml_str = xml.decode("utf-8")
    envelope = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap12:Envelope xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
        '<soap12:Header>'
        f'<cteCabecMsg xmlns="{NS_WSDL_CTE}"><cUF>{uf}</cUF><versaoDados>1.00</versaoDados></cteCabecMsg>'
        "</soap12:Header><soap12:Body>"
        f'<cteDistDFeInteresse xmlns="{NS_WSDL_CTE}"><cteDadosMsg>{xml_str}</cteDadosMsg>'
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


# ─────────────────────────────────────────────────────────────────
# Carga de chaves
# ─────────────────────────────────────────────────────────────────

def carregar_chaves(arquivo: Path) -> list[str]:
    """Lê chaves de acesso (44 dígitos) de um arquivo em vários formatos.

    Formatos suportados:
      - .txt  — uma chave por linha (com ou sem pontuação)
      - .csv  — qualquer coluna pode conter a chave; auto-detecta delimitador
                (,  ;  \\t) e codificação (utf-8, utf-8-sig, latin-1, cp1252)
      - .xlsx / .xls — Excel; varre todas as células procurando 44 dígitos
      - .json — array de strings ou array de objetos com campo "chave"

    - Extrai só dígitos de cada token.
    - Mantém só chaves com exatamente 44 dígitos.
    - Remove duplicadas preservando a ordem de primeira ocorrência.
    - Retorna lista vazia se o arquivo não tiver nenhuma chave válida.
    """
    if not arquivo.exists():
        raise FileNotFoundError(arquivo)

    sufixo = arquivo.suffix.lower()

    # .xlsx / .xls — usa openpyxl
    if sufixo in (".xlsx", ".xls", ".xlsm"):
        chaves = _carregar_xlsx(arquivo)
        return _dedup(chaves)

    # .json
    if sufixo == ".json":
        return _dedup(_carregar_json(arquivo))

    # .csv OU .txt (texto puro) — detecta por conteúdo
    texto = _ler_texto_tolerante(arquivo)
    if _parece_csv(texto):
        chaves = _carregar_csv_texto(texto)
    else:
        chaves = _carregar_txt_texto(texto)
    return _dedup(chaves)


def _dedup(seq):
    seen = set()
    out = []
    for c in seq:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out


def _carregar_txt_texto(texto: str) -> list[str]:
    out = []
    for linha in texto.splitlines():
        c = "".join(filter(str.isdigit, linha.strip()))
        if len(c) == 44:
            out.append(c)
    return out


def _ler_texto_tolerante(arquivo: Path) -> str:
    """Tenta várias codificações comuns em arquivos brasileiros."""
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            return arquivo.read_text(encoding=enc)
        except UnicodeDecodeError:
            continue
    # último recurso: lê em latin-1 com erros substituídos
    return arquivo.read_text(encoding="latin-1", errors="replace")


def _parece_csv(texto: str) -> bool:
    """Heurística: se tem vírgula/ponto-e-vírgula/tab consistentemente entre
    campos, é CSV. Senão, é txt puro (uma chave por linha)."""
    linhas = [l for l in texto.splitlines() if l.strip()][:10]
    if not linhas:
        return False
    # se a maioria das linhas tem vírgula/;/tab, é CSV
    com_delim = sum(1 for l in linhas if "," in l or ";" in l or "\t" in l)
    return com_delim >= len(linhas) * 0.5


def _detectar_delimitador(texto: str) -> str:
    """Detecta o delimitador mais comum na primeira linha não-vazia."""
    import csv as _csv
    sample = "\n".join(l for l in texto.splitlines()[:5] if l.strip())
    try:
        dialect = _csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except Exception:
        return ";"  # padrão PT-BR


def _carregar_csv_texto(texto: str) -> list[str]:
    """Varre todas as células de um CSV procurando chaves de 44 dígitos."""
    import csv as _csv
    import io
    delim = _detectar_delimitador(texto)
    chaves = []
    reader = _csv.reader(io.StringIO(texto), delimiter=delim)
    for row in reader:
        for celula in row:
            c = "".join(filter(str.isdigit, celula.strip()))
            if len(c) == 44:
                chaves.append(c)
    return chaves


def _carregar_xlsx(arquivo: Path) -> list[str]:
    """Lê todas as células de um Excel e extrai chaves de 44 dígitos."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise RuntimeError(
            "Para ler .xlsx/.xls, instale openpyxl: pip install openpyxl"
        )
    chaves = []
    # read_only=True para não travar com arquivos grandes
    wb = load_workbook(arquivo, read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                for celula in row:
                    if celula is None:
                        continue
                    s = str(celula)
                    c = "".join(filter(str.isdigit, s.strip()))
                    if len(c) == 44:
                        chaves.append(c)
    finally:
        wb.close()
    return chaves


def _carregar_json(arquivo: Path) -> list[str]:
    """Aceita JSON no formato:
      - array de strings
      - array de objetos com campo 'chave', 'chaveAcesso', 'chNFe' etc.
      - objeto único (não-array) com campo 'chaves' (lista)
    """
    import json as _json
    chaves = []
    try:
        dados = _json.loads(arquivo.read_text(encoding="utf-8-sig"))
    except Exception:
        return chaves
    campos_chave = ("chave", "chaveacesso", "chnfe", "chave_acesso", "key", "access_key")

    def extrair(obj):
        if isinstance(obj, str):
            c = "".join(filter(str.isdigit, obj.strip()))
            if len(c) == 44:
                chaves.append(c)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                kn = str(k).lower().replace("-", "").replace("_", "")
                if kn in campos_chave or any(c2 in kn for c2 in ("chave", "chnfe")):
                    extrair(v)
            # também tenta todos os valores (fallback)
            for v in obj.values():
                if isinstance(v, (str, dict, list)):
                    extrair(v)
        elif isinstance(obj, list):
            for item in obj:
                extrair(item)

    extrair(dados)
    return chaves


# ─────────────────────────────────────────────────────────────────
# Processamento de uma chave
# ─────────────────────────────────────────────────────────────────

def _decodificar_doczip(retorno: bytes) -> bytes | None:
    """Decodifica o primeiro docZip do retorno SOAP. Retorna None se vazio."""
    try:
        root = etree.fromstring(retorno)
    except Exception:
        return None
    for doc in root.xpath("//*[local-name()='docZip']"):
        if not doc.text:
            continue
        try:
            return gzip.decompress(base64.b64decode(doc.text))
        except Exception:
            continue
    return None


def _extrair_status(retorno: bytes) -> tuple[str, str]:
    """Extrai (cStat, xMotivo) do retorno SOAP."""
    try:
        root = etree.fromstring(retorno)
    except Exception:
        return "", ""
    cs = root.xpath("//*[local-name()='cStat']/text()")
    mt = root.xpath("//*[local-name()='xMotivo']/text()")
    return (cs[0].strip() if cs else ""), (mt[0].strip() if mt else "")


def _processar_uma_chave(
    chave: str,
    idx: int,
    total: int,
    session,
    emp: Empresa,
    pasta: Path,
    log,
    documento: str,  # "nfe" ou "cte"
) -> tuple[str, str]:
    """Baixa uma chave. Retorna (status, mensagem).

    Status possíveis:
      - "OK"           = XML salvo
      - "JA_EXISTIA"   = arquivo já existia no disco
      - "DV_INV"       = dígito verificador inválido (pulada)
      - "REJEITADO"    = SEFAZ rejeitou (cStat != 100/138/215 não encontrado)
      - "NAO_ENCONTRADO" = SEFAZ retornou sem docZip (chave não existe mais)
      - "ERRO"         = exceção de rede/HTTP
    """
    destino = pasta / f"{chave}.xml"
    if destino.exists():
        return "JA_EXISTIA", f"[{idx}/{total}] já existe — pulando {chave}"

    # DV antes da request — economiza 1 round-trip
    ok, motivo_dv = validar_chave(chave)
    if not ok:
        return "DV_INV", f"[{idx}/{total}] {chave} — DV inválido: {motivo_dv}"

    try:
        if documento == "cte":
            xml = _montar_cte(chave, emp)
            url = emp.url_cte()
            retorno = _enviar_cte(session, xml, url, emp.uf)
        else:
            xml = _montar_nfe(chave, emp)
            url = emp.url_nfe()
            retorno = _enviar_nfe(session, xml, url)

        cstat, motivo = _extrair_status(retorno)

        # SEFAZ retornou documento
        doc_bytes = _decodificar_doczip(retorno)
        if doc_bytes:
            try:
                destino.write_bytes(doc_bytes)
                return "OK", (
                    f"[{idx}/{total}] SALVO {chave} "
                    f"(cStat={cstat} {classificar_status(cstat)})"
                )
            except Exception as e:
                return "ERRO", f"[{idx}/{total}] {chave} — salvou no disco falhou: {e}"

        # cStat 215 ou 217 → chave não existe mais na base
        if cstat in ("215", "217", "404"):
            return "NAO_ENCONTRADO", f"[{idx}/{total}] {chave} — {motivo} (cStat={cstat})"

        # Rejeição qualquer
        return "REJEITADO", f"[{idx}/{total}] {chave} — {motivo} (cStat={cstat})"

    except Exception as e:
        return "ERRO", f"[{idx}/{total}] {chave} — ERRO: {e}"


# ─────────────────────────────────────────────────────────────────
# Worker principal — chamado pela GUI
# ─────────────────────────────────────────────────────────────────

def baixar_por_chaves(
    emp: Empresa,
    arquivo_chaves: Path,
    log=print,
    parar=None,
    documento: str = "nfe",   # "nfe" (55/65) ou "cte" (57)
    max_paralelo: int = MAX_PARALELO,
    saida_nao_encontradas: Path | None = None,
) -> None:
    """Baixa todas as chaves do arquivo .txt em paralelo.

    `documento` define o endpoint:
      - "nfe": NFeDistribuicaoDFe (modelos 55 e 65) — usa consChNFe
      - "cte": CTeDistribuicaoDFe  (modelo 57)       — usa consChCTe

    Grava em `saida_nao_encontradas` (se informado) as chaves que não
    foram baixadas (DV inválido, rejeição SEFAZ ou erro de rede).
    """
    log(f"[Busca-Chaves] {emp.nome} — documento={documento}")
    log(f"[Busca-Chaves] certificado: {emp.certificado_pfx}")
    log(f"[Busca-Chaves] arquivo: {arquivo_chaves}")
    log(f"[Busca-Chaves] destino: {emp.pasta_xml}")

    try:
        chaves = carregar_chaves(arquivo_chaves)
    except FileNotFoundError:
        log(f"[Busca-Chaves] ERRO: arquivo não encontrado: {arquivo_chaves}")
        return

    if not chaves:
        log("[Busca-Chaves] Nenhuma chave de 44 dígitos encontrada no .txt.")
        return

    log(f"[Busca-Chaves] {len(chaves)} chave(s) carregada(s) — paralelo={max_paralelo}")

    cert = garantir_certificado(emp)
    pasta = Path(emp.pasta_xml)
    pasta.mkdir(parents=True, exist_ok=True)
    session = montar_session(cert)

    contadores = {"OK": 0, "JA_EXISTIA": 0, "DV_INV": 0, "REJEITADO": 0,
                  "NAO_ENCONTRADO": 0, "ERRO": 0}
    nao_encontradas: list[str] = []

    with ThreadPoolExecutor(max_workers=max_paralelo) as ex:
        futures = {}
        for i, chave in enumerate(chaves, 1):
            if parar and parar():
                log("[Busca-Chaves] Encerrado antes de submeter todas as chaves.")
                break
            fut = ex.submit(
                _processar_uma_chave, chave, i, len(chaves),
                session, emp, pasta, log, documento,
            )
            futures[fut] = chave

        for fut in as_completed(futures):
            if parar and parar():
                log("[Busca-Chaves] Encerrado pelo usuário.")
                break
            chave = futures[fut]
            try:
                status, msg = fut.result()
            except Exception as e:
                status, msg = "ERRO", f"{chave} — exceção no worker: {e}"
            log(msg)
            contadores[status] = contadores.get(status, 0) + 1
            if status in ("DV_INV", "REJEITADO", "NAO_ENCONTRADO", "ERRO"):
                nao_encontradas.append(chave)

    log(
        f"[Busca-Chaves] Concluído — "
        f"OK={contadores['OK']} ja_existiam={contadores['JA_EXISTIA']} "
        f"DV_inv={contadores['DV_INV']} rejeitados={contadores['REJEITADO']} "
        f"nao_encontrados={contadores['NAO_ENCONTRADO']} "
        f"erros={contadores['ERRO']}"
    )

    # Grava chaves não encontradas para nova tentativa
    if saida_nao_encontradas and nao_encontradas:
        saida_nao_encontradas.parent.mkdir(parents=True, exist_ok=True)
        with saida_nao_encontradas.open("a", encoding="utf-8") as f:
            for c in nao_encontradas:
                f.write(c + "\n")
        log(f"[Busca-Chaves] chaves não baixadas → {saida_nao_encontradas}")