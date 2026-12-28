"""Hypothesis functional tests for the public concrete transforms.v2 API."""

import os

# torch 2.14.1's optional Dynamo import can raise while torchvision imports its
# model ops on Python 3.14; these transform-only tests do not need Dynamo.
os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
