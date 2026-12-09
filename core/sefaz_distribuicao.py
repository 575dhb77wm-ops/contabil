"""
Distribuição DF-e unificada — busca diretamente na SEFAZ via certificado,
sem precisar de arquivo de chaves. Filtra pelos modelos escolhidos (55/65/57/evento).

Endpoint: https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx

A SEFAZ autoriza o CNPJ do certificado a baixar **todos** os documentos
fiscais em que ele aparece. Aqui escolhemos quais salvar baseado em `emp.modelos`.

Reusa o loop_nsu do sefaz_nfe_nsu (já otimizado com retry, validação, etc.).
"""
from __future__ import annotations

from pathlib import Path

from .sefaz_nfe_nsu import loop_nsu, loop_periodo  # noqa: F401
from .config import Empresa


def loop_distribuicao(
    emp: Empresa,
    arquivo_nsu: Path,
    log=print,
    parar=None,
    nsu_inicial: str | None = None,
    salvar_nsu: bool = True,
) -> None:
    """Loop contínuo usando apenas certificado + filtro de modelos."""
    loop_nsu(emp, arquivo_nsu, log=log, parar=parar,
             nsu_inicial=nsu_inicial, salvar_nsu=salvar_nsu)


def loop_distribuicao_periodo(
    emp: Empresa,
    arquivo_nsu: Path,
    data_inicio: str,
    data_fim: str,
    log=print,
    parar=None,
) -> None:
    """Loop por período (data início × data fim) usando apenas certificado."""
    loop_periodo(emp, arquivo_nsu, data_inicio, data_fim, log=log, parar=parar)
