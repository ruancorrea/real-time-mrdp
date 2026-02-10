import pandas as pd
import os
import glob
from datetime import datetime, timedelta
import math
import matplotlib.pyplot as plt
import seaborn as sns

def plot_willy_tradeoff():
    """
    Analisa o dataset real (DATASET_willy.csv) para cada dia (instância),
    calcula a penalidade média e a ociosidade média global, e gera um
    gráfico de trade-off (Ociosidade vs. Penalidade).
    """
    dataset_path = 'DATASET_willy.csv'
    if not os.path.exists(dataset_path):
        print(f"Erro: Arquivo {dataset_path} não encontrado.")
        return

    print(f"Lendo {dataset_path}...")
    try:
        df = pd.read_csv(dataset_path, skipinitialspace=True)
    except Exception as e:
        print(f"Erro ao ler CSV: {e}")
        return

    # --- Normalização e Preparação dos Dados ---
    df.columns = [c.strip() for c in df.columns]
    df['DATA DA VENDA'] = df['DATA DA VENDA'].astype(str).str.strip()
    df['date'] = pd.to_datetime(df['DATA DA VENDA'], format='%d/%m/%Y', errors='coerce')
    df['NR. VENDA LOCAL'] = df['NR. VENDA LOCAL'].astype(str).str.strip()
    df['NOME'] = df['NOME'].astype(str).str.strip()

    if df['date'].isna().all():
        print("Erro: Nenhuma data válida encontrada.")
        return

    unique_dates = sorted(df['date'].dropna().unique())
    date_to_instance = {d: i for i, d in enumerate(unique_dates)}
    df['instance'] = df['date'].map(date_to_instance)

    instance_metrics = []
    print(f"Processando {len(unique_dates)} instâncias (dias) encontradas...")

    # --- Loop por cada instância (dia) para calcular métricas ---
    for target_date, instance_id in date_to_instance.items():
        group = df[df['instance'] == instance_id].copy()
        
        # --- 1. Cálculo da Penalidade Média (lógica de analyze_willy.py) ---
        deadlines = {}
        report_pattern = os.path.join("reports", "*", f"instance_{int(instance_id)}_v*.csv")
        report_files = glob.glob(report_pattern)
        if report_files:
            rep_df = pd.read_csv(report_files[0])
            rep_df['delivery_id'] = rep_df['delivery_id'].astype(str).str.strip()
            for _, row in rep_df.iterrows():
                if 'deadline_time' in row and pd.notna(row['deadline_time']):
                    deadlines[row['delivery_id']] = pd.to_datetime(row['deadline_time'])

        total_penalty = 0.0
        count_penalty = 0
        for _, row in group.iterrows():
            d_id = row['NR. VENDA LOCAL']
            if d_id in deadlines and 'HR. RETORNO' in row and pd.notna(row['HR. RETORNO']):
                time_str = str(row['HR. RETORNO']).strip()
                if not time_str: continue
                try:
                    deadline_dt = deadlines[d_id].replace(tzinfo=None)
                    sim_base_date = datetime(2025, 1, 1).date()
                    sale_time = datetime.strptime(str(row['HR. VENDA']).strip(), "%H:%M:%S").time()
                    return_time = datetime.strptime(time_str, "%H:%M:%S").time()
                    sale_dt = datetime.combine(sim_base_date, sale_time)
                    completion_dt = datetime.combine(sim_base_date, return_time)
                    if completion_dt < sale_dt: completion_dt += timedelta(days=1)
                    
                    delay_minutes = (completion_dt - deadline_dt).total_seconds() / 60.0
                    lateness = max(0.0, delay_minutes)
                    penalty = int(math.ceil(lateness / 5.0) * 100) if lateness > 0 else 0
                    total_penalty += penalty
                    count_penalty += 1
                except (ValueError, TypeError):
                    continue
        avg_penalty = total_penalty / count_penalty if count_penalty > 0 else 0.0

        # --- 2. Cálculo da Ociosidade Média Global (lógica de investigate_willy.py) ---
        driver_stats = []
        drivers = group['NOME'].unique()
        for driver in drivers:
            driver_data = group[group['NOME'] == driver]
            intervals = []
            for _, row in driver_data.iterrows():
                try:
                    start_str = str(row.get('HR. SAÍDA', '')).strip()
                    if not start_str or start_str.lower() == 'nan':
                        start_str = str(row.get('HR. VENDA', '')).strip()
                    end_str = str(row.get('HR. RETORNO', '')).strip()
                    if start_str and end_str and end_str.lower() != 'nan':
                        start_dt = datetime.strptime(f"{row['DATA DA VENDA']} {start_str}", "%d/%m/%Y %H:%M:%S")
                        end_dt = datetime.strptime(f"{row['DATA DA VENDA']} {end_str}", "%d/%m/%Y %H:%M:%S")
                        if end_dt < start_dt: end_dt += timedelta(days=1)
                        intervals.append((start_dt, end_dt))
                except (ValueError, TypeError):
                    continue
            
            if intervals:
                intervals.sort(key=lambda x: x[0])
                merged = []
                curr_start, curr_end = intervals[0]
                for next_start, next_end in intervals[1:]:
                    if next_start <= curr_end:
                        curr_end = max(curr_end, next_end)
                    else:
                        merged.append((curr_start, curr_end))
                        curr_start, curr_end = next_start, next_end
                merged.append((curr_start, curr_end))
                
                driver_stats.append({
                    'start': min(start for start, end in intervals),
                    'end': max(end for start, end in intervals),
                    'active_seconds': sum((end - start).total_seconds() for start, end in merged)
                })

        avg_global_idle_min = 0.0
        if driver_stats:
            global_start = min(d['start'] for d in driver_stats)
            global_end = max(d['end'] for d in driver_stats)
            global_duration = global_end - global_start
            total_fleet_active_seconds = sum(d['active_seconds'] for d in driver_stats)
            n_drivers = len(drivers)
            total_capacity_seconds = global_duration.total_seconds() * n_drivers
            global_idle_seconds = max(0, total_capacity_seconds - total_fleet_active_seconds)
            avg_global_idle_min = (global_idle_seconds / n_drivers) / 60.0 if n_drivers > 0 else 0.0

        instance_metrics.append({
            'instance': instance_id,
            'avg_penalty': avg_penalty,
            'total_penalty': total_penalty,
            'avg_idle_time': avg_global_idle_min,
            'n_vehicles': len(drivers)
        })

    if not instance_metrics:
        print("Nenhuma métrica pôde ser calculada. Verifique os dados.")
        return

    # --- 3. Geração do Gráfico ---
    results_df = pd.DataFrame(instance_metrics)
    print("\nMétricas calculadas para os dados reais:")
    print(results_df.head())

    print("\nGerando gráfico de trade-off para os dados reais...")
    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(12, 8))

    # Usar scatterplot, onde cada ponto é um dia de operação
    plot = sns.scatterplot(
        data=results_df,
        x="avg_idle_time",
        y="avg_penalty",
        hue="n_vehicles",    # Cor por número de motoristas
        size="n_vehicles",   # Tamanho por número de motoristas
        sizes=(50, 300),
        palette="viridis",
        legend="full"
    )

    # Adicionar quadrantes
    mid_idle = results_df['avg_idle_time'].median()
    mid_penalty = results_df['avg_penalty'].median()
    
    plt.axvline(x=mid_idle, color='gray', linestyle='--', alpha=0.5)
    plt.axhline(y=mid_penalty, color='gray', linestyle='--', alpha=0.5)

    ax = plt.gca()
    xlim = ax.get_xlim()
    ylim = ax.get_ylim()
    
    ax.text(xlim[0] + (mid_idle - xlim[0])*0.05, ylim[1] - (ylim[1] - mid_penalty)*0.05, 
            "Sobrecarga\n(Baixa Ociosidade, Alta Penalidade)", fontsize=9, color='red', alpha=0.6, ha='left', va='top')
    ax.text(xlim[1] - (xlim[1] - mid_idle)*0.05, ylim[1] - (ylim[1] - mid_penalty)*0.05, 
            "Ineficiente\n(Alta Ociosidade, Alta Penalidade)", fontsize=9, color='orange', alpha=0.6, ha='right', va='top')
    ax.text(xlim[0] + (mid_idle - xlim[0])*0.05, ylim[0] + (mid_penalty - ylim[0])*0.05, 
            "Ideal\n(Baixa Ociosidade, Baixa Penalidade)", fontsize=9, color='green', alpha=0.6, ha='left', va='bottom')
    ax.text(xlim[1] - (xlim[1] - mid_idle)*0.05, ylim[0] + (mid_penalty - ylim[0])*0.05, 
            "Folga Operacional\n(Alta Ociosidade, Baixa Penalidade)", fontsize=9, color='blue', alpha=0.6, ha='right', va='bottom')

    plt.title("8. Trade-off: Ociosidade vs Penalidade (Dados Reais 'Willy')")
    plt.xlabel("Ociosidade Média Global por Veículo (min)")
    plt.ylabel("Penalidade Média por Entrega")
    plot.legend(title='Nº de Motoristas', bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.tight_layout()
    
    output_filename = "grafico_8_willy_tradeoff.png"
    plt.savefig(output_filename)
    print(f"\nGráfico salvo como '{output_filename}'")
    plt.close()

    # --- 4. Gráfico de Penalidade Média por Quantidade de Veículos ---
    print("\nGerando gráfico de Penalidade Média por Quantidade de Veículos...")
    plt.figure(figsize=(12, 7))
    ax = sns.barplot(data=results_df, x="n_vehicles", y="avg_penalty", palette="magma", errorbar=None)
    plt.title("9. Penalidade Média por Quantidade de Veículos (Dados Reais 'Willy')")
    plt.xlabel("Quantidade de Veículos Utilizados")
    plt.ylabel("Penalidade Média")
    for container in ax.containers:
        ax.bar_label(container, fmt='%.2f', padding=3)
    plt.tight_layout()
    plt.savefig("grafico_9_willy_penalidade_media.png")
    plt.close()

    # --- 5. Gráfico de Penalidade Total por Quantidade de Veículos ---
    print("\nGerando gráfico de Penalidade Total por Quantidade de Veículos...")
    plt.figure(figsize=(12, 7))
    ax = sns.barplot(data=results_df, x="n_vehicles", y="total_penalty", palette="rocket", errorbar=None)
    plt.title("10. Penalidade Total por Quantidade de Veículos (Dados Reais 'Willy')")
    plt.xlabel("Quantidade de Veículos Utilizados")
    plt.ylabel("Penalidade Total")
    for container in ax.containers:
        ax.bar_label(container, fmt='%.2f', padding=3)
    plt.tight_layout()
    plt.savefig("grafico_10_willy_penalidade_total.png")
    plt.close()

if __name__ == "__main__":
    plot_willy_tradeoff()