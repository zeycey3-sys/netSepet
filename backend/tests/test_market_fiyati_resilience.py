import requests

from services import market_fiyati


class FakeResponse:
    def __init__(
        self,
        data=None,
        status_code=200,
    ):
        self._data = (
            data
            if data is not None
            else {"content": []}
        )
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"HTTP {self.status_code}",
                response=self,
            )

    def json(self):
        return self._data


def make_payload(query="elma"):
    return {
        "keywords": query,
        "pages": 0,
        "size": 24,
        "latitude": 42.0,
        "longitude": 35.0,
        "distance": 3,
    }


def setup_function():
    market_fiyati.clear_market_fiyati_cache()


def test_successful_response_is_cached(monkeypatch):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        return FakeResponse(
            {
                "content": [
                    {
                        "title": "Elma",
                        "productDepotInfoList": [],
                    }
                ]
            }
        )

    monkeypatch.setattr(
        market_fiyati.requests,
        "post",
        fake_post,
    )

    payload = make_payload()

    first = market_fiyati._post_market_fiyati_search(
        payload,
        "test",
    )
    second = market_fiyati._post_market_fiyati_search(
        payload,
        "test",
    )

    assert first == second
    assert call_count == 1


def test_connection_error_is_retried(monkeypatch):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1

        if call_count < 3:
            raise requests.ConnectionError(
                "geçici bağlantı hatası"
            )

        return FakeResponse({"content": []})

    monkeypatch.setattr(
        market_fiyati.requests,
        "post",
        fake_post,
    )
    monkeypatch.setattr(
        market_fiyati.time,
        "sleep",
        lambda _seconds: None,
    )

    result = market_fiyati._post_market_fiyati_search(
        make_payload("süt"),
        "test",
    )

    assert result == {"content": []}
    assert call_count == 3


def test_retryable_http_status_is_retried(
    monkeypatch,
):
    responses = [
        FakeResponse(status_code=503),
        FakeResponse(status_code=429),
        FakeResponse(
            {"content": [{"title": "Pirinç"}]},
            status_code=200,
        ),
    ]

    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        response = responses[call_count]
        call_count += 1
        return response

    monkeypatch.setattr(
        market_fiyati.requests,
        "post",
        fake_post,
    )
    monkeypatch.setattr(
        market_fiyati.time,
        "sleep",
        lambda _seconds: None,
    )

    result = market_fiyati._post_market_fiyati_search(
        make_payload("pirinç"),
        "test",
    )

    assert result == {
        "content": [{"title": "Pirinç"}]
    }
    assert call_count == 3


def test_failed_response_is_not_cached(monkeypatch):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        raise requests.ConnectionError(
            "bağlantı kurulamadı"
        )

    monkeypatch.setattr(
        market_fiyati.requests,
        "post",
        fake_post,
    )
    monkeypatch.setattr(
        market_fiyati.time,
        "sleep",
        lambda _seconds: None,
    )

    payload = make_payload("şampuan")

    first = market_fiyati._post_market_fiyati_search(
        payload,
        "test",
    )
    second = market_fiyati._post_market_fiyati_search(
        payload,
        "test",
    )

    assert first is None
    assert second is None

    # Her çağrı kendi üç denemesini yapmalı; başarısız sonuç
    # önbellekten dönmemeli.
    assert call_count == 6


def test_non_retryable_http_error_stops_immediately(
    monkeypatch,
):
    call_count = 0

    def fake_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return FakeResponse(status_code=400)

    monkeypatch.setattr(
        market_fiyati.requests,
        "post",
        fake_post,
    )
    monkeypatch.setattr(
        market_fiyati.time,
        "sleep",
        lambda _seconds: None,
    )

    result = market_fiyati._post_market_fiyati_search(
        make_payload("hatalı"),
        "test",
    )

    assert result is None
    assert call_count == 1
