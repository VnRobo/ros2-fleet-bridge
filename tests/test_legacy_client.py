import json
from unittest.mock import Mock

import pytest
import requests

from vnrobo_fleet_bridge import vnrobo_client

URL = "http://localhost:8000/receiver"


@pytest.mark.parametrize("kwargs", [{"endpoint": URL}, {"base_url": URL}])
def test_receiver_path_and_payload(kwargs, monkeypatch):
    post = Mock(return_value=Mock(status_code=204))
    monkeypatch.setattr(requests.Session, "post", post)
    client = vnrobo_client.VnRoboClient("dummy", "r1", **kwargs)
    assert client.send(battery=0)
    post.assert_called_once()
    assert post.call_args.args == (URL,)
    body = json.loads(post.call_args.kwargs["data"])
    assert body["robotId"] == "r1"
    assert body["battery"] == 0


@pytest.mark.parametrize("kwargs", [{}, {"endpoint": URL, "base_url": URL}, {"base_url": " "}])
def test_ambiguous_or_missing_url(kwargs):
    with pytest.raises(ValueError):
        vnrobo_client.VnRoboClient("dummy", "r1", **kwargs)


def test_transport_errors_do_not_log_details(monkeypatch, caplog):
    post = Mock(side_effect=[requests.Timeout("sensitive"), Mock(status_code=400, text="sensitive")])
    monkeypatch.setattr(requests.Session, "post", post)
    client = vnrobo_client.VnRoboClient("dummy", "r1", URL)
    assert not client.send()
    assert not client.send()
    assert "sensitive" not in caplog.text


def test_missing_requests(monkeypatch):
    monkeypatch.setattr(vnrobo_client, "requests", None)
    assert not vnrobo_client.VnRoboClient("dummy", "r1", URL).send()
