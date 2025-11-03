from importlib.resources import path
import json
from ninja import Query, Router, Schema
from .models import BytesnetPricingModel
from ninja.errors import HttpError

# The bytesnet pricing isn't very rigorously defined at the moment
# Need to negotiate with client for how the PT will load the Bytesnet model
bytesnet_pricing = BytesnetPricingModel()
ENUMERATION_DICTIONARY = {
    '/iaas': {
        'storage_type': [
            'hdd',
            'ssd'
        ],
        'term': [
            12,
            36
        ]
    },
    '/hpc': {
        'storage_type': [
            'hdd',
            'ssd',
            'ddn'
        ],
        'term': [
            12,
            36
        ],
        'a100_unit': [
            'one',
            'half',
            'fourth',
            'eigth'
        ]
    },
    '/additional': {
        'term': [
            12,
            36
        ]
    },
    '/connectivity': {
        'connectivity': [
            100,
            200,
            500,
            1000
        ],
        'term': [
            12,
            36
        ]
    }
}
api = Router(tags=['bytesnet'])

class Storage(Schema):
    storage_type: str='hdd'
    storage_amount: int=0

class A100(Schema):
    a100_unit: str='one'
    a100_amount: int=0

def non_negative_validation(item, name):
    if item < 0:
        raise HttpError(400, name + ' cannot be negative')

def is_enumerated_validation(item, name, enumerations):
    if item not in enumerations:
        raise HttpError(400, 'Invalid option for ' + name + ': ' + str(item))

@api.get("/enumerations")
def get_enumerations(request):
    return ENUMERATION_DICTIONARY

@api.get("")
def get_pricing_components(request):
    return {"pricing_components": [
        "iaas",
        "hpc",
        "additional",
        "connectivity"
    ]}


@api.get("/iaas")
def get_iaas_pricing(request, term: int = 12, vcpus: int = 0, memory: int = 0, storage: Storage=Query(...)):
    """
    IaaS: Get an estimate for IaaS based requirements
    """
    path_enumerations = ENUMERATION_DICTIONARY['/iaas']
    non_negative_validation(vcpus, 'vCPUs')
    non_negative_validation(memory, 'memory')
    non_negative_validation(storage.storage_amount, 'storage amount')
    is_enumerated_validation(storage.storage_type, 'storage type', path_enumerations['storage_type'])
    is_enumerated_validation(term, 'term', path_enumerations['term'])
    return bytesnet_pricing.get_iaas_estimate(
        term,
        vcpus,
        memory,
        storage.storage_type,
        storage.storage_amount
    )


@api.get("/additional")
def get_additional_pricing(request, term: int = 12, firewalls: int = 0, windows_servers: int = 0,
                           data_replication: bool = False):
    """
    Additional: Get an estimate for additional requirements
    """
    path_enumerations = ENUMERATION_DICTIONARY['/additional']
    is_enumerated_validation(term, 'term', path_enumerations['term'])
    non_negative_validation(firewalls, 'firewalls')
    non_negative_validation(windows_servers, 'windows servers')
    return bytesnet_pricing.get_additional_estimate(
        firewalls,
        term,
        windows_servers,
        data_replication
    )


@api.get("/connectivity")
def get_connectivity_pricing(request, term: int = 12, connectivity: int = 100):
    """
    Connectivity: Get an estimate for connectivity requirements
    """
    path_enumerations = ENUMERATION_DICTIONARY['/connectivity']
    is_enumerated_validation(term, 'term', path_enumerations['term'])
    is_enumerated_validation(connectivity, 'connectivity', path_enumerations['connectivity'])
    return bytesnet_pricing.get_connectivity_estimate(term, connectivity)


@api.get("/hpc")
def get_hpc_pricing(
        request, 
        term: int=12, 
        vcpus: int=0, 
        memory: int=0, 
        storage: Storage=Query(...),
        a100nvdia: A100 = Query(...)
    ):
    """
    HPC: Get an estimate for HPC based requirements
    """
    path_enumerations = ENUMERATION_DICTIONARY['/hpc']
    non_negative_validation(vcpus, 'vCPUs')
    non_negative_validation(memory, 'memory')
    non_negative_validation(storage.storage_amount, 'storage amount')
    is_enumerated_validation(storage.storage_type, 'storage type', path_enumerations['storage_type'])
    is_enumerated_validation(term, 'term', path_enumerations['term'])
    is_enumerated_validation(a100nvdia.a100_unit, 'A100 unit size', path_enumerations['a100_unit'])
    return bytesnet_pricing.get_hpc_estimate(
        term,
        vcpus,
        memory,
        storage.storage_type,
        storage.storage_amount,
        a100nvdia.a100_unit,
        a100nvdia.a100_amount
    )
