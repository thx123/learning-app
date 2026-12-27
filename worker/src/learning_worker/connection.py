import os

from temporalio.client import Client


async def connect(identity: str) -> Client:
    address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    namespace = os.environ.get("TEMPORAL_NAMESPACE", "default")
    # Temporal keeps the identity in every history. The default includes this computer's name.
    return await Client.connect(address, namespace=namespace, identity=identity)
