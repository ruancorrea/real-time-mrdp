from dataclasses import dataclass, field
from typing import Dict

@dataclass
class Monitor:
    total_deliveries_created: int = 0
    total_deliveries_late: int = 0
    total_penalty_incurred: int = 0
    total_route_time_minutes: float = 0.0
    deliveries_per_vehicle: Dict[int, int] = field(default_factory=dict)

    @property
    def total_deliveries_completed(self) -> int:
        """Calcula o total de entregas concluídas a partir do dicionário por veículo."""
        return sum(self.deliveries_per_vehicle.values())

    def get_average_penalty_per_delivery(self) -> float:
        if self.total_deliveries_completed == 0:
            return 0.0
        return self.total_penalty_incurred / self.total_deliveries_completed

    def display(self):
        """Imprime um resumo formatado do painel."""
        print("\n--- Painel de Monitoramento do Administrador ---")
        print(f"  Pedidos Criados:          {self.total_deliveries_created}")
        print(f"  Pedidos Completados:      {self.total_deliveries_completed}")
        print(f"  Pedidos Atrasados (Prazo Estourado): {self.total_deliveries_late}")
        print("-" * 45)
        print(f"  Penalidade Total Acumulada: {self.total_penalty_incurred}")
        print(f"  Penalidade Média por Entrega: {self.get_average_penalty_per_delivery():.2f}")
        print(f"  Tempo Total em Rota (min):  {self.total_route_time_minutes:.2f}")
        print("\n--- Entregas por Veículo ---")
        if not self.deliveries_per_vehicle:
            print("  Nenhuma entrega atribuída aos veículos.")
        else:
            for vehicle_id, count in self.deliveries_per_vehicle.items():
                print(f"  Veículo {vehicle_id}: {count} entregas")
        print("--------------------------------------------------\n")