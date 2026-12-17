# Extrator Lattes GESAD — versão 2.5

Código de apoio ao TCC sobre indicadores de produção científica do GESAD. A interface em Streamlit recebe PDFs textuais do Currículo Lattes, extrai publicações e registros formais de software, aplica recortes temporais por pesquisador, consolida publicações por DOI e exporta planilhas para conferência e uso no Power BI. A classificação Qualis de **periódicos** e de **conferências/eventos** usa referências distintas.

## Instalação e execução

Requer Python 3.10 ou superior. Na pasta do projeto:

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

No Windows, ative o ambiente com `.venv\Scripts\activate`; no Linux/macOS, use `source .venv/bin/activate`. Abra o endereço local exibido pelo Streamlit. Para verificar as rotinas sem currículos reais: `python -m unittest discover -s tests -v`.

## Entradas e filtros

1. Ajuste o intervalo de anos na barra lateral e envie um ou mais PDFs textuais exportados do Lattes. O programa não acessa o CNPq.
2. Informe, para cada currículo, o ano de ingresso no GESAD; o recorte de publicações começa no maior entre o ano geral e o ano individual. O ano inicial dos registros de software é configurado separadamente.
3. Envie uma tabela Qualis de periódicos (CSV/XLSX, campos ISSN, Estrato, Area, Periodo). Um modelo **fictício** está em `exemplos/`. Selecione a área e o período apresentados na interface.
4. Envie uma tabela Qualis de conferências/eventos da área Computação (CSV/XLSX, campos Sigla, Nome_Evento, Estrato, Area).
5. Processe os currículos, confira os avisos e baixe a planilha. As abas incluem Publicacoes, AutoriaPublicacoes, MapaQualis, ClassificacaoQualis e registros de software. O campo `Estrato_BI` permite filtrar os registros individuais no Power BI.

As tabelas Qualis adotadas no estudo e o catálogo de ISSNs conferidos **não acompanham este pacote de código**. O aplicativo tenta ler arquivos opcionais em `dados/GESAD_Qualis_Computacao_2021_2024_CONFERIR_PERIODO.csv`, `dados/GESAD_Qualis_Eventos_Computacao_2025.csv` e `dados/GESAD_ISSN_Periodicos_Conferidos.csv`; quando não estão presentes, informa a ausência e aceita tabelas de referência enviadas pela interface. O catálogo serve somente para identificar ISSN por nome exato da revista; sem ele, a revisão manual de ISSNs continua disponível. Para reproduzir exatamente os números do TCC, são necessários também os mesmos PDFs, referências e escolhas de recorte usados na pesquisa, sujeitos às permissões de acesso a esses materiais.

## Cuidados de interpretação

O estrato se refere ao **veículo**, não mede a qualidade ou as citações de um artigo individual. As referências históricas usadas para publicações de 2025 e 2026 são identificadas na planilha e não equivalem a uma classificação oficial específica de cada trabalho nesses anos. A consolidação por DOI não elimina necessariamente duplicatas sem DOI. Revise ISSNs, eventos, registros de software e divergências antes de usar as contagens. O código não define metas de desempenho nem faz avaliação automática de resultados.

## Disponibilidade

Esta versão contém somente código, testes e um modelo fictício de entrada. Não publique neste repositório currículos, planilhas exportadas, resultados internos nem arquivos de referência sem verificar a autorização e a fonte. Ao citar a implementação no TCC, use o endereço do repositório e, após o envio, o identificador do commit da versão examinada.
