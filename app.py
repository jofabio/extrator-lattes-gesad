"""Interface Streamlit — PDFs Lattes enviados manualmente, sem acesso ao CNPq."""
import tempfile
import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st
from src.extrator_pdf import extrair_curriculo, ler_metadados_pdf
from src.recorte_temporal import aplicar_recorte
from src.consolidacao import consolidar
from src.exportacao_v2 import tabelas, gerar_excel
from src.qualis import ler_qualis, classificar, modelo_csv, modelo_revisao, ler_revisao
from src.qualis_eventos import ler_eventos, classificar_eventos
from src.registros_software import ANO_INICIAL_PADRAO, consolidar_software

st.set_page_config(page_title='GESAD | Extrator Lattes', page_icon='📚', layout='wide')
st.title('📚 GESAD — Extrator Lattes')
st.caption('Versão 2.5 · Publicações e registros de software · PDFs Lattes')
st.info('As contagens podem incluir registros duplicados, especialmente entre publicações sem DOI. Os resultados são preliminares e destinam-se exclusivamente a fins de pesquisa e modelagem.')

with st.sidebar:
    st.header('Critérios de análise')
    ano_inicio, ano_fim = st.slider('Período de publicação', min_value=1990, max_value=2026, value=(2014, 2026))
    st.caption('O período geral vale para todos. O ano de ingresso individual, quando informado, restringe ainda mais o início da contagem.')

st.subheader('Qualis histórico (opcional)')
st.caption('A referência de periódicos adotada na pesquisa está incluída no aplicativo. O campo abaixo permite carregar uma tabela alternativa com ISSN, Estrato, Area e Periodo.')
st.info('Critério adotado na pesquisa: as referências selecionadas para periódicos e conferências são aplicadas às publicações de 2025 e 2026. O ano da publicação e a referência utilizada ficam registrados no Excel para a descrição metodológica.')
qualis_upload = st.file_uploader('Tabela de periódicos Qualis (CSV ou XLSX)', type=['csv','xlsx'], key='qualis')
with st.expander('Modelo de estrutura para outras tabelas Qualis'):
    st.caption('Este modelo contém ISSNs e estratos fictícios para demonstrar a estrutura do arquivo.')
    st.download_button('Baixar modelo CSV fictício', modelo_csv(), file_name='modelo_qualis_FICTICIO.csv', mime='text/csv')
st.subheader('Qualis de conferências / eventos (Computação)')
st.caption('A base de eventos 2025 incluída no aplicativo é a referência adotada para conferências de 2025 e 2026. Você pode carregar outra base de Computação abaixo.')
eventos_upload = st.file_uploader('Tabela Qualis de eventos (CSV ou XLSX)', type=['csv','xlsx'], key='eventos')
uploads = st.file_uploader('Selecione um ou vários PDFs textuais do Lattes', type=['pdf'], accept_multiple_files=True)
anos_ingresso = {}
anos_software = {}
assinaturas = []
if uploads:
    st.subheader('Ano de ingresso de cada pesquisador no GESAD')
    st.caption('Escolha o ano para cada currículo. Sem ano informado, aplica-se somente o período geral e essa limitação ficará registrada no Excel. O ano de publicação é utilizado, não a data de atualização do Lattes.')
    for i, upload in enumerate(uploads):
        digest = hashlib.sha256(upload.getvalue()).hexdigest()[:16]
        chave = f'{upload.name}|{digest}'
        opcoes = ['Não informado'] + list(range(1990, 2031))
        escolha = st.selectbox(f'Ingresso — {upload.name}', options=opcoes, index=0, key=f'ingresso_{digest}_{i}', help='O ano escolhido é inclusivo: publicações desse ano em diante podem entrar na análise.')
        anos_ingresso[chave] = None if escolha == 'Não informado' else int(escolha)
    if any(a is None for a in anos_ingresso.values()):
        st.warning('Há pesquisadores sem ano de ingresso informado. Para eles, somente o período global será aplicado.')
    st.caption('Exemplo: período geral 2020–2026 + ingresso em 2023 = publicações de 2023–2026.')
    st.subheader('Ano inicial dos registros de software')
    st.caption('O recorte de software usa a data de registro informada no Lattes e tem um ano inicial próprio por pesquisador.')
    for i, upload in enumerate(uploads):
        conteudo = upload.getvalue()
        digest = hashlib.sha256(conteudo).hexdigest()[:16]
        chave = f'{upload.name}|{digest}'
        metadados = {}
        if conteudo.startswith(b'%PDF-') and len(conteudo) <= 30*1024*1024:
            try:
                metadados = ler_metadados_pdf(conteudo)
            except (ValueError, RuntimeError):
                pass  # A validação do processamento informa erros no PDF.
        nome = metadados.get('Nome_Pesquisador') or upload.name
        padrao = ANO_INICIAL_PADRAO.get(metadados.get('ID_Lattes'), 'Todos os anos')
        opcoes_software = ['Todos os anos'] + list(range(1900, 2101))
        escolha = st.selectbox(f'Software — {nome}', options=opcoes_software,
                              index=opcoes_software.index(padrao), key=f'software_{digest}_{i}',
                              help='Inclui o próprio ano escolhido. Todos os anos mantém o histórico completo desse currículo.')
        anos_software[chave] = None if escolha == 'Todos os anos' else int(escolha)
        assinaturas.append((chave, anos_ingresso[chave], anos_software[chave]))
configuracao_atual = (ano_inicio, ano_fim, tuple(assinaturas))
if st.button('Processar currículos', type='primary', disabled=not uploads):
    lotes = []
    lotes_software = []
    excluidos = []
    mensagens = []
    barra = st.progress(0)
    ids_processados = set()
    for i, upload in enumerate(uploads):
        try:
            conteudo = upload.getvalue()
            if not conteudo.startswith(b'%PDF-'):
                raise ValueError('Arquivo não possui assinatura PDF válida.')
            if len(conteudo)>30*1024*1024:
                raise ValueError('Limite de 30 MB por PDF.')
            with tempfile.TemporaryDirectory() as temp_dir:
                path = Path(temp_dir) / 'curriculo.pdf'
                path.write_bytes(conteudo)
                registros, software, info = extrair_curriculo(path)
            if not info.get('ID_Lattes'):
                raise ValueError('ID Lattes não identificado no PDF. Confira a primeira página do currículo.')
            if info['ID_Lattes'] in ids_processados:
                raise ValueError('ID Lattes repetido no mesmo lote; mantenha apenas um PDF por pesquisador.')
            ids_processados.add(info['ID_Lattes'])
            digest = hashlib.sha256(conteudo).hexdigest()[:16]
            chave = f'{upload.name}|{digest}'
            ingresso = anos_ingresso[chave]
            registros, fora, inicio_efetivo = aplicar_recorte(registros, ano_inicio, ano_fim, ingresso)
            info = {**info, 'Ano_Ingresso_GESAD': ingresso, 'Ano_Inicial_Efetivo': inicio_efetivo,
                    'Ano_Final_Analise': ano_fim, 'Arquivo_Origem': upload.name,
                    'Ano_Inicial_Software': anos_software[chave],
                    'Situacao_Ingresso': 'Informado pelo usuario' if ingresso is not None else 'Nao informado: somente filtro geral'}
            excluidos.extend({**r, 'ID_Lattes': info['ID_Lattes'], 'Nome_Pesquisador': info.get('Nome_Pesquisador',''),
                              'Ano_Ingresso_GESAD': ingresso, 'Ano_Inicial_Efetivo': inicio_efetivo,
                              'Arquivo_Origem': upload.name} for r in fora)
            lotes.append((registros, info))
            lotes_software.append((software, info))
            mensagens.append(f'✅ {upload.name}: {len(registros)} publicações incluídas e {len(fora)} fora do recorte. Início efetivo {inicio_efetivo}.')
        except Exception as exc:
            mensagens.append(f'❌ {upload.name}: {exc}')
        barra.progress((i+1)/len(uploads))
    st.session_state['lotes'] = lotes
    st.session_state['software'] = consolidar_software(lotes_software)
    st.session_state['excluidos'] = excluidos
    st.session_state['mensagens'] = mensagens
    st.session_state['configuracao'] = configuracao_atual

if 'mensagens' in st.session_state:
    for mensagem in st.session_state['mensagens']:
        (st.error if mensagem.startswith('❌') else st.success)(mensagem)

if st.session_state.get('lotes') and st.session_state.get('configuracao') == configuracao_atual:
    pesquisadores, pubs, autorias, observacoes, erros = consolidar(st.session_state['lotes'])
    for erro in erros: st.warning(erro)
    dados_qualis = None
    pasta_dados = Path(__file__).resolve().parent / 'dados'
    fonte_periodicos = 'GESAD_Qualis_Computacao_2021_2024_CONFERIR_PERIODO.csv'
    try:
        if qualis_upload is not None:
            fonte_periodicos = qualis_upload.name
            conteudo_qualis = qualis_upload.getvalue()
        else:
            conteudo_qualis = (pasta_dados / fonte_periodicos).read_bytes()
        dados_qualis, rejeitadas = ler_qualis(conteudo_qualis, fonte_periodicos)
        st.info(f'Referência de periódicos carregada: {fonte_periodicos}. {len(dados_qualis)} entradas válidas.')
        if rejeitadas:
            st.warning(f'{len(rejeitadas)} linhas da tabela Qualis foram rejeitadas (exemplos: {rejeitadas[:10]}).')
    except Exception as exc:
        st.error(f'Falha ao carregar a referência de periódicos: {exc}')
    catalogo_issns = []
    try:
        catalogo_issns = pd.read_csv(
            pasta_dados / 'GESAD_ISSN_Periodicos_Conferidos.csv', sep=';',
            encoding='utf-8-sig', dtype=str, keep_default_na=False
        ).to_dict('records')
    except Exception as exc:
        st.warning(f'Falha ao carregar o catálogo de ISSNs conferidos: {exc}')
    st.download_button('Baixar planilha de revisão dos ISSNs (CSV)', data=modelo_revisao(pubs), file_name='GESAD_Revisao_ISSN.csv', mime='text/csv')
    revisao_upload = st.file_uploader('Opcional: importar revisão de ISSNs preenchida (CSV/XLSX)', type=['csv','xlsx'], key='revisao')
    revisoes = {}
    if revisao_upload:
        try:
            revisoes, invalidos = ler_revisao(revisao_upload.getvalue(), revisao_upload.name, {p['ID_Publicacao'] for p in pubs if p.get('Categoria') == 'Periodico'})
            if invalidos: st.warning(f'Linhas inválidas na revisão: {invalidos[:15]}')
            st.info(f'{len(revisoes)} ISSNs válidos importados da revisão manual.')
        except Exception as exc:
            st.error(f'Erro na revisão de ISSNs: {exc}')
    if dados_qualis:
        areas = sorted({r['Area'] for r in dados_qualis})
        periodos = sorted({r['Periodo'] for r in dados_qualis})
        ca, cp = st.columns(2)
        area = ca.selectbox('Área de avaliação Qualis', areas)
        periodo = cp.selectbox('Período informado na tabela de referência', periodos)
        pubs, avisos = classificar(pubs, observacoes, dados_qualis, area, periodo,
                                   revisoes, fonte=fonte_periodicos, catalogo=catalogo_issns)
        for aviso in avisos: st.warning(aviso)
    else:
        pubs, _ = classificar(pubs, observacoes, [], '', '', revisoes,
                              catalogo=catalogo_issns)
    periodicos = [p for p in pubs if p.get('Categoria') == 'Periodico']
    identificados = sum(bool(p.get('ISSN')) for p in periodicos)
    classificados = sum(bool(p.get('Qualis_Estrato')) for p in periodicos)
    automaticos = sum(p.get('ISSN_Metodo') == 'Nome exato da revista em catálogo de ISSNs conferidos' for p in periodicos)
    st.caption(f'Periódicos no recorte: {len(periodicos)}. Com ISSN identificado: {identificados}. Classificados na referência: {classificados}. ISSNs identificados automaticamente pelo nome da revista: {automaticos}.')
    tabela_eventos = []
    referencia_eventos = 'Classificação de Eventos 2025'
    if eventos_upload is None:
        try:
            padrao = Path(__file__).resolve().parent / 'dados' / 'GESAD_Qualis_Eventos_Computacao_2025.csv'
            tabela_eventos, rejeitadas_ev = ler_eventos(padrao.read_bytes(), padrao.name)
            st.info(f'Base de eventos incluída no aplicativo: {len(tabela_eventos)} eventos da área COMPUTAÇÃO. Pode substituí-la com upload.')
        except Exception as exc:
            st.error(f'Erro ao carregar base padrão de eventos: {exc}')
    if eventos_upload is not None:
        referencia_eventos = eventos_upload.name
        try:
            tabela_eventos, rejeitadas_ev = ler_eventos(eventos_upload.getvalue(), eventos_upload.name)
            st.success(f'{len(tabela_eventos)} registros válidos na tabela de eventos.')
            if rejeitadas_ev: st.warning(f'{len(rejeitadas_ev)} registros de eventos inválidos ou fora da área COMPUTAÇÃO.')
        except Exception as exc:
            st.error(f'Tabela Qualis de eventos inválida: {exc}')
    pubs, avisos_eventos = classificar_eventos(pubs, observacoes, tabela_eventos,
                                               referencia=referencia_eventos)
    for aviso in avisos_eventos: st.warning(aviso)
    estratos_referencia = {r['Estrato'] for r in tabela_eventos}
    if dados_qualis:
        estratos_referencia.update(r['Estrato'] for r in dados_qualis
                                   if r['Area'] == area and r['Periodo'] == periodo)
    tab = tabelas(pesquisadores, pubs, autorias, observacoes,
                  st.session_state.get('excluidos', []), estratos_referencia)
    tab.update(st.session_state.get('software', {}))
    principais = [p for p in pubs if p['Categoria'] in ('Periodico','Conferencia')]
    col1,col2,col3,col4 = st.columns(4)
    col1.metric('Pesquisadores',len(pesquisadores))
    col2.metric('Publicações principais*',len(principais))
    col3.metric('Periódicos',sum(p['Categoria']=='Periodico' for p in pubs))
    col4.metric('Conferências',sum(p['Categoria']=='Conferencia' for p in pubs))
    st.caption('*Contagem preliminar; DOI repetido consolidado, coincidências sem DOI ainda podem exigir revisão.')
    ca, cb = st.columns(2)
    ca.metric('Periódicos Qualis A1–A4 identificados', sum(p['Categoria']=='Periodico' and bool(p.get('Qualis_A')) for p in pubs))
    cb.metric('Conferências Qualis A1–A4 identificadas', sum(p['Categoria']=='Conferencia' and bool(p.get('Evento_Qualis_A')) for p in pubs))
    st.subheader('Mapa Qualis por estrato')
    st.dataframe(pd.DataFrame(tab['MapaQualis']), use_container_width=True, hide_index=True)
    st.caption(f'Referência de eventos adotada: {referencia_eventos}. O critério de aplicação a publicações de 2025 e 2026 aparece na aba ClassificacaoQualis do Excel.')
    st.caption('Sem ISSN ou sem tabela válida, a classificação permanece desconhecida — não é Qualis B/C por padrão. Conferências usam a tabela própria de eventos, quando importada.')
    st.subheader('Controle do recorte por pesquisador')
    st.dataframe(pd.DataFrame(tab['Pesquisadores']), use_container_width=True, hide_index=True)
    st.caption(f"{len(tab['RegistrosExcluidos'])} registros excluídos documentados na aba RegistrosExcluidos da exportação.")
    st.subheader('Resumo anual')
    resumo = pd.DataFrame(tab['ResumoAnual'])
    if not resumo.empty:
        st.bar_chart(resumo.set_index('Ano')[['Periodicos','Conferencias']])
        st.dataframe(resumo, use_container_width=True, hide_index=True)
    else: st.info('Não há produções no período selecionado.')
    st.subheader('Resultado de classificação Qualis')
    st.dataframe(pd.DataFrame(tab['ClassificacaoQualis']), use_container_width=True, hide_index=True)
    st.subheader('Publicações e pendências de revisão')
    categoria = st.multiselect('Filtrar categorias',sorted(set(r['Categoria'] for r in observacoes)),default=sorted(set(r['Categoria'] for r in observacoes)))
    filtradas=[r for r in observacoes if r['Categoria'] in categoria]
    df=pd.DataFrame(filtradas)
    if not df.empty:
        colunas=['Nome_Pesquisador','Categoria','Ano','Titulo','DOI','Pagina_PDF','Situacao_Duplicidade','Revisao']
        st.dataframe(df[colunas],use_container_width=True,hide_index=True)
    suspeitas=[r for r in observacoes if r['Situacao_Duplicidade']=='Revisar coincidencia sem DOI' or r.get('Revisao')]
    st.warning(f'{len(suspeitas)} observações precisam de revisão por possível coincidência ou dados incompletos.') if suspeitas else st.success('Nenhuma pendência detectada pelas regras automáticas atuais.')
    st.subheader('Registros de software')
    registros_software = tab.get('RegistrosSoftware', [])
    software_incluido = [r for r in registros_software if r['Recorte'] == 'Incluído']
    datas_revisar = sum(bool(r['Conferência da data']) for r in software_incluido)
    coluna_total, coluna_datas = st.columns(2)
    coluna_total.metric('Registros de software únicos no recorte', len(software_incluido))
    coluna_datas.metric('Datas a conferir', datas_revisar)
    if software_incluido:
        df_software = pd.DataFrame(software_incluido)
        por_ano = df_software.groupby(['Ano no Lattes', 'Currículo de origem']).size().unstack(fill_value=0)
        st.dataframe(por_ano.reset_index(), use_container_width=True, hide_index=True)
        st.dataframe(df_software[['Título do software', 'Número normalizado', 'Data no Lattes',
                                  'Currículo de origem', 'Conferência da data']],
                     use_container_width=True, hide_index=True)
    else:
        st.info('Nenhum registro formal de software foi localizado dentro do recorte selecionado.')
    pendencias_software = len(tab.get('RevisaoSoftware', [])) + sum(r['Recorte'] == 'Revisar' for r in registros_software)
    if pendencias_software:
        st.warning('Há registros de software incompletos. Confira as abas RegistrosSoftware e RevisaoSoftware no Excel.')
    st.caption('O total usa números distintos. A série usa o ano informado no Lattes. Os registros fora do recorte ficam no Excel para conferência.')
    try:
        xlsx=gerar_excel(tab)
        st.download_button('📥 Baixar Excel para Power BI',data=xlsx,file_name='GESAD_Producao_Cientifica.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        st.download_button('Baixar registros de revisão (CSV)',data=pd.DataFrame(observacoes).to_csv(index=False,sep=';').encode('utf-8-sig'),file_name='GESAD_Revisao.csv',mime='text/csv')
    except Exception as exc:
        st.error(f'Falha ao gerar Excel: {exc}')
else:
    st.caption('Selecione PDFs e clique em Processar currículos para visualizar os resultados.')

if st.session_state.get('lotes') and st.session_state.get('configuracao') != configuracao_atual:
    st.warning('A seleção de PDFs ou os recortes mudaram. Clique em Processar currículos para recalcular os indicadores e baixar o Excel atualizado.')
