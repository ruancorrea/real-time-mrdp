import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import os

def plot_speed_sensitivity_by_vehicles():
    # Diretório base onde o script está localizado
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Mapeamento das velocidades para os arquivos correspondentes
    files_map = {
        20: 'results_test_datadeval_20khm.csv',
        30: 'results_test_datadeval_30khm.csv',
        40: 'results_test_datadeval_40khm.csv',
        50: 'results_test_datadeval_50khm.csv',
        60: 'results_test_datadeval_60khm.csv',
        70: 'results_test_datadeval_70khm.csv',
        80: 'results_test_datadeval_80khm.csv'
    }

    # Mapeamento para nomes mais legíveis no gráfico
    strategies_map = {
        "greedy_clustering+brkga": "FirstFit + BRKGA",
        "ckmeans+brkga": "CK-Means + BRKGA",
        #"brkga_hybrid": "BRKGA Híbrido",
        "greedy_hybrid": "Greedy",
        "manual_hybrid": "Cálculo Manual",
    }

    dfs = []

    print("Lendo arquivos de resultados...")
    for speed, filename in files_map.items():
        file_path = os.path.join(base_dir, filename)
        if os.path.exists(file_path):
            try:
                df = pd.read_csv(file_path)
                # Adiciona a coluna de velocidade para diferenciar os datasets
                df['Speed'] = speed
                dfs.append(df)
                print(f" - {filename}: Carregado com sucesso ({len(df)} registros)")
            except Exception as e:
                print(f" - {filename}: Erro ao ler ({e})")
        else:
            print(f" - {filename}: Arquivo não encontrado")

    if not dfs:
        print("Nenhum dado foi carregado. Verifique se os arquivos CSV estão na pasta.")
        return

    # Concatena todos os dataframes
    full_df = pd.concat(dfs, ignore_index=True)

    # Filtra apenas as estratégias de interesse e renomeia
    full_df = full_df[full_df['strategy'].isin(strategies_map.keys())].copy()
    full_df['strategy'] = full_df['strategy'].map(strategies_map)

    # Agregação: Calcula a média da penalidade por estratégia, velocidade e número de veículos
    agg_df = full_df.groupby(['strategy', 'Speed', 'n_vehicles'])['avg_penalty'].mean().reset_index()

    # Configuração do estilo do gráfico
    sns.set_theme(style="whitegrid")
    
    # Criar um FacetGrid para separar por número de veículos
    # col_wrap=3 significa que teremos no máximo 3 gráficos por linha
    g = sns.FacetGrid(agg_df, col="n_vehicles", col_wrap=3, height=4, aspect=1.2, sharey=False)
    
    g.map_dataframe(
        sns.lineplot,
        x="Speed",
        y="avg_penalty",
        hue="strategy",
        style="strategy",
        markers=True,
        dashes=False,
        linewidth=2.5,
        markersize=8,
        palette="tab10"
    )

    # Ajustes de legenda e títulos
    g.add_legend(title="Estratégia", bbox_to_anchor=(1.02, 0.5), loc='center left')
    g.set_titles("Frota: {col_name} Veículo(s)")
    g.set_axis_labels("Velocidade Média (km/h)", "Penalidade Média")
    
    # Ajustar ticks do eixo X para mostrar apenas as velocidades testadas
    for ax in g.axes.flat:
        ax.set_xticks(list(files_map.keys()))
        ax.grid(True, which='both', linestyle='--', linewidth=0.5)

    g.fig.suptitle("Sensibilidade à Velocidade do Motorista por Número de Veículos", y=1.02, fontsize=16)
    
    output_file = os.path.join(base_dir, "grafico_sensibilidade_velocidade_por_veiculos.png")
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\nGráfico gerado e salvo em: {output_file}")
    plt.close()

if __name__ == "__main__":
    plot_speed_sensitivity_by_vehicles()
