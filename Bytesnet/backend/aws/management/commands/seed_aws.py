# Will clean this up if I have time
import json
import requests
import csv
from aws.models import Instance, Storage, DataTransfer
from django.core.management.base import BaseCommand
from django.core.management import call_command
import tqdm

# Specifying the parameters I want to enumerate per endpoint
PARAMETER_ENUMERATIONS = {
    '/instances': [
        'operating_system',
        'term',
        'offering_class',
        'purchase_option',
        'offering_class',
        'location',
        'network_performance'
    ],
    '/storage': [
        'location',
        'storage_media'
    ],
    '/data_transfer': [
        'transfer_type',
        'from_location',
        'to_location'
    ]
}

RELEVANT_REGIONS = [
    'eu-central-1', # Europe (Frankfurt)
    'eu-west-2', # Europe (London)
    'eu-west-3' # Europe (Paris)
]

class Command(BaseCommand):
    """
    Django management stuff to add the seed_aws command
    """
    help = "seed database for testing and development."

    def add_arguments(self, parser):
        parser.add_argument('--mode', type=str, help="Mode")

    def handle(self, *args, **options):
        self.stdout.write('Commencing AWS seeding.')
        seeder = Seeder()
        seeder.do_seeding()
        make_enumerations()
        self.stdout.write('Done.')


def make_enumerations():
    """
    Get options for enumerated vars, this will be convenient for dropdowns
    I only want this to have to happen when the DB is reseeded so I decide to do it here
    """
    # Load the iterables to examine and store them in a dict for convenience
    print("Generating enumeration dictionary")
    storages = Storage.objects.all()
    instances = Instance.objects.all()
    transfers = DataTransfer.objects.all()
    endpoints_to_databases = {
        '/storage': storages,
        '/data_transfer': transfers,
        '/instances': instances
    }

    # Build and save the enumerations
    enumeration_dictionary = {}
    for endpoint in endpoints_to_databases.keys():
        enumeration_dictionary[endpoint] = {}
        for param in PARAMETER_ENUMERATIONS[endpoint]:
            enumeration_dictionary[endpoint][param] = set()
        for item in endpoints_to_databases[endpoint]:
            item_dict = item.__dict__
            for param in enumeration_dictionary[endpoint].keys():
                enumeration_dictionary[endpoint][param].add(item_dict[param])
        for param in enumeration_dictionary[endpoint].keys():
            enumeration_dictionary[endpoint][param] = list(enumeration_dictionary[endpoint][param])
            if '?' in enumeration_dictionary[endpoint][param]: # Remove unknown flag values indicators
                enumeration_dictionary[endpoint][param].remove('?')
            if 0 in enumeration_dictionary[endpoint][param]:
                enumeration_dictionary[endpoint][param].remove(0) # may have to be careful with this in the future
    with open('resources/aws_enumerations.json', 'w') as fp: 
        json.dump(enumeration_dictionary, fp)


class Seeder:
    def __init__(self):
        # TODO other AWS pricing files
        call_command('makemigrations')
        call_command('migrate')
        self.data = []
        for region in RELEVANT_REGIONS:
            content = requests.get('https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/' + region + '/index.csv')
            content = content.content.decode('utf-8').splitlines()
            reader = csv.reader(content, delimiter=",", quotechar='"')
            for row in reader:
                self.data.append(row)
        sku_row = 0
        while self.data[sku_row][0] != 'SKU':
            sku_row += 1
        count = 0
        self.name_to_column = {}
        for name in self.data[sku_row]:
            self.name_to_column[name] = count
            count += 1
        self.data = self.data[sku_row + 1:]
        self.bulk = {
            'instance': [],
            'storage': [],
            'transfer': []
        }

    def read_attribute(self, row_number, name, default_if_empty):
        """
        Read attributes from 2D list, columns are indexed by name
        """
        entry = self.data[row_number][self.name_to_column[name]]
        return default_if_empty if (entry == '' or entry == 'NA') else entry

    def save_storage(self, row_number):
        """
        Save a storage item to DB
        """
        self.bulk['storage'].append(Storage(
            location=self.read_attribute(row_number, 'Location', '?'),
            storage_media=self.read_attribute(row_number, 'Storage Media', '?'),
            volume_type=self.read_attribute(row_number, 'Volume Type', '?'),
            volume_size=int(self.read_attribute(row_number, 'Max Volume Size', '0 TiB')[:-4]),
            max_iops_volume=self.read_attribute(row_number, 'Max IOPS/volume', '0'),
            max_throughput=self.read_attribute(row_number, 'Max throughput/volume', '?'),
            usage_type=self.read_attribute(row_number, 'usageType', '?'),
            unit=self.read_attribute(row_number, 'Unit', '?'),
            price_per_unit=float(self.read_attribute(row_number, 'PricePerUnit', '0')),
            description=self.read_attribute(row_number, 'PriceDescription', '?')
        ))

    def save_data_transfer(self, row_number):
        """
        Save a data transfer item to DB
        """
        self.bulk['transfer'].append(DataTransfer(
            transfer_type=self.read_attribute(row_number, 'Transfer Type', '?'),
            from_location=self.read_attribute(row_number, 'From Location', '?'),
            to_location=self.read_attribute(row_number, 'To Location', '?'),
            unit=self.read_attribute(row_number, 'Unit', '?'),
            price_per_unit=float(self.read_attribute(row_number, 'PricePerUnit', '0')),
            description=self.read_attribute(row_number, 'PriceDescription', '?')
        ))

    def save_instance(self, grouping):
        """
        Save an instance to DB
        """
        hourly, monthly, upfront = 0, 0, 0
        instance_row = grouping[0]
        for item in grouping:  # Combining pricing dimensions
            if self.data[item][self.name_to_column['Unit']] == "Hrs":
                hourly += float(self.data[item][self.name_to_column['PricePerUnit']])
                monthly += hourly * 24 * 30
            elif self.data[item][self.name_to_column['Unit']] == "Quantity":
                upfront += float(self.data[item][self.name_to_column['PricePerUnit']])
                years = int(self.data[item][self.name_to_column['LeaseContractLength']][0])
                monthly = upfront / (12. * years)
        clock_speed = self.read_attribute(instance_row, 'Clock Speed', "0 GHz")
        if clock_speed[-3:] == "GHz":
            try:
                clock_speed = float(clock_speed[:-4])
            except ValueError:
                # Sometimes clock speed is 'up to...' idk how to interpret
                return
        else:
            return
        self.bulk['instance'].append(Instance(
            clock_speed=clock_speed,
            current_generation=self.read_attribute(instance_row, 'Current Generation', "No") == "Yes",
            dedicated_ebs_throughput=self.read_attribute(instance_row, 'Dedicated EBS Throughput', '?'),
            instance_family=self.read_attribute(instance_row, 'Instance Family', '?'),
            instance_type=self.read_attribute(instance_row, 'Instance Type', '?'),
            instance_sku=self.read_attribute(instance_row, 'SKU', '?'),
            location=self.read_attribute(instance_row, 'Location', '?'),
            market_option=self.read_attribute(instance_row, 'MarketOption', '?'),
            memory=float(self.read_attribute(instance_row, 'Memory', '0 GiB')[:-4]),
            network_performance=self.read_attribute(instance_row, 'Network Performance', '?'),
            normalization_size_factor=float(self.read_attribute(instance_row, 'Normalization Size Factor', "-1")),
            operating_system=self.read_attribute(instance_row, 'Operating System', '?'),
            physical_processor=self.read_attribute(instance_row, 'Physical Processor', '?'),
            storage=self.read_attribute(instance_row, 'Storage', '?'),
            tenancy=self.read_attribute(instance_row, 'Tenancy', '?'),
            vcpus=int(self.read_attribute(instance_row, 'vCPU', "0")),
            gpus=int(self.read_attribute(instance_row, 'GPU', "0")),
            on_demand=self.read_attribute(instance_row, 'TermType', '?') == "OnDemand",
            term=int(self.read_attribute(instance_row, 'LeaseContractLength', "0")[0]),
            offering_class=self.read_attribute(instance_row, 'OfferingClass', '?'),
            purchase_option=self.read_attribute(instance_row, 'PurchaseOption', '?'),
            hourly=hourly,
            upfront=upfront,
            monthly=monthly,
            description=self.read_attribute(instance_row, 'PriceDescription', '?')
        ))

    def do_seeding(self):
        """
        Actually performing the seeding
        """
        # Clear the DBs
        Instance.objects.all().delete()
        DataTransfer.objects.all().delete()
        Storage.objects.all().delete()

        # Group instances by instance + term code (multiple price dimensions for this combination) + seeding storage and transfer
        print("Creating data transfer and storage objects, grouping instance entries by instance SKU and price term.")
        instance_grouping = {}
        for i in range(len(self.data)):
            if len(self.data[i]) <= self.name_to_column['Product Family']:
                continue
            pfamily = self.data[i][self.name_to_column['Product Family']]
            if pfamily == 'Storage':
                self.save_storage(i)
            elif pfamily == 'Data Transfer':
                self.save_data_transfer(i)
            else:
                if pfamily[:16] != "Compute Instance" or float(self.data[i][self.name_to_column['PricePerUnit']]) == 0:
                    continue
                name = self.data[i][0] + '.' + self.data[i][1]
                if name not in instance_grouping:
                    instance_grouping[name] = [i]  # Store a reference to the row, not the row itself
                else:
                    instance_grouping[name].append(i)

        # Seed the instances using the grouping from above
        print("Creating instance objects:")
        with tqdm.tqdm(total=len(instance_grouping)) as pbar:
            for grouping in instance_grouping.values():
                self.save_instance(grouping)
                pbar.update(1)

        # Bulk saving is much faster
        print('Bulk saving to DB, this could take a little bit.')
        Instance.objects.bulk_create(self.bulk['instance'])
        Storage.objects.bulk_create(self.bulk['storage'])
        DataTransfer.objects.bulk_create(self.bulk['transfer'])
