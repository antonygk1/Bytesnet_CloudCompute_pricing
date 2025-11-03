from ninja import Router
import json
import os

api = Router(tags=['google'])
JSON_PATH = "resources/pricelist.json"
SKIP = {"cores", "memory", "gceu", "maxNumberOfPd", "maxPdSize", "ssd", "ubuntu-pro"}


@api.get("/findMin")
def get_min_price_of_product(request, product_name: str):
    js_dic = json.load(open(JSON_PATH))
    js_dic = js_dic['gcp_price_list']

    js_dic.pop('sustained_use_base', None)
    js_dic.pop('sustained_use_tiers_new', None)
    js_dic.pop('sustained_use_tiers', None)
    providers_dic = {}
    for provider in js_dic:
        providers_dic[provider] = {}

        for location in js_dic[provider]:

            current_price = js_dic[provider][location]
            if location == 'tiers' or location == 'ubuntu-pro':
                providers_dic.pop(provider)
            if location in SKIP or type(current_price) != float:
                continue

            providers_dic[provider][location] = current_price

    for provider in providers_dic:
        min_loc = ''
        for location in providers_dic[provider]:
            if len(min_loc) == 0:
                min_loc = location
            if providers_dic[provider][location] < providers_dic[provider][min_loc]:
                min_loc = location
        if len(min_loc) != 0:
            providers_dic[provider] = {min_loc: providers_dic[provider][min_loc]}

    # for _ in providers_dic:
    #     print(_, providers_dic[_])
    try:
        return {product_name: providers_dic[product_name]}
    except KeyError:
        return None


@api.get("/getProductList")
def get_products_list(request):
    js_dic = json.load(open(JSON_PATH))
    js_dic = js_dic['gcp_price_list']

    js_dic.pop('sustained_use_base', None)
    js_dic.pop('sustained_use_tiers_new', None)
    js_dic.pop('sustained_use_tiers', None)
    providers_dic = []
    for provider in js_dic:
        providers_dic.append(provider)

    return providers_dic


