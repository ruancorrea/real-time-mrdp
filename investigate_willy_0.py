import pandas as pd
import os
from datetime import datetime, timedelta

def investigate_willy_0():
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
    
    # Normalizar nomes das colunas
    df.columns = [c.strip() for c in df.columns]
    
    # Limpar e converter datas
    df['DATA DA VENDA'] = df['DATA DA VENDA'].astype(str).str.strip()
    df['date'] = pd.to_datetime(df['DATA DA VENDA'], format='%d/%m/%Y', errors='coerce')
    
    # Identificar Instância 0 (primeira data)
    unique_dates = sorted(df['date'].dropna().unique())
    if not unique_dates:
        print("Nenhuma data válida encontrada.")
        return
        
    target_date = unique_dates[0]
    print(f"Analisando Instância 0: Data {target_date.date()}")
    
    # Filtrar dados da instância 0
    df_inst0 = df[df['date'] == target_date].copy()
    
    if 'NOME' not in df_inst0.columns:
        print("Coluna 'NOME' não encontrada.")
        return

    df_inst0['NOME'] = df_inst0['NOME'].astype(str).str.strip()
    
    # Agrupar por motorista
    drivers = df_inst0['NOME'].unique()
    
    driver_stats = []

    for driver in drivers:
        driver_data = df_inst0[df_inst0['NOME'] == driver]
        
        intervals = []
        
        for _, row in driver_data.iterrows():
            try:
                # Tenta pegar HR. SAÍDA, se falhar pega HR. VENDA
                start_str = str(row.get('HR. SAÍDA', '')).strip()
                if not start_str or start_str.lower() == 'nan':
                     start_str = str(row.get('HR. VENDA', '')).strip()
                
                end_str = str(row.get('HR. RETORNO', '')).strip()
                
                if start_str and end_str and end_str.lower() != 'nan':
                    start_dt = datetime.strptime(f"{row['DATA DA VENDA']} {start_str}", "%d/%m/%Y %H:%M:%S")
                    end_dt = datetime.strptime(f"{row['DATA DA VENDA']} {end_str}", "%d/%m/%Y %H:%M:%S")
                    
                    # Ajuste para virada de dia (se retorno for menor que saída, assume dia seguinte)
                    if end_dt < start_dt:
                         end_dt += timedelta(days=1)

                    intervals.append((start_dt, end_dt))
            except ValueError:
                continue
        
        if intervals:
            # Sort by start time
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
            
            total_active_seconds = sum((end - start).total_seconds() for start, end in merged)
            
            first_activity = min(start for start, end in intervals)
            last_activity = max(end for start, end in intervals)
            
            total_duration = last_activity - first_activity
            idle_time = total_duration - timedelta(seconds=total_active_seconds)
            if idle_time.total_seconds() < 0: idle_time = timedelta(0)
            
            deliveries_count = len(driver_data)
            
            driver_stats.append({
                'driver': driver,
                'start': first_activity,
                'end': last_activity,
                'count': deliveries_count,
                'duration': total_duration,
                'idle': idle_time,
                'active_seconds': total_active_seconds
            })

    # Ordenar por horário de início
    driver_stats.sort(key=lambda x: x['start'])
    
    print(f"\nEncontrados {len(drivers)} motoristas na Instância 0.")
    print("-" * 140)
    print(f"{'Motorista':<25} | {'Início (1ª Saída)':<20} | {'Fim (Último Retorno)':<20} | {'Duração':<10} | {'Ociosidade':<10} | {'Entregas':<8}")
    print("-" * 140)
    
    for stat in driver_stats:
        print(f"{stat['driver']:<25} | {stat['start'].strftime('%d/%m %H:%M:%S')}      | {stat['end'].strftime('%d/%m %H:%M:%S')}      | {str(stat['duration']):<10} | {str(stat['idle']):<10} | {stat['count']:<8}")

    # --- Análise Global da Frota (Comparável com Simulação) ---
    if driver_stats:
        global_start = min(d['start'] for d in driver_stats)
        global_end = max(d['end'] for d in driver_stats)
        global_duration = global_end - global_start
        
        total_fleet_active_seconds = sum(d['active_seconds'] for d in driver_stats)
        n_drivers = len(drivers)
        
        total_capacity_seconds = global_duration.total_seconds() * n_drivers
        global_idle_seconds = max(0, total_capacity_seconds - total_fleet_active_seconds)
        avg_global_idle_min = (global_idle_seconds / n_drivers) / 60.0
        
        print("\n" + "="*140)
        print(f"ANÁLISE GLOBAL DA FROTA (Para comparação com algoritmos)")
        print(f"Janela Operacional: {global_start.strftime('%H:%M')} até {global_end.strftime('%H:%M')} (Duração: {global_duration})")
        print(f"Capacidade Total ({n_drivers} motoristas): {timedelta(seconds=total_capacity_seconds)}")
        print(f"Tempo Total Trabalhado (Soma): {timedelta(seconds=total_fleet_active_seconds)}")
        print(f"Ociosidade Global Média por Veículo: {avg_global_idle_min:.2f} min")
        print("="*140)

if __name__ == "__main__":
    investigate_willy_0()