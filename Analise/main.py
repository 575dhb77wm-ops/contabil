import pandas as pd
import numpy as np

from .excel import ler_excel
from .pdf import ler_pdf


def executar(excel_path: str, pdf_path: str) -> str:
    """Executa o pipeline de comparação e devolve o texto do relatório."""
    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    with redirect_stdout(buf):
        excel = ler_excel(excel_path)
        pdf = ler_pdf(pdf_path)

        print("Excel:")
        print(excel.head())
        print("\nPDF:")
        print(pdf.head())

        excel["num"] = (
            pd.to_numeric(excel["num"], errors="coerce")
            .astype("Int64")
            .astype(str)
        )
        pdf["num"] = (
            pd.to_numeric(pdf["num"], errors="coerce")
            .astype("Int64")
            .astype(str)
        )

        excel["valor total"] = pd.to_numeric(excel["valor total"], errors="coerce")
        pdf["valor total"] = (
            pdf["valor total"]
            .astype(str)
            .str.strip()
            .str.replace(".", "", regex=False)
            .str.replace(",", ".", regex=False)
        )
        pdf["valor total"] = pd.to_numeric(pdf["valor total"], errors="coerce")

        excel = excel.groupby("num", as_index=False).agg({"valor total": "sum"}).rename(columns={"valor total": "valor total_excel"})
        pdf = pdf.groupby("num", as_index=False).agg({"valor total": "sum"}).rename(columns={"valor total": "valor total_pdf"})

        comparacao = excel.merge(pdf, on="num", how="outer", indicator=True)

        somente_excel = comparacao[comparacao["_merge"] == "left_only"]
        somente_pdf = comparacao[comparacao["_merge"] == "right_only"]
        divergencias = comparacao[
            (comparacao["_merge"] == "both")
            & (~np.isclose(comparacao["valor total_excel"], comparacao["valor total_pdf"], atol=0.01))
        ]

        print("\nNotas apenas no Excel:")
        print(somente_excel[["num", "valor total_excel"]])
        print("\nNotas apenas no PDF:")
        print(somente_pdf[["num", "valor total_pdf"]])
        print("\nValores divergentes:")
        print(divergencias[["num", "valor total_excel", "valor total_pdf"]])

    return buf.getvalue()


# =========================
# 1. CAMINHOS DOS ARQUIVOS
# =========================

caminho_excel = (
    r"C:\Users\lozer\PycharmProjects\PythonProject"
    r"\Analise\arquivos\dados.xlsx"
)

caminho_pdf = (
    r"C:\Users\lozer\PycharmProjects\PythonProject"
    r"\Analise\arquivos\documento.pdf"
)


# =========================
# 2. LER OS ARQUIVOS
# =========================
