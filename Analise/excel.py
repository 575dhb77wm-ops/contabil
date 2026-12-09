import pandas as pd

from .util import (
    encontrar_coluna,
    padronizar_colunas
)


def ler_excel(caminho):

    print("Abas encontradas:", pd.ExcelFile(caminho).sheet_names)

    df = pd.read_excel(
        caminho,
        sheet_name="NFC",
        header=0
    )

    df = padronizar_colunas(df)

    print(df.columns.tolist())

    col_nota = encontrar_coluna(
        df,
        "numero",
        "num",
        "número"
    )

    col_valor = encontrar_coluna(
        df,
        "valor_total",
        "valor total"
    )

    df = df.rename(columns={
        col_nota: "num",
        col_valor: "valor total"
    })

    return df