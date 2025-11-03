from django.db import models
from django.db.models import DecimalField, BooleanField, CharField, IntegerField


class Instance(models.Model):
    clock_speed = DecimalField(max_digits=2, decimal_places=1)
    current_generation = BooleanField()
    dedicated_ebs_throughput = CharField(max_length=25)
    instance_family = CharField(max_length=20)
    instance_type = CharField(max_length=20)
    instance_sku = CharField(max_length=20)
    location = CharField(max_length=80)
    market_option = CharField(max_length=20)
    memory = DecimalField(max_digits=9, decimal_places=4, default=0)
    network_performance = CharField(max_length=20)
    normalization_size_factor = DecimalField(max_digits=15, decimal_places=8, default=-1)
    operating_system = CharField(max_length=50)
    physical_processor = CharField(max_length=60)
    storage = CharField(max_length=20)
    tenancy = CharField(max_length=10)
    vcpus = IntegerField()
    gpus = IntegerField()
    on_demand = BooleanField(default=False)
    term = IntegerField()
    offering_class = CharField(max_length=15)
    purchase_option = CharField(max_length=15)
    hourly = DecimalField(max_digits=12, decimal_places=8)
    upfront = DecimalField(max_digits=15, decimal_places=8)
    monthly = DecimalField(max_digits=15, decimal_places=8, default=0)
    description = CharField(max_length=100)


class Storage(models.Model):
    location = CharField(max_length=80)
    storage_media = CharField(max_length=20)
    volume_type = CharField(max_length=20)
    volume_size = IntegerField(default=0)
    max_iops_volume = CharField(max_length=40)
    max_throughput = CharField(max_length=20)
    usage_type = CharField(max_length=40)
    unit = CharField(max_length=8)
    price_per_unit = DecimalField(max_digits=12, decimal_places=8, default=0)
    description = CharField(max_length=100, default='?')


class DataTransfer(models.Model):
    transfer_type = CharField(max_length=20)
    from_location = CharField(max_length=80)
    to_location = CharField(max_length=80)
    unit = CharField(max_length=10)
    price_per_unit = DecimalField(max_digits=12, decimal_places=8, default=0)
    description = CharField(max_length=100, default='?')
