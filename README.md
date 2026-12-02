# Classificador de chamados

Projeto de classificação de texto em português para triagem de chamados. O aplicativo recebe uma mensagem e sugere uma das categorias abaixo.

| Categoria | Exemplo |
| --- | --- |
| Acesso | “Meu login foi bloqueado.” |
| Cobrança | “Paguei a mensalidade e recebi outro boleto.” |
| Erro | “A tela fica em branco ao exportar.” |
| Solicitação | “Gostaria de adicionar um filtro por unidade.” |

## Executar

Requer Python 3.11 ou superior. Crie um ambiente virtual na raiz do projeto.

```sh
python -m venv .venv
```

No PowerShell do Windows

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe classificador.py prever "Paguei a mensalidade e recebi outro boleto"
.\.venv\Scripts\python.exe classificador.py avaliar
```

No Linux ou macOS

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python classificador.py prever "Paguei a mensalidade e recebi outro boleto"
.venv/bin/python classificador.py avaliar
```

`prever` mostra a categoria sugerida e a probabilidade estimada pelo modelo. Essa estimativa é uma saída bruta da regressão logística. `avaliar` imprime as métricas por classe, a matriz de confusão e os textos classificados incorretamente. O treinamento roda localmente a cada execução.

## Modelo e dados

1. `dados/treino.csv` contém **80 exemplos sintéticos**, 20 por categoria. `dados/teste.csv` reserva outros **32 textos**, oito por categoria. Os dados são fictícios e escritos em português.
2. O pipeline gera pesos TF-IDF para palavras individuais e pares de palavras, com normalização de acentos. O vocabulário e seus pesos são aprendidos só com os textos de treino.
3. A regressão logística estima a categoria. Para a avaliação, o modelo é comparado a uma referência que sempre prevê a classe mais frequente do treino.
4. A avaliação valida que nenhum texto idêntico após normalização aparece nos dois conjuntos. O foco é medir o desempenho neste conjunto sintético e mostrar como inspecionar os erros.

## Resultados no teste

| Método | Acurácia |
| --- | ---: |
| Referência de classe mais frequente | 25,0% |
| TF-IDF + regressão logística | **90,6%** |

O modelo classificou **29 de 32** chamados corretamente e obteve **F1 macro de 0,905**. Na matriz, as linhas são as categorias reais e as colunas são as previsões.

| Real / Prevista | Acesso | Cobrança | Erro | Solicitação |
| --- | ---: | ---: | ---: | ---: |
| Acesso | 6 | 2 | 0 | 0 |
| Cobrança | 0 | 7 | 1 | 0 |
| Erro | 0 | 0 | 8 | 0 |
| Solicitação | 0 | 0 | 0 | 8 |

Dois chamados de acesso com termos pouco representados no treino, como “sessão” e “credenciais”, foram classificados como cobrança. Um chamado sobre o valor de uma parcela caiu em Erro. A amostra pequena e sintética limita o resultado a este experimento. Uma avaliação com chamados reais anonimizados permitiria medir a qualidade em condições de uso.

## Testes

Com o ambiente virtual ativo

```sh
python -m unittest discover -s tests -v
```

Os testes verificam a separação dos dados, uma previsão para cada categoria e a rejeição de chamados sem texto.
