"""
Leitura de PDF de NFC-e.

Reescrito para usar SOMENTE pdfplumber (sem camelot/playa) — compatível
com build PyInstaller one-file.
"""
import pandas as pd
import pdfplumber


def ler_pdf(caminho):
    """Lê o PDF e devolve um DataFrame com colunas [num, valor total]."""

    dados = []

    with pdfplumber.open(caminho) as pdf:
        total_paginas = len(pdf.pages)

    for pagina in range(1, total_paginas + 1):
        print(f"Lendo página {pagina}/{total_paginas}")

        with pdfplumber.open(caminho) as pdf:
            page = pdf.pages[pagina - 1]
            tabelas = page.extract_tables() or []

        for tabela in tabelas:
            # tabela é list[list[str]] — converter para DataFrame
            if not tabela or len(tabela) < 2:
                continue
            try:
                df = pd.DataFrame(tabela)
            except Exception:
                continue

            linha_cabecalho = None
            for indice, linha in df.iterrows():
                valores = [str(v).strip() if v is not None else "" for v in linha]
                if "Nota" in valores and "Valor Contábil" in valores:
                    linha_cabecalho = indice
                    break

            if linha_cabecalho is None:
                continue

            # Dados começam depois do cabeçalho
            df_dados = df.iloc[linha_cabecalho + 1:].copy()

            # Colunas: índice 3 = Nota, índice 10 = Valor Contábil
            if df_dados.shape[1] <= 10:
                continue

            parcial = df_dados.iloc[:, [3, 10]].copy()
            parcial.columns = ["num", "valor total"]
            dados.append(parcial)

    if not dados:
        return pd.DataFrame(columns=["num", "valor total"])

    resultado = pd.concat(dados, ignore_index=True)

    resultado["num"] = resultado["num"].astype(str).str.strip()
    resultado["valor total"] = resultado["valor total"].astype(str).str.strip()

    # Mantém somente notas numéricas
    resultado = resultado[resultado["num"].str.fullmatch(r"\d+")]

    return resultado
