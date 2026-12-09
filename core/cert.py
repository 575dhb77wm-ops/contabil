"""
Conversão de certificado .pfx → arquivos .pem.

Os endpoints da SEFAZ exigem mTLS, e o `requests` aceita tuplas PEM.

Segurança:
  - Cache vai para %LOCALAPPDATA%\\FaciliteContabil\\certs\\ (não %TEMP%)
  - **Chave privada em disco fica em PEM sem senha** (PEM plaintext tradicional)
  - No Windows, o ACL do diretório de cache é restrito só ao usuário atual
    (via `icacls /inheritance:r`) — esse é o controle de acesso real
  - Validade do cache controlada por SHA-256 do .pfx; conteúdo muda → reconverte

Por que NÃO cifrar a chave em disco:
  - O `requests` (urllib3) não tem API pra passar passphrase do `.pem`.
    Manter `.pem` cifrado faz o TLS cliente falhar com
    "Client private key is encrypted, password is required".
  - Cifragem genuína exigiria senha mestra do app (próxima iteração), e
    sem ela a passphrase precisa estar em memória pra passar pro requests
    → anula a cifragem em disco.
  - O ACL do NTFS já garante que **outros usuários** do PC não leem o cache.
    Esse é o teto de proteção razoável sem senha mestra.
"""
from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import threading
from pathlib import Path

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    pkcs12,
)

_LOCK = threading.Lock()
_SYSTEM = platform.system()


# ─────────────────────────────────────────────────────────────
# Pasta de cache: por-usuário, fora de %TEMP%
# ─────────────────────────────────────────────────────────────

def _cache_base() -> Path:
    """Pasta onde o cache de certificados é mantido."""
    if _SYSTEM == "Windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        p = Path(base) / "FaciliteContabil" / "certs"
    else:
        p = Path.home() / ".facilite_contabil" / "certs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _restringir_permissoes_windows(pasta: Path) -> None:
    """Quebra herança de ACL no diretório (Windows) ou chmod 700 (outros).

    Best-effort: se falhar, o cache continua dentro de LOCALAPPDATA (que já
    é por-usuário), só não fica com ACL endurecido.
    """
    if _SYSTEM != "Windows":
        try:
            pasta.chmod(0o700)
        except Exception:
            pass
        return

    try:
        usuario = os.environ.get("USERNAME")
        if usuario:
            subprocess.run(
                ["icacls", str(pasta), "/inheritance:r",
                 "/grant:r", f"{usuario}:(OI)(CI)F"],
                check=False, capture_output=True, timeout=10,
            )
    except Exception:
        pass


def _cache_paths(emp) -> tuple[Path, Path, Path]:
    """(cert_pem, key_pem, marker) — cache durável em LOCALAPPDATA."""
    pfx_path = Path(emp.certificado_pfx)
    h = hashlib.sha256(pfx_path.read_bytes()).hexdigest()[:16]
    cache_dir = _cache_base()
    _restringir_permissoes_windows(cache_dir)
    eid = emp.id or "dfe"
    return (
        cache_dir / f"{eid}_{h}_cert.pem",
        cache_dir / f"{eid}_{h}_key.pem",
        cache_dir / f"{eid}_{h}.marker",
    )


def garantir_certificado(emp) -> tuple[str, str]:
    """Garante que o .pfx da empresa está convertido em PEM (cache durável).

    Returns: (cert_pem_path, key_pem_path). Ambos em PEM sem senha.

    O cache é invalidado se o conteúdo do .pfx mudar (SHA-256 do arquivo).
    A chave privada em disco depende do ACL do diretório para acesso restrito.
    """
    with _LOCK:
        if not emp.certificado_pfx or not os.path.exists(emp.certificado_pfx):
            raise FileNotFoundError(f"Certificado não encontrado: {emp.certificado_pfx!r}")

        cert_pem, key_pem, marker = _cache_paths(emp)

        pfx_hash = hashlib.sha256(Path(emp.certificado_pfx).read_bytes()).hexdigest()
        if (
            cert_pem.exists()
            and key_pem.exists()
            and marker.exists()
            and marker.read_text() == pfx_hash
        ):
            return str(cert_pem), str(key_pem)

        # Converte do .pfx
        dados = Path(emp.certificado_pfx).read_bytes()
        private_key, certificate, _ = pkcs12.load_key_and_certificates(
            dados, emp.certificado_senha.encode("utf-8")
        )
        if private_key is None:
            raise RuntimeError("Chave privada não encontrada no PFX.")
        if certificate is None:
            raise RuntimeError("Certificado não encontrado no PFX.")

        # Certificado (público) → texto puro em disco
        cert_pem.write_bytes(certificate.public_bytes(Encoding.PEM))
        # Chave privada → texto puro em disco (acesso controlado por ACL do diretório)
        key_pem.write_bytes(
            private_key.private_bytes(
                encoding=Encoding.PEM,
                format=PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=NoEncryption(),
            )
        )

        marker.write_text(pfx_hash)
        return str(cert_pem), str(key_pem)
