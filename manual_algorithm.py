from dataclasses import dataclass
from typing import List

@dataclass
class Order:
    id: str
    distance_km: float
    deadline_min: float

@dataclass
class Driver:
    id: str
    capacity: int

def manual_delivery_assignment(
    orders: List[Order],
    drivers: List[Driver],
    speed_km_min: float = 0.5,     # 30 km/h
    max_group_radius: float = 3.0, # km
    stop_penalty: float = 2.0      # custo por pedido
):
    """
    Heurística inspirada em decisão manual de restaurantes.
    """

    # 1️⃣ Converter distância → tempo e calcular slack
    enriched_orders = []
    for o in orders:
        travel_time = o.distance_km / speed_km_min
        slack = o.deadline_min - travel_time

        enriched_orders.append({
            "order": o,
            "travel_time": travel_time,
            "slack": slack
        })

    # 2️⃣ Ordenar por urgência (menor slack primeiro)
    enriched_orders.sort(key=lambda x: x["slack"])

    routes = []

    # 3️⃣ Criar rotas simples (clusterização manual)
    while enriched_orders:
        current = enriched_orders.pop(0)
        route = [current]

        for candidate in enriched_orders[:]:
            if len(route) >= max(d.capacity for d in drivers):
                break

            # regra simples de proximidade
            if candidate["order"].distance_km <= max_group_radius:
                route.append(candidate)
                enriched_orders.remove(candidate)

        # 4️⃣ Calcular tempo total da rota
        total_time = sum(r["travel_time"] for r in route)

        # 5️⃣ Checar viabilidade temporal
        feasible = all(
            total_time <= r["order"].deadline_min
            for r in route
        )

        if not feasible:
            # se não for viável, quebra a rota
            route = [route[0]]
            total_time = route[0]["travel_time"]

        cost = total_time + stop_penalty * len(route)

        routes.append({
            "orders": route,
            "total_time": total_time,
            "cost": cost
        })

    # 6️⃣ Alocar rotas aos motoristas
    assignments = []
    drivers_sorted = sorted(drivers, key=lambda d: d.capacity, reverse=True)

    for driver in drivers_sorted:
        for route in routes[:]:
            if len(route["orders"]) <= driver.capacity:
                assignments.append({
                    "driver": driver.id,
                    "orders": [r["order"].id for r in route["orders"]],
                    "order_sequence": sorted(
                        route["orders"],
                        key=lambda x: x["order"].distance_km,
                        reverse=True
                    ),
                    "cost": route["cost"]
                })
                routes.remove(route)
                break

    return assignments

if __name__ == "__main__":
    orders = [
        Order("P1", 2.0, 40),
        Order("P2", 2.5, 45),
        Order("P3", 3.0, 35),
        Order("P4", 6.0, 60),
    ]

    drivers = [
        Driver("M1", 3),
        Driver("M2", 2),
    ]

    result = manual_delivery_assignment(orders, drivers)

    for r in result:
        print(r)
