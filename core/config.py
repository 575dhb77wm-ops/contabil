"""
Cadastro de empresas e configurações persistentes (empresas.json).

Resolve o problema de paths fixos: cada empresa tem seu próprio certificado,
CNPJ, UF, ambiente e tipo de serviço. A GUI lê/edita este arquivo.

Onde o arquivo é salvo:
  - Windows: %LOCALAPPDATA%\\FaciliteContabil\\empresas.json
              (evita o bug de sumir quando o .exe é executado a partir de
              um pacote PyInstaller — antes salvava no _MEIPASS e o PyInstaller
              limpava entre execuções).
"""
from __future__ import annotations

import json
import os
import platform
from dataclasses import asdict, dataclass, field
from pathlib import Path


def _local_data_dir() -> Path:
    """Pasta por-usuário onde o app persiste dados (fora do .exe)."""
    if platform.system() == "Windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        p = Path(base) / "FaciliteContabil"
    else:
        p = Path.home() / ".facilite_contabil"
    p.mkdir(parents=True, exist_ok=True)
    return p


# Caminho canônico persistente (fora do .exe)
ARQUIVO_EMPRESAS = _local_data_dir() / "empresas.json"

# Tipos de serviço suportados por empresa
TIPOS_SERVICO = ("nfe_nsu", "nfe_saida", "cte_nsu", "nfce_nsu")

# Modelos de documento fiscal (usados como filtro na distribuição por NSU)
MODELOS_DOCUMENTO = (
    ("55", "NF-e  (modelo 55)"),
    ("65", "NFC-e (modelo 65)"),
    ("57", "CT-e  (modelo 57)"),
    ("evento", "Eventos"),
)


@dataclass
class Empresa:
    id: str
    nome: str
    cnpj: str
    uf: str = "32"
    ambiente: str = "1"  # 1=produção, 2=homologação
    certificado_pfx: str = ""
    certificado_senha: str = ""
    tipos: list[str] = field(default_factory=list)
    pasta_xml: str = "downloads"
    # Filtro de modelos a salvar quando usar distribuição por NSU.
    # Opções: "55"=NF-e, "65"=NFC-e, "57"=CT-e, "evento".
    # Vazio = salva tudo (comportamento original).
    modelos: list[str] = field(default_factory=list)
    url: str = ""
    intervalo: int = 30  # segundos entre consultas

    def url_nfe(self) -> str:
        """Endpoint NFe/NFCe (porta 443, HTTPS)."""
        return "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"

    def url_cte(self) -> str:
        """Endpoint CTe (porta 80, HTTP)."""
        return "http://www1.cte.fazenda.gov.br/CTeDistribuicaoDFe/CTeDistribuicaoDFe.asmx"

    # Compat: alguns pontos legados do código ainda chamam url_padrao().
    # Resolve pra NFe por padrão (caso mais comum).
    def url_padrao(self) -> str:
        return self.url_nfe()


def carregar() -> list[Empresa]:
    if not ARQUIVO_EMPRESAS.exists():
        return []
    try:
        dados = json.loads(ARQUIVO_EMPRESAS.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [Empresa(**d) for d in dados]


def salvar(empresas: list[Empresa]) -> None:
    ARQUIVO_EMPRESAS.write_text(
        json.dumps([asdict(e) for e in empresas], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def buscar_por_id(empresas: list[Empresa], id_: str) -> Empresa | None:
    for e in empresas:
        if e.id == id_:
            return e
    return None