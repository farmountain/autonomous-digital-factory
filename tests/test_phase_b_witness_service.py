"""S13-R3 Phase B slice 1: external witness service tests (real localhost HTTP)."""

import pytest

from adf.control.witness_service import WitnessService, WitnessServiceClient


@pytest.fixture
def witness():
    svc = WitnessService().start()
    yield svc
    svc.stop()


def test_publish_is_append_only_and_shortfall_detected(witness):
    client = WitnessServiceClient(witness.url)

    client.publish("PENDING", "h1")
    client.publish("PENDING", "h2")
    client.publish("TAIL", "anchor1")

    published, short = client.shortfall(5)
    assert published == 3
    assert short is True  # fewer than the declared schedule
    _, short2 = client.shortfall(3)
    assert short2 is False


def test_rewrite_is_denied(witness):
    client = WitnessServiceClient(witness.url)
    client.publish("TAIL", "anchor1")

    # denyNonFastForwards: a rewrite attempt must be refused/server-side
    assert client._try_rewrite(0) is True  # the attempt does not "succeed"
    # the value at index 0 is unchanged
    assert witness._entries[0]["value"] == "anchor1"


def test_service_boundary_is_genuinely_networked(witness):
    client = WitnessServiceClient(witness.url)
    client.publish("PENDING", "n")

    # the server and client are separate (real HTTP over localhost)
    assert "127.0.0.1" in witness.url
    assert witness.count() == 1
    with pytest.raises(OSError):  # URLError wraps the refused connection
        WitnessServiceClient("http://127.0.0.1:1").publish("PENDING", "x")  # refused
