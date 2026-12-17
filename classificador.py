"""Classificação de chamados em português pela linha de comando."""

import argparse
import csv
from pathlib import Path

from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.pipeline import FeatureUnion, make_pipeline

DADOS = Path(__file__).resolve().parent / "dados"
CATEGORIAS = {
    "acesso": "Acesso",
    "cobranca": "Cobrança",
    "erro": "Erro",
    "solicitacao": "Solicitação",
}


def normalizar(texto):
    return " ".join(texto.casefold().split())


def carregar(path):
    """Lê um CSV de texto e categoria e valida os registros."""
    textos, categorias, vistos = [], [], set()
    with path.open(encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if leitor.fieldnames != ["texto", "categoria"]:
            raise ValueError(f"{path.name} precisa das colunas texto e categoria.")
        for linha in leitor:
            texto = (linha["texto"] or "").strip()
            categoria = (linha["categoria"] or "").strip()
            chave = normalizar(texto)
            if None in linha or not chave or categoria not in CATEGORIAS:
                raise ValueError(f"Registro inválido em {path.name}, linha {leitor.line_num}.")
            if chave in vistos:
                raise ValueError(f"Texto repetido em {path.name}, linha {leitor.line_num}.")
            vistos.add(chave)
            textos.append(texto)
            categorias.append(categoria)
    if set(categorias) != set(CATEGORIAS):
        raise ValueError(f"{path.name} precisa ter exemplos de todas as categorias.")
    return textos, categorias


def treinar(textos, categorias):
    modelo = make_pipeline(
        FeatureUnion([
            ("palavras", TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode",
                                         sublinear_tf=True)),
            ("caracteres", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5),
                                           strip_accents="unicode", sublinear_tf=True)),
        ]),
        LogisticRegression(max_iter=1000),
    )
    return modelo.fit(textos, categorias)


def prever(modelo, texto):
    """Retorna a classe com maior estimativa de probabilidade e seu valor."""
    texto = texto.strip()
    if not texto:
        raise ValueError("Informe o texto do chamado.")
    probabilidades = modelo.predict_proba([texto])[0]
    indice = probabilidades.argmax()
    return str(modelo.classes_[indice]), float(probabilidades[indice])


def avaliar(textos_treino, classes_treino, arquivo="teste.csv"):
    textos_teste, classes_teste = carregar(DADOS / arquivo)
    sobreposicao = set(map(normalizar, textos_treino)) & set(map(normalizar, textos_teste))
    if sobreposicao:
        raise ValueError("Há textos em comum nos conjuntos de treino e teste.")

    modelo = treinar(textos_treino, classes_treino)
    previsoes = modelo.predict(textos_teste)
    referencia = DummyClassifier(strategy="most_frequent")
    referencia.fit(textos_treino, classes_treino)
    base = referencia.predict(textos_teste)
    chaves = list(CATEGORIAS)
    nomes = list(CATEGORIAS.values())

    print(f"Treino: {len(textos_treino)} chamados | Teste: {len(textos_teste)} chamados")
    print(f"Referência (classe mais frequente): {accuracy_score(classes_teste, base):.1%} de acurácia")
    print(f"Modelo: {accuracy_score(classes_teste, previsoes):.1%} de acurácia")
    print(f"F1 macro: {f1_score(classes_teste, previsoes, average='macro'):.3f}\n")
    print(classification_report(
        classes_teste, previsoes, labels=chaves, target_names=nomes, zero_division=0
    ))
    matriz = confusion_matrix(classes_teste, previsoes, labels=chaves)
    largura = max(map(len, nomes)) + 2
    print("Matriz de confusão (linhas: real | colunas: prevista)")
    print(" " * largura + "".join(f"{nome:>{largura}}" for nome in nomes))
    for nome, linha in zip(nomes, matriz):
        print(f"{nome:<{largura}}" + "".join(f"{valor:>{largura}}" for valor in linha))

    erros = [(texto, real, previsto) for texto, real, previsto in
             zip(textos_teste, classes_teste, previsoes) if real != previsto]
    if erros:
        print("\nChamados classificados incorretamente")
        for texto, real, previsto in erros:
            print(f"- {CATEGORIAS[real]} → {CATEGORIAS[previsto]} | {texto}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    comandos.add_parser("avaliar", help="Avaliar o modelo no conjunto reservado.")
    comandos.add_parser("validar", help="Avaliar nos exemplos adicionais.")
    comando_prever = comandos.add_parser("prever", help="Classificar um chamado.")
    comando_prever.add_argument("texto", help="Texto livre em português.")
    args = parser.parse_args(argv)

    try:
        textos, categorias = carregar(DADOS / "treino.csv")
        if args.comando == "validar":
            avaliar(textos, categorias, "validacao.csv")
        elif args.comando == "avaliar":
            avaliar(textos, categorias)
        else:
            categoria, estimativa = prever(treinar(textos, categorias), args.texto)
            print(f"Categoria: {CATEGORIAS[categoria]}")
            print(f"Probabilidade estimada pelo modelo: {estimativa:.1%}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
