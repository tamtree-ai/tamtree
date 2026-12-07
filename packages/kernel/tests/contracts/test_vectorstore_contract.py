"""The in-memory reference adapter through the §17.5 contract base.

The adapter itself lives in `tamtree_testkit.vectorstore` since knowledge-plugins
A6, where the server's knowledge suites use it as their store; this keeps it
honest against the same conformance kit every real store passes.
"""

from tamtree_plugin_sdk.testing import CollectionLifecycleContract, VectorStoreAdapterContract
from tamtree_testkit.vectorstore import InMemoryVectorStore


class TestInMemoryVectorStoreContract(VectorStoreAdapterContract):
    def make_adapter(self) -> InMemoryVectorStore:
        return InMemoryVectorStore()


class TestInMemoryCollectionLifecycle(CollectionLifecycleContract):
    def make_adapter(self) -> InMemoryVectorStore:
        return InMemoryVectorStore()
