import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import timedelta
import os

# Caminho do arquivo CSV
FILE_PATH = r"c:\Users\Witwicky\Desktop\Mestrado\MDRP\project\DATASET_willy.csv"

def generate_charts_11_12():
    if not os.path.exists(FILE_PATH):
        print(f"Erro: Arquivo não encontrado em {FILE_PATH}")
        return

    # Ler o CSV
    try:
        df = pd.read_csv(FILE_PATH)
    except Exception as e:
        print(f"Erro ao ler o CSV: {e}")
        return
    
    # Limpar nomes das colunas (remover espaços extras)
    df.columns = [c.strip() for c in df.columns]
    
    # Verificar colunas necessárias
    required_cols = ['DATA DA VENDA', 'NOME', 'HR. RETORNO', 'HR. SAÍDA']
    for col in required_cols:
        if col not in df.columns:
            print(f"Erro: Coluna '{col}' não encontrada no CSV.")
            return

    # Remover linhas com valores nulos nas colunas essenciais
    df = df.dropna(subset=required_cols).copy()

    # Limpar espaços em branco nos dados das colunas de texto
    for col in required_cols:
        df[col] = df[col].astype(str).str.strip()

    # --- Processamento de Datas e Horas ---
    
    # Combina Data e Hora de Retorno para criar um objeto datetime completo
    df['timestamp_retorno'] = pd.to_datetime(
        df['DATA DA VENDA'] + ' ' + df['HR. RETORNO'], 
        format='%d/%m/%Y %H:%M:%S', 
        dayfirst=True, 
        errors='coerce'
    )

    df['timestamp_saida'] = pd.to_datetime(
        df['DATA DA VENDA'] + ' ' + df['HR. SAÍDA'], 
        format='%d/%m/%Y %H:%M:%S', 
        dayfirst=True, 
        errors='coerce'
    )
    
    # Remover linhas onde a conversão de data falhou
    df = df.dropna(subset=['timestamp_retorno', 'timestamp_saida'])

    # Ajustar virada de dia: se o retorno for antes da saída, assume-se que foi no dia seguinte
    mask_virada = df['timestamp_retorno'] < df['timestamp_saida']
    df.loc[mask_virada, 'timestamp_retorno'] += timedelta(days=1)

    # --- Lógica de Identificação de Rotas ---

    # 1. Ordenar por Motorista e Horário de Retorno
    df = df.sort_values(by=['NOME', 'timestamp_retorno'])

    # 2. Calcular a diferença de tempo entre a entrega atual e a anterior (agrupado por motorista)
    df['diff_tempo'] = df.groupby('NOME')['timestamp_retorno'].diff()

    # 3. Definir o limite de 10 minutos
    limite_tempo = timedelta(minutes=10)
    limite_tempo = timedelta(seconds=10)
    
    # 4. Identificar onde começa uma nova rota
    df['nova_rota'] = (df['diff_tempo'].isna()) | (df['diff_tempo'] > limite_tempo)
    
    # 5. Criar um ID único para cada rota
    df['id_rota'] = df['nova_rota'].cumsum()

    # --- Cálculos Estatísticos por Motorista ---

    # 1. Média de entregas por rota
    entregas_por_rota = df.groupby(['id_rota', 'NOME']).size().reset_index(name='qtd_entregas')
    media_por_motorista = entregas_por_rota.groupby('NOME')['qtd_entregas'].mean().reset_index(name='media_entregas')
    
    # 2. Total de entregas realizadas
    total_por_motorista = df.groupby('NOME').size().reset_index(name='total_entregas')
    
    # 3. Quantidade de dias trabalhados
    dias_por_motorista = df.groupby('NOME')['timestamp_retorno'].apply(lambda x: x.dt.date.nunique()).reset_index(name='dias_trabalhados')

    # Juntar todas as estatísticas em um único DataFrame
    stats = media_por_motorista.merge(total_por_motorista, on='NOME').merge(dias_por_motorista, on='NOME')
    
    print("-" * 80)
    print("Estatísticas Calculadas por Motorista:")
    print("-" * 80)
    print(stats.sort_values(by='media_entregas', ascending=False).to_string(index=False))
    print("-" * 80)

    # Configuração do estilo dos gráficos
    sns.set_theme(style="whitegrid")

    # --- GRÁFICO 11: Média de Entregas por Rota ---
    
    # Ordenar para melhor visualização
    stats_g11 = stats.sort_values(by='media_entregas', ascending=False)

    plt.figure(figsize=(12, 7))
    g11 = sns.barplot(
        data=stats_g11,
        x='NOME',
        y='media_entregas',
        palette='viridis',
        hue='NOME',
        legend=False
    )

    plt.title('GRÁFICO 11: Quantidade Média de Entregas por Rota\n(Agrupamento: HR. RETORNO com diferença <= 10s)', fontsize=14)
    plt.xlabel('Motorista', fontsize=12)
    plt.ylabel('Média de Entregas', fontsize=12)
    plt.xticks(rotation=45, ha='right')
    
    # Adicionar valores nas barras
    for container in g11.containers:
        g11.bar_label(container, fmt='%.2f', padding=3)

    plt.tight_layout()
    plt.savefig('grafico_11_media_entregas.png')
    print("Gráfico 11 salvo como 'grafico_11_media_entregas.png'")
    plt.close()

    # --- GRÁFICO 12: Total de Entregas e Dias Trabalhados (Barras Duplas) ---
    
    # Ordenar por total de entregas
    stats_g12 = stats.sort_values(by='total_entregas', ascending=False)
    
    # Transformar para formato longo (long format) para o Seaborn agrupar as barras
    df_melted = stats_g12.melt(id_vars='NOME', value_vars=['total_entregas', 'dias_trabalhados'], 
                               var_name='Métrica', value_name='Quantidade')
    
    # Renomear as métricas para a legenda ficar bonita
    df_melted['Métrica'] = df_melted['Métrica'].replace({
        'total_entregas': 'Total de Entregas',
        'dias_trabalhados': 'Dias Trabalhados'
    })

    plt.figure(figsize=(14, 8))
    g12 = sns.barplot(
        data=df_melted,
        x='NOME',
        y='Quantidade',
        hue='Métrica',
        palette='muted'
    )
    
    plt.title('GRÁFICO 12: Total de Entregas e Dias Trabalhados por Motorista', fontsize=14)
    plt.xlabel('Motorista', fontsize=12)
    plt.ylabel('Quantidade', fontsize=12)
    plt.xticks(rotation=45, ha='right')
    plt.legend(title=None)
    
    # Adicionar valores nas barras
    for container in g12.containers:
        g12.bar_label(container, fmt='%.0f', padding=3)

    plt.tight_layout()
    plt.savefig('grafico_12_total_dias.png')
    print("Gráfico 12 salvo como 'grafico_12_total_dias.png'")
    plt.close()

    # --- GRÁFICO 13: Tempo Médio por Entrega ---

    # 1. Calcular métricas de cada rota individualmente
    # Agrupamos por rota para pegar o início real (min saída) e fim real (max retorno) daquela viagem
    rotas = df.groupby(['id_rota', 'NOME']).agg(
        inicio_rota=('timestamp_saida', 'min'),
        fim_rota=('timestamp_retorno', 'max'),
        qtd_entregas=('timestamp_retorno', 'count')
    ).reset_index()

    # Calcular duração da rota em minutos
    rotas['duracao_min'] = (rotas['fim_rota'] - rotas['inicio_rota']).dt.total_seconds() / 60.0
    rotas = rotas[rotas['duracao_min'] > 0]

    # 2. Calcular média ponderada por motorista
    stats_tempo = rotas.groupby('NOME').agg(
        tempo_total_min=('duracao_min', 'sum'),
        total_entregas=('qtd_entregas', 'sum')
    ).reset_index()

    stats_tempo['tempo_medio_por_entrega'] = stats_tempo['tempo_total_min'] / stats_tempo['total_entregas']
    stats_tempo = stats_tempo.sort_values(by='tempo_medio_por_entrega', ascending=True)

    plt.figure(figsize=(12, 7))
    g13 = sns.barplot(
        data=stats_tempo,
        x='NOME',
        y='tempo_medio_por_entrega',
        palette='viridis',
        hue='NOME',
        legend=False
    )

    plt.title('GRÁFICO 13: Tempo Médio Gasto por Entrega\n(Tempo Total em Rota / Total de Entregas)', fontsize=14)
    plt.xlabel('Motorista', fontsize=12)
    plt.ylabel('Tempo Médio (minutos)', fontsize=12)
    plt.xticks(rotation=45, ha='right')
    
    for container in g13.containers:
        g13.bar_label(container, fmt='%.1f', padding=3)

    plt.tight_layout()
    plt.savefig('grafico_13_tempo_medio.png')
    print("Gráfico 13 salvo como 'grafico_13_tempo_medio.png'")
    plt.close()

    # --- GRÁFICOS 14 e 15: Evolução Temporal (Agrupamento por Dias) ---

    # Definir data de referência (início dos dados)
    data_inicial = df['timestamp_retorno'].min()

    # Agrupar por rota para obter o tamanho e a data de referência da rota
    # Usamos o timestamp_retorno mínimo da rota para definir em qual bloco de dias ela cai
    rota_agg = df.groupby(['id_rota', 'NOME']).agg(
        tamanho_rota=('timestamp_retorno', 'count'),
        data_ref=('timestamp_retorno', 'min')
    ).reset_index()

    # Calcular dias decorridos
    rota_agg['dias_decorridos'] = (rota_agg['data_ref'] - data_inicial).dt.days
    
    # Definir blocos
    rota_agg['periodo_5d'] = rota_agg['dias_decorridos'] // 5
    rota_agg['periodo_10d'] = rota_agg['dias_decorridos'] // 10

    # --- Gráfico 14: Blocos de 5 dias ---
    media_5d = rota_agg.groupby(['periodo_5d', 'NOME'])['tamanho_rota'].mean().reset_index()
    unique_5d = sorted(media_5d['periodo_5d'].unique())
    
    plt.figure(figsize=(14, 7))
    ax = sns.barplot(
        data=media_5d,
        x='periodo_5d',
        y='tamanho_rota',
        palette='viridis',
        errorbar=None,
        order=unique_5d
    )
    
    plt.title('GRÁFICO 14: Evolução da Média de Entregas por Rota (Média das Médias - 5 Dias)', fontsize=14)
    plt.xlabel('Período (Dias)', fontsize=12)
    plt.ylabel('Média das Médias de Entregas', fontsize=12)
    
    labels_5d = [f"{int(p)*5}-{int(p+1)*5-1}" for p in unique_5d]
    ax.set_xticks(range(len(unique_5d)))
    ax.set_xticklabels(labels_5d, rotation=45)
    
    for container in ax.containers:
        ax.bar_label(container, fmt='%.2f', padding=3)
        
    plt.tight_layout()
    plt.savefig('grafico_14_evolucao_5d.png')
    print("Gráfico 14 salvo como 'grafico_14_evolucao_5d.png'")
    plt.close()

    # --- Gráfico 15: Blocos de 10 dias ---
    media_10d = rota_agg.groupby(['periodo_10d', 'NOME'])['tamanho_rota'].mean().reset_index()
    unique_10d = sorted(media_10d['periodo_10d'].unique())
    
    plt.figure(figsize=(14, 7))
    ax = sns.barplot(
        data=media_10d,
        x='periodo_10d',
        y='tamanho_rota',
        palette='viridis',
        errorbar=None,
        order=unique_10d
    )
    
    plt.title('GRÁFICO 15: Evolução da Média de Entregas por Rota (Média das Médias - 10 Dias)', fontsize=14)
    plt.xlabel('Período (Dias)', fontsize=12)
    plt.ylabel('Média das Médias de Entregas', fontsize=12)
    
    labels_10d = [f"{int(p)*10}-{int(p+1)*10-1}" for p in unique_10d]
    ax.set_xticks(range(len(unique_10d)))
    ax.set_xticklabels(labels_10d, rotation=45)
    
    for container in ax.containers:
        ax.bar_label(container, fmt='%.2f', padding=3)
        
    plt.tight_layout()
    plt.savefig('grafico_15_evolucao_10d.png')
    print("Gráfico 15 salvo como 'grafico_15_evolucao_10d.png'")
    plt.close()

if __name__ == "__main__":
    generate_charts_11_12()
