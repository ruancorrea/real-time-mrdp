import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

def calculate_idle_from_report(row):
    strategy = row['strategy']
    instance = row['instance']
    n_vehicles = row['n_vehicles']
    
    report_path = os.path.join("reports", str(strategy), f"instance_{instance}_v{n_vehicles}.csv")
    
    if not os.path.exists(report_path):
        return None
    
    try:
        rep_df = pd.read_csv(report_path)
    except Exception:
        return None

    if 'dispatch_time' not in rep_df.columns or 'completion_time' not in rep_df.columns:
        return None
        
    # Convert to datetime, coerce errors
    rep_df['dispatch_time'] = pd.to_datetime(rep_df['dispatch_time'], errors='coerce')
    rep_df['completion_time'] = pd.to_datetime(rep_df['completion_time'], errors='coerce')
    
    # Drop rows with NaT
    rep_df = rep_df.dropna(subset=['dispatch_time', 'completion_time'])
    
    if rep_df.empty:
        return 0.0
        
    # Definir a Janela Operacional Global da Instância
    # Do primeiro despacho de qualquer veículo até a última conclusão de qualquer veículo
    global_start = rep_df['dispatch_time'].min()
    global_end = rep_df['completion_time'].max()
    
    if pd.isna(global_start) or pd.isna(global_end):
        return 0.0
        
    global_duration_seconds = (global_end - global_start).total_seconds()
    total_fleet_active_seconds = 0.0

    # Calcular tempo ativo total da frota
    for _, group in rep_df.groupby('vehicle_id'):
        intervals = []
        for _, r in group.iterrows():
            intervals.append((r['dispatch_time'], r['completion_time']))
            
        if not intervals:
            continue
            
        # Sort
        intervals.sort(key=lambda x: x[0])
        
        # Merge overlapping intervals
        merged = []
        if intervals:
            curr_start, curr_end = intervals[0]
            for next_start, next_end in intervals[1:]:
                if next_start <= curr_end:
                    curr_end = max(curr_end, next_end)
                else:
                    merged.append((curr_start, curr_end))
                    curr_start, curr_end = next_start, next_end
            merged.append((curr_start, curr_end))
            
        active_duration = sum((end - start).total_seconds() for start, end in merged)
        total_fleet_active_seconds += active_duration

    # Ociosidade = (Tempo Total Disponível da Frota) - (Tempo Total Trabalhado)
    # Tempo Disponível = Duração da Operação * Número de Veículos na Frota
    n_vehicles = int(row['n_vehicles'])
    total_capacity_seconds = global_duration_seconds * n_vehicles
    
    total_idle_seconds = max(0.0, total_capacity_seconds - total_fleet_active_seconds)
    
    return (total_idle_seconds / n_vehicles) / 60.0 # Média por veículo em minutos

def generate_plots():
    # Configuração: Filtro e Renomeação de Algoritmos
    # Apenas os algoritmos presentes neste dicionário serão plotados.
    # Chave = Nome original no CSV, Valor = Nome para exibição no gráfico.
    strategies_map = {
        "greedy_clustering+brkga": "Greedy Clust + BRKGA",
        "ckmeans+brkga": "CK-Means + BRKGA",
        #"brkga_hybrid": "BRKGA Híbrido",
        "greedy_hybrid": "Greedy",
        "manual_hybrid": "Cálculo Manual",
    }

    csv_file = 'results_test_datadeval.csv'
    
    # Verifica se o arquivo existe, tenta usar a cópia se o original não existir (baseado no contexto)
    if not os.path.exists(csv_file):
        if os.path.exists('results_test_datadeval copy.csv'):
            csv_file = 'results_test_datadeval copy.csv'
            print(f"Aviso: Usando '{csv_file}' pois o original não foi encontrado.")
        else:
            print(f"Erro: Arquivo {csv_file} não encontrado. Execute o pytest.py primeiro.")
            return

    print(f"Lendo dados de {csv_file}...")
    try:
        df = pd.read_csv(csv_file)
    except Exception as e:
        print(f"Erro ao ler CSV: {e}")
        return

    # Filtragem e Renomeação
    # Mantém apenas as estratégias presentes no dicionário keys
    df = df[df['strategy'].isin(strategies_map.keys())].copy()
    
    # Calcular ociosidade antes de renomear as estratégias (pois precisamos dos nomes originais para os arquivos)
    print("Calculando tempos de ociosidade a partir dos relatórios...")
    df['avg_idle_time'] = df.apply(calculate_idle_from_report, axis=1)
    
    # Renomeia as estratégias na coluna 'strategy'
    df['strategy'] = df['strategy'].map(strategies_map)

    if df.empty:
        print("Aviso: O DataFrame está vazio após a filtragem. Verifique os nomes das estratégias no 'strategies_map'.")
        return

    # Configuração do estilo dos gráficos
    sns.set_theme(style="whitegrid")
    
    # --- 1. Quantas entregas cada veiculo faz por rota? ---
    # Interpretação: Distribuição de carga por veículo, agrupado pelo tamanho da frota disponível.
    print("Gerando gráfico 1: Entregas por veículo...")
    
    # Transformar colunas de veículos em linhas (formato longo) para facilitar o plot
    vehicle_cols = [col for col in df.columns if col.startswith('vehicle_')]
    df_long = pd.melt(df, id_vars=['strategy', 'n_vehicles'], value_vars=vehicle_cols, 
                      var_name='vehicle_id', value_name='deliveries')
    
    # Remover veículos não utilizados (-1)
    df_long = df_long[df_long['deliveries'] != -1]
    
    # Extrair apenas o número do veículo para o eixo X (ex: 'vehicle_1' -> 1)
    df_long['vehicle_num'] = df_long['vehicle_id'].str.extract(r'(\d+)').astype(int)

    # Plotar usando FacetGrid para separar por número de veículos disponíveis
    g = sns.catplot(
        data=df_long, kind="bar",
        x="vehicle_num", y="deliveries", hue="strategy", col="n_vehicles",
        col_wrap=3, height=4, aspect=1.2, sharey=False, errorbar=None,
        palette="viridis"
    )
    g.set_axis_labels("ID do Veículo", "Média de Entregas")
    g.set_titles("Frota: {col_name} Veículo(s)")
    g.fig.suptitle("1. Distribuição de Entregas por Veículo (Média)", y=1.02)
    
    # Adicionando valores exatos nas barras
    for ax in g.axes.flat:
        for container in ax.containers:
            ax.bar_label(container, fmt='%.1f', label_type='edge', padding=2, fontsize=8, rotation=90)
            
    plt.savefig("grafico_1_entregas_por_veiculo.png", bbox_inches='tight')
    plt.close()

    # --- 2. Penalidade média geral por algoritmo ---
    print("Gerando gráfico 2: Penalidade média geral...")
    plt.figure(figsize=(12, 7))
    ax = sns.barplot(data=df, x="strategy", y="avg_penalty", errorbar=None, palette="magma")
    plt.title("2. Penalidade Média Geral por Algoritmo")
    plt.xlabel("Algoritmo")
    plt.ylabel("Penalidade Média (por entrega)")
    plt.xticks(rotation=45)
    
    # Adicionando valores exatos
    for container in ax.containers:
        ax.bar_label(container, fmt='%.2f', padding=3)
        
    plt.tight_layout()
    plt.savefig("grafico_2_penalidade_geral.png")
    plt.close()

    # --- 3. Penalidade média por veiculo por algoritmo ---
    # Interpretação: Como a penalidade média do sistema varia conforme a quantidade de veículos aumenta.
    print("Gerando gráfico 3: Penalidade por tamanho da frota...")
    plt.figure(figsize=(12, 7))
    sns.lineplot(
        data=df, x="n_vehicles", y="avg_penalty", hue="strategy", style="strategy",
        markers=True, dashes=False, errorbar=None, palette="tab10", linewidth=2.5, markersize=9
    )
    plt.title("3. Penalidade Média vs Quantidade de Veículos")
    plt.xlabel("Quantidade de Veículos")
    plt.ylabel("Penalidade Média (por entrega)")
    plt.xticks(sorted(df['n_vehicles'].unique()))
    plt.grid(True, which='both', linestyle='--', linewidth=0.5)
    plt.legend(title='Estratégia', bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()
    plt.savefig("grafico_3_penalidade_por_frota.png")
    plt.close()

    # --- 4. Tempo de execução médio geral por algoritmo ---
    print("Gerando gráfico 4: Tempo de execução geral...")
    plt.figure(figsize=(12, 7))
    ax = sns.barplot(data=df, x="strategy", y="execution_time", errorbar=None, palette="rocket")
    plt.title("4. Tempo de Execução Médio Geral por Algoritmo")
    plt.xlabel("Algoritmo")
    plt.ylabel("Tempo de Execução (s)")
    plt.xticks(rotation=45)
    
    # Adicionando valores exatos
    for container in ax.containers:
        ax.bar_label(container, fmt='%.4f', padding=3)
        
    plt.tight_layout()
    plt.savefig("grafico_4_tempo_execucao_geral.png")
    plt.close()

    # --- 5. Tempo de execução médio por veiculo por algoritmo ---
    # Interpretação: Como o tempo de execução escala com a quantidade de veículos.
    print("Gerando gráfico 5: Tempo de execução por tamanho da frota...")
    plt.figure(figsize=(12, 7))
    sns.lineplot(
        data=df, x="n_vehicles", y="execution_time", hue="strategy", style="strategy",
        markers=True, dashes=False, errorbar=None, palette="tab10", linewidth=2.5, markersize=9
    )
    plt.title("5. Tempo de Execução vs Quantidade de Veículos")
    plt.xlabel("Quantidade de Veículos")
    plt.ylabel("Tempo de Execução (s)")
    plt.xticks(sorted(df['n_vehicles'].unique()))
    plt.grid(True, which='both', linestyle='--', linewidth=0.5)
    plt.legend(title='Estratégia', bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()
    plt.savefig("grafico_5_tempo_execucao_por_frota.png")
    plt.close()

    # --- 6. Tempo de Ociosidade Médio vs Quantidade de Veículos ---
    # Interpretação: Eficiência do uso da frota.
    if 'avg_idle_time' in df.columns and df['avg_idle_time'].notna().any():
        print("Gerando gráfico 6: Tempo de ociosidade por tamanho da frota...")
        plt.figure(figsize=(12, 7))
        sns.lineplot(
            data=df, x="n_vehicles", y="avg_idle_time", hue="strategy", style="strategy",
            markers=True, dashes=False, errorbar=None, palette="tab10", linewidth=2.5, markersize=9
        )
        plt.title("6. Tempo de Ociosidade Médio vs Quantidade de Veículos")
        plt.xlabel("Quantidade de Veículos")
        plt.ylabel("Tempo de Ociosidade Médio (min)")
        plt.xticks(sorted(df['n_vehicles'].unique()))
        plt.grid(True, which='both', linestyle='--', linewidth=0.5)
        plt.legend(title='Estratégia', bbox_to_anchor=(1.05, 1), loc='upper left')
        plt.tight_layout()
        plt.savefig("grafico_6_ociosidade_por_frota.png")
        plt.close()

    # --- 7. Relação Ociosidade vs Penalidade (Trade-off) ---
    if 'avg_idle_time' in df.columns and df['avg_idle_time'].notna().any():
        print("Gerando gráfico 7: Ociosidade vs Penalidade (Trade-off)...")
        plt.figure(figsize=(12, 8))
        
        # Garantir que n_vehicles seja numérico para ordenação e agregação
        df['n_vehicles'] = pd.to_numeric(df['n_vehicles'], errors='coerce')
        
        # Agrupar por estratégia e número de veículos para obter a média (reduzindo o ruído)
        df_agg = df.groupby(['strategy', 'n_vehicles'])[['avg_idle_time', 'avg_penalty']].mean().reset_index()
        df_agg = df_agg.sort_values(by=['strategy', 'n_vehicles'])

        sns.lineplot(
            data=df_agg, x="avg_idle_time", y="avg_penalty", hue="strategy", style="strategy",
            markers=True, dashes=False, palette="tab10", linewidth=2, markersize=10, sort=False
        )
        
        # Adicionar anotações indicando a quantidade de veículos em cada ponto
        for i in range(df_agg.shape[0]):
            row = df_agg.iloc[i]
            if pd.notna(row['avg_idle_time']) and pd.notna(row['avg_penalty']):
                plt.text(
                    row['avg_idle_time'], row['avg_penalty'], 
                    f" {int(row['n_vehicles'])}v", 
                    fontsize=9, ha='left', va='bottom', fontweight='bold'
                )

        # Adicionar quadrantes baseados na mediana para separar o trade-off
        mid_idle = df_agg['avg_idle_time'].median()
        mid_penalty = df_agg['avg_penalty'].median()
        
        plt.axvline(x=mid_idle, color='gray', linestyle='--', alpha=0.5)
        plt.axhline(y=mid_penalty, color='gray', linestyle='--', alpha=0.5)

        # Rótulos dos quadrantes
        ax = plt.gca()
        xlim = ax.get_xlim()
        ylim = ax.get_ylim()
        
        # Posicionamento relativo dos textos nos 4 cantos
        ax.text(xlim[0] + (mid_idle - xlim[0])*0.05, ylim[1] - (ylim[1] - mid_penalty)*0.05, 
                "Sobrecarga\n(Baixa Ociosidade, Alta Penalidade)", fontsize=9, color='red', alpha=0.6, ha='left', va='top')
        ax.text(xlim[1] - (xlim[1] - mid_idle)*0.05, ylim[1] - (ylim[1] - mid_penalty)*0.05, 
                "Ineficiente\n(Alta Ociosidade, Alta Penalidade)", fontsize=9, color='orange', alpha=0.6, ha='right', va='top')
        ax.text(xlim[0] + (mid_idle - xlim[0])*0.05, ylim[0] + (mid_penalty - ylim[0])*0.05, 
                "Ideal\n(Baixa Ociosidade, Baixa Penalidade)", fontsize=9, color='green', alpha=0.6, ha='left', va='bottom')
        ax.text(xlim[1] - (xlim[1] - mid_idle)*0.05, ylim[0] + (mid_penalty - ylim[0])*0.05, 
                "Folga Operacional\n(Alta Ociosidade, Baixa Penalidade)", fontsize=9, color='blue', alpha=0.6, ha='right', va='bottom')

        plt.title("7. Trade-off: Ociosidade vs Penalidade (Média por Tamanho de Frota)")
        plt.xlabel("Tempo de Ociosidade Médio (min)")
        plt.ylabel("Penalidade Média (por entrega)")
        plt.grid(True, which='both', linestyle='--', linewidth=0.5)
        plt.legend(title='Estratégia', bbox_to_anchor=(1.05, 1), loc='upper left')
        plt.tight_layout()
        plt.savefig("grafico_7_ociosidade_vs_penalidade.png")
        plt.close()

    # --- Tabela Resumo ---
    print("\n--- Tabela Resumo das Estratégias ---")
    summary_cols = ['avg_penalty', 'execution_time']
    if 'avg_idle_time' in df.columns:
        summary_cols.append('avg_idle_time')
    
    summary = df.groupby('strategy')[summary_cols].mean().reset_index()
    
    col_map = {'strategy': 'Estratégia', 'avg_penalty': 'Penalidade Média', 'execution_time': 'Tempo Execução (s)', 'avg_idle_time': 'Ociosidade (min)'}
    summary_display = summary.rename(columns=col_map)
    
    summary_display['Penalidade Média'] = summary_display['Penalidade Média'].map('{:.2f}'.format)
    summary_display['Tempo Execução (s)'] = summary_display['Tempo Execução (s)'].map('{:.4f}'.format)
    if 'Ociosidade (min)' in summary_display.columns:
        summary_display['Ociosidade (min)'] = summary_display['Ociosidade (min)'].map('{:.2f}'.format)
        
    markdown_table = summary_display.to_markdown(index=False)
    print(markdown_table)
    with open("resumo_estrategias.md", "w", encoding="utf-8") as f:
        f.write("# Resumo Comparativo das Estratégias\n\n" + markdown_table)

    print("\nConcluído! Os gráficos foram salvos como arquivos .png e o resumo em resumo_estrategias.md.")

if __name__ == "__main__":
    generate_plots()