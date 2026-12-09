"""
NFCe de Entrada — Distribuição por NSU direto na SEFAZ (sem chaves.txt).

Usa o mesmo endpoint da NFe (NFeDistribuicaoDFe) mas filtra apenas
documentos do modelo 65 (NFCe).

Reusa o loop_nsu de NFe, forçando o filtro de modelo "65".
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from .sefaz_nfe_nsu import loop_nsu, loop_periodo
from .config import Empresa


def loop_nfce_nsu(
    emp: Empresa,
    arquivo_nsu: Path,
    log=print,
    parar=None,
    nsu_inicial: str | None = None,
    salvar_nsu: bool = True,
) -> None:
    """Loop NSU para NFCe — força filtro de modelo 65."""
    # Garante que o filtro é "65" (NFCe), preservando outros campos
    emp_filtrado = replace(emp, modelos=["65"])
    log(f"[NFCe-NSU] {emp.nome} — filtro: somente NFCe (modelo 65)")
    loop_nsu(emp_filtrado, arquivo_nsu, log=log, parar=parar,
             nsu_inicial=nsu_inicial, salvar_nsu=salvar_nsu)


def loop_nfce_periodo(
    emp: Empresa,
    arquivo_nsu: Path,
    data_inicio: str,
    data_fim: str,
    log=print,
    parar=None,
) -> None:
    """Loop por período para NFCe — força filtro de modelo 65."""
    emp_filtrado = replace(emp, modelos=["65"])
    log(f"[NFCe-Período] {emp.nome} — filtro: somente NFCe (modelo 65)")
    loop_periodo(emp_filtrado, arquivo_nsu, data_inicio, data_fim,
                 log=log, parar=parar)
