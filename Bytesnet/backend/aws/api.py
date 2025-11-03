import json
import datetime
from time import strftime
from ninja.orm import create_schema
from pricing_tool.settings import DEBUG
from os import path
from math import ceil
from django.http import Http404
from django.shortcuts import get_object_or_404
from ninja import Router, ModelSchema
from ninja.errors import HttpError
from .models import DataTransfer, Instance, Storage
from django.core.management import call_command
from timeloop import Timeloop

LAST_UPDATE_PATH = 'resources/last_aws_update.txt'
AWS_ENUM_PATH = 'resources/aws_enumerations.json'

# Handle auto updating
tl = Timeloop()
api = Router(tags=['aws'])
if not path.exists(LAST_UPDATE_PATH):
    with open(LAST_UPDATE_PATH, 'w') as fp:
        fp.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"))
    call_command('seed_aws')

@tl.job(interval=datetime.timedelta(days=5))
def update_if_needed():
    last_update = datetime.datetime.strptime(
        open(LAST_UPDATE_PATH).read(),
        "%Y-%m-%d %H:%M:%S.%f"
    )
    if datetime.timedelta(4) < datetime.datetime.now() - last_update:
        call_command('seed_aws')
update_if_needed()
tl.start(block=False)

# Load the enumeration dictionary from json (set up during seeding)
ENUMERATION_DICTIONARY = {"Nothing here. Did you seed the AWS DB?"}
if path.exists(AWS_ENUM_PATH):
    ENUMERATION_DICTIONARY = json.load(open(AWS_ENUM_PATH))

# Autogenerate response schema
PRICING_FIELDS = [
    ('amount', int, 0),
    ('total_price', float, 0),
    ('price_description', str, '')
]
InstanceSchema = create_schema(Instance, custom_fields = PRICING_FIELDS)
StorageSchema = create_schema(Storage, custom_fields = PRICING_FIELDS)
DataTransferSchema = create_schema(DataTransfer, custom_fields = PRICING_FIELDS)

def non_negative_validation(item, name):
    if item < 0:
        raise HttpError(400, name + ' cannot be negative')

def is_enumerated_validation(item, name, enumerations):
    if item not in enumerations:
        raise HttpError(400, 'Invalid option for ' + name + ': ' + str(item))

def get_instances_needed(gpus, vcpus, memory, instance):
    """
    Helper function for get_instance_by_resources that finds the 
    instances needed to satisfy compute requirements
    """
    count_needed = 0 if gpus == 0 else ceil(gpus/float(instance.gpus))
    if vcpus > 0:
        count_needed = max(count_needed, ceil(vcpus/float(instance.vcpus)))
    if memory > 0:
        count_needed = max(count_needed, ceil(memory/float(instance.memory)))
    return count_needed

def get_instance_by_resources(qs, gpus=0, vcpus=0, memory=0):
    """
    This is a helper function for the proper instances endpoint
    It gets the most price efficient instance (potentially buying multiple of this instance)
    for meeting overall resource requirements
    """
    qs = qs.filter(
        vcpus__gte = 1 if vcpus > 0 else 0,
        gpus__gte = 1 if gpus > 0 else 0,
        memory__gte = 1 if memory > 0 else 0,
    )
    if len(qs) == 0:
        raise Http404()
    best_count_needed = 0
    count_needed = get_instances_needed(gpus, vcpus, memory, qs[0])
    best_instance_index, best_price = 0, count_needed * qs[0].monthly
    for i in range(1, len(qs)):
        count_needed = get_instances_needed(gpus, vcpus, memory, qs[i])
        this_price = count_needed * qs[i].monthly
        if this_price < best_price:
            best_price = this_price
            best_instance_index = i
            best_count_needed = count_needed
    return qs[best_instance_index], count_needed

def get_instance_by_instance_requirements(qs, gpus=0, vcpus=0, memory=0):
    """
    This is a helper function for the proper instances endpoint
    It gets cheapest instance that meets the specified requirements
    """
    qs = qs.filter(
        vcpus__gte=vcpus,
        gpus__gte=gpus,
        memory__gte=memory,
    )
    qs = qs.order_by("monthly")
    if len(qs) > 0:
        return qs[0]
    raise Http404()

@api.get("/instances", response=InstanceSchema)
def get_instance_estimate(
        request,
        vcpus: int = 0,
        memory: float = 0,
        gpus: int = 0,
        operating_system: str = 'Linux',
        term: int = 3,
        offering_class: str = "standard",
        purchase_option: str = "All Upfront",
        location: str = 'EU (Frankfurt)',
        amount: int = 0
    ):
    """
    Instance requirements: get the cheapest instance that satisfies the requirements from parameters
    """
    try:
        # Validate input
        path_enumerations = ENUMERATION_DICTIONARY['/instances']
        non_negative_validation(vcpus, 'vCPUs')
        non_negative_validation(gpus, 'GPUs')
        non_negative_validation(memory, 'Memory')
        non_negative_validation(amount, 'Instances')
        is_enumerated_validation(operating_system, 'operating system', path_enumerations['operating_system'])
        is_enumerated_validation(term, 'term', path_enumerations['term'])
        is_enumerated_validation(offering_class, 'offering class', path_enumerations['offering_class'])
        is_enumerated_validation(purchase_option, 'purchase option', path_enumerations['purchase_option'])
        is_enumerated_validation(location, 'location', path_enumerations['location'])

        # Get instances and apply filters
        qs = Instance.objects.all().filter(
            term=term,
            offering_class=offering_class,
            purchase_option=purchase_option
        )
        if operating_system != "":
            qs = qs.filter(operating_system=operating_system)
        if location:
            qs = qs.filter(location=location)

        # Select best instance and return pricing
        if amount == 0:
            instance, count_needed = get_instance_by_resources(qs, gpus, vcpus, memory)
            instance.amount = count_needed
            instance.total_price = count_needed * instance.monthly
            instance.price_description = 'The averaged monthly price for ' + str(count_needed) + ' ' \
                + instance.instance_type + ' is ' + str(instance.total_price) + '.\n'
            return instance
        instance = get_instance_by_instance_requirements(qs, gpus, vcpus, memory)
        instance.amount = amount
        instance.total_price = amount * instance.monthly
        instance.price_description = 'The averaged monthly price for ' + str(amount) + \
            ' ' + instance.instance_type + ' is ' + str(instance.total_price) + '.\n'
        return instance

    # Error handling  
    except HttpError as httpError:
        raise httpError
    except Http404:
        raise Http404("There are no instances that meet those requirements")
    except Exception as unknownException:
        if DEBUG:
            raise unknownException
        raise HttpError(500, "Internal server error")
        
@api.get("/storage", response=StorageSchema)
def get_storage_estimate(request, location: str = 'EU (Frankfurt)', storage_media: str = 'HDD-backed', amount: int = 0):
    """
    Storage: get storage pricing estimate
    """
    try:
        path_enumerations = ENUMERATION_DICTIONARY['/storage']
        is_enumerated_validation(location, 'location', path_enumerations['location'])
        is_enumerated_validation(storage_media, 'storage media', path_enumerations['storage_media'])
        qs = Storage.objects.all()
        qs = qs.filter(
            location=location,
            storage_media=storage_media
        ).order_by("price_per_unit")
        storage = qs[0]
        storage.amount = amount
        storage.total_price = amount * storage.price_per_unit
        storage.price_description = 'With ' + str(amount) + ' ' + storage.storage_media + \
            ' GB at $' + str(storage.price_per_unit) + ' each the total price per month is ' + str(storage.total_price) + '.\n'
        return storage
    except HttpError as httpError:
        raise httpError
    except IndexError:
        raise Http404("There are no storage options that meet these requirements.")
    except Exception as unknownException:
        if DEBUG:
            raise unknownException
        raise HttpError(500, "Internal server error")


@api.get("/data_transfer", response=DataTransferSchema)
def get_data_transfer_estimate(request, transfer_type: str, to_location: str, from_location: str, amount: int = 0):
    """
    Data transfer: Get data transfer pricing estimate
    """
    try:
        path_enumerations = ENUMERATION_DICTIONARY['/data_transfer']
        is_enumerated_validation(to_location, 'to location', path_enumerations['to_location'])
        is_enumerated_validation(from_location, 'from location', path_enumerations['from_location'])
        is_enumerated_validation(transfer_type, 'transfer type', path_enumerations['transfer_type'])
        qs = DataTransfer.objects.all()
        qs = qs.filter(
            transfer_type=transfer_type,
            to_location=to_location,
            from_location=from_location
        )
        qs.order_by("price_per_unit")
        transfer = qs[0]
        transfer.amount = amount
        transfer.total_price = amount * transfer.price_per_unit
        transfer.price_description = 'With ' + str(amount) + ' GB transferred between ' + transfer.from_location + ' and ' + transfer.to_location + \
            'at ' + str(transfer.price_per_unit) + ' per GB, the total price per month is ' + str(transfer.total_price) + '.\n'
        return transfer
    except HttpError as httpError:
        raise httpError
    except IndexError:
        raise Http404("There are no data transfer options that meet those requirements")
    except Exception as unknownException:
        if DEBUG:
            raise unknownException
        raise HttpError(500, "Internal server error")


@api.get("/enumerations")
def get_enumerations(request):
    """
    Enumerations: Get options for enumerated variables
    """
    return ENUMERATION_DICTIONARY