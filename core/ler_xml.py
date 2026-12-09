"""
Leitor de XMLs fiscais (NFe, NFCe e CTe).

Extrai campos essenciais para visualização no app:
  - tipo (NFe / NFCe / CTe)
  - chave de acesso
  - número
  - série
  - data de emissão
  - emitente (nome, CNPJ, UF)
  - destinatário (nome, CNPJ/CPF, UF)
  - valor total da nota
  - quantidade de itens
  - arquivo de origem

Função pública:
    ler_xml(caminho: str | Path) -> dict
    ler_pasta(caminho: str | Path) -> list[dict]
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

# Namespaces mais comuns nos XMLs fiscais
NS = {
    "nfe":  "http://www.portalfiscal.inf.br/nfe",
    "cte":  "http://www.portalfiscal.inf.br/cte",
    "nfce": "http://www.portalfiscal.inf.br/nfce",
}


# ────────────────────────────────────────────────────────────────────────────
# helpers
# ────────────────────────────────────────────────────────────────────────────

def _text(elem: ET.Element | None, default: str = "") -> str:
    if elem is None or elem.text is None:
        return default
    return elem.text.strip()


def _formatar_doc(doc: str) -> str:
    """Formata CNPJ (14) ou CPF (11) com pontuação. Retorna como veio se não bater."""
    doc = re.sub(r"\D", "", doc or "")
    if len(doc) == 14:
        return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
    if len(doc) == 11:
        return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    return doc


def _formatar_valor(valor: str | float | None) -> str:
    try:
        v = float(valor or 0)
    except (TypeError, ValueError):
        return "R$ 0,00"
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _formatar_data(data: str) -> str:
    """Converte 2025-10-08T14:30:00-03:00 ou 2025-10-08 para formato BR."""
    if not data:
        return ""
    data = data.split("T")[0]  # pega só a parte da data
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", data)
    if not m:
        return data
    return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"


NS_ABRASF = "http://www.abrasf.org.br/nfse"
NS_SPED    = "http://www.sped.fazenda.gov.br/nfse"


def _detectar_tipo(root: ET.Element) -> str:
    """Identifica o tipo do documento fiscal.

    Suporta:
      - NFe / NFCe (modelo 55 / 65)
      - CTe (modelo 57)
      - NFS-e (padrão ABRASF — prefeituras antigas)
      - NFS-e (padrão NACIONAL SPED — modelo novo, obrigatório)
    """
    tag = root.tag.lower()
    # Detecta NFSe SPED pela tag raiz + namespace
    if "nfse" in tag or "abrasf" in tag or "sped" in tag:
        return "NFS-e"
    if "cte" in tag:
        return "CTe"
    if "nfce" in tag or "nfe" in tag:
        ide = root.find(".//{http://www.portalfiscal.inf.br/nfe}ide")
        if ide is not None:
            tp_imp = ide.findtext("{http://www.portalfiscal.inf.br/nfe}tpImp", default="1")
            if tp_imp == "4":
                return "NFCe"
        return "NFe"
    return "Desconhecido"


# ────────────────────────────────────────────────────────────────────────────
# parsers específicos
# ────────────────────────────────────────────────────────────────────────────

def _parse_nfe(root: ET.Element) -> dict[str, Any]:
    N = "{http://www.portalfiscal.inf.br/nfe}"

    ide      = root.find(f".//{N}ide")
    emit     = root.find(f".//{N}emit")
    dest     = root.find(f".//{N}dest")
    total    = root.find(f".//{N}total/{N}ICMSTot")
    inf_nfe  = root.find(f".//{N}infNFe")
    itens    = root.findall(f".//{N}det")

    # Chave de acesso (atributo Id da tag infNFe, sem prefixo "NFe")
    chave = ""
    if inf_nfe is not None:
        id_attr = inf_nfe.attrib.get("Id", "")
        chave = id_attr.replace("NFe", "", 1).strip()

    # Emitente
    emit_nome  = _text(emit.find(f"{N}xNome")) if emit is not None else ""
    emit_cnpj  = _text(emit.find(f"{N}CNPJ"))  if emit is not None else ""
    emit_cpf   = _text(emit.find(f"{N}CPF"))   if emit is not None else ""
    emit_uf    = _text(emit.find(f".//{N}enderEmit/{N}UF")) if emit is not None else ""

    # Destinatário
    dest_nome  = _text(dest.find(f"{N}xNome")) if dest is not None else ""
    dest_doc   = _text(dest.find(f"{N}CNPJ")) or _text(dest.find(f"{N}CPF")) or _text(dest.find(f"{N}idEstrangeiro")) if dest is not None else ""
    dest_uf    = _text(dest.find(f".//{N}enderDest/{N}UF")) if dest is not None else ""

    return {
        "tipo":     _detectar_tipo(root),
        "chave":    chave,
        "numero":   _text(ide.find(f"{N}nNF")) if ide is not None else "",
        "serie":    _text(ide.find(f"{N}serie")) if ide is not None else "",
        "data":     _formatar_data(_text(ide.find(f"{N}dhEmi")) or _text(ide.find(f"{N}dEmi"))) if ide is not None else "",
        "emitente_nome":  emit_nome,
        "emitente_doc":   _formatar_doc(emit_cnpj or emit_cpf),
        "emitente_uf":    emit_uf,
        "dest_nome":      dest_nome or "(não informado)",
        "dest_doc":       _formatar_doc(dest_doc),
        "dest_uf":        dest_uf,
        "valor_total":    _formatar_valor(_text(total.find(f"{N}vNF")) if total is not None else "0"),
        "valor_produtos": _formatar_valor(_text(total.find(f"{N}vProd")) if total is not None else "0"),
        "icms":           _formatar_valor(_text(total.find(f"{N}vICMS")) if total is not None else "0"),
        "itens":          len(itens),
    }


def _parse_cte(root: ET.Element) -> dict[str, Any]:
    N = "{http://www.portalfiscal.inf.br/cte}"

    ide     = root.find(f".//{N}ide")
    emit    = root.find(f".//{N}emit")
    rem     = root.find(f".//{N}rem")
    dest    = root.find(f".//{N}dest")
    v_prest = root.find(f".//{N}vPrest")
    inf_cte = root.find(f".//{N}infCte")
    inf_nfe = root.find(f".//{N}infCTe")
    inf     = inf_cte or inf_nfe

    chave = ""
    if inf is not None:
        id_attr = inf.attrib.get("Id", "")
        chave = id_attr.replace("CTe", "", 1).strip()

    # Emitente
    emit_nome = _text(emit.find(f"{N}xNome")) if emit is not None else ""
    emit_doc  = _text(emit.find(f"{N}CNPJ")) or _text(emit.find(f"{N}CPF")) if emit is not None else ""

    # Remetente
    rem_nome = _text(rem.find(f"{N}xNome")) if rem is not None else ""
    rem_doc  = _text(rem.find(f".//{N}CNPJ") or rem.find(f".//{N}CPF")) if rem is not None else ""

    # Destinatário
    dest_nome = _text(dest.find(f"{N}xNome")) if dest is not None else ""
    dest_doc  = _text(dest.find(f".//{N}CNPJ") or dest.find(f".//{N}CPF")) if dest is not None else ""

    valor = _text(v_prest.find(f"{N}vTPrest")) if v_prest is not None else "0"

    return {
        "tipo":     "CTe",
        "chave":    chave,
        "numero":   _text(ide.find(f"{N}nCT")) if ide is not None else "",
        "serie":    _text(ide.find(f"{N}serie")) if ide is not None else "",
        "data":     _formatar_data(_text(ide.find(f"{N}dhEmi"))) if ide is not None else "",
        "emitente_nome":  emit_nome,
        "emitente_doc":   _formatar_doc(emit_doc),
        "emitente_uf":    _text(emit.find(f".//{N}enderEmit/{N}UF")) if emit is not None else "",
        "dest_nome":      rem_nome or dest_nome or "(não informado)",
        "dest_doc":       _formatar_doc(rem_doc or dest_doc),
        "dest_uf":        "",
        "valor_total":    _formatar_valor(valor),
        "valor_produtos": "",
        "icms":           _formatar_valor(_text(v_prest.find(f"{N}vICMS")) if v_prest is not None else "0"),
        "itens":          0,
    }


# ────────────────────────────────────────────────────────────────────────────
# API pública
# ────────────────────────────────────────────────────────────────────────────

def _parse_nfse(root: ET.Element) -> dict[str, Any]:
    """Parser de NFS-e no padrão ABRASF (maioria dos municípios brasileiros).

    Estrutura esperada:
      <CompNfse> <Nfse> <InfNfse Id="NFS...">
        <Numero>...</Numero>
        <Serie>...</Serie>
        <DataEmissao>...</DataEmissao>
        <PrestadorServico>
          <IdentificacaoPrestador><Cnpj>...</Cnpj>...</IdentificacaoPrestador>
          <RazaoSocial>...</RazaoSocial>
          <Endereco><Uf>...</Uf>...</Endereco>
        </PrestadorServico>
        <TomadorServico>
          <IdentificacaoTomador>
            <CpfCnpj><Cnpj>...</Cnpj> ou <Cpf>...</Cpf></CpfCnpj>
          </IdentificacaoTomador>
          <RazaoSocial>...</RazaoSocial>
          <Endereco><Uf>...</Uf>...</Endereco>
        </TomadorServico>
        <Servico>
          <Valores>
            <ValorServicos>1000.00</ValorServicos>
            <ValorIss>50.00</ValorIss>
          </Valores>
          <ItemListaServico>...</ItemListaServico>
          <Discriminacao>...</Discriminacao>
        </Servico>
        <ValorCredito>0.00</ValorCredito>
      </InfNfse> </Nfse> </CompNfse>
    """
    N = f"{{{NS_ABRASF}}}"
    # Procura o InfNfse em qualquer profundidade, com qualquer namespace
    inf = root.find(f".//{N}InfNfse")
    if inf is None:
        for el in root.iter():
            tag_local = el.tag.split("}")[-1] if "}" in el.tag else el.tag
            if tag_local == "InfNfse":
                inf = el
                break
    if inf is None:
        raise ValueError("XML NFS-e sem tag InfNfse")

    def _find_local(parent, name):
        """Busca filho ignorando namespace."""
        if parent is None:
            return None
        for child in parent:
            tag_local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if tag_local == name:
                return child
        return None

    def _text_local(parent, name, default=""):
        el = _find_local(parent, name)
        return el.text.strip() if el is not None and el.text else default

    # Chave de acesso do atributo Id
    id_attr = inf.attrib.get("Id", "")
    chave = id_attr.replace("NFS", "", 1).replace("nfse", "", 1).strip()

    # Dados básicos
    numero = _text_local(inf, "Numero")
    serie  = _text_local(inf, "Serie")
    data   = _formatar_data(_text_local(inf, "DataEmissao"))

    # Prestador
    prestador   = _find_local(inf, "PrestadorServico")
    prest_id    = _find_local(prestador, "IdentificacaoPrestador") if prestador is not None else None
    prest_doc   = ""
    if prest_id is not None:
        prest_doc = _text_local(prest_id, "Cnpj") or _text_local(prest_id, "Cpf")
    prest_nome   = _text_local(prestador, "RazaoSocial") if prestador is not None else ""
    prest_ender  = _find_local(prestador, "Endereco") if prestador is not None else None
    prest_uf     = _text_local(prest_ender, "Uf") if prest_ender is not None else ""

    # Tomador (ABRASF)
    tomador   = _find_local(inf, "TomadorServico")
    tom_id    = _find_local(tomador, "IdentificacaoTomador") if tomador is not None else None
    tom_doc   = ""
    if tom_id is not None:
        cpfcnpj = _find_local(tom_id, "CpfCnpj")
        if cpfcnpj is not None:
            tom_doc = _text_local(cpfcnpj, "Cnpj") or _text_local(cpfcnpj, "Cpf")
    tom_nome   = _text_local(tomador, "RazaoSocial") if tomador is not None else ""
    tom_ender  = _find_local(tomador, "Endereco") if tomador is not None else None
    tom_uf     = _text_local(tom_ender, "Uf") if tom_ender is not None else ""

    # Serviço
    servico        = _find_local(inf, "Servico")
    valores        = _find_local(servico, "Valores") if servico is not None else None
    valor_servicos = _text_local(valores, "ValorServicos", "0") if valores is not None else "0"
    valor_iss      = _text_local(valores, "ValorIss", "0") if valores is not None else "0"
    iss_retido     = _text_local(servico, "IssRetido", "2") if servico is not None else "2"
    item_servico   = _text_local(servico, "ItemListaServico") if servico is not None else ""

    valor_total = valor_servicos  # NFS-e: total = valor dos serviços

    return {
        "tipo":     "NFS-e",
        "chave":    chave,
        "numero":   numero,
        "serie":    serie,
        "data":     data,
        "emitente_nome":  prest_nome,
        "emitente_doc":   _formatar_doc(prest_doc),
        "emitente_uf":    prest_uf,
        "dest_nome":      tom_nome or "(não informado)",
        "dest_doc":       _formatar_doc(tom_doc),
        "dest_uf":        tom_uf,
        "valor_total":    _formatar_valor(valor_total),
        "valor_produtos": _formatar_valor(valor_total),
        "icms":           _formatar_valor(0),
        "iss":            _formatar_valor(valor_iss),
        "iss_retido":     "Sim" if iss_retido == "1" else "Não",
        "item_servico":   item_servico,
        "itens":          1,
    }


def _parse_nfse_sped(root: ET.Element) -> dict[str, Any]:
    """Parser de NFS-e no padrão NACIONAL SPED (modelo novo, obrigatório desde 2026).

    Estrutura esperada:
      <NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
        <infNFSe Id="NFS...">
          <xLocEmi>...</xLocEmi>
          <nNFSe>...</nNFSe>
          <dhProc>2026-01-15T10:30:00-03:00</dhProc>
          <emit>
            <CNPJ>...</CNPJ>
            <xNome>...</xNome>
            <enderNac>
              <UF>ES</UF>
            </enderNac>
          </emit>
          <DPS>
            <infDPS Id="DPS...">
              <serie>...</serie>
              <nDPS>...</nDPS>
              <dCompet>2026-01-15</dCompet>
              <prest>
                <CNPJ>...</CNPJ>
                <regTrib>...</regTrib>
              </prest>
              <toma>
                <CNPJ>...</CNPJ>  ou <CPF>...</CPF>
                <xNome>...</xNome>
                <end>
                  <endNac>
                    <cMun>...</cMun>
                    <CEP>...</CEP>
                  </endNac>
                </end>
              </toma>
              <serv>
                <cServ>
                  <cTribNac>...</cTribNac>
                  <xDescServ>...</xDescServ>
                </cServ>
              </serv>
              <valores>
                <vServPrest>
                  <vServ>920.00</vServ>
                </vServPrest>
                <trib>...</trib>
              </valores>
            </infDPS>
          </DPS>
        </infNFSe>
        <Signature>...</Signature>
      </NFSe>

    OBS: existe também <valores><vLiq>920.00</vLiq></valores> direto em infNFSe
         (resumo), mas os dados completos estão no <DPS><infDPS>.
    """
    N = f"{{{NS_SPED}}}"

    def _find_local(parent, name):
        if parent is None:
            return None
        for child in parent:
            tag_local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if tag_local == name:
                return child
        return None

    def _text_local(parent, name, default=""):
        el = _find_local(parent, name)
        return el.text.strip() if el is not None and el.text else default

    def _all_local(parent, name):
        if parent is None:
            return []
        return [c for c in parent
                if (c.tag.split("}")[-1] if "}" in c.tag else c.tag) == name]

    # Encontra infNFSe em qualquer profundidade
    inf = root.find(f".//{N}infNFSe")
    if inf is None:
        for el in root.iter():
            tag_local = el.tag.split("}")[-1] if "}" in el.tag else el.tag
            if tag_local.lower() == "infnfse":
                inf = el
                break
    if inf is None:
        raise ValueError("XML NFS-e SPED sem tag infNFSe")

    # Chave
    id_attr = inf.attrib.get("Id", "")
    chave = id_attr.replace("NFS", "", 1).strip()

    # Número, local emissão
    numero   = _text_local(inf, "nNFSe")
    local_em = _text_local(inf, "xLocEmi")
    dh_proc  = _text_local(inf, "dhProc")

    # Emitente (tag <emit>)
    emit     = _find_local(inf, "emit")
    emit_doc = ""
    if emit is not None:
        emit_doc = _text_local(emit, "CNPJ") or _text_local(emit, "CPF")
    emit_nome = _text_local(emit, "xNome")
    emit_ender = _find_local(emit, "enderNac") if emit is not None else None
    emit_uf   = _text_local(emit_ender, "UF") if emit_ender is not None else ""
    if not emit_uf and emit is not None:
        # Pode estar em enderExt ao invés de enderNac
        enderExt = _find_local(emit, "enderExt")
        if enderExt is not None:
            emit_uf = _text_local(enderExt, "UF") or _text_local(enderExt, "cPais")

    # DPS (Declaração de Prestação de Serviço) — onde estão os dados completos
    dps = _find_local(inf, "DPS")
    inf_dps = _find_local(dps, "infDPS") if dps is not None else None

    serie  = ""
    d_compet = ""
    servico_descricao = ""
    item_servico = ""
    valor_servico = "0"
    valor_iss = "0"

    if inf_dps is not None:
        serie  = _text_local(inf_dps, "serie")
        d_compet = _text_local(inf_dps, "dCompet")
        servico = _find_local(inf_dps, "serv")
        c_serv = _find_local(servico, "cServ") if servico is not None else None
        if c_serv is not None:
            item_servico = _text_local(c_serv, "cTribNac")
            servico_descricao = _text_local(c_serv, "xDescServ")
        valores = _find_local(inf_dps, "valores")
        if valores is not None:
            v_serv_prest = _find_local(valores, "vServPrest")
            if v_serv_prest is not None:
                valor_servico = _text_local(v_serv_prest, "vServ", "0")
            # ISS dentro de trib/tribMun ou direto
            trib = _find_local(valores, "trib")
            trib_mun = _find_local(trib, "tribMun") if trib is not None else None
            if trib_mun is not None:
                valor_iss = _text_local(trib_mun, "vISSQN", "0") or valor_iss
            # Se não achou, tenta vISSQN direto
            if valor_iss == "0":
                valor_iss = _text_local(valores, "vISSQN", "0")

    # Fallback: <valores><vLiq> direto no infNFSe
    if valor_servico == "0":
        valores_resumo = _find_local(inf, "valores")
        if valores_resumo is not None:
            valor_servico = _text_local(valores_resumo, "vLiq", "0")

    # Data emissão: usa dCompet do DPS se disponível, senão dhProc
    data = _formatar_data(d_compet or dh_proc)

    # Tomador (do DPS)
    toma = _parse_nfse_toma(inf_dps)
    tom_nome = toma["nome"] or "(não informado)"
    tom_doc  = toma["doc"]
    tom_uf   = toma["uf"]

    return {
        "tipo":     "NFS-e",
        "chave":    chave,
        "numero":   numero,
        "serie":    serie,
        "data":     data,
        "local":    local_em,
        "emitente_nome":  emit_nome,
        "emitente_doc":   _formatar_doc(emit_doc),
        "emitente_uf":    emit_uf,
        "dest_nome":      tom_nome,
        "dest_doc":       tom_doc,
        "dest_uf":        tom_uf,
        "valor_total":    _formatar_valor(valor_servico),
        "valor_produtos": _formatar_valor(valor_servico),
        "icms":           _formatar_valor(0),
        "iss":            _formatar_valor(valor_iss),
        "iss_retido":     "",
        "item_servico":   item_servico,
        "descricao":      servico_descricao[:200],
        "itens":          1,
    }


def _parse_nfse_toma(inf_dps: ET.Element) -> dict:
    """Extrai dados do tomador (destinatário) do DPS SPED."""
    if inf_dps is None:
        return {"nome": "", "doc": "", "uf": ""}
    N = f"{{{NS_SPED}}}"
    toma = inf_dps.find(f"{N}toma")
    if toma is None:
        # tenta local name
        for child in inf_dps:
            t = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if t == "toma":
                toma = child
                break
    if toma is None:
        return {"nome": "", "doc": "", "uf": ""}
    def _find_local(parent, name):
        for child in parent:
            t = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if t == name:
                return child
        return None
    def _text_local(parent, name, default=""):
        el = _find_local(parent, name)
        return el.text.strip() if el is not None and el.text else default
    doc = _text_local(toma, "CNPJ") or _text_local(toma, "CPF")
    nome = _text_local(toma, "xNome")
    end = _find_local(toma, "end")
    uf = ""
    if end is not None:
        end_nac = _find_local(end, "endNac")
        if end_nac is not None:
            uf = _text_local(end_nac, "UF") or _text_local(end_nac, "cPais")
        end_ext = _find_local(end, "endExt")
        if not uf and end_ext is not None:
            uf = _text_local(end_ext, "cPais")
    return {"nome": nome, "doc": _formatar_doc(doc), "uf": uf}


def ler_xml(caminho: str | Path) -> dict[str, Any]:
    """Lê um XML fiscal e devolve um dicionário com os campos extraídos."""
    caminho = Path(caminho)
    try:
        tree = ET.parse(str(caminho))
        root = tree.getroot()
    except ET.ParseError as e:
        return {
            "tipo": "ERRO",
            "arquivo": caminho.name,
            "erro": f"XML inválido: {e}",
        }

    try:
        # Detecta o schema de NFS-e (SPED nacional é o novo padrão obrigatório)
        ns_tag = root.tag
        if "sped" in ns_tag.lower():
            dados = _parse_nfse_sped(root)
        elif "nfse" in ns_tag.lower() or "abrasf" in ns_tag.lower():
            dados = _parse_nfse(root)
        elif "cte" in ns_tag.lower():
            dados = _parse_cte(root)
        else:
            dados = _parse_nfe(root)
    except Exception as e:
        return {
            "tipo": "ERRO",
            "arquivo": caminho.name,
            "erro": f"Falha ao extrair dados: {e}",
        }

    dados["arquivo"] = caminho.name
    dados["caminho"] = str(caminho)
    return dados


def ler_pasta(caminho: str | Path) -> list[dict[str, Any]]:
    """Lê todos os .xml de uma pasta (não recursivo)."""
    caminho = Path(caminho)
    if not caminho.is_dir():
        return []
    resultados = []
    for arq in sorted(caminho.glob("*.xml")):
        resultados.append(ler_xml(arq))
    return resultados


def resumo(resultados: list[dict[str, Any]]) -> str:
    """Linha(s) resumindo os resultados para o log."""
    if not resultados:
        return "Nenhum XML lido."
    ok = [r for r in resultados if r.get("tipo") != "ERRO"]
    erros = [r for r in resultados if r.get("tipo") == "ERRO"]
    tipos: dict[str, int] = {}
    for r in ok:
        tipos[r["tipo"]] = tipos.get(r["tipo"], 0) + 1
    linhas = [f"Lidos: {len(resultados)} XML(s) ({len(ok)} OK, {len(erros)} com erro)."]
    if tipos:
        linhas.append("Tipos: " + ", ".join(f"{k}={v}" for k, v in tipos.items()))
    total = sum(
        float(r.get("valor_total", "R$ 0").replace("R$", "").replace(".", "").replace(",", ".") or 0)
        for r in ok
    )
    linhas.append(f"Valor total: R$ {total:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
    return "\n".join(linhas)
