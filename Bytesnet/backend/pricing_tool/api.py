from ninja import NinjaAPI
from bytesnet.api import api as bytesnet_api
from aws.api import api as aws_api
from google.api import api as google_api

api = NinjaAPI()
api.add_router("bytesnet/", bytesnet_api)
api.add_router("aws/", aws_api)
api.add_router("google/", google_api)

@api.get("")
def get_companies(request):
    return {
        "bytesnet": {
            "name": "Bytesnet"
        },
        "aws": {
            "name": "AWS"
        }
    }