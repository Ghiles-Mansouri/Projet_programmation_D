"""Service 3 - Alerts : lit les ventes déposées dans Redis et affiche des alertes."""
import json
import os
import time

import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
QUEUE = "events:transactions"
BIG_ORDER_QTY = int(os.getenv("BIG_ORDER_QTY", "4"))
DAILY_TARGET = float(os.getenv("DAILY_REVENUE_TARGET", "500"))


def connect() -> redis.Redis:
    """Attend que Redis soit disponible."""
    while True:
        try:
            client = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)
            client.ping()
            return client
        except redis.RedisError:
            print("Redis not ready, retrying in 3 seconds...", flush=True)
            time.sleep(3)


def main() -> None:
    client = connect()
    print("alerts: waiting for events", flush=True)
    revenue_by_day = {}
    target_reached = set()
    while True:
        # BLPOP attend qu'un événement arrive dans la liste, puis le retire
        try:
            item = client.blpop(QUEUE, timeout=5)
        except redis.RedisError:
            client = connect()
            continue
        if item is None:
            continue

        event = json.loads(item[1])
        product, quantity, amount = event["product"], event["quantity"], event["amount"]
        day = event["sold_at"][:10]
        revenue_by_day[day] = revenue_by_day.get(day, 0.0) + amount
        print(f"[event] sale #{event['id']}: {quantity} x {product} = {amount}", flush=True)

        # Alerte 1 : grosse commande
        if quantity >= BIG_ORDER_QTY:
            print(f"[ALERT] big order: {quantity} x {product}", flush=True)
        # Alerte 2 : objectif de la journée atteint (une seule fois par jour)
        if revenue_by_day[day] >= DAILY_TARGET and day not in target_reached:
            target_reached.add(day)
            print(f"[ALERT] daily target {DAILY_TARGET} reached on {day}: {revenue_by_day[day]:.2f}", flush=True)


if __name__ == "__main__":
    main()
