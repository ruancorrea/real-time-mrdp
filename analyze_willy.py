import pandas as pd
import os
import glob
from datetime import datetime, timedelta
import math

def analyze_willy():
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
    
    # Normalizar nomes das colunas e dados
    df.columns = [c.strip() for c in df.columns]
    
    if 'NR. VENDA LOCAL' not in df.columns or 'DATA DA VENDA' not in df.columns:
        print("Colunas necessárias ('NR. VENDA LOCAL', 'DATA DA VENDA') não encontradas.")
        return

    df['NR. VENDA LOCAL'] = df['NR. VENDA LOCAL'].astype(str).str.strip()
    
    # Limpar espaços em branco da coluna de data antes de converter
    df['DATA DA VENDA'] = df['DATA DA VENDA'].astype(str).str.strip()
    df['date'] = pd.to_datetime(df['DATA DA VENDA'], format='%d/%m/%Y', errors='coerce')

    if df['date'].isna().all():
        print("Erro: Nenhuma data válida encontrada. Verifique o formato da coluna 'DATA DA VENDA'.")
        return

    # Mapear datas para instâncias (0, 1, 2...)
    unique_dates = sorted(df['date'].dropna().unique())
    date_to_instance = {d: i for i, d in enumerate(unique_dates)}
    df['instance'] = df['date'].map(date_to_instance)
    
    results = []
    print(f"Processando {len(unique_dates)} instâncias encontradas...")
    
    # Processar cada instância
    for instance_id in sorted(date_to_instance.values()):
        group = df[df['instance'] == instance_id]
        
        # Tentar obter os prazos (deadlines) dos relatórios gerados pelo pytest.py
        # Procuramos qualquer arquivo de relatório para esta instância para pegar o deadline correto
        deadlines = {}
        report_pattern = os.path.join("reports", "*", f"instance_{int(instance_id)}_v*.csv")
        report_files = glob.glob(report_pattern)
        
        if report_files:
            try:
                # Lê o primeiro relatório encontrado apenas para mapear ID -> Deadline
                rep_df = pd.read_csv(report_files[0])
                rep_df['delivery_id'] = rep_df['delivery_id'].astype(str).str.strip()
                
                for _, row in rep_df.iterrows():
                    if 'deadline_time' in row and pd.notna(row['deadline_time']):
                        deadlines[row['delivery_id']] = pd.to_datetime(row['deadline_time'])
            except Exception as e:
                print(f"Aviso: Erro ao ler relatório de prazos para instância {instance_id}: {e}")
        
        # Calcular métricas
        total_penalty = 0.0
        count_penalty = 0
        
        # Contagem de veículos e entregas por veículo
        if 'NOME' in group.columns:
            group['NOME'] = group['NOME'].astype(str).str.strip()
            drivers_counts = group['NOME'].value_counts()
            n_vehicles_utilizados = len(drivers_counts)
            deliveries_per_vehicle = drivers_counts.tolist() # Ordenado decrescente
        else:
            n_vehicles_utilizados = 0
            deliveries_per_vehicle = []

        # Calcular penalidade comparando HR. RETORNO com deadline obtido
        for _, row in group.iterrows():
            d_id = row['NR. VENDA LOCAL']
            
            if d_id in deadlines and 'HR. RETORNO' in row and pd.notna(row['HR. RETORNO']):
                time_str = str(row['HR. RETORNO']).strip()
                if not time_str: continue
                
                try:
                    deadline_dt = deadlines[d_id]
                    # Remover timezone para comparação se necessário
                    if deadline_dt.tzinfo:
                        deadline_dt = deadline_dt.replace(tzinfo=None)

                    # Construir datetime de conclusão (HR. RETORNO) alinhado com a simulação (2025)
                    # A simulação usa 01/01/2025 como base.
                    sim_base_date = datetime(2025, 1, 1).date()
                    sale_time = datetime.strptime(str(row['HR. VENDA']).strip(), "%H:%M:%S").time()
                    return_time = datetime.strptime(time_str, "%H:%M:%S").time()
                    
                    sale_dt = datetime.combine(sim_base_date, sale_time)
                    completion_dt = datetime.combine(sim_base_date, return_time)
                    
                    # Se o retorno for antes da venda (considerando apenas hora), assumimos dia seguinte
                    if completion_dt < sale_dt:
                        completion_dt += timedelta(days=1)
                    
                    # Penalidade = atraso em minutos (se houver)
                    delay_minutes = (completion_dt - deadline_dt).total_seconds() / 60.0
                    
                    # Lógica alinhada com compute_penalty_from_arrival (service/helpers.py)
                    # Penalidade por blocos de 5 minutos (100 pontos por bloco)
                    lateness = max(0.0, delay_minutes)
                    if lateness <= 0:
                        penalty = 0
                    else:
                        blocks = math.ceil(lateness / 5.0)
                        penalty = int(blocks * 100)
                    
                    total_penalty += penalty
                    count_penalty += 1
                except ValueError:
                    continue
        
        avg_penalty = total_penalty / count_penalty if count_penalty > 0 else 0.0
        
        row_data = {
            'instance': int(instance_id),
            'avg_penalty': round(avg_penalty, 2),
            '_n_vehicles_utilizados': n_vehicles_utilizados
        }
        
        for idx, count in enumerate(deliveries_per_vehicle):
            row_data[f'vehicle_{idx+1}'] = count
            
        results.append(row_data)

    if not results:
        print("Aviso: Nenhum resultado foi gerado.")
        return

    final_df = pd.DataFrame(results).fillna(-1) # Preenche veículos vazios com -1
    final_df.to_csv('results_total_willy.csv', index=False)
    print(f"Arquivo 'results_total_willy.csv' gerado com sucesso ({len(final_df)} linhas).")

if __name__ == "__main__":
    analyze_willy()