import os

# Explicit opt-in to the local identity fixture. Without it the control plane
# fails closed, which is what production runs see.
os.environ.setdefault("ADF_TEST_IDENTITY", "1")
