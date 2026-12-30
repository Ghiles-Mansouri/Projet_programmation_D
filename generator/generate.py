import os
import random
from datetime import datetime, timedelta

import requests

API_URL = os.getenv("API_URL", "http://localhost/collector")
COUNT = int(os.getenv("COUNT", "50"))
DAYS_BACK = int(os.getenv("DAYS_BACK", "0"))

PRODUCTS = {
    "poulet entier": 9.5,
    "demi-poulet": 5.5,
    "cuisse": 3.0,
    "pommes de terre": 4.0,
    "sauce": 1.0,
}


def random_sale() -> dict:
    product = random.choice(list(PRODUCTS))
    # pics du midi et du soir
    hour = random.choices([11, 12, 13, 14, 18, 19, 20, 21],
                          weights=[2, 5, 5, 2, 2, 4, 4, 2])[0]
    day = datetime.now() - timedelta(days=random.randint(0, DAYS_BACK))
    sold_at = day.replace(hour=hour, minute=random.randint(0, 59),
                          second=random.randint(0, 59), microsecond=0)
    return {
        "product": product,
        "quantity": random.randint(1, 4),
        "unit_price": PRODUCTS[product],
        "sold_at": sold_at.isoformat(),
    }


def main():
    sent = 0
    for _ in range(COUNT):
        response = requests.post(f"{API_URL}/transactions",
                                 json=random_sale(), timeout=10)
        if response.status_code == 201:
            sent += 1
        else:
            print("Rejected:", response.status_code, response.text)
    print(f"{sent}/{COUNT} sales sent to {API_URL}")


if __name__ == "__main__":
    main()
    # Dans le cluster avec Istio : arrête le proxy pour que le Job se termine
    if os.getenv("ISTIO_QUIT") == "true":
        try:
            requests.post("http://127.0.0.1:15020/quitquitquit", timeout=2)
        except requests.RequestException:
            pass
