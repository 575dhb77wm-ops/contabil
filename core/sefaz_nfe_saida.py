"""
NFe de Saída — Distribuição por NSU (notas EMITIDAS pela empresa).

Endpoint: https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx

Mesma implementação da NFe de Entrada. A diferença é o certificado:
o CNPJ do certificado é o EMITENTE, e a SEFAZ retorna as NF-e em que ele aparece
como emitente (ou envolvido como transportador/etc).

Reusa o loop_nsu do sefaz_nfe_nsu (otimizado com retry, validação, etc.).
"""
from .sefaz_nfe_nsu import loop_nsu  # noqa: F401
