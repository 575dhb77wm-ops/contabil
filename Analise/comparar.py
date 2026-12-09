from .util import converter_valor


def comparar(excel, pdf):

    excel["valor total"] = converter_valor(excel["valor total"])
    pdf["valor total"] = converter_valor(pdf["valor total"])

    pdf = (
        pdf.groupby("num", as_index=False)
           .agg({"valor total": "sum"})
    )

    comparacao = excel.merge(
        pdf,
        on="num",
        how="outer",
        suffixes=("_excel", "_pdf"),
        indicator=True
    )

    return comparacao