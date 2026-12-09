def encontrar_coluna(df, *nomes):

    colunas = {
        str(c).strip().lower(): c
        for c in df.columns
    }

    for nome in nomes:
        nome = nome.strip().lower()

        if nome in colunas:
            return colunas[nome]

    return None


def converter_valor(coluna):
    """
    Converte:
    1.234,56 -> 1234.56
    """

    return (
        coluna.astype(str)
              .str.strip()
              .str.replace(".", "", regex=False)
              .str.replace(",", ".", regex=False)
              .replace("", "0")
              .astype(float)
    )


def padronizar_colunas(df):

    df.columns = (
        df.columns
        .astype(str)
        .str.strip()          # remove espaços no início e fim
        .str.lower()
    )

    return df


def somente_numeros(texto):
    """
    Mantém apenas números.
    """

    return "".join(filter(str.isdigit, str(texto)))


def limpar_dataframe(df):
    """
    Remove linhas totalmente vazias.
    """

    return df.dropna(how="all").reset_index(drop=True)