"""Meta WhatsApp Cloud API client and WhatsApp login codes. Meta is mocked: nothing is sent."""
from unittest import mock

import pytest

from apps.accounts.sms import SMSDeliveryError, WhatsAppOTPProvider, get_sms_provider
from apps.notifications.providers import DeliveryError, MetaWhatsApp, whatsapp_number

TOKEN = "test-token-not-real"


@pytest.fixture
def meta(settings):
    settings.WHATSAPP_PROVIDER = "meta"
    settings.WHATSAPP_PHONE_NUMBER_ID = "1234567890"
    settings.WHATSAPP_ACCESS_TOKEN = TOKEN
    settings.WHATSAPP_API_VERSION = "v21.0"
    settings.WHATSAPP_DEFAULT_COUNTRY_CODE = "91"
    return settings


def _resp(status=200, data=None):
    r = mock.Mock(status_code=status)
    r.json.return_value = data if data is not None else {"messages": [{"id": "wamid.TEST"}]}
    return r


def test_numbers_get_the_country_code():
    assert whatsapp_number("98765 43210") == "919876543210"
    assert whatsapp_number("+91 98765-43210") == "919876543210"


def test_template_message_shape_and_clean_parameters(meta):
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        result = MetaWhatsApp().send_template("9876543210", "order_confirmation", "en", ["Asha", "", "line one\nline two"])
    assert result.message_id == "wamid.TEST"
    url = post.call_args.args[0]
    body = post.call_args.kwargs["json"]
    assert url == "https://graph.facebook.com/v21.0/1234567890/messages"
    assert post.call_args.kwargs["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert body["to"] == "919876543210"
    params = body["template"]["components"][0]["parameters"]
    # Meta rejects empty parameters and newlines
    assert [p["text"] for p in params] == ["Asha", "-", "line one line two"]


def test_template_without_parameters_has_no_components(meta):
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        MetaWhatsApp().send_template("9876543210", "hello_world", "en_US", [])
    assert "components" not in post.call_args.kwargs["json"]["template"]


def test_meta_errors_are_readable_and_never_contain_the_token(meta):
    err = {"error": {"message": "(#131030) Recipient phone number not in allowed list", "code": 131030,
                     "error_data": {"details": "Recipient phone number not in allowed list"}}}
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp(400, err)):
        with pytest.raises(DeliveryError) as exc:
            MetaWhatsApp().send_template("9876543210", "order_confirmation", "en", ["x"])
    assert "not in allowed list" in str(exc.value)
    assert "#131030" in str(exc.value)
    assert TOKEN not in str(exc.value)
    assert exc.value.retryable is False


def test_rate_limits_are_retried(meta):
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp(429, {"error": {"code": 130429, "message": "Rate limit"}})):
        with pytest.raises(DeliveryError) as exc:
            MetaWhatsApp().send_template("9876543210", "order_confirmation", "en", ["x"])
    assert exc.value.retryable is True


def test_whatsapp_login_code_uses_the_authentication_template(meta):
    meta.OTP_PROVIDER = "whatsapp"
    meta.WHATSAPP_OTP_TEMPLATE = "login_code"
    meta.WHATSAPP_OTP_LANGUAGE = "en"
    meta.WHATSAPP_OTP_COPY_BUTTON = True
    provider = get_sms_provider()
    assert isinstance(provider, WhatsAppOTPProvider)
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        provider.send_otp("+919876543210", "482913")
    template = post.call_args.kwargs["json"]["template"]
    assert template["name"] == "login_code"
    body, button = template["components"]
    assert body == {"type": "body", "parameters": [{"type": "text", "text": "482913"}]}
    assert button == {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": "482913"}]}


def test_whatsapp_login_code_needs_a_template(meta):
    meta.OTP_PROVIDER = "whatsapp"
    meta.WHATSAPP_OTP_TEMPLATE = ""
    with pytest.raises(SMSDeliveryError):
        get_sms_provider().send_otp("+919876543210", "482913")


@pytest.mark.django_db
def test_login_request_reports_the_whatsapp_channel_and_sends_once(meta, client):
    meta.OTP_PROVIDER = "whatsapp"
    meta.OTP_TEST_MODE = False
    meta.WHATSAPP_OTP_TEMPLATE = "login_code"
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        r = client.post("/api/v1/auth/otp/request/", {"phone": "9876500011"}, format="json")
    assert r.status_code in (200, 201), r.json()
    assert r.json()["channel"] == "whatsapp"
    assert r.json()["test_mode"] is False
    meta_calls = [c for c in post.call_args_list if str(c.args[0]).startswith("https://graph.facebook.com/")]
    assert len(meta_calls) == 1
    assert meta_calls[0].kwargs["json"]["to"] == "919876500011"


@pytest.mark.django_db
def test_login_request_fails_cleanly_when_whatsapp_rejects(meta, client):
    meta.OTP_PROVIDER = "whatsapp"
    meta.OTP_TEST_MODE = False
    meta.WHATSAPP_OTP_TEMPLATE = "login_code"
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp(400, {"error": {"code": 132001, "message": "Template does not exist"}})):
        r = client.post("/api/v1/auth/otp/request/", {"phone": "9876500012"}, format="json")
    assert r.status_code == 503
    assert TOKEN not in r.content.decode()


def _meta_calls(post):
    return [c for c in post.call_args_list if str(c.args[0]).startswith("https://graph.facebook.com/")]


@pytest.mark.django_db
def test_text_mode_sends_the_login_code_as_plain_text(meta, client):
    meta.OTP_PROVIDER = "whatsapp"
    meta.OTP_TEST_MODE = False
    meta.WHATSAPP_MESSAGE_MODE = "text"
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        r = client.post("/api/v1/auth/otp/request/", {"phone": "9876500021"}, format="json")
    assert r.status_code in (200, 201), r.json()
    (call,) = _meta_calls(post)
    body = call.kwargs["json"]
    assert body["type"] == "text"
    assert "is your Everfold login code" in body["text"]["body"]
    assert "\u2014" not in body["text"]["body"]


def test_text_mode_explains_the_24_hour_window(meta):
    err = {"error": {"code": 131047, "message": "Re-engagement message"}}
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp(400, err)):
        with pytest.raises(DeliveryError) as exc:
            MetaWhatsApp().send_text("9876543210", "hello")
    assert "24 hours" in str(exc.value)


def test_template_wording_fills_parameters():
    from apps.notifications.whatsapp_templates import body_text, fill

    text = fill(body_text("order_dispatched"), ["Asha", "CAL1", "", "AWB9", "https://x.test/t"])
    assert text.startswith("Hi Asha, your order CAL1 is on its way with -.")
    assert "{{" not in text


@pytest.mark.django_db
def test_listed_test_numbers_keep_the_test_code_and_send_nothing(meta, client):
    meta.OTP_PROVIDER = "whatsapp"
    meta.OTP_TEST_MODE = False
    meta.OTP_TEST_NUMBERS = ["9999999999"]
    with mock.patch("apps.notifications.providers.requests.post", return_value=_resp()) as post:
        r = client.post("/api/v1/auth/otp/request/", {"phone": "9999999999"}, format="json")
        assert r.json()["test_mode"] is True
        assert not _meta_calls(post)
        v = client.post("/api/v1/auth/otp/verify/", {"phone": "9999999999", "code": meta.OTP_TEST_CODE}, format="json")
    assert v.status_code in (200, 201), v.json()


def test_env_file_is_never_read_under_pytest(tmp_path, monkeypatch):
    from common.env import load_env_file

    f = tmp_path / ".env"
    f.write_text("EVERFOLD_PROBE_SECRET=live\n", encoding="utf-8")
    monkeypatch.delenv("EVERFOLD_PROBE_SECRET", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    load_env_file(f)
    import os

    assert "EVERFOLD_PROBE_SECRET" not in os.environ
