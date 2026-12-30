# Arquitetura e reprodutibilidade

[Voltar ao README](../README.md)

## Componentes

| Arquivo | Responsabilidade |
| --- | --- |
| `app.py` | Interface Streamlit e coordenação do processamento |
| `src/extrator_pdf.py` | Extração de metadados e registros de PDFs textuais |
| `src/recorte_temporal.py` | Aplicação de intervalos por pesquisador |
| `src/consolidacao.py` | Consolidação de publicações e associação de autorias |
| `src/qualis.py` | Classificação de periódicos e revisão de ISSN |
| `src/qualis_eventos.py` | Classificação de conferências |
| `src/registros_software.py` | Coleta e consolidação de registros de software |
| `src/mapa_qualis.py` | Resumo de classificação |
| `src/exportacao_v2.py` | Exportação tabular em Excel |
| `main.py` e `src/relatorios.py` | Interface de linha de comando e relatório do MVP |
| `tests/` | Testes unitários e verificações de exportação |

## Modelo conceitual

```mermaid
erDiagram
    PESQUISADOR ||--o{ AUTORIA : possui
    PUBLICACAO ||--o{ AUTORIA : recebe
```

Cada autoria associa um pesquisador a uma publicação. A relação conceitual não implica que o projeto utilize um banco de dados relacional: o exportador gera tabelas em Excel para consumo analítico.

## Reproduzir uma demonstração

1. Instale as dependências e execute o Streamlit conforme o README.
2. Use PDFs textuais de exemplo criados para testes ou currículos cuja utilização tenha sido autorizada.
3. Use o [modelo fictício de Qualis](../exemplos/modelo_qualis_FICTICIO.csv) apenas para demonstrar a estrutura de entrada. Forneça referências de eventos separadamente.
4. Confira recortes, possíveis duplicatas, avisos de classificação e registros pendentes.
5. Exporte o Excel e examine as abas antes de conectar ao Power BI.

Para uma demonstração pública, substitua currículos, resultados internos e referências restritas por dados sintéticos. O código sozinho não permite reproduzir exatamente os indicadores do TCC.

## Limitações e evolução

- PDF digitalizado sem camada textual não é tratado como OCR.
- A deduplicação por DOI depende da existência e qualidade desse identificador.
- A classificação depende de referências, recortes e revisão humana.
- A interface concentra a coordenação; uma futura evolução pode separar mais responsabilidades da apresentação.
- A publicação de dados, screenshots e dashboards deve respeitar autorização e privacidade.

## Qualidade

Execute `python -m unittest discover -s tests -v` a partir da raiz. Os testes verificam regras de negócio e planilhas, mas não constituem teste completo de interface ou validação científica.
