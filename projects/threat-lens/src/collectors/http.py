"""Shared transport for authorized intelligence sources."""

import json
import logging
import re
import time

import httpx

from src.config_loader import (
    validate_source_url,
    ConfigurationError,
)

logger = logging.getLogger(__name__)


# Collection security limits

MAX_RETRY_DELAY_SECONDS = 60
MAX_RESPONSE_SIZE_BYTES = 50 * 1024 * 1024
STREAM_CHUNK_SIZE = 65536


class CollectionError(Exception):
    """Raised when intelligence collection fails."""


class ResponseValidationError(CollectionError):
    """Raised when an intelligence response is invalid."""


def reject_duplicate_keys(pairs: list[tuple]) -> dict:
    """Reject ambiguous JSON objects."""

    result = {}

    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key detected.")

        result[key] = value

    return result


def reject_invalid_constant(value: str):
    """Reject nonstandard JSON numeric constants."""

    raise ValueError("Invalid JSON numeric constant.")


class HTTPCollector:
    """Retrieve authorized feeds with bounded streaming and retries."""

    content_types = ("application/json",)
    request_interval = 0.0

    def __init__(self, source: dict, settings: dict):
        self.source = source
        self.next_request = 0.0

        self.url = self.source["url"]

        collection = settings.get("collection")

        if not isinstance(collection, dict):
            raise ConfigurationError(
                "Invalid collection configuration."
            )

        self.timeout = collection.get(
            "request_timeout_seconds"
        )

        self.max_retries = collection.get(
            "max_retries"
        )

        self.retry_delay = collection.get(
            "retry_delay_seconds"
        )

        self.max_response_size = collection.get(
            "max_response_size_bytes"
        )

        self._validate_limits()

    def _validate_limits(self):
        """Validate resource consumption limits."""

        limits = {
            "timeout": (
                self.timeout,
                1,
                120,
            ),
            "max_retries": (
                self.max_retries,
                0,
                5,
            ),
            "retry_delay": (
                self.retry_delay,
                0,
                30,
            ),
            "max_response_size": (
                self.max_response_size,
                1,
                MAX_RESPONSE_SIZE_BYTES,
            ),
        }

        for name, (value, minimum, maximum) in limits.items():

            if (
                type(value) is not int
                or not minimum <= value <= maximum
            ):
                raise ConfigurationError(
                    f"Invalid collection limit: {name}"
                )

    def _validate_response_headers(
        self,
        response: httpx.Response,
    ) -> int | None:
        """Validate response metadata before reading content."""

        content_type = response.headers.get(
            "content-type",
            "",
        ).split(";")[0].strip().lower()

        if content_type not in self.content_types:
            raise ResponseValidationError(
                "Unexpected response content type."
            )

        content_encoding = response.headers.get(
            "content-encoding",
            "identity",
        ).strip().lower()

        if content_encoding != "identity":
            raise ResponseValidationError(
                "Compressed responses are prohibited."
            )

        content_length = response.headers.get(
            "content-length"
        )

        if content_length is None:
            return None

        if not re.fullmatch(
            r"[0-9]{1,20}",
            content_length,
        ):
            raise ResponseValidationError(
                "Invalid Content-Length header."
            )

        declared_size = int(content_length)

        if declared_size > self.max_response_size:
            raise ResponseValidationError(
                "Declared response size exceeds limits."
            )

        return declared_size

    def _download(self, client: httpx.Client, params: dict | None) -> bytes:
        """Download a response while enforcing size limits."""

        with client.stream("GET", self.url, params=params) as response:

            response.raise_for_status()

            declared_size = (
                self._validate_response_headers(response)
            )

            data = bytearray()

            for chunk in response.iter_bytes(
                chunk_size=STREAM_CHUNK_SIZE
            ):

                if (
                    len(data) + len(chunk)
                    > self.max_response_size
                ):
                    raise ResponseValidationError(
                        "Response exceeded maximum allowed size."
                    )

                data.extend(chunk)

            if not data:
                raise ResponseValidationError(
                    "Empty intelligence response."
                )

            if (
                declared_size is not None
                and len(data) != declared_size
            ):
                raise ResponseValidationError(
                    "Response size does not match Content-Length."
                )

            return bytes(data)

    def _calculate_retry_delay(
        self,
        attempt: int,
    ) -> int:
        """Calculate bounded exponential backoff."""

        return min(
            self.retry_delay * (2 ** attempt),
            MAX_RETRY_DELAY_SECONDS,
        )
    def fetch(self, params: dict | None = None, headers: dict | None = None) -> bytes:
        self._validate_limits()
        validate_source_url(self.url, self.source.get("allowed_hosts", []))
        with httpx.Client(
            timeout=self.timeout,
            verify=True,
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": "ThreatLens/0.1.0",
                "Accept": ", ".join(self.content_types),
                "Accept-Encoding": "identity",
                **(headers or {}),
            },
        ) as client:
            for attempt in range(self.max_retries + 1):
                delay = self._calculate_retry_delay(attempt)
                if self.request_interval:
                    wait = self.next_request - time.monotonic()
                    if wait > 0:
                        time.sleep(wait)
                    self.next_request = time.monotonic() + self.request_interval
                try:
                    return self._download(client, params)
                except httpx.HTTPStatusError as exc:
                    status = exc.response.status_code
                    if status != 429 and not 500 <= status <= 599:
                        raise CollectionError(f"Unexpected HTTP status: {status}") from None
                    requested_delay = exc.response.headers.get("Retry-After")
                    if requested_delay is not None:
                        if not re.fullmatch(r"[0-9]{1,3}", requested_delay) or int(requested_delay) > MAX_RETRY_DELAY_SECONDS:
                            raise CollectionError("Server requested a retry outside the local retry budget.") from None
                        delay = max(delay, int(requested_delay))
                    logger.warning("Retryable HTTP status received: %s", status)
                except (httpx.TimeoutException, httpx.NetworkError):
                    logger.warning("Temporary network failure during collection.")
                except httpx.RequestError:
                    raise CollectionError("Unrecoverable HTTP request failure.") from None
                if attempt < self.max_retries:
                    time.sleep(delay)
        raise CollectionError("Collection failed after all attempts.")


def decode_json(data: bytes):
    return json.loads(
        data,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_invalid_constant,
    )
