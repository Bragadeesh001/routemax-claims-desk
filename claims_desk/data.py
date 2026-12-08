import csv

from claims_desk.config import PAST_DECISIONS_CSV, SHIPMENTS_CSV


def load_shipments() -> dict:
    shipments_by_id = {}
    # utf-8-sig also accepts a file saved by Excel with a byte-order mark.
    with open(SHIPMENTS_CSV, newline="", encoding="utf-8-sig") as csv_file:
        for row in csv.DictReader(csv_file):
            shipments_by_id[row["shipment_id"]] = row
    return shipments_by_id


def load_past_decisions() -> dict:
    past_by_shipment = {}
    with open(PAST_DECISIONS_CSV, newline="", encoding="utf-8-sig") as csv_file:
        for row in csv.DictReader(csv_file):
            past_by_shipment[row["shipment_id"]] = row
    return past_by_shipment
