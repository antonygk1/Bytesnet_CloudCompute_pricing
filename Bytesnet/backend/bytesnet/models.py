# Room for improvement in this file, this is just a quick and dirty version
# Need to discuss with client how pricing will be represented in the long term

import json
import csv

RESOURCE_PATH = "resources/"
PRICING_PATH = RESOURCE_PATH + "bytesnet_pricing.csv"
TRANSLATION_PATH = RESOURCE_PATH + "bytesnet_translation.json"

def get_row_pricing_representation():
    file = open(PRICING_PATH, newline='')
    reader = csv.reader(file)
    return list(reader)


def make_description(name, term, price, quantity: int = 1):
    description = "The monthly price for "
    description += "a" if quantity == 1 else str(quantity)
    description += " " + str(name) + ("" if quantity == 1 else "s")
    description += " on a " + str(term) + " month term is " + str(price) + "\n"
    return description


def add_estimate(response, unit_price: float, name: str, term: int = 12, quantity: int = 1):
    price = unit_price * quantity
    response['total_price'] += price
    response['price_description'] += make_description(name, term, price, quantity)


# Using a DB for such a simple case seems like overkill
class BytesnetPricingModel:

    def __init__(self):
        rows = get_row_pricing_representation()
        translation = json.load(open(TRANSLATION_PATH))
        key_list = list(translation.keys())
        self.model = {}
        for row in rows:
            if row[0] in key_list:
                self.model[translation[row[0]]] = {
                    "12": float(row[2].replace(',', '')),
                    "36": float(row[3].replace(',', ''))
                }

    def get_connectivity_estimate(
            self,
            term,
            connectivity
    ):
        price = self.model["connectivity" + str(connectivity)][str(term)]
        return {
            "total_price": price,
            "price_description": make_description(str(connectivity) + "Mbit connectivity", term, price, 1)
        }

    def get_additional_estimate(
            self,
            firewalls: int = 0,
            term: int = 12,
            windows_servers: int = 0,
            data_replication: bool = False
    ):
        response = {"total_price": 0, "price_description": ""}
        if firewalls > 0:
            add_estimate(response, self.model["firewall"][str(term)], "fortigate fortinet firewall", term, firewalls)
        if windows_servers > 0:
            add_estimate(response, self.model["windows"][str(term)], "windows server", term, windows_servers)
        if data_replication:
            add_estimate(response, self.model["replication"][str(term)], "replication software", term, 1)
        return response

    def get_iaas_estimate(
            self,
            term: int = 12,
            vcpus: int = 0,
            memory: int = 0,
            storage_type: str = "hdd",
            storage_amount: int = 0
    ):
        response = {"total_price": 0, "price_description": ""}
        if vcpus > 0:
            add_estimate(response, self.model["iaas-vcpu"][str(term)], "vCPU", term, vcpus)
        if memory > 0:
            add_estimate(response, self.model["iaas-memory"][str(term)], "RAM GB", term, memory)
        if storage_amount > 0:
            this_price = self.model["iaas-" + storage_type][str(term)] * storage_amount
            response['total_price'] += this_price
            response['price_description'] += make_description(storage_type + " storage TB", term, this_price, storage_amount)
        return response

    def get_hpc_estimate(
            self,
            term: int = 12,
            vcpus: int = 0,
            memory: int = 0,
            storage_type: str = "hdd",
            storage_amount: int = 0,
            nvidia_unit="one",
            nvidia_amount=0
    ):
        str_term = str(term)
        response = {"total_price": 0, "price_description": ""}
        if vcpus > 0:
            add_estimate(response, self.model["iaas-vcpu"][str_term], "vCPU", term, vcpus)
        if memory > 0:
            add_estimate(response, self.model["iaas-memory"][str_term], "RAM GB", term, memory)
        if storage_amount > 0:
            this_price = self.model["iaas-" + storage_type][str_term] * storage_amount
            response['total_price'] += this_price
            response['price_description'] += make_description(storage_type + " storage TB", term, this_price, storage_amount)
        if nvidia_amount > 0:
            unit = 'nvidia_' + nvidia_unit + '_'
            unit_price = self.model[unit + 'vcpu'][str_term] + self.model[unit + 'ram'][str_term] + self.model[unit + 'ssd'][str_term]
            response['total_price'] += unit_price * nvidia_amount
            response['price_description'] += 'The price for ' + str(nvidia_amount) + ' A100 units of size ' + nvidia_unit + ' is ' +  str(unit_price * nvidia_amount) + '\n'
        return response
