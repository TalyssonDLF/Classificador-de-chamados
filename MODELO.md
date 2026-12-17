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

O conjunto de treino contém 112 relatos sintéticos, 28 por categoria. O classificador combina TF-IDF de palavras e pares de palavras com sequências de 3 a 5 caracteres dentro de cada palavra. A regressão logística estima a categoria. A pontuação bruta inferior a 0,45 sinaliza uma sugestão incerta.

## Resultados reproduzíveis

| Amostra sintética | Comando | Acertos | F1 macro |
| --- | --- | ---: | ---: |
| Original, usada para identificar lacunas | `python classificador.py avaliar` | 32/32 | 1,000 |
| Adicional, fora do treino | `python classificador.py validar` | 23/24 | 0,958 |

A versão anterior acertava 29 dos 32 casos originais. Esses erros orientaram a expansão dos exemplos de treino e a primeira amostra serve como teste de regressão. Na segunda amostra, um débito após cancelamento foi classificado como erro em vez de cobrança. Os resultados medem apenas a classificação de categoria em relatos fictícios. A equipe precisa validar o desempenho em uso real.

As confirmações e correções da equipe ficam separadas do modelo. O sistema preserva a sugestão original e não treina automaticamente com relatos de clientes.

## Testes

Com o ambiente virtual ativo

```sh
python -m unittest discover -s tests -v
```

Os testes verificam a separação dos dados, uma previsão para cada categoria e a rejeição de chamados sem texto.
